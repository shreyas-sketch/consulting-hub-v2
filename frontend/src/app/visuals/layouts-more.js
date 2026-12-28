// Layouts for the other kinds of content: sides (comparisons), a mind map, a 2x2, a flowchart and charts.
import { darken, mix } from "./color";
import { arc, ellipse, poly, polar, rect, wedge } from "./path";
import { widthOf } from "./text";

// ---- sides: [{label, icon, points: [{label, detail}]}] ----
// A list of points under a side. Returns the height.
function points(d, s, x, y, w, o = {}) {
  let top = y;
  d.data.sides[s].points.forEach((p, k) => {
    const b = `sides.${s}.points.${k}`;
    const h = d.labelSize(b, w - 26, { hs: 15, ds: 13 }).h;
    d.circle(x + 6, top + 10, 5, { fill: o.dot || d.color(s) });
    d.label(b, s, x + 26, top, { w: w - 26, anchor: "start", hs: 15, ds: 13, fill: o.fill || d.st.ink, detailFill: o.detailFill });
    top += h + 14;
  });
  return top - y - 14;
}
const pointsH = (d, s, w) => d.data.sides[s].points.reduce((a, _, k) => a + d.labelSize(`sides.${s}.points.${k}`, w - 26, { hs: 15, ds: 13 }).h + 14, -14);

function versus(d) {
  const n = d.data.sides.length;
  const w = n > 2 ? 270 : 330;
  const gap = n > 2 ? 22 : 56;
  const H = Math.max(...d.data.sides.map((_, s) => pointsH(d, s, w - 48))) + 136;
  d.data.sides.forEach((_, s) => {
    const x = s * (w + gap);
    d.path(rect(x, 0, w, H, 16), { fill: d.tint(s, 0.91), stroke: d.st.look === "tint" || d.st.look === "outline" ? d.color(s) : null, sw: d.st.sw, el: `c${s}` });
    d.shape([["M", x, 88], ["L", x, 16], ...arc(x + 16, 16, 16, 16, 180, 270), ["L", x + w - 16, 0], ...arc(x + w - 16, 16, 16, 16, -90, 0), ["L", x + w, 88], ["Z"]], s, { angle: 0 });
    d.icon(`sides.${s}.icon`, x + 44, 44, 38, d.on(s));
    d.text(`sides.${s}.label`, x + 78, 44, { w: w - 98, size: 20, weight: 700, anchor: "start", valign: "middle", max: 2, fill: d.on(s) });
    points(d, s, x + 24, 112, w - 48);
  });
  if (n === 2) {
    d.circle(w + gap / 2, H / 2, 34, { fill: d.st.bg, stroke: d.st.ink, sw: d.st.sw });
    d.text("vs", w + gap / 2, H / 2, { value: "vs", size: 20, weight: 700, valign: "middle" });
  }
}

function scales(d) {
  const [X, w] = [250, 270];
  const heavy = d.data.sides[0].points.length - d.data.sides[1].points.length;
  const tilt = Math.max(-1, Math.min(1, heavy)) * 20;
  const y = [tilt, -tilt];
  const metal = { fill: d.st.look === "outline" ? d.st.bg : d.st.panel, stroke: d.st.ink, sw: d.st.sw };
  d.path(poly([[-9, 0], [9, 0], [13, 236], [-13, 236]], 2), metal);
  d.path(poly([[-74, 254], [-50, 234], [50, 234], [74, 254]], 5), metal);
  d.path(poly([[-X, y[0] - 5], [X, y[1] - 5], [X, y[1] + 5], [-X, y[0] + 5]], 3), metal);
  d.circle(0, 0, 15, metal);
  [0, 1].forEach((s) => {
    const cx = s ? X : -X;
    const top = y[s];
    const pan = top + 134;
    d.line([[cx, top], [cx - 92, pan]], { stroke: d.st.muted, sw: 1.5 });
    d.line([[cx, top], [cx + 92, pan]], { stroke: d.st.muted, sw: 1.5 });
    d.circle(cx, top, 6, { fill: d.st.ink });
    d.shape(ellipse(cx, pan - 40, 42), s);
    d.icon(`sides.${s}.icon`, cx, pan - 40, 44, d.on(s));
    d.path([["M", cx - 104, pan], ["L", cx + 104, pan], ["C", cx + 74, pan + 40, cx - 74, pan + 40, cx - 104, pan], ["Z"]], { ...d.paint(s), el: `c${s}` });
    d.text(`sides.${s}.label`, cx, 274, { w, size: 20, weight: 700, fill: d.text4(s), max: 2 });
    points(d, s, cx - w / 2, 316, w);
  });
}

