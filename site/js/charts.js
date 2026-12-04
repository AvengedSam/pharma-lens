// Chart builders on Observable Plot. Each returns draw(width) so a chart can redraw when its panel resizes.
import * as Plot from "https://cdn.jsdelivr.net/npm/@observablehq/plot@0.6.19/+esm";

export const COLOURS = {
  ink: "#1F2D33", body: "#3B4A50", muted: "#5B6B73", soft: "#8A9AA1", rule: "#E4EDEF",
  teal: "#009AA0", tealDark: "#0B6E73", violet: "#8A6FD0", coral: "#E0566F", neutral: "#9FC3CB",
  spark: "#2F3E46", heatLow: "#F1FAFA", heatHigh: "#4DBDC0", tileLow: "#D3EEF0", tileHigh: "#3AAAB0",
};

const STYLE = { fontFamily: "inherit", fontSize: "11px", color: COLOURS.ink, background: "transparent", overflow: "visible" };
const TIP = { fill: "white", stroke: COLOURS.rule, textPadding: 8 };

function axes(xFormat, yFormat, extra = {}) {
  return [
    Plot.gridY({ stroke: COLOURS.rule, strokeOpacity: 1, ...(extra.gridTicks ? { ticks: extra.gridTicks } : {}) }),
    Plot.axisY({ tickSize: 0, tickPadding: 6, color: COLOURS.muted, label: extra.yLabel ?? null, tickFormat: yFormat,
      ...(extra.gridTicks ? { ticks: extra.gridTicks } : {}) }),
    Plot.axisX({ tickSize: 0, tickPadding: 6, color: COLOURS.muted, label: extra.xLabel ?? null, tickFormat: xFormat,
      ...(extra.xTicks ? { ticks: extra.xTicks } : {}) }),
  ];
}

// Watches a container and redraws the chart when its width changes. Returns a function that stops watching.
export function mount(element, draw) {
  let drawn = 0;
  let frame = 0;
  const render = () => {
    const width = Math.floor(element.clientWidth);
    if (!width || width === drawn) return;
    drawn = width;
    element.replaceChildren(draw(width));
  };
  const observer = new ResizeObserver(() => {
    cancelAnimationFrame(frame);
    frame = requestAnimationFrame(render);
  });
  observer.observe(element);
  render();
  return () => observer.disconnect();
}

// Years on x, one 2px line per series, crosshair with every series in one tooltip, value at the end of each line.
export function lines({ data, series, label, format, tickFormat = format, tipFormat = format, height = 230 }) {
  const names = series.map((s) => s.name);
  const years = [...new Set(data.map((d) => d.year))].sort((a, b) => a - b);
  const byYear = years.map((year) => {
    const row = { year };
    for (const d of data.filter((r) => r.year === year)) row[d.series] = d.value;
    return row;
  });
  const title = (row) => [String(row.year), ...names.filter((n) => row[n] !== undefined).map((n) => `${n}: ${tipFormat(row[n])}`)].join("\n");
  return (width) => Plot.plot({
    width, height, marginLeft: 44, marginRight: 52, marginTop: 14, marginBottom: 26, style: STYLE,
    ariaLabel: label,
    x: { type: "point", domain: years, padding: 0.25 },
    y: { domain: [0, Math.max(...data.map((d) => d.value)) * 1.08], nice: true },
    color: { domain: names, range: series.map((s) => s.colour) },
    marks: [
      ...axes((d) => String(d), tickFormat, { gridTicks: 4 }),
      Plot.ruleY([0], { stroke: COLOURS.rule }),
      Plot.ruleX(byYear, Plot.pointerX({ x: "year", stroke: COLOURS.soft, strokeWidth: 1 })),
      Plot.lineY(data, { x: "year", y: "value", z: "series", stroke: "series", strokeWidth: 2 }),
      Plot.dot(data, Plot.pointerX({ x: "year", y: "value", fill: "series", r: 4, stroke: "white", strokeWidth: 2 })),
      Plot.text(data, Plot.selectLast({ x: "year", y: "value", z: "series", text: (d) => format(d.value),
        dx: 7, textAnchor: "start", fill: COLOURS.body, fontSize: 11 })),
      Plot.tip(byYear, Plot.pointerX({ x: "year", title, ...TIP })),
    ],
  });
}

