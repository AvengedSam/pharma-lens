import { connect, query } from "./db.js";
import * as fmt from "./format.js";
import { COLOURS, mount, lines, tileMap, rampLegend, bars, signalScatter, sparkline, lineLegend } from "./charts.js";

const view = document.getElementById("view");
const searchInput = document.getElementById("drug-search");
const resultsList = document.getElementById("drug-results");

const SOURCE_NAMES = {
  partd: "Medicare Part D", medicaid: "Medicaid", faers: "FAERS",
  nlem: "India essential medicines", nppa: "NPPA ceiling prices",
};
const CARE_LEVELS = { P: "primary", S: "secondary", T: "tertiary" };
const TABLE_LIMIT = 250;

const state = {
  year: null, totals: null, drugs: [], byKey: new Map(), defaultDrug: null, lastDrug: null,
  cleanups: [], token: 0,
};

// ---------- small DOM helpers (all text goes in with textContent) ----------

function el(tag, attrs = {}, ...children) {
  const node = document.createElement(tag);
  for (const [name, value] of Object.entries(attrs)) {
    if (value === null || value === undefined || value === false) continue;
    if (name === "class") node.className = value;
    else if (name === "text") node.textContent = value;
    else node.setAttribute(name, value);
  }
  for (const child of children.flat()) {
    if (child === null || child === undefined || child === false) continue;
    node.append(child instanceof Node ? child : document.createTextNode(String(child)));
  }
  return node;
}

function drugLink(key, name) {
  return el("a", { href: `#/drug/${encodeURIComponent(key)}`, text: name });
}

function rgb(hex) {
  return [1, 3, 5].map((i) => parseInt(hex.slice(i, i + 2), 16));
}

function heatColour(share) {
  const low = rgb(COLOURS.heatLow);
  const high = rgb(COLOURS.heatHigh);
  const t = Math.max(0, Math.min(1, share));
  return `rgb(${low.map((v, i) => Math.round(v + (high[i] - v) * t)).join(",")})`;
}

// columns: [{ label, value(row) -> string | Node, num, heat(row) -> 0..1, cls(row) }]
function table(columns, rows, { tall = false, caption = null } = {}) {
  const head = el("tr", {}, columns.map((c) => el("th", { scope: "col", class: c.num ? "num" : null, text: c.label })));
  const body = el("tbody");
  for (const row of rows) {
    const tr = el("tr");
    for (const c of columns) {
      const value = c.value(row);
      const classes = [c.num ? "num" : "", c.cls ? c.cls(row) : ""].filter(Boolean);
      const td = el("td", { class: classes.join(" ") || null });
      if (value instanceof Node) td.append(value);
      else td.textContent = value ?? "";
      if (c.heat) {
        const share = c.heat(row);
        if (share !== null && share !== undefined && !Number.isNaN(share)) {
          td.style.background = heatColour(share);
          td.classList.add("heat");
        }
      }
      tr.append(td);
    }
    body.append(tr);
  }
  return el("div", { class: `table-wrap${tall ? " tall" : ""}` },
    el("table", {}, caption ? el("caption", { class: "visually-hidden", text: caption }) : null, el("thead", {}, head), body));
}

function tableView(columns, rows) {
  return el("details", { class: "tableview" }, el("summary", { text: "Show the numbers" }), table(columns, rows));
}

function panel(area, title, subtitle = null) {
  const heading = el("h2", { text: title });
  const sub = el("p", { class: "sub", text: subtitle ?? "" });
  if (!subtitle) sub.hidden = true;
  const body = el("div", { class: "chart loading" }, el("p", { class: "empty-note", text: "Loading…" }));
  const node = el("section", { class: `panel area-${area}` }, heading, sub, body);
  return {
    node, body,
    title(text) { heading.textContent = text; },
    subtitle(text) { sub.textContent = text; sub.hidden = !text; },
    show(...children) { body.classList.remove("loading"); body.replaceChildren(...children.flat().filter(Boolean)); },
    note(text) { this.show(el("p", { class: "empty-note", text })); },
  };
}

function chart(target, draw, ...extras) {
  const host = el("div");
  target.show(host, ...extras);
  state.cleanups.push(mount(host, draw));
}

function tile(label) {
  const labelNode = el("p", { class: "label", text: label });
  const value = el("p", { class: "value", text: "…" });
  const caption = el("p", { class: "caption", text: " " });
  const node = el("article", { class: "tile" }, labelNode, value, caption);
  return {
    node,
    set({ text, caption: captionText = "", valueClass = "", captionClass = "", spark = null }) {
      value.textContent = text;
      value.className = `value ${valueClass}`.trim();
      caption.textContent = captionText || " ";
      caption.className = `caption ${captionClass}`.trim();
      node.querySelector(".spark")?.remove();
      if (spark) node.append(spark);
    },
  };
}

