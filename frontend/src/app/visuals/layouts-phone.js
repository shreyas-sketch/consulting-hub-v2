// Portrait drawings for a phone screen, about 370 wide so that the words stay readable. Practice in Pictures and
// the Visual Builder reveal use them in place of the slide-shaped layout of the same key; the editor never lists them.
import { darken, mix, onFill } from "./color";
import { ellipse, poly, polar, rect } from "./path";

const W = 356;
const each = (d, fn) => d.data.items.forEach((it, i) => fn(it, i, `items.${i}`));

function cards(d) {
  let y = 0;
  each(d, (it, i, b) => {
    const h = Math.max(92, d.labelSize(b, W - 112, { hs: 18, ds: 15.5 }).h + 32);
    d.path(rect(0, y, W, h, 14), { fill: d.tint(i, 0.88), el: `c${i}` });
    d.circle(46, y + h / 2, 29, { ...d.paint(i), el: `c${i}` });
    d.icon(`${b}.icon`, 46, y + h / 2, 30, d.on(i));
    d.label(b, i, 92, y + h / 2, { w: W - 112, anchor: "start", valign: "middle", hs: 18, ds: 15.5, detailFill: d.st.ink });
    y += h + 14;
  });
}

// Stops down one line. With a start and an end (the bridge) those are the blocks at the two ends.
const path = (ends) => (d) => {
  const { before, after } = ends ? d.data : {};
  const { ink, bg, dark } = d.st;
  const X = 36;
  const rows = d.data.items.map((_, i) => Math.max(70, d.labelSize(`items.${i}`, W - 92, { hs: 18, ds: 15.5 }).h + 14));
  const block = (ref, y, fill) => {
    const h = d.measure(d.data[ref], W - 40, 17, 700).h + 32;
    d.path(rect(0, y, W, h, 14), { fill });
    d.text(ref, W / 2, y + h / 2, { w: W - 40, size: 17, weight: 700, valign: "middle", fill: onFill(fill) });
    return h;
  };
  let y = before ? block("before", 0, mix(ink, bg, dark ? 0.75 : 0.85)) : 0;
  const end = y + rows.reduce((a, h) => a + h, 0);
  const road = dark ? mix(bg, "#ffffff", 0.3) : mix(ink, bg, 0.2);
  const [from, to] = [before ? y + 12 : y, after ? end - 12 : end];
  d.line([[X, from], [X, to]], { stroke: road, sw: 20 });
  d.line([[X, from + 4], [X, to - 4]], { stroke: "#ffffff", sw: 2, dash: [9, 8] });
  each(d, (it, i, b) => {
    const cy = y + rows[i] / 2;
    d.circle(X, cy, 28, { ...d.paint(i), stroke: bg, sw: 3, el: `c${i}` });
    d.icon(`${b}.icon`, X, cy, 28, d.on(i));
    d.label(b, i, 82, cy, { w: W - 92, anchor: "start", valign: "middle", hs: 18, ds: 15.5 });
    y += rows[i];
  });
  if (after) block("after", y, d.base(0));
};

function funnel(d) {
  const n = d.data.items.length;
  const cut = (W - 170) / n;
  let y = 0;
  each(d, (it, i, b) => {
    const [a, z] = [W - i * cut, W - (i + 1) * cut];
    d.shape(poly([[(W - a) / 2, y], [(W + a) / 2, y], [(W + z) / 2, y + 82], [(W - z) / 2, y + 82]], 8), i);
    d.text(`${b}.value`, W / 2, y + 8, { w: z - 20, size: 29, weight: 700, fill: d.on(i), max: 1 });
    d.text(`${b}.label`, W / 2, y + 48, { w: z - 16, size: 16, weight: 700, fill: d.on(i), max: 1 });
    y += 90 + d.text(`${b}.detail`, W / 2, y + 88, { w: W, size: 15 }) + 14;
  });
}