// US tile grid map: one rounded tile per state, shaded light to dark by value.
export function tileMap({ states, label, format, describe }) {
  const placed = states.filter((s) => s.tile_row !== null && s.tile_col !== null);
  const cols = [...new Set(placed.map((s) => s.tile_col))].sort((a, b) => a - b);
  const rows = [...new Set(placed.map((s) => s.tile_row))].sort((a, b) => a - b);
  const colRange = Array.from({ length: cols.at(-1) - cols[0] + 1 }, (_, i) => cols[0] + i);
  const rowRange = Array.from({ length: rows.at(-1) - rows[0] + 1 }, (_, i) => rows[0] + i);
  const values = placed.map((s) => s.value).filter((v) => v !== null && v > 0);
  const max = values.length ? Math.max(...values) : 1;
  return (width) => {
    const cell = Math.min(46, width / colRange.length);
    return Plot.plot({
      width: Math.min(width, cell * colRange.length), height: cell * rowRange.length * 0.9,
      margin: 0, padding: 0.1, style: STYLE, ariaLabel: label,
      x: { axis: null, domain: colRange },
      y: { axis: null, domain: rowRange },
      color: { type: "linear", domain: [0, max], range: [COLOURS.tileLow, COLOURS.tileHigh] },
      marks: [
        Plot.cell(placed, { x: "tile_col", y: "tile_row", fill: (s) => (s.value > 0 ? s.value : null), rx: 4 }),
        Plot.cell(placed.filter((s) => !(s.value > 0)), { x: "tile_col", y: "tile_row", fill: "#EFF2F3", rx: 4 }),
        Plot.text(placed, { x: "tile_col", y: "tile_row", text: "state_code", fill: COLOURS.ink,
          fontSize: cell < 28 ? 8 : 10, fontWeight: 600 }),
        Plot.tip(placed, Plot.pointer({ x: "tile_col", y: "tile_row", title: describe, ...TIP })),
      ],
    });
  };
}

export function rampLegend(min, max, format) {
  const wrap = document.createElement("div");
  wrap.className = "legend";
  const key = document.createElement("span");
  key.className = "key";
  const low = document.createElement("span");
  low.textContent = format(min);
  const ramp = document.createElement("span");
  ramp.className = "ramp";
  ramp.style.background = `linear-gradient(90deg, ${COLOURS.tileLow}, ${COLOURS.tileHigh})`;
  const high = document.createElement("span");
  high.textContent = format(max);
  key.append(low, ramp, high);
  wrap.append(key);
  return wrap;
}

// Vertical bars, at most 24px thick, rounded at the value end, value on top of each bar.
export function bars({ data, label, format, colour = COLOURS.teal, height = 230 }) {
  return (width) => {
    const plotWidth = width - 44 - 8;
    const band = plotWidth / Math.max(1, data.length);
    const inset = Math.max(2, (band - 24) / 2);
    return Plot.plot({
      width, height, marginLeft: 44, marginRight: 8, marginTop: 20, marginBottom: 26, style: STYLE, ariaLabel: label,
      x: { type: "band", domain: data.map((d) => d.category), padding: 0 },
      y: { domain: [0, Math.max(...data.map((d) => d.value)) * 1.1], nice: true },
      marks: [
        ...axes(null, format, { gridTicks: 4 }),
        Plot.barY(data, { x: "category", y: "value", fill: colour, insetLeft: inset, insetRight: inset, ry2: 4 }),
        Plot.ruleY([0], { stroke: COLOURS.rule }),
        Plot.text(data, { x: "category", y: "value", text: (d) => format(d.value), dy: -8, fill: COLOURS.body, fontSize: 11 }),
        Plot.tip(data, Plot.pointerX({ x: "category", y: "value", title: (d) => `${d.category}\n${format(d.value)}`, ...TIP })),
      ],
    });
  };
}