function insight(heading, highlight = null, sentence = null) {
  const highlightNode = el("p", { class: "highlight", text: highlight ?? "…" });
  const sentenceNode = el("p", { class: "sentence", text: sentence ?? "" });
  const node = el("article", { class: "insight" }, el("h3", { text: heading }), highlightNode, sentenceNode);
  return {
    node,
    set(value, text) {
      highlightNode.replaceChildren(value instanceof Node ? value : document.createTextNode(value));
      sentenceNode.textContent = text;
    },
  };
}

// Runs one panel's queries; a failure shows in that panel and leaves the rest of the page working.
async function fill(token, target, work) {
  try {
    await work(() => token === state.token);
  } catch (error) {
    console.error(error);
    if (token === state.token && target) target.note("This part couldn't load. Refresh the page to try again.");
  }
}

// ---------- overview ----------

async function overview(token) {
  const year = state.year;
  const totals = state.totals;
  const spendTile = tile(`Part D spending, ${year}`);
  const claimsTile = tile(`Part D claims, ${year}`);
  const casesTile = tile("FAERS cases analysed");
  const signalsTile = tile("Side effect signals");
  const drugsTile = tile("Drugs covered");
  const spend = panel("a", "US drug spending by year, USD billions",
    "Medicaid leaves out rows CMS suppresses, so it is a floor. 2026 Medicaid covers two quarters.");
  const map = panel("b", `Part D drug cost by state, ${year}`, "Hover or tap a state for its drug cost and claims.");
  const top = panel("c", "Top 10 drugs by Part D spending, USD millions", "All years. Select a drug to open its profile.");
  const janAushadhi = panel("d", "India: Jan Aushadhi store sales, crore INR",
    "Government generic medicine stores only. Not India's drug sales.");
  const topDrug = insight("Top drug by Part D spending");
  const topTerm = insight("Most reported side effect");
  const production = insight("India pharma production index");

  view.append(
    el("section", { class: "kpis", "aria-label": "Headline numbers" },
      [spendTile, claimsTile, casesTile, signalsTile, drugsTile].map((t) => t.node)),
    el("div", { class: "grid" }, spend.node, map.node, top.node, janAushadhi.node,
      el("div", { class: "insights" }, topDrug.node, topTerm.node, production.node)),
  );

  casesTile.set({
    text: fmt.compact(totals.total_cases, 2),
    caption: `Received ${fmt.quarter(totals.first_q)} to ${fmt.quarter(totals.last_q)}`,
  });
  drugsTile.set({ text: fmt.count(state.drugs.length), caption: "with data in at least one source" });

  await Promise.all([
    fill(token, spend, async (alive) => {
      const yearly = await query(`
        select year, sum(partd_spending_usd)::double as partd, sum(partd_claims)::double as claims,
               sum(medicaid_reimbursed_usd)::double as medicaid
        from us_spend_yearly group by year order by year`);
      if (!alive()) return;
      const current = yearly.find((r) => r.year === year);
      const previous = yearly.find((r) => r.year === year - 1);
      spendTile.set({
        text: fmt.usd(current?.partd, 1), caption: fmt.change(current?.partd, previous?.partd, year), captionClass: "up",
        spark: sparkline(yearly.filter((r) => r.partd !== null).map((r) => ({ x: r.year, y: r.partd }))),
      });
      claimsTile.set({
        text: fmt.compact(current?.claims, 2), caption: fmt.change(current?.claims, previous?.claims, year), captionClass: "up",
        spark: sparkline(yearly.filter((r) => r.claims !== null).map((r) => ({ x: r.year, y: r.claims }))),
      });
      const total = current?.partd;
      const [best] = await query(`
        select d.drug_key, d.drug_name, y.partd_spending_usd::double as spend
        from us_spend_yearly y join drugs d using (drug_key)
        where y.year = ? and y.partd_spending_usd is not null
        order by spend desc limit 1`, year);
      if (!alive()) return;
      topDrug.set(drugLink(best.drug_key, best.drug_name),
        `$${fmt.number(best.spend / 1e9, 1)} billion in ${year}, ${fmt.percent(best.spend / total, 1)} of all Part D drug spending.`);
      drawSpendLines(spend, yearly, 1e9);
    }),
    fill(token, map, async (alive) => {
      const states = await query(`
        select s.state_code, s.state_name, s.tile_row, s.tile_col, t.cost, t.claims
        from us_states s left join (
          select state_code, sum(total_drug_cost_usd)::double as cost, sum(claims)::double as claims
          from us_state_spend where year = ? group by state_code
        ) t using (state_code)
        order by s.state_code`, year);
      if (alive()) drawStateMap(map, states, "Part D drug cost by state");
    }),
    fill(token, top, async (alive) => {
      const rows = await query(`
        with top as (
          select drug_key, sum(partd_spending_usd) as total from us_spend_yearly
          group by drug_key order by total desc nulls last limit 10
        )
        select t.drug_key, d.drug_name, t.total::double as total, y.year, y.partd_spending_usd::double as spend
        from top t join drugs d using (drug_key) join us_spend_yearly y using (drug_key)
        where y.partd_spending_usd is not null
        order by total desc, y.year`);
      if (!alive()) return;
      const years = [...new Set(rows.map((r) => r.year))].sort((a, b) => a - b);
      const drugs = [];
      for (const r of rows) {
        let drug = drugs.find((d) => d.drug_key === r.drug_key);
        if (!drug) drugs.push(drug = { drug_key: r.drug_key, drug_name: r.drug_name });
        drug[r.year] = r.spend / 1e6;
      }
      const max = Math.max(...rows.map((r) => r.spend / 1e6));
      top.show(table([
        { label: "Drug", value: (d) => drugLink(d.drug_key, d.drug_name) },
        ...years.map((y) => ({ label: String(y), num: true, value: (d) => fmt.number(d[y], 0), heat: (d) => (d[y] ?? null) / max })),
      ], drugs, { tall: true, caption: "Top 10 drugs by Part D spending, USD millions" }));
    }),
    fill(token, janAushadhi, async (alive) => {
      const data = await query(`
        select financial_year as category, min(financial_year_start) as start_year, sum(sales_crore_inr)::double as value
        from india_janaushadhi_sales group by financial_year order by start_year`);
      if (!alive()) return;
      const crore = (v) => fmt.number(v, 0);
      chart(janAushadhi, bars({ data, label: "Jan Aushadhi store sales by financial year, crore INR", format: crore }),
        tableView([
          { label: "Financial year", value: (d) => d.category },
          { label: "Sales, crore INR", num: true, value: (d) => fmt.number(d.value, 1) },
        ], data));
    }),
    fill(token, null, async (alive) => {
      const [pairs] = await query(`
        select count(*)::double as pairs, count(*) filter (where is_signal)::double as signals from side_effects`);
      if (alive()) {
        signalsTile.set({ text: fmt.compact(pairs.signals, 1), valueClass: "coral", caption: `of ${fmt.count(pairs.pairs)} pairs checked` });
      }
    }),
    fill(token, null, async (alive) => {
      const [term] = await query("select reaction_term, cases::double as cases from side_effect_terms order by cases desc limit 1");
      if (alive()) {
        topTerm.set(term.reaction_term,
          `${fmt.count(term.cases)} cases report it, ${fmt.percent(term.cases / totals.total_cases, 1)} of all cases analysed.`);
      }
    }),
    fill(token, null, async (alive) => {
      const [latest] = await query(`
        with latest as (select max(month_start) as month_start from india_pharma_production),
        base as (
          select max(p.base_year) as base_year from india_pharma_production p join latest using (month_start)
        )
        select cast(p.month_start as varchar) as month, p.base_year, p.index_value::double as index_value,
               p.growth_rate_pct::double as growth
        from india_pharma_production p join latest using (month_start) join base using (base_year)`);
      if (!alive()) return;
      const growth = latest.growth === null ? ""
        : ` ${latest.growth >= 0 ? "Up" : "Down"} ${fmt.number(Math.abs(latest.growth), 1)}% on a year earlier.`;
      production.set(fmt.number(latest.index_value, 1),
        `${fmt.monthYear(latest.month)}, base ${latest.base_year} = 100.${growth} Volume, not sales.`);
    }),
  ]);
}