function iceberg(d) {
  const [a, b] = [pointsH(d, 0, 300), pointsH(d, 1, 300)];
  const up = Math.max(170, a + 46);
  const down = Math.max(270, b + 60);
  const ice = (s) => d.colors[s] || d.st.ramp || (d.st.look === "outline" ? d.color(s) : "#3a8fcf");
  const water = ice(1);
  const [L, R] = [-250, 480];
  d.path([["M", L, 0], ["C", L + 90, -10, L + 150, 10, L + 240, 0], ["C", L + 330, -10, L + 420, 10, L + 520, 0], ["C", L + 600, -8, R - 60, 8, R, 0], ["L", R, down + 30], ["L", L, down + 30], ["Z"]], { fill: mix(water, d.st.bg, d.st.dark ? 0.7 : 0.8), el: "c1" });
  const f = (pts, k, s, el) => d.path(poly(pts, 2), { fill: d.st.look === "outline" ? d.st.bg : mix(ice(s), "#ffffff", k), stroke: d.st.look === "solid" || d.st.look === "gradient" ? null : ice(s), sw: d.st.sw, el });
  const face = (s) => (d.st.look === "outline" ? d.color(s) : darken(ice(s), 0.45));
  const u = up - 30;
  f([[-128, -2], [-84, -u * 0.55], [-38, -u * 0.62], [-6, -u], [14, -2]], 0.3, 0, "c0");
  f([[14, -2], [-6, -u], [44, -u * 0.58], [88, -u * 0.4], [122, -2]], 0.55, 0, "c0");
  f([[-160, 3], [16, 3], [-8, down], [-92, down * 0.72], [-150, down * 0.36]], 0.12, 1, "c1");
  f([[16, 3], [156, 3], [138, down * 0.4], [78, down * 0.74], [-8, down]], 0.36, 1, "c1");
  d.icon("sides.0.icon", -18, -u * 0.3, 42, face(0));
  d.icon("sides.1.icon", -10, down * 0.38, 58, face(1));
  const x = 190;
  d.text("sides.0.label", x, -up + 4, { w: 280, size: 19, weight: 700, anchor: "start", fill: d.st.ink, max: 1 });
  points(d, 0, x, -up + 36, 300, { dot: ice(0) });
  d.text("sides.1.label", x, 24, { w: 280, size: 19, weight: 700, anchor: "start", fill: d.st.ink, max: 1 });
  points(d, 1, x, 56, 280, { dot: water, detailFill: d.st.ink });
}

function venn(d) {
  const n = d.data.sides.length;
  const R = n === 2 ? 150 : 132;
  const c = n === 2 ? [[-84, 0], [84, 0]] : [[0, -78], [-84, 64], [84, 64]];
  const solid = d.st.look === "solid" || d.st.look === "gradient";
  c.forEach(([x, y], s) => d.path(ellipse(x, y, R), { fill: d.color(s), op: solid ? 0.62 : 0.2, stroke: d.color(s), sw: d.st.sw, el: `c${s}` }));
  const far = n === 2 ? [[-150, 0], [150, 0]] : [[0, -140], [-142, 98], [142, 98]];
  far.forEach(([x, y], s) => {
    const ink = solid ? d.st.ink : d.st.ink;
    d.icon(`sides.${s}.icon`, x, y - 26, 32, ink);
    d.text(`sides.${s}.label`, x, y - 2, { w: 118, size: 16, weight: 700, max: 3, maxH: 56, fill: ink });
  });
  if (d.data.centre) d.text("centre", 0, n === 2 ? 0 : 18, { w: n === 2 ? 112 : 92, size: 16, weight: 700, valign: "middle", max: 4, maxH: n === 2 ? 110 : 66 });
  const w = 230;
  const put = (s, x, y, mid) => points(d, s, x, mid ? y - pointsH(d, s, w) / 2 : y, w);
  if (n === 2) { put(0, -84 - R - 34 - w, 0, true); put(1, 84 + R + 34, 0, true); }
  else { put(0, R + 24, -160, false); put(1, -84 - R - 34 - w, 90, true); put(2, 84 + R + 34, 90, true); }
}

function table(d) {
  const { sides } = d.data;
  const w = sides.length > 3 ? 216 : 262;
  const rows = Math.max(...sides.map((s) => s.points.length));
  const o = { hs: 15, ds: 13 };
  let y = 74;
  sides.forEach((_, s) => {
    d.shape(rect(s * (w + 6), 0, w, 66, 8), s);
    d.icon(`sides.${s}.icon`, s * (w + 6) + 34, 33, 30, d.on(s));
    d.text(`sides.${s}.label`, s * (w + 6) + 60, 33, { w: w - 74, size: 17, weight: 700, anchor: "start", valign: "middle", max: 2, fill: d.on(s) });
  });
  for (let r = 0; r < rows; r += 1) {
    const h = Math.max(52, ...sides.map((s, i) => (s.points[r] ? d.labelSize(`sides.${i}.points.${r}`, w - 32, o).h + 26 : 0)));
    sides.forEach((s, i) => {
      d.path(rect(i * (w + 6), y, w, h, 6), { fill: r % 2 ? d.tint(i, 0.95) : d.tint(i, 0.88), el: `c${i}` });
      if (s.points[r]) d.label(`sides.${i}.points.${r}`, i, i * (w + 6) + 16, y + h / 2, { ...o, w: w - 32, anchor: "start", valign: "middle", fill: d.st.ink });
    });
    y += h + 6;
  }
}