function radar(d) {
  const { labels, series: [s] } = d.data;
  const { ink, muted, bg, dark } = d.st;
  const R = 104;
  const at = (i, r) => polar(0, 0, r, -90 + (i * 360) / labels.length);
  const len = (v) => Math.max(5, (v / Math.max(10, ...s.values)) * R);
  const faint = mix(muted, bg, dark ? 0.6 : 0.7);
  [0.25, 0.5, 0.75, 1].forEach((k) => d.path(poly(labels.map((_, i) => at(i, R * k))), { stroke: faint, sw: k === 1 ? 1.8 : 1 }));
  labels.forEach((_, i) => d.line([[0, 0], at(i, R)], { stroke: faint, sw: 1 }));
  const web = poly(s.values.map((v, i) => at(i, len(v))));
  d.path(web, { fill: d.base(0), op: 0.24, el: "c0" });
  d.path(web, { stroke: d.base(0), sw: 3.5, el: "c0" });
  labels.forEach((_, i) => {
    d.circle(...at(i, len(s.values[i])), 6, { fill: d.base(i), stroke: bg, sw: 2, el: `c${i}` });
    const [lx, ly] = at(i, R + 12);
    const mid = Math.abs(lx) < 12;
    const o = { w: mid ? 200 : 88, anchor: mid ? "middle" : lx > 0 ? "start" : "end" };
    const h = d.measure(labels[i], o.w, 14.5, 700).h;
    const y = mid ? (ly < 0 ? ly - h - 24 : ly) : ly - (h + 24) / 2;
    d.text(`labels.${i}`, lx, y, { ...o, size: 14.5, weight: 700, fill: ink });
    d.text(`v0.${i}`, lx, y + h, { ...o, value: String(s.values[i]), size: 19, weight: 700, fill: d.text4(i) });
  });
}

// Layers, narrow at the top.
function levels(d) {
  const n = d.data.items.length;
  let y = 0;
  each(d, (it, i, b) => {
    const [a, z] = [190 + (i * (W - 190)) / n, 190 + ((i + 1) * (W - 190)) / n];
    d.shape(poly([[(W - a) / 2, y], [(W + a) / 2, y], [(W + z) / 2, y + 54], [(W - z) / 2, y + 54]], 7), i);
    d.text(`${b}.label`, W / 2, y + 27, { w: a - 24, size: 16.5, weight: 700, fill: d.on(i), valign: "middle", max: 2, maxH: 46 });
    y += 62 + (it.detail ? d.text(`${b}.detail`, W / 2, y + 59, { w: W, size: 15 }) + 8 : 0);
  });
}

// A ring of icons, then each step in words.
function wheel(d) {
  const n = d.data.items.length;
  const R = 104;
  const at = (i) => polar(W / 2, R + 28, R, -90 + (i * 360) / n);
  d.path(ellipse(W / 2, R + 28, R), { stroke: d.st.faint, sw: 9 });
  if (d.data.centre) d.text("centre", W / 2, R + 28, { w: 120, size: 17, weight: 700, valign: "middle", max: 3 });
  each(d, (it, i, b) => { d.circle(...at(i), 27, { ...d.paint(i), el: `c${i}` }); d.icon(`${b}.icon`, ...at(i), 27, d.on(i)); });
  let y = R * 2 + 82;
  each(d, (it, i, b) => {
    d.circle(15, y + 12, 14, { ...d.paint(i), el: `c${i}` });
    d.text(`n${i}`, 15, y + 12, { value: String(i + 1), size: 15, weight: 700, valign: "middle", fill: d.on(i) });
    y += d.label(b, i, 42, y, { w: W - 42, anchor: "start", hs: 17, ds: 15 }) + 16;
  });
}

// One topic joined to several points: the topic below what leads to it (causes), or above what comes from it.
const joined = (below) => (d) => {
  const bases = d.data.items || d.data.branches;
  const key = d.data.items ? "items" : "branches";
  const fill = d.base(0);
  const name = d.data.centre || "";
  const ch = name ? d.measure(name, W - 40, 18, 700).h + 30 : 0;
  const lead = bases.map((x, i) => (x.leaves || []).map((_, j) => `${key}.${i}.leaves.${j}.label`));
  const hs = bases.map((x, i) => (x.leaves ? d.measure(x.label, W - 116, 17, 700).h + lead[i].reduce((a, r) => a + d.measure(d.get(r), W - 116, 15).h + 2, 0) : d.labelSize(`${key}.${i}`, W - 116, { hs: 17, ds: 15 }).h) + 26);
  const total = hs.reduce((a, h) => a + h + 10, 0);
  const top = below || !ch ? 0 : ch + 12;
  const mid = (i) => top + hs.slice(0, i).reduce((a, h) => a + h + 10, 0) + hs[i] / 2;
  if (ch) d.line([[16, below ? mid(0) : ch - 4], [16, below ? total + 6 : mid(hs.length - 1)]], { stroke: d.st.faint, sw: 5 });
  bases.forEach((x, i) => {
    const [cy, h, b] = [mid(i), hs[i], `${key}.${i}`];
    if (ch) d.line([[16, cy], [34, cy]], { stroke: d.st.faint, sw: 5 });
    d.path(rect(32, cy - h / 2, W - 32, h, 12), { fill: d.tint(i, 0.88), el: `c${i}` });
    d.circle(64, cy, 22, { ...d.paint(i), el: `c${i}` });
    d.icon(`${b}.icon`, 64, cy, 23, d.on(i));
    if (!x.leaves) d.label(b, i, 98, cy, { w: W - 116, anchor: "start", valign: "middle", hs: 17, ds: 15, detailFill: d.st.ink });
    else {
      let y = cy - h / 2 + 12;
      y += d.text(`${b}.label`, 98, y, { w: W - 116, size: 17, weight: 700, anchor: "start", fill: d.text4(i) }) + 2;
      lead[i].forEach((r) => { y += d.text(r, 98, y, { w: W - 116, size: 15, anchor: "start" }) + 2; });
    }
  });
  if (!ch) return;
  const y = below ? total + 4 : 0;
  d.path(rect(0, y, W, ch, 14), { fill });
  d.text("centre", W / 2, y + ch / 2, { w: W - 40, size: 18, weight: 700, valign: "middle", fill: onFill(fill) });
};