function drawSpendLines(target, yearly, unit) {
  const series = [
    { name: "Part D spending", key: "partd", colour: COLOURS.teal },
    { name: "Medicaid reimbursed", key: "medicaid", colour: COLOURS.violet },
  ];
  const data = [];
  for (const r of yearly) {
    for (const s of series) {
      if (r[s.key] !== null && r[s.key] !== undefined) data.push({ year: r.year, series: s.name, value: r[s.key] / unit });
    }
  }
  if (!data.length) {
    target.note("No US spending recorded for this drug.");
    return;
  }
  const word = unit === 1e9 ? "billions" : unit === 1e6 ? "millions" : "thousands";
  const short = unit === 1e9 ? "bn" : unit === 1e6 ? "M" : "K";
  const label = (v) => fmt.number(v, v >= 100 ? 0 : 1);
  const shown = series.filter((s) => data.some((d) => d.series === s.name));
  const tickDigits = Math.max(...data.map((d) => d.value)) < 10 ? 1 : 0;
  chart(target, lines({
    data, series: shown, label: `US spending by year, USD ${word}`, format: label,
    tickFormat: (v) => fmt.number(v, tickDigits), tipFormat: (v) => `$${fmt.number(v, 1)}${short}`,
  }), lineLegend(shown), tableView([
    { label: "Year", value: (r) => String(r.year) },
    ...shown.map((s) => ({ label: `${s.name}, USD ${word}`, num: true, value: (r) => (r[s.key] === null ? "" : fmt.number(r[s.key] / unit, 2)) })),
  ], yearly.filter((r) => shown.some((s) => r[s.key] !== null))));
}