// ---- mind map: centre, branches [{label, icon, leaves: [{label}]}] ----
function mindmap(d) {
  const br = d.data.branches;
  const right = br.map((_, i) => i).filter((i) => i % 2 === 0);
  const left = br.map((_, i) => i).filter((i) => i % 2);
  const cm = d.measure(d.data.centre || "", 170, 20, 700);
  const [cw, ch] = [Math.max(120, cm.w + 44), cm.h + 34];
  [[right, 1], [left, -1]].forEach(([list, s]) => {
    const hs = list.map((i) => Math.max(62, br[i].leaves.reduce((a, _, k) => a + d.measure(br[i].leaves[k].label, 180, 14).h + 20, -4)));
    let y = -(hs.reduce((a, h) => a + h + 26, -26)) / 2;
    list.forEach((i, q) => {
      const cy = y + hs[q] / 2;
      const m = d.measure(br[i].label, 150, 16, 700);
      const bw = m.w + 70;
      const x0 = cw / 2 + 74;
      const at = (x) => s * x;
      d.link(at(cw / 2 - 4), 0, at(x0), cy, { stroke: d.color(i), sw: 3 });
      let ly = cy - br[i].leaves.reduce((a, _, k) => a + d.measure(br[i].leaves[k].label, 180, 14).h + 20, -4) / 2;
      br[i].leaves.forEach((lf, k) => {
        const lm = d.measure(lf.label, 180, 14);
        const h = lm.h + 14;
        const lx = x0 + bw + 48;
        d.link(at(x0 + bw), cy, at(lx), ly + h / 2, { stroke: d.color(i), sw: 1.75 });
        const w = lm.w + 26;
        d.path(rect(s > 0 ? lx : -lx - w, ly, w, h, 9), { fill: d.tint(i, 0.86), el: `c${i}` });
        d.text(`branches.${i}.leaves.${k}.label`, at(lx + w / 2), ly + h / 2, { w: 180, size: 14, valign: "middle" });
        ly += h + 6;
      });
      const h = Math.max(44, m.h + 20);
      d.shape(rect(s > 0 ? x0 : -x0 - bw, cy - h / 2, bw, h, 14), i);
      const L0 = s > 0 ? x0 : -x0 - bw;
      d.icon(`branches.${i}.icon`, L0 + 26, cy, 24, d.on(i));
      d.text(`branches.${i}.label`, L0 + 46, cy, { w: 150, size: 16, weight: 700, anchor: "start", valign: "middle", fill: d.on(i) });
      y += hs[q] + 26;
    });
  });
  d.path(rect(-cw / 2, -ch / 2, cw, ch, 18), { fill: d.st.look === "outline" ? d.st.bg : d.st.ink, stroke: d.st.ink, sw: d.st.sw });
  d.text("centre", 0, 0, { w: 170, size: 20, weight: 700, valign: "middle", fill: d.st.look === "outline" ? d.st.ink : d.st.bg });
}

function tree(d) {
  const br = d.data.branches;
  const lh = (i, k) => d.measure(br[i].leaves[k].label, 230, 14.5).h;
  let y = 0;
  const mid = br.map((b, i) => {
    const h = Math.max(64, b.leaves.reduce((a, _, k) => a + lh(i, k) + 16, 0));
    const m = y + h / 2; y += h + 20; return m;
  });
  const cy = (mid[0] + mid[mid.length - 1]) / 2;
  br.forEach((b, i) => {
    d.path([["M", 96, cy], ["L", 136, cy], ["L", 136, mid[i]], ["L", 176, mid[i]]], { stroke: d.color(i), sw: 2.5 });
    d.shape(rect(176, mid[i] - 27, 214, 54, 10), i, { angle: 0 });
    d.icon(`branches.${i}.icon`, 204, mid[i], 28, d.on(i));
    d.text(`branches.${i}.label`, 228, mid[i], { w: 152, size: 16, weight: 700, anchor: "start", valign: "middle", max: 2, fill: d.on(i) });
    let ly = mid[i] - b.leaves.reduce((a, _, k) => a + lh(i, k) + 16, -16) / 2;
    b.leaves.forEach((_, k) => {
      const h = lh(i, k);
      d.path([["M", 390, mid[i]], ["L", 412, mid[i]], ["L", 412, ly + h / 2], ["L", 434, ly + h / 2]], { stroke: d.color(i), sw: 1.75 });
      d.circle(438, ly + h / 2, 4, { fill: d.color(i) });
      d.text(`branches.${i}.leaves.${k}.label`, 452, ly, { w: 230, size: 14.5, anchor: "start" });
      ly += h + 16;
    });
  });
  d.path(ellipse(20, cy, 78), { fill: d.st.look === "outline" ? d.st.bg : d.st.ink, stroke: d.st.ink, sw: d.st.sw });
  d.text("centre", 20, cy, { w: 122, size: 18, weight: 700, valign: "middle", max: 4, maxH: 100, fill: d.st.look === "outline" ? d.st.ink : d.st.bg });
}