// Key figures, two in a row.
function tiles(d) {
  const n = d.data.items.length;
  const cw = (W - 12) / 2;
  let y = 0;
  for (let r = 0; r < n; r += 2) {
    const row = [r, r + 1].filter((i) => i < n);
    const w = row.length === 1 ? W : cw;
    const h = Math.max(...row.map((i) => d.measure(d.data.items[i].value, w - 24, 32, 700).h + d.labelSize(`items.${i}`, w - 24, { hs: 16, ds: 14.5 }).h)) + 38;
    row.forEach((i, c) => {
      const x = c * (cw + 12);
      d.path(rect(x, y, w, h, 14), { fill: d.tint(i, 0.86), el: `c${i}` });
      const v = d.text(`items.${i}.value`, x + w / 2, y + 14, { w: w - 24, size: 32, weight: 700, fill: d.text4(i) });
      d.label(`items.${i}`, i, x + w / 2, y + 20 + v, { w: w - 24, hs: 16, ds: 14.5, fill: d.st.ink });
    });
    y += h + 12;
  }
}

// Sides one under the other, each with its points. The iceberg gets a water line and a deep lower half.
const sides = (ice) => (d) => {
  let y = 0;
  d.data.sides.forEach((s, i) => {
    const deep = ice && i === 1;
    const fill = deep ? darken(d.base(0), 0.28) : d.tint(i, 0.88);
    const ink = deep ? "#ffffff" : d.st.ink;
    const refs = s.points.map((_, j) => `sides.${i}.points.${j}`);
    const ph = refs.map((r) => d.labelSize(r, W - 62, { hs: 16, ds: 14.5 }).h + 9);
    const h = 66 + ph.reduce((a, x) => a + x, 0) + 6;
    d.path(rect(0, y, W, h, 14), { fill, el: `c${i}` });
    d.circle(34, y + 34, 21, deep ? { fill: "#ffffff", el: `c${i}` } : { ...d.paint(i), el: `c${i}` });
    d.icon(`sides.${i}.icon`, 34, y + 34, 23, deep ? fill : d.on(i));
    d.text(`sides.${i}.label`, 68, y + 34, { w: W - 84, size: 19, weight: 700, anchor: "start", valign: "middle", fill: deep ? ink : d.text4(i), max: 2, maxH: 50 });
    let py = y + 66;
    refs.forEach((r, j) => {
      d.circle(24, py + 10, 4, { fill: deep ? "#ffffff" : d.base(i), el: `c${i}` });
      d.label(r, i, 40, py, { w: W - 62, anchor: "start", hs: 16, ds: 14.5, fill: ink, detailFill: deep ? "#ffffff" : undefined });
      py += ph[j];
    });
    y += h;
    if (ice && !i) d.path([["M", 0, y + 9], ["C", W * 0.17, y, W * 0.33, y + 18, W * 0.5, y + 9], ["C", W * 0.67, y, W * 0.83, y + 18, W, y + 9]], { stroke: d.base(0), sw: 4 });
    y += ice ? 18 : 12;
  });
  if (!ice && d.data.centre) {
    const fill = d.base(0);
    const h = d.measure(d.data.centre, W - 40, 17, 700).h + 26;
    d.path(rect(0, y, W, h, 14), { fill });
    d.text("centre", W / 2, y + h / 2, { w: W - 40, size: 17, weight: 700, valign: "middle", fill: onFill(fill) });
  }
};