function drawStateMap(target, states, label) {
  const withValue = states.map((s) => ({ ...s, value: s.cost }));
  const costs = withValue.map((s) => s.value).filter((v) => v > 0);
  if (!costs.length) {
    target.note(`No Part D state data for this drug in ${state.year}.`);
    return;
  }
  const describe = (s) => (s.cost > 0
    ? `${s.state_name}\n${fmt.usd(s.cost, 1)} drug cost\n${fmt.compact(s.claims, 1)} claims`
    : `${s.state_name}\nNo Part D data`);
  chart(target, tileMap({ states: withValue, label, describe }),
    rampLegend(0, Math.max(...costs), (v) => fmt.usd(v, 1)),
    tableView([
      { label: "State", value: (s) => s.state_name },
      { label: "Drug cost", num: true, value: (s) => fmt.usd(s.cost, 2) },
      { label: "Claims", num: true, value: (s) => fmt.count(s.claims) },
    ], [...withValue].filter((s) => s.cost > 0).sort((a, b) => b.cost - a.cost)));
}

// ---------- drug profile ----------

function sourceChips(drug) {
  const sources = [
    ["Part D", drug.has_partd], ["Medicaid", drug.has_medicaid], ["FAERS", drug.has_faers],
    ["India list", drug.is_essential_medicine_india], ["NPPA price", drug.has_ceiling_price_india],
  ];
  return el("div", { class: "chips", "aria-label": "Sources with data for this drug" },
    sources.map(([name, on]) => el("span", { class: on ? "chip" : "chip off", text: on ? name : `No ${name}` })));
}

