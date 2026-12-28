// Portrait drawings for a phone screen, about 370 wide so that the words stay readable. Practice in Pictures uses them
// in place of the slide-shaped layout of the same key; the Visual Builder never lists them.
import { mix, onFill } from "./color";
import { poly, polar, rect } from "./path";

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
function path(d) {
  const { before, after } = d.data;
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
}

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

export const PHONE_LAYOUTS = { columns: cards, stairs: path, bridge: path, funnel, radar };