// Side effects of one drug: cases against PRR, both on log scales. Coral dots meet the signal rule.
export function signalScatter({ points, label, format }) {
  const below = points.filter((p) => !p.is_signal);
  const signals = points.filter((p) => p.is_signal);
  // gridlines and ticks on powers of ten only, so the log scale reads cleanly
  const decades = (values) => {
    const low = Math.floor(Math.log10(Math.min(...values)));
    const high = Math.ceil(Math.log10(Math.max(...values)));
    return Array.from({ length: high - low + 1 }, (_, i) => 10 ** (low + i));
  };
  const yTicks = decades([...points.map((p) => p.prr), 2]);
  const xTicks = decades(points.map((p) => p.cases));
  const tick = (d) => (d < 1 ? String(d) : format.count(d));
  return (width) => Plot.plot({
    width, height: 250, marginLeft: 44, marginRight: 14, marginTop: 26, marginBottom: 38, style: STYLE, ariaLabel: label,
    x: { type: "log", domain: [xTicks[0], xTicks.at(-1)] },
    y: { type: "log", domain: [yTicks[0], yTicks.at(-1)] },
    marks: [
      Plot.gridY(yTicks, { stroke: COLOURS.rule, strokeOpacity: 1 }),
      Plot.axisY(yTicks, { tickSize: 0, tickPadding: 6, color: COLOURS.muted, label: "PRR (log scale)", labelAnchor: "top", labelArrow: "none", tickFormat: tick }),
      Plot.axisX(xTicks, { tickSize: 0, tickPadding: 6, color: COLOURS.muted, label: "Cases reporting it (log scale)", labelAnchor: "center", labelArrow: "none", tickFormat: tick }),
      Plot.ruleY([2], { stroke: COLOURS.coral, strokeOpacity: 0.8 }),
      Plot.text([2], { y: (d) => d, frameAnchor: "right", text: () => "PRR 2", dy: -7, fill: COLOURS.body, fontSize: 10 }),
      Plot.dot(below, { x: "cases", y: "prr", r: 4, fill: COLOURS.neutral, stroke: "white", strokeWidth: 1 }),
      Plot.dot(signals, { x: "cases", y: "prr", r: 4, fill: COLOURS.coral, stroke: "white", strokeWidth: 1 }),
      Plot.tip(points, Plot.pointer({ x: "cases", y: "prr", maxRadius: 24, ...TIP, title: (p) => [
        p.reaction_term,
        `${format.count(p.cases)} cases, PRR ${format.number(p.prr, 2)}, chi-square ${format.number(p.chi, 1)}`,
        p.is_signal ? "Meets the signal rule" : "Below the signal rule",
      ].join("\n") })),
    ],
  });
}

// Small trend line for a KPI tile. Decorative: the tile's own text carries the number.
export function sparkline(values, colour = COLOURS.spark) {
  const points = values.filter((v) => v.y !== null && v.y !== undefined);
  if (points.length < 2) return document.createElement("span");
  const svg = Plot.plot({
    width: 86, height: 42, margin: 4, style: STYLE,
    x: { axis: null }, y: { axis: null, domain: [Math.min(...points.map((p) => p.y)) * 0.92, Math.max(...points.map((p) => p.y)) * 1.04] },
    marks: [
      Plot.lineY(points, { x: "x", y: "y", stroke: colour, strokeWidth: 1.5 }),
      Plot.dot(points, Plot.selectLast({ x: "x", y: "y", fill: colour, r: 2.5 })),
    ],
  });
  svg.setAttribute("aria-hidden", "true");
  svg.classList.add("spark");
  return svg;
}

export function lineLegend(series) {
  const wrap = document.createElement("div");
  wrap.className = "legend";
  for (const s of series) {
    const key = document.createElement("span");
    key.className = "key";
    const swatch = document.createElement("span");
    swatch.className = s.dot ? "dot" : "line";
    swatch.style.background = s.colour;
    const name = document.createElement("span");
    name.textContent = s.name;
    key.append(swatch, name);
    wrap.append(key);
  }
  return wrap;
}