function orgchart(d) {
  const br = d.data.branches;
  const [w, gap] = [176, 22];
  const W = br.length * w + (br.length - 1) * gap;
  const m = d.measure(d.data.centre || "", 240, 19, 700);
  const cw = m.w + 56;
  const top = m.h + 30;
  br.forEach((b, i) => {
    const x = i * (w + gap) + w / 2;
    d.path([["M", W / 2, top], ["L", W / 2, top + 26], ["L", x, top + 26], ["L", x, top + 54]], { stroke: d.st.muted });
  });
  br.forEach((b, i) => {
    const x = i * (w + gap);
    d.shape(rect(x, top + 54, w, 92, 12), i);
    d.icon(`branches.${i}.icon`, x + w / 2, top + 80, 30, d.on(i));
    d.text(`branches.${i}.label`, x + w / 2, top + 119, { w: w - 20, size: 15.5, weight: 700, valign: "middle", max: 2, maxH: 42, fill: d.on(i) });
    let y = top + 158;
    b.leaves.forEach((_, k) => {
      const h = d.measure(b.leaves[k].label, w - 30, 13.5).h + 16;
      d.path(rect(x, y, w, h, 8), { fill: d.tint(i, 0.88), el: `c${i}` });
      d.text(`branches.${i}.leaves.${k}.label`, x + w / 2, y + h / 2, { w: w - 30, size: 13.5, valign: "middle" });
      y += h + 7;
    });
  });
  d.path(rect(W / 2 - cw / 2, 0, cw, top, 12), { fill: d.st.look === "outline" ? d.st.bg : d.st.ink, stroke: d.st.ink, sw: d.st.sw });
  d.text("centre", W / 2, top / 2, { w: 240, size: 19, weight: 700, valign: "middle", fill: d.st.look === "outline" ? d.st.ink : d.st.bg });
}

// ---- 2x2: x_axis, y_axis {label, low, high}, items = top left, top right, bottom left, bottom right ----
function quadrants(d) {
  const w = 280;
  const h = Math.max(150, ...d.data.items.map((_, i) => d.labelSize(`items.${i}`, w - 40).h + 86));
  const g = 8;
  d.data.items.forEach((_, i) => {
    const [x, y] = [(i % 2) * (w + g), Math.floor(i / 2) * (h + g)];
    d.shape(rect(x, y, w, h, 12), i);
    d.icon(`items.${i}.icon`, x + w / 2, y + 38, 38, d.on(i));
    const on = d.st.look === "solid" || d.st.look === "gradient" ? d.on(i) : null;
    d.label(`items.${i}`, i, x + w / 2, y + 66, { w: w - 40, fill: on || d.text4(i), detailFill: on || d.st.ink });
  });
  const [W, H] = [w * 2 + g, h * 2 + g];
  axes(d, W, H);
}
function axes(d, W, H) {
  const small = { size: 13, w: 120, fill: d.st.muted };
  d.arrow(0, H + 20, W, H + 20, { stroke: d.st.ink });
  d.arrow(-20, H, -20, 0, { stroke: d.st.ink });
  d.text("x_axis.label", W / 2, H + 32, { w: W * 0.5, size: 16, weight: 700 });
  d.text("x_axis.low", 0, H + 34, { ...small, anchor: "start" });
  d.text("x_axis.high", W, H + 34, { ...small, anchor: "end" });
  d.text("y_axis.high", -34, 0, { ...small, anchor: "end" });
  d.text("y_axis.low", -34, H, { ...small, anchor: "end", valign: "bottom" });
  d.text("y_axis.label", -34, H / 2, { w: 110, size: 16, weight: 700, anchor: "end", valign: "middle" });
}