async function drugPage(token, requested) {
  const key = requested ?? state.lastDrug ?? state.defaultDrug;
  const drug = state.byKey.get(key);
  if (!drug) {
    view.append(el("p", { class: "status error", text: "That drug isn't in the data. Search for another one above." }));
    return;
  }
  state.lastDrug = key;
  document.querySelector('.pill[data-page="drug"]').setAttribute("href", `#/drug/${encodeURIComponent(key)}`);
  document.title = `${drug.drug_name} | Pharma Lens`;
  const year = state.year;

  const picker = el("article", { class: "tile picker" },
    el("p", { class: "label", text: "Drug profile" }), el("p", { class: "value", text: drug.drug_name }), sourceChips(drug));
  const spendTile = tile(`Part D spending, ${year}`);
  const claimsTile = tile(`Part D claims, ${year}`);
  const casesTile = tile("FAERS cases naming it");
  const signalsTile = tile("Side effect signals");
  const spend = panel("a", "US spending on this drug",
    "Medicaid leaves out rows CMS suppresses, so it is a floor. 2026 Medicaid covers two quarters.");
  const map = panel("b", `Part D drug cost by state, ${year}`, "Hover or tap a state for its drug cost and claims.");
  const effects = panel("c", "Reported side effects, most reported first", "Cases that name this drug as a suspect.");
  const scatter = panel("d", "Side effect signals for this drug",
    "Each dot is a side effect. Coral dots meet the rule: PRR at least 2, chi-square at least 4, 3 or more cases.");
  const prices = panel("e", "India: NPPA ceiling prices");
  const nlem = panel("f", "India: essential medicines list", "National List of Essential Medicines 2022.");
  const strongest = insight("Strongest signal");
  const mostReported = insight("Most reported side effect");
  const readFirst = insight("Read this first", "A signal is not proof",
    "It means the side effect is reported unusually often with this drug. Anyone can file a report and reports aren't checked. This isn't medical advice.");

  view.append(
    el("section", { class: "kpis", "aria-label": `Headline numbers for ${drug.drug_name}` },
      picker, spendTile.node, claimsTile.node, casesTile.node, signalsTile.node),
    el("div", { class: "grid drug" }, spend.node, map.node, effects.node, scatter.node, prices.node, nlem.node,
      el("div", { class: "insights" }, strongest.node, mostReported.node, readFirst.node)),
  );

  const period = `Received ${fmt.quarter(state.totals.first_q)} to ${fmt.quarter(state.totals.last_q)}`;

  await Promise.all([
    fill(token, spend, async (alive) => {
      const yearly = await query(`
        select year, partd_spending_usd::double as partd, partd_claims::double as claims,
               medicaid_reimbursed_usd::double as medicaid
        from us_spend_yearly where drug_key = ? order by year`, key);
      if (!alive()) return;
      const current = yearly.find((r) => r.year === year);
      const previous = yearly.find((r) => r.year === year - 1);
      spendTile.set({
        text: fmt.usd(current?.partd, 2),
        caption: current?.partd ? fmt.change(current.partd, previous?.partd, year) : "No Part D spending",
        captionClass: "up",
        spark: sparkline(yearly.filter((r) => r.partd !== null).map((r) => ({ x: r.year, y: r.partd }))),
      });
      claimsTile.set({
        text: current?.claims ? fmt.compact(current.claims, 2) : "--",
        caption: current?.claims ? fmt.change(current.claims, previous?.claims, year) : "No Part D claims",
        captionClass: "up",
        spark: sparkline(yearly.filter((r) => r.claims !== null).map((r) => ({ x: r.year, y: r.claims }))),
      });
      const largest = Math.max(0, ...yearly.flatMap((r) => [r.partd ?? 0, r.medicaid ?? 0]));
      // billions only when the line clears 2bn, so small drugs don't plot as 0.8 and 0.1
      const unit = largest >= 2e9 ? 1e9 : largest >= 2e6 ? 1e6 : 1e3;
      if (largest > 0) spend.title(`US spending on this drug, USD ${unit === 1e9 ? "billions" : unit === 1e6 ? "millions" : "thousands"}`);
      drawSpendLines(spend, yearly, unit);
    }),
    fill(token, map, async (alive) => {
      const states = await query(`
        select s.state_code, s.state_name, s.tile_row, s.tile_col, t.cost, t.claims
        from us_states s left join (
          select state_code, sum(total_drug_cost_usd)::double as cost, sum(claims)::double as claims
          from us_state_spend where drug_key = ? and year = ? group by state_code
        ) t using (state_code)
        order by s.state_code`, key, year);
      if (alive()) drawStateMap(map, states, `Part D drug cost by state for ${drug.drug_name}`);
    }),
    fill(token, effects, async (alive) => {
      const [rows, quarters] = [
        await query(`
          select reaction_term, cases::double as cases, prr::double as prr, chi_square::double as chi, is_signal
          from side_effects where drug_key = ? order by cases desc, reaction_term`, key),
        await query(`
          select cast(quarter_start as varchar) as quarter, cases::double as cases
          from side_effects_quarterly where drug_key = ? order by quarter`, key),
      ];
      if (!alive()) return;
      const signals = rows.filter((r) => r.is_signal);
      casesTile.set({
        text: drug.faers_cases ? fmt.compact(drug.faers_cases, 1) : "0", caption: period,
        spark: sparkline(quarters.map((q, i) => ({ x: i, y: q.cases })), COLOURS.coral),
      });
      signalsTile.set({ text: fmt.count(signals.length), valueClass: "coral", caption: `of ${fmt.count(rows.length)} side effects reported` });

      if (!rows.length) {
        effects.note("No FAERS case names this drug as a suspect.");
        scatter.note("No side effects to plot.");
        strongest.set("None", "No FAERS case names this drug as a suspect.");
        mostReported.set("None", "No FAERS case names this drug as a suspect.");
        return;
      }
      const maxCases = rows[0].cases;
      effects.show(
        table([
          { label: "Side effect", value: (r) => r.reaction_term },
          { label: "Cases", num: true, value: (r) => fmt.count(r.cases), heat: (r) => r.cases / maxCases },
          { label: "PRR", num: true, value: (r) => (r.cases >= 3 && r.prr !== null ? fmt.number(r.prr, 2) : "") },
          { label: "Chi-square", num: true, value: (r) => (r.cases >= 3 && r.chi !== null ? fmt.number(r.chi, 1) : "") },
          { label: "Signal", value: (r) => (r.is_signal ? "Signal" : ""), cls: (r) => (r.is_signal ? "flag" : "") },
        ], rows.slice(0, TABLE_LIMIT), { caption: `Reported side effects for ${drug.drug_name}` }),
        rows.length > TABLE_LIMIT
          ? el("p", { class: "empty-note", text: `Showing the ${TABLE_LIMIT} most reported of ${fmt.count(rows.length)}. The chart plots all of them with 3 or more cases.` })
          : null,
      );

      const points = rows.filter((r) => r.cases >= 3 && r.prr > 0);
      if (points.length) {
        chart(scatter, signalScatter({ points, label: `Side effects of ${drug.drug_name}: cases against PRR`, format: fmt }),
          lineLegend([{ name: "Meets the signal rule", colour: COLOURS.coral, dot: true },
            { name: "Below the signal rule", colour: COLOURS.neutral, dot: true }]),
          signals.length ? tableView([
            { label: "Signal", value: (r) => r.reaction_term },
            { label: "Cases", num: true, value: (r) => fmt.count(r.cases) },
            { label: "PRR", num: true, value: (r) => fmt.number(r.prr, 2) },
            { label: "Chi-square", num: true, value: (r) => fmt.number(r.chi, 1) },
          ], [...signals].sort((a, b) => b.chi - a.chi)) : null);
      } else {
        scatter.note("No side effect has 3 or more cases yet, so none can be tested.");
      }

      const best = [...signals].sort((a, b) => b.chi - a.chi || b.cases - a.cases)[0];
      if (best) {
        strongest.set(best.reaction_term,
          `Reported ${fmt.number(best.prr, 1)} times as often as with other drugs, in ${fmt.count(best.cases)} cases.`);
      } else {
        strongest.set("None", "No side effect meets the signal rule for this drug.");
      }
      const top = rows[0];
      mostReported.set(top.reaction_term,
        `${fmt.count(top.cases)} of the ${fmt.count(drug.faers_cases)} cases naming this drug (${fmt.percent(top.cases / drug.faers_cases, 0)}) report it.`);
    }),
    fill(token, prices, async (alive) => {
      const [priced, listed] = [
        await query(`
          select dosage_form_strength as form, unit, ceiling_price_inr::double as price
          from india_ceiling_prices where drug_key = ? order by form`, key),
        await query(`
          select dosage_form_strength as form, level_of_care
          from india_essential_medicines where drug_key = ? order by form`, key),
      ];
      if (!alive()) return;
      const status = listed.length > 0
        ? `On India's essential medicines list (${listed.length} ${listed.length === 1 ? "formulation" : "formulations"})`
        : "Not on India's essential medicines list";
      const priceText = priced.length > 1 ? `. NPPA sets a ceiling price for ${priced.length} formulations.`
        : priced.length === 1 ? ". NPPA sets a ceiling price for 1 formulation." : ". No NPPA ceiling price.";
      prices.subtitle(status + priceText);
      if (priced.length) {
        prices.show(table([
          { label: "Form and strength", value: (r) => r.form },
          { label: "Unit", value: (r) => r.unit },
          { label: "Price (INR)", num: true, value: (r) => fmt.number(r.price, 2) },
        ], priced, { caption: `NPPA ceiling prices for ${drug.drug_name}` }));
      } else {
        prices.note("NPPA doesn't set a ceiling price for this drug.");
      }
      if (listed.length) {
        nlem.show(table([
          { label: "Formulation", value: (r) => r.form },
          { label: "Level of care", value: (r) => r.level_of_care.split(",").map((c) => CARE_LEVELS[c.trim()] ?? c).join(", ") },
        ], listed, { caption: `Essential medicine formulations for ${drug.drug_name}` }));
      } else {
        nlem.note("Not on the list.");
      }
    }),
  ]);
}

