// Number and date formats. Always en-US, whatever the reader's locale.
const cache = new Map();

function fixed(digits) {
  if (!cache.has(digits)) {
    cache.set(digits, new Intl.NumberFormat("en-US", { minimumFractionDigits: digits, maximumFractionDigits: digits }));
  }
  return cache.get(digits);
}

const missing = (v) => v === null || v === undefined || Number.isNaN(v);

export const number = (v, digits = 0) => (missing(v) ? "--" : fixed(digits).format(v));
export const count = (v) => (missing(v) ? "0" : fixed(0).format(v));
export const percent = (v, digits = 1) => (missing(v) ? "--" : `${fixed(digits).format(v * 100)}%`);

// 287.5bn, 8.34M, 256.6K, 6,036
export function compact(v, digits = 1) {
  if (missing(v)) return "--";
  const size = Math.abs(v);
  if (size >= 1e9) return `${fixed(digits).format(v / 1e9)}bn`;
  if (size >= 1e6) return `${fixed(digits).format(v / 1e6)}M`;
  if (size >= 1e3) return `${fixed(digits).format(v / 1e3)}K`;
  return fixed(0).format(v);
}

export const usd = (v, digits = 1) => (missing(v) ? "--" : `$${compact(v, digits)}`);

export function change(current, previous, year) {
  if (missing(current) || missing(previous) || previous === 0) return "";
  const delta = current / previous - 1;
  return `${delta >= 0 ? "▲" : "▼"} ${fixed(1).format(Math.abs(delta) * 100)}% vs ${year - 1}`;
}

const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];

// "2026-07-01" -> "2026 Q3"
export function quarter(isoDate) {
  const [year, month] = isoDate.split("-").map(Number);
  return `${year} Q${Math.floor((month - 1) / 3) + 1}`;
}

// "2026-10-01" -> "Oct 2026"
export function monthYear(isoDate) {
  const [year, month] = isoDate.split("-").map(Number);
  return `${MONTHS[month - 1]} ${year}`;
}