function matrix(d) {
  const cw = (W - 10) / 2;
  const { x_axis: x, y_axis: yy } = d.data;
  const cap = (value, cx, y) => d.text(`cap${cx}${y}`, cx, y, { value, w: W, size: 14.5, weight: 700, fill: d.st.muted });
  const hs = [0, 2].map((r) => Math.max(120, ...[r, r + 1].map((i) => d.labelSize(`items.${i}`, cw - 22, { hs: 16.5, ds: 14.5 }).h + 74)));
  let y = cap([yy.label, yy.high].filter(Boolean).join(": "), W / 2, 0) + 8;
  hs.forEach((h, r) => {
    [0, 1].forEach((c) => {
      const i = r * 2 + c;
      const x0 = c * (cw + 10);
      d.path(rect(x0, y, cw, h, 12), { fill: d.tint(i, 0.85), el: `c${i}` });
      d.circle(x0 + cw / 2, y + 32, 20, { ...d.paint(i), el: `c${i}` });
      d.icon(`items.${i}.icon`, x0 + cw / 2, y + 32, 22, d.on(i));
      d.label(`items.${i}`, i, x0 + cw / 2, y + 60, { w: cw - 22, hs: 16.5, ds: 14.5, detailFill: d.st.ink });
    });
    y += h + 10;
  });
  y += cap([yy.label, yy.low].filter(Boolean).join(": "), W / 2, y) + 4;
  cap(`${x.low || "Low"} \u2190 ${x.label || ""} \u2192 ${x.high || "High"}`, W / 2, y);
}

function bars(d) {
  const { labels, series, unit } = d.data;
  const max = Math.max(1e-9, ...series.flatMap((s) => s.values));
  const many = series.length > 1;
  let y = 0;
  if (many) series.forEach((s, k) => { d.circle(8, y + 10, 7, { fill: d.base(k), el: `c${k}` }); y += d.text(`series.${k}.name`, 24, y, { w: W - 24, size: 15, weight: 700, anchor: "start" }) + 6; });
  labels.forEach((_, i) => {
    y += d.text(`labels.${i}`, 0, y, { w: W, size: 16, weight: 700, anchor: "start" }) + 4;
    series.forEach((s, k) => {
      const c = many ? k : i;
      const w = Math.max(6, (s.values[i] / max) * (W - 92));
      d.path(rect(0, y, W - 92, 24, 6), { fill: d.st.faint, op: 0.4 });
      d.shape(rect(0, y, w, 24, 6), c, { angle: 0 });
      d.text(`v${k}.${i}`, W, y + 12, { value: `${s.values[i].toLocaleString("en-IN")}${unit === "%" ? "%" : ""}`, w: 86, size: 16, weight: 700, anchor: "end", valign: "middle" });
      y += 30;
    });
    y += 10;
  });
  if (unit && unit !== "%") d.text("unit", 0, y, { w: W, size: 14, anchor: "start", fill: d.st.muted });
}

const [steps, bridge, causes, results, compare, ice] = [path(false), path(true), joined(true), joined(false), sides(false), sides(true)];
export const PHONE_LAYOUTS = {
  columns: cards, ribbons: cards, hexes: cards, fan: cards, temple: cards, gears: cards, chain: cards,
  stairs: steps, road: steps, chevrons: steps, timeline: steps, plants: steps, bridge,
  funnel, pyramid: levels, layers: levels, rings: levels, cycle: wheel, hub: results, stats: tiles, gauges: tiles,
  converge: causes, fishbone: causes, diverge: results, mindmap: results, tree: results, orgchart: results,
  versus: compare, table: compare, scales: compare, venn: compare, iceberg: ice,
  quadrants: matrix, crossroads: matrix, column: bars, bars, radar,
};
// The portrait drawing that shows each kind of idea best, so that a row of ideas looks like a row of different pictures.
export const PHONE_BEST = { list: "columns", steps: "road", growth: "plants", cycle: "cycle", levels: "pyramid", funnel: "funnel", causes: "converge", outcomes: "diverge", numbers: "stats", bridge: "bridge",
  compare: "versus", iceberg: "iceberg", overlap: "venn", map: "mindmap", matrix: "quadrants", chart: "bars" };