// ---------- data quality ----------

async function quality(token) {
  const kpiSpecs = [
    ["Part D spending matched", "partd", "Spending USD on drugs, all years (annual file)", "of Part D drug spending"],
    ["Medicaid spending matched", "medicaid", "Reimbursed USD (unsuppressed rows)", "of Medicaid dollars"],
    ["FAERS mentions matched", "faers", "Primary suspect drug mentions", "of suspect drug mentions"],
    ["NPPA prices matched", "nppa", "Ceiling prices (formulations)", "of ceiling price formulations"],
  ];
  const tiles = kpiSpecs.map(([label]) => tile(label));
  const sourcesTile = tile("Sources");
  const matches = panel("a", "How much of each source matched a drug",
    "Rows under each source show how matches were made. (medium) is lower confidence.");
  const freshness = panel("b", "Latest data in each source");
  const method = panel("d", "How names are matched");
  method.show(el("p", { class: "note", text:
    "Every source names drugs differently. Names are matched to RxNorm ingredients locally first, then through RxNav name search. "
    + "A match made only on a cleaned or completed name counts as medium confidence. Supplies such as needles and test strips are left out of the drug rows." }));

  view.append(
    el("section", { class: "kpis", "aria-label": "Match rates" }, tiles.map((t) => t.node), sourcesTile.node),
    el("div", { class: "grid quality" }, matches.node, freshness.node, method.node,
      el("div", { class: "insights" },
        insight("Signal rule", "PRR ≥ 2, χ² ≥ 4, 3+ cases",
          "From Evans 2001. PRR compares how often a side effect is reported with a drug against all other drugs.").node,
        insight("Side effect terms", `${fmt.count(state.totals.terms)} most reported`,
          "MedDRA allows under 1,000 terms in a publication. A test fails the build at 1,000.").node,
        insight("Checked on every push", "Tests in CI",
          "Unique keys, every drug known, PRR recomputes from the published counts, and match rates stay above their floors.").node)),
  );

  await Promise.all([
    fill(token, matches, async (alive) => {
      const rows = await query("select source, measure, total::double as total, matched::double as matched, matched_share::double as share from match_rates");
      if (!alive()) return;
      kpiSpecs.forEach(([, source, measure, caption], i) => {
        const row = rows.find((r) => r.source === source && r.measure === measure);
        tiles[i].set({ text: fmt.percent(row?.share, 1), valueClass: "teal", caption });
      });
      const order = Object.keys(SOURCE_NAMES);
      const sorted = rows.map((r, i) => ({ ...r, i })).sort((a, b) => order.indexOf(a.source) - order.indexOf(b.source) || a.i - b.i);
      sorted.forEach((r, i) => { r.first = i === 0 || sorted[i - 1].source !== r.source; });
      matches.show(table([
        { label: "Source", value: (r) => (r.first ? SOURCE_NAMES[r.source] ?? r.source : ""), cls: (r) => (r.first ? "group" : "") },
        { label: "Matched", num: true, value: (r) => fmt.percent(r.share, 2), heat: (r) => r.share },
        { label: "What was matched", value: (r) => r.measure },
      ], sorted, { tall: true, caption: "Match rates by source" }));
    }),
    fill(token, freshness, async (alive) => {
      const rows = await query("select source, publisher, latest_period, rows::double as row_count from source_freshness");
      if (!alive()) return;
      sourcesTile.set({ text: fmt.count(rows.length), valueClass: "teal", caption: "public data, free to reuse" });
      freshness.show(table([
        { label: "Source", value: (r) => r.source },
        { label: "Latest", value: (r) => r.latest_period },
        { label: "Rows", num: true, value: (r) => fmt.compact(r.row_count, 1) },
      ], rows, { tall: true, caption: "Latest data in each source" }));
    }),
  ]);
}