function crossroads(d) {
  const [q, g] = [104, 14];
  const pos = [[-1, -1], [1, -1], [-1, 1], [1, 1]];
  d.data.items.forEach((_, i) => {
    const [sx, sy] = pos[i];
    const [x, y] = [sx > 0 ? g : -g - q, sy > 0 ? g : -g - q];
    const off = 13;
    d.path(rect(x + sx * off, y + sy * off, q, q, 8), { fill: d.tint(i, 0.6), el: `c${i}` });
    d.shape(rect(x, y, q, q, 8), i);
    d.icon(`items.${i}.icon`, x + q / 2, y + q / 2, 52, d.on(i));
    d.label(`items.${i}`, i, sx * (g + q + off + 20), sy * (g + q / 2 + 4), { w: 210, anchor: sx > 0 ? "start" : "end", valign: "middle" });
  });
  const L = q + g + 46;
  d.line([[0, -L], [0, L]], { stroke: d.st.muted, dash: [6, 6], sw: 1.5 });
  d.line([[-L, 0], [L, 0]], { stroke: d.st.muted, dash: [6, 6], sw: 1.5 });
  const axis = (ref, x, y, o) => { const a = d.data[ref.split(".")[0]]; const v = ref.endsWith("high") ? a.high : a.low; d.text(ref, x, y, { w: 170, size: 13, fill: d.st.muted, value: `${a.label}: ${v.toLowerCase()}`, ...o }); };
  axis("y_axis.high", 0, -L - 8, { valign: "bottom" });
  axis("y_axis.low", 0, L + 8, {});
  axis("x_axis.low", -L - 8, 0, { anchor: "end", valign: "middle" });
  axis("x_axis.high", L + 8, 0, { anchor: "start", valign: "middle" });
}

// ---- flowchart: nodes [{id, label, type: start|step|decision|end}], edges [{from, to, label}] ----
function flowchart(d) {
  const { nodes, edges } = d.data;
  const at = Object.fromEntries(nodes.map((n, i) => [n.id, i]));
  const level = nodes.map(() => 0);
  const back = new Set();
  const state = nodes.map(() => 0);
  const walk = (i) => {                                 // an arrow to a step still being walked is a loop back
    state[i] = 1;
    edges.forEach((e, k) => { if (at[e.from] !== i) return; const j = at[e.to]; if (state[j] === 1) back.add(k); else if (!state[j]) walk(j); });
    state[i] = 2;
  };
  nodes.forEach((_, i) => { if (!state[i]) walk(i); });
  for (let r = 0; r < nodes.length; r += 1) edges.forEach((e, k) => { if (!back.has(k)) level[at[e.to]] = Math.max(level[at[e.to]], level[at[e.from]] + 1); });
  const rows = [];
  nodes.forEach((_, i) => { (rows[level[i]] = rows[level[i]] || []).push(i); });
  const size = nodes.map((n) => {
    const dec = n.type === "decision";
    const m = d.measure(n.label, dec ? 130 : 170, 15, 700);
    return dec ? [Math.max(190, m.w * 1.75), Math.max(96, m.h * 2.1 + 20)] : [Math.max(150, m.w + 44), Math.max(54, m.h + 28)];
  });
  const pos = [];
  let y = 0;
  rows.forEach((row, r) => {
    if (r) row.sort((a, b) => { const px = (i) => { const p = edges.filter((e, k) => at[e.to] === i && !back.has(k) && pos[at[e.from]]).map((e) => pos[at[e.from]][0]); return p.length ? p.reduce((s, v) => s + v, 0) / p.length : 0; }; return px(a) - px(b) || a - b; });
    const h = Math.max(...row.map((i) => size[i][1]));
    const W = row.reduce((a, i) => a + size[i][0] + 54, -54);
    let x = -W / 2;
    row.forEach((i) => { pos[i] = [x + size[i][0] / 2, y + h / 2]; x += size[i][0] + 54; });
    y += h + 62;
  });
  const right = Math.max(...nodes.map((_, i) => pos[i][0] + size[i][0] / 2));
  const tags = [];
  edges.forEach((e, k) => {
    const [a, b] = [at[e.from], at[e.to]];
    const c = d.st.muted;
    const [x1, y1] = pos[a];
    const [x2, y2] = pos[b];
    const skips = !back.has(k) && level[b] - level[a] > 1 && nodes.some((_, i) => level[i] > level[a] && level[i] < level[b] && Math.abs(pos[i][0] - x2) < size[i][0] / 2 + 12);
    if (back.has(k) || skips) {
      const lane = right + 34 + tags.filter((t) => t.lane).length * 22;
      d.path([["M", x1 + size[a][0] / 2, y1], ["L", lane, y1], ["L", lane, y2], ["L", x2 + size[b][0] / 2 + 8, y2]], { stroke: c, dash: back.has(k) ? [7, 6] : null });
      d.head(x2 + size[b][0] / 2 + 2, y2, 180, c);
      tags.push({ lane: true, label: e.label, k, x: x1 + size[a][0] / 2 + 20, y: y1 - 12 });
      return;
    }
    const [sy, ey] = [y1 + size[a][1] / 2, y2 - size[b][1] / 2 - 3];
    if (Math.abs(x1 - x2) < 2) d.arrow(x1, sy, x2, ey, { stroke: c });
    else { const m = ey - 26; d.path([["M", x1, sy], ["L", x1, m], ["L", x2, m], ["L", x2, ey - 6]], { stroke: c }); d.head(x2, ey, 90, c); }
    tags.push({ label: e.label, k, x: Math.abs(x1 - x2) < 2 ? x1 : x2, y: Math.abs(x1 - x2) < 2 ? sy + 20 : ey - 36 });
  });
  nodes.forEach((n, i) => {
    const [x, yy] = pos[i];
    const [w, h] = size[i];
    const box = [x - w / 2, yy - h / 2, w, h];
    if (n.type === "decision") d.shape(poly([[x, yy - h / 2], [x + w / 2, yy], [x, yy + h / 2], [x - w / 2, yy]], 6), i);
    else d.shape(rect(...box, n.type === "step" ? 10 : h / 2), i);
    d.text(`nodes.${i}.label`, x, yy, { w: n.type === "decision" ? 130 : 170, size: 15, weight: 700, valign: "middle", fill: d.on(i) });
  });
  tags.filter((t) => t.label).forEach((t) => {
    const w = widthOf(t.label, 13, 700, d.st.font) + 12;
    d.path(rect(t.x - w / 2, t.y - 10, w, 20, 5), { fill: d.st.bg });
    d.text(`edges.${t.k}.label`, t.x, t.y, { w: 160, size: 13, weight: 700, valign: "middle", fill: d.st.muted });
  });
}

