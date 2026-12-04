// DuckDB-WASM in the browser. Each Parquet file is registered by URL, so DuckDB reads it with
// HTTP range requests: the footer first, then only the row groups a query needs.
import * as duckdb from "https://cdn.jsdelivr.net/npm/@duckdb/duckdb-wasm@1.32.0/+esm";

const FILES = [
  "drugs", "drug_aliases", "us_spend_yearly", "us_state_spend", "us_states",
  "side_effects", "side_effects_quarterly", "side_effect_terms", "side_effect_totals",
  "india_essential_medicines", "india_ceiling_prices", "india_janaushadhi_sales",
  "india_pharma_production", "match_rates", "source_freshness",
];

let connection = null;
let queue = Promise.resolve();

export async function connect() {
  const bundle = await duckdb.selectBundle(duckdb.getJsDelivrBundles());
  const workerUrl = URL.createObjectURL(
    new Blob([`importScripts("${bundle.mainWorker}");`], { type: "text/javascript" }));
  const db = new duckdb.AsyncDuckDB(new duckdb.VoidLogger(), new Worker(workerUrl));
  await db.instantiate(bundle.mainModule, bundle.pthreadWorker);
  URL.revokeObjectURL(workerUrl);
  // Range reads only: never fall back to downloading a whole file.
  await db.open({
    filesystem: { reliableHeadRequests: true, allowFullHTTPReads: false, forceFullHTTPReads: false },
  });

  const base = new URL("data/", document.baseURI);
  await Promise.all(FILES.map((name) => db.registerFileURL(
    `${name}.parquet`, new URL(`${name}.parquet`, base).href, duckdb.DuckDBDataProtocol.HTTP, false)));

  connection = await db.connect();
  try {
    await connection.query("SET enable_http_metadata_cache = true");
  } catch {
    // older builds don't have the setting; queries still work without it
  }
  for (const name of FILES) {
    await connection.query(`CREATE VIEW ${name} AS SELECT * FROM read_parquet('${name}.parquet')`);
  }
}

function plain(value) {
  if (typeof value === "bigint") return Number(value);
  return value;
}

function rows(table) {
  const names = table.schema.fields.map((f) => f.name);
  return table.toArray().map((row) => {
    const out = {};
    for (const name of names) out[name] = plain(row[name]);
    return out;
  });
}

// One query at a time on the single connection; parameters go through a prepared statement.
export function query(sql, ...params) {
  const run = async () => {
    if (params.length === 0) return rows(await connection.query(sql));
    const statement = await connection.prepare(sql);
    try {
      return rows(await statement.query(...params));
    } finally {
      await statement.close();
    }
  };
  const result = queue.then(run, run);
  queue = result.catch(() => {});
  return result;
}