// ---------- search ----------

function findDrugs(text) {
  const q = text.trim().toLowerCase();
  if (q.length < 2) return [];
  const found = [];
  for (const d of state.drugs) {
    let score = 9;
    let via = null;
    if (d.lower.startsWith(q)) score = 0;
    else {
      const alias = d.aliases.find((a) => a.lower.startsWith(q));
      if (alias) { score = 1; via = alias.alias; }
      else if (d.lower.includes(q)) score = 2;
      else {
        const inside = d.aliases.find((a) => a.lower.includes(q));
        if (inside) { score = 3; via = inside.alias; }
      }
    }
    if (score < 9) found.push({ drug: d, score, via: via && via.toLowerCase() !== d.lower ? via : null });
  }
  found.sort((a, b) => a.score - b.score || b.drug.spend - a.drug.spend || b.drug.cases - a.drug.cases
    || a.drug.drug_name.localeCompare(b.drug.drug_name));
  return found.slice(0, 8);
}

function setupSearch() {
  let matches = [];
  let active = -1;

  const close = () => {
    resultsList.hidden = true;
    searchInput.setAttribute("aria-expanded", "false");
    searchInput.removeAttribute("aria-activedescendant");
  };
  const choose = (match) => {
    close();
    searchInput.value = "";
    searchInput.blur();
    location.hash = `#/drug/${encodeURIComponent(match.drug.drug_key)}`;
  };
  const render = () => {
    if (searchInput.value.trim().length < 2) {
      close();
      return;
    }
    resultsList.replaceChildren(...(matches.length
      ? matches.map((m, i) => el("li", {
        id: `drug-option-${i}`, role: "option", "data-index": String(i), "aria-selected": i === active ? "true" : "false",
      }, m.drug.drug_name, m.via ? el("span", { class: "alias", text: ` (${m.via})` }) : null))
      : [el("li", { class: "empty", role: "option", "aria-disabled": "true", text: "No drug matches that name" })]));
    resultsList.hidden = false;
    searchInput.setAttribute("aria-expanded", "true");
    if (active >= 0) searchInput.setAttribute("aria-activedescendant", `drug-option-${active}`);
    else searchInput.removeAttribute("aria-activedescendant");
  };

  searchInput.disabled = false;
  searchInput.addEventListener("input", () => {
    matches = findDrugs(searchInput.value);
    active = matches.length ? 0 : -1;
    render();
  });
  searchInput.addEventListener("keydown", (event) => {
    if (event.key === "ArrowDown" && matches.length) {
      active = Math.min(active + 1, matches.length - 1);
      render();
      event.preventDefault();
    } else if (event.key === "ArrowUp" && matches.length) {
      active = Math.max(active - 1, 0);
      render();
      event.preventDefault();
    } else if (event.key === "Enter" && matches[active]) {
      choose(matches[active]);
      event.preventDefault();
    } else if (event.key === "Escape") {
      close();
    }
  });
  searchInput.addEventListener("blur", () => setTimeout(close, 150));
  resultsList.addEventListener("mousedown", (event) => {
    const item = event.target.closest("li[data-index]");
    if (!item) return;
    event.preventDefault();
    choose(matches[Number(item.dataset.index)]);
  });
}