// ---- charts: labels, series [{name, values}], unit ----
export const fmt = (v) => Number(v).toLocaleString("en-IN", { maximumFractionDigits: 2 });
function scale(d) {
  const all = d.data.series.flatMap((s) => s.values);
  const [hi, lo] = [Math.max(0, ...all), Math.min(0, ...all)];
  const raw = (hi - lo || 1) / 5;
  const p = 10 ** Math.floor(Math.log10(raw));
  const step = [1, 2, 2.5, 5, 10].map((k) => k * p).find((s) => s >= raw);
  const [a, b] = [Math.floor(lo / step + 1e-9) * step, Math.ceil(hi / step - 1e-9) * step];
  const ticks = [];
  for (let v = a; v <= b + step / 2; v += step) ticks.push(Math.abs(v) < step / 1e6 ? 0 : v);
  return { a, b, ticks };
}
function legend(d, W, y) {
  const { series } = d.data;
  if (series.length < 2) return;
  const ws = series.map((s) => widthOf(s.name, 14, 400, d.st.font) + 44);
  let x = W / 2 - ws.reduce((a, w) => a + w, 0) / 2;
  series.forEach((_, i) => { d.circle(x + 7, y, 7, { fill: d.color(i), el: `c${i}` }); d.text(`series.${i}.name`, x + 21, y, { w: 220, size: 14, anchor: "start", valign: "middle" }); x += ws[i]; });
}
function frame(d, W, H) {
  const s = scale(d);
  const Y = (v) => H - ((v - s.a) / (s.b - s.a)) * H;
  s.ticks.forEach((t, i) => { d.line([[0, Y(t)], [W, Y(t)]], { stroke: d.st.faint, sw: 1.25, dash: t === 0 ? null : [5, 5] }); d.text(`t${i}`, -12, Y(t), { value: fmt(t), w: 90, size: 13, anchor: "end", valign: "middle", fill: d.st.muted }); });
  d.line([[0, Y(0)], [W, Y(0)]], { stroke: d.st.muted, sw: 1.75 });
  if (d.data.unit) d.text("unit", -12, -26, { w: 160, size: 13, weight: 700, anchor: "end", valign: "middle", fill: d.st.muted });
  legend(d, W, -34);
  return Y;
}
const one = (d) => d.data.series.length === 1;
const chartW = (d, per) => Math.max(520, d.data.labels.length * per);

function column(d) {
  const { labels, series } = d.data;
  const m = series.length;
  const H = 300;
  const W = chartW(d, 44 + m * 34);
  const Y = frame(d, W, H);
  const slot = W / labels.length;
  const bw = Math.min(64, (slot * 0.68) / m);
  labels.forEach((_, i) => {
    const x0 = slot * (i + 0.5) - (bw * m) / 2;
    series.forEach((s, k) => {
      const v = s.values[i];
      const ci = one(d) ? i : k;
      const [y, h] = [Math.min(Y(v), Y(0)), Math.abs(Y(v) - Y(0))];
      const r = Math.min(6, h, bw / 2);
      const x = x0 + k * bw + 2;
      const w = bw - 4;
      if (h > 0) d.shape(v >= 0 ? [["M", x, y + h], ["L", x, y + r], ...(r ? arc(x + r, y + r, r, r, 180, 270) : []), ["L", x + w - r, y], ...(r ? arc(x + w - r, y + r, r, r, -90, 0) : []), ["L", x + w, y + h], ["Z"]] : rect(x, y, w, h, 0), one(d) ? (d.st.ramp ? 0 : ci) : ci);
      d.text(`v${i}.${k}`, x + w / 2, v >= 0 ? y - 5 : y + h + 5, { value: fmt(v), w: 90, size: m > 2 ? 11.5 : 14, weight: 700, valign: v >= 0 ? "bottom" : "top" });
    });
    d.text(`labels.${i}`, slot * (i + 0.5), H + 12 + (scale(d).a < 0 ? 14 : 0), { w: slot - 8, size: 14 });
  });
}
function bars(d) {
  const { labels, series, unit } = d.data;
  const m = series.length;
  const W = 520;
  const s = scale(d);
  const X = (v) => ((v - s.a) / (s.b - s.a)) * W;
  const bh = m > 1 ? 22 : 34;
  const slot = bh * m + 20;
  legend(d, W, -30);
  labels.forEach((_, i) => {
    const y0 = i * slot;
    d.text(`labels.${i}`, Math.min(0, X(0)) - 14, y0 + (bh * m) / 2, { w: 190, size: 15, weight: 700, anchor: "end", valign: "middle" });
    series.forEach((q, k) => {
      const v = q.values[i];
      const y = y0 + k * bh;
      if (!d.st.sketch) d.path(rect(X(0), y + 2, W - X(0), bh - 4, 6), { fill: d.st.panel });
      if (v) d.shape(rect(Math.min(X(0), X(v)), y + 2, Math.abs(X(v) - X(0)), bh - 4, 6), one(d) ? (d.st.ramp ? 0 : i) : k, { angle: 0 });
      d.text(`v${i}.${k}`, Math.max(X(v), X(0)) + 10, y + bh / 2, { value: `${fmt(v)}${unit === "%" ? "%" : ""}`, w: 120, size: m > 1 ? 13 : 16, weight: 700, anchor: "start", valign: "middle" });
    });
  });
  if (unit && unit !== "%") d.text("unit", W, labels.length * slot + 2, { w: 200, size: 13, anchor: "end", fill: d.st.muted });
}
function lines(fill) {
  return (d) => {
    const { labels, series } = d.data;
    const H = 290;
    const W = chartW(d, 82);
    const Y = frame(d, W, H);
    const X = (i) => ((i + 0.5) * W) / labels.length;
    series.forEach((s, k) => {
      const pts = s.values.map((v, i) => [X(i), Y(v)]);
      const path = [["M", ...pts[0]]];
      for (let i = 1; i < pts.length; i += 1) { const mx = (pts[i - 1][0] + pts[i][0]) / 2; path.push(fill ? ["C", mx, pts[i - 1][1], mx, pts[i][1], ...pts[i]] : ["L", ...pts[i]]); }
      if (fill) d.path([...path, ["L", pts[pts.length - 1][0], Y(0)], ["L", pts[0][0], Y(0)], ["Z"]], { fill: { from: mix(d.color(k), d.st.bg, 0.45), to: mix(d.color(k), d.st.bg, 0.92), angle: 90 }, op: series.length > 1 ? 0.7 : 1, el: `c${k}` });
      d.path(path, { stroke: d.color(k), sw: 3.5, el: `c${k}` });
      pts.forEach(([x, y], i) => {
        d.path(ellipse(x, y, 5.5), { fill: d.st.bg, stroke: d.color(k), sw: 3 });
        if (one(d) || i === pts.length - 1) d.text(`v${i}.${k}`, x, y - 11, { value: fmt(s.values[i]), w: 90, size: 13.5, weight: 700, valign: "bottom", fill: one(d) ? d.st.ink : d.text4(k) });
      });
    });
    labels.forEach((_, i) => d.text(`labels.${i}`, X(i), H + 12, { w: W / labels.length - 8, size: 14 }));
  };
}
function donut(d) {
  const { labels, series: [s], unit } = d.data;
  const tot = s.values.reduce((a, v) => a + v, 0);
  let a = -90;
  const [R, r] = [160, 88];
  const rows = labels.length;
  s.values.forEach((v, i) => {
    const sw = (v / tot) * 360;
    if (sw > 0) {
      const g = sw > 6 && rows > 1 ? 0.8 : 0;
      d.shape(wedge(0, 0, R, r, a + g, a + Math.min(sw, 359.9) - g), i);
      if (sw > 24) d.text(`p${i}`, ...polar(0, 0, (R + r) / 2, a + sw / 2), { value: `${Math.round((v / tot) * 100)}%`, w: 70, size: 17, weight: 700, valign: "middle", fill: d.on(i) });
    }
    a += sw;
    const y = (i - (rows - 1) / 2) * 44;
    d.shape(rect(R + 56, y - 11, 22, 22, 6), i);
    d.text(`labels.${i}`, R + 92, y, { w: 210, size: 16, weight: 700, anchor: "start", valign: "middle", max: 2, maxH: 40 });
    d.text(`v${i}.0`, R + 320, y, { value: `${fmt(v)}${unit === "%" ? "%" : ""}`, w: 110, size: 16, anchor: "start", valign: "middle", fill: d.st.muted });
  });
  d.text("total", 0, -10, { value: fmt(tot), w: 140, size: 30, weight: 700, valign: "middle", max: 1 });
  d.text("unit", 0, 20, { value: unit || "Total", w: 130, size: 14, valign: "middle", fill: d.st.muted });
}