// ---------- routing ----------

function parseHash() {
  const parts = location.hash.replace(/^#\/?/, "").split("/");
  const page = ["overview", "drug", "quality"].includes(parts[0]) ? parts[0] : "overview";
  const key = page === "drug" && parts.length > 1 && parts[1] ? decodeURIComponent(parts.slice(1).join("/")) : null;
  return { page, key };
}

async function route() {
  for (const stop of state.cleanups) stop();
  state.cleanups = [];
  const token = ++state.token;
  const { page, key } = parseHash();
  for (const pill of document.querySelectorAll(".pill")) {
    if (pill.dataset.page === page) pill.setAttribute("aria-current", "page");
    else pill.removeAttribute("aria-current");
  }
  document.title = "Pharma Lens";
  view.replaceChildren();
  if (page === "overview") await overview(token);
  else if (page === "drug") await drugPage(token, key);
  else await quality(token);
}

async function start() {
  const status = document.getElementById("status");
  try {
    await connect();
    status.textContent = "Loading drug names…";
    const drugs = await query(`
      select drug_key, drug_name, has_partd, has_medicaid, has_faers, is_essential_medicine_india, has_ceiling_price_india,
             coalesce(partd_spend_latest_year_usd, 0)::double as spend, coalesce(faers_cases, 0)::double as cases,
             faers_cases::double as faers_cases
      from drugs`);
    const aliases = await query("select alias, drug_key from drug_aliases");
    const [{ year }] = await query("select max(year) as year from us_spend_yearly where partd_spending_usd is not null");
    const [totals] = await query(`
      select total_cases::double as total_cases, cast(first_quarter_start as varchar) as first_q,
             cast(last_quarter_start as varchar) as last_q, published_terms::double as terms
      from side_effect_totals`);

    for (const d of drugs) {
      d.lower = d.drug_name.toLowerCase();
      d.aliases = [];
      state.byKey.set(d.drug_key, d);
    }
    for (const a of aliases) state.byKey.get(a.drug_key)?.aliases.push({ alias: a.alias, lower: a.alias.toLowerCase() });
    state.drugs = drugs;
    state.year = year;
    state.totals = totals;
    state.defaultDrug = drugs.find((d) => d.lower === "atorvastatin")?.drug_key ?? drugs[0].drug_key;

    setupSearch();
    window.addEventListener("hashchange", () => {
      window.scrollTo({ top: 0 });
      route();
    });
    await route();
  } catch (error) {
    console.error(error);
    status.textContent = "The data engine couldn't start in this browser. Try a recent Chrome, Edge, Firefox or Safari.";
    status.classList.add("error");
    if (!status.isConnected) view.replaceChildren(status);
  }
}

start();