// One series on a web: every label a spoke, the scale 0 to 10 when the values fit it.
function radar(d) {
  const { labels, series: [s] } = d.data;
  const n = labels.length;
  const top = Math.max(...s.values);
  const max = top <= 10 ? 10 : top;
  const R = 168;
  const at = (i, r) => polar(0, 0, r, -90 + (i * 360) / n);
  const { ink, muted, bg, dark } = d.st;
  const faint = mix(muted, bg, dark ? 0.6 : 0.7);
  [0.25, 0.5, 0.75, 1].forEach((k) => d.path(poly(labels.map((_, i) => at(i, R * k))), { stroke: faint, sw: k === 1 ? 1.8 : 1 }));
  labels.forEach((_, i) => d.line([[0, 0], at(i, R)], { stroke: faint, sw: 1 }));
  const c = d.base(0);
  const web = poly(s.values.map((v, i) => at(i, Math.max(6, (v / max) * R))));
  d.path(web, { fill: c, op: 0.24, el: "c0" });
  d.path(web, { stroke: c, sw: 3.5, el: "c0" });
  labels.forEach((_, i) => {
    const [x, y] = at(i, Math.max(6, (s.values[i] / max) * R));
    d.circle(x, y, 7, { fill: d.base(i), stroke: bg, sw: 2.5, el: `c${i}` });
    const [lx, ly] = at(i, R + 24);
    const mid = Math.abs(lx) < 20;
    const o = { w: 170, anchor: mid ? "middle" : lx > 0 ? "start" : "end" };
    const h = d.measure(labels[i], o.w, 16, 700).h;
    const y0 = mid ? (ly < 0 ? ly - h - 24 : ly - 6) : ly - (h + 24) / 2;
    d.text(`labels.${i}`, lx, y0, { ...o, size: 16, weight: 700, fill: ink });
    d.text(`v0.${i}`, lx, y0 + h, { ...o, value: fmt(s.values[i]), size: 19, weight: 700, fill: d.text4(i) });
  });
}

const D = (shape, key, name, fn, families, need) => ({ shape, key, name, fn, families, need, min: 0, max: 99 });
const two = (x) => x.sides.length === 2;
export const MORE_LAYOUTS = [
  D("sides", "versus", "Side by side", versus, ["compare", "iceberg", "overlap"], (x) => x.sides.length < 4), D("sides", "scales", "Balance", scales, ["compare"], two),
  D("sides", "table", "Table", table, ["compare"]), D("sides", "iceberg", "Iceberg", iceberg, ["iceberg"], two), D("sides", "venn", "Overlap", venn, ["overlap"], (x) => x.sides.length < 4),
  D("map", "mindmap", "Mind map", mindmap, ["map"]), D("map", "tree", "Tree", tree, ["map"]), D("map", "orgchart", "Hierarchy", orgchart, ["map"], (x) => x.branches.length < 6),
  D("matrix", "quadrants", "2x2 matrix", quadrants, ["matrix"]), D("matrix", "crossroads", "Four corners", crossroads, ["matrix"]),
  D("flow", "flowchart", "Flowchart", flowchart, ["flow"]),
  D("chart", "column", "Columns", column, ["chart"]), D("chart", "bars", "Bars", bars, ["chart"]), D("chart", "line", "Line", lines(false), ["chart"], (x) => x.labels.length > 2),
  D("chart", "area", "Area", lines(true), ["chart"], (x) => x.labels.length > 2 && x.series.flatMap((s) => s.values).every((v) => v >= 0)),
  D("chart", "radar", "Web", radar, ["chart"], (x) => x.series.length === 1 && x.labels.length > 2 && x.labels.length <= 10 && x.series[0].values.every((v) => v >= 0) && x.series[0].values.some((v) => v > 0)),
  D("chart", "donut", "Donut", donut, ["chart"], (x) => x.series.length === 1 && x.labels.length <= 8 && x.series[0].values.every((v) => v >= 0) && x.series[0].values.some((v) => v > 0)),
];
