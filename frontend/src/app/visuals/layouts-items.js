// Layouts for a list of items ({label, detail, icon, value}), with an optional centre idea (and before/after for the
// bridge). Each draws round its own origin; scene.js adds the title, margins and background.
import { darken, lighten, mix, onFill } from "./color";
import { arc, ellipse, poly, polar, rect, wedge } from "./path";

const each = (d, fn) => d.data.items.forEach((it, i) => fn(it, i, `items.${i}`, d.data.items.length));
const sideOf = (cos) => (cos < -0.2 ? "left" : cos > 0.2 ? "right" : null);

// ---- lists ----
function fan(d) {
  const n = d.data.items.length;
  const [R, r] = [200, 96];
  const step = 180 / n;
  const pts = [];
  each(d, (it, i, b) => {
    const [a0, a1] = [180 + i * step + 1.4, 180 + (i + 1) * step - 1.4];
    const m = (a0 + a1) / 2;
    d.shape(wedge(0, 0, R, r, a0, a1), i);
    d.icon(`${b}.icon`, ...polar(0, 0, (R + r) / 2, m), Math.min(42, 230 / n), d.on(i));
    const side = sideOf(Math.cos((m * Math.PI) / 180)) || "top";
    pts.push({ base: b, i, side, ax: polar(0, 0, R + 6, m)[0], ay: polar(0, 0, R + 6, m)[1] });
  });
  d.callouts(pts, { xl: -R - 44, xr: R + 44, w: 190 });
  if (d.data.centre) d.text("centre", 0, -6, { w: r * 1.65, size: 17, weight: 700, valign: "bottom", max: 3, maxH: 70 });
}

function chain(d) {
  const [w, h, step] = [150, 82, 116];
  const n = d.data.items.length;
  const ring = (x) => rect(x, -h / 2, w, h, h / 2);
  each(d, (it, i) => d.path(ring(i * step), { stroke: d.color(i), sw: 15, el: `c${i}` }));
  each(d, (it, i) => {                                   // the top right of each link goes over the next one: interlocked
    if (i < n - 1) {
      const cx = i * step + w - h / 2;
      d.path([["M", cx - 6, -h / 2], ["L", cx, -h / 2], ...arc(cx, 0, h / 2, h / 2, -90, 0)], { stroke: d.color(i), sw: 15, el: `c${i}` });
    }
  });
  each(d, (it, i, b) => {
    const x = i * step + w / 2;
    d.icon(`${b}.icon`, x, 0, 32, d.text4(i));
    d.label(b, i, x, (i % 2 ? 1 : -1) * (h / 2 + 24), { w: step * 2 - 34, valign: i % 2 ? "top" : "bottom" });
  });
}

function columns(d) {
  const n = d.data.items.length;
  const w = n > 4 ? 158 : 190;
  const gap = 18;
  const H = Math.max(...d.data.items.map((_, i) => d.labelSize(`items.${i}`, w - 32).h)) + 92;
  each(d, (it, i, b) => {
    const x = i * (w + gap);
    d.path(rect(x, 0, w, H, 14), { fill: d.tint(i, 0.9), stroke: d.st.look === "outline" || d.st.look === "tint" ? d.color(i) : null, sw: d.st.sw, el: `c${i}` });
    d.path(ellipse(x + w / 2, 0, 38), { fill: d.st.bg });
    d.shape(ellipse(x + w / 2, 0, 32), i);
    d.icon(`${b}.icon`, x + w / 2, 0, 32, d.on(i));
    d.label(b, i, x + w / 2, 54, { w: w - 32, fill: onColor(d, i), detailFill: d.st.ink });
  });
}
const onColor = (d, i) => d.text4(i);

function hub(d) {
  const n = d.data.items.length;
  const R = n > 6 ? 178 : 160;
  const off = n % 2 ? -90 : -90 + 180 / n;
  const pts = [];
  each(d, (it, i, b) => {
    const a = off + (i * 360) / n;
    const [x, y] = polar(0, 0, R, a);
    d.line([polar(0, 0, 70, a), polar(0, 0, R - 38, a)], { stroke: d.color(i), sw: 3 });
    d.shape(ellipse(x, y, 38), i);
    d.icon(`${b}.icon`, x, y, 34, d.on(i));
    const cos = Math.cos((a * Math.PI) / 180);
    const side = sideOf(cos) || (Math.sin((a * Math.PI) / 180) < 0 ? "top" : "bottom");
    const [ax, ay] = side === "left" ? [x - 42, y] : side === "right" ? [x + 42, y] : [x, y + (side === "top" ? -38 : 38)];
    pts.push({ base: b, i, side, ax, ay });
  });
  d.circle(0, 0, 76, { fill: d.st.bg, stroke: d.st.ink, sw: d.st.sw });
  d.circle(0, 0, 68, { fill: d.st.look === "outline" ? null : d.st.panel });
  if (d.data.centre) d.text("centre", 0, 0, { w: 112, size: 18, weight: 700, valign: "middle", max: 3, maxH: 92 });
  else d.icon("centre_icon", 0, 0, 52, d.st.ink, d.data.centre_icon || "target");
  d.callouts(pts, { xl: -R - 74, xr: R + 74, w: 190 });
}

function ribbons(d) {
  const n = d.data.items.length;
  const cols = n > 5 ? 2 : 1;
  const w = cols === 2 ? 400 : 620;
  const per = Math.ceil(n / cols);
  let y = 0;
  for (let r = 0; r < per; r += 1) {
    const row = [r, r + per].filter((i, c) => c < cols && i < n);
    const h = Math.max(72, ...row.map((i) => d.labelSize(`items.${i}`, w - 170).h + 28));
    row.forEach((i) => {
      const x = i >= per ? w + 26 : 0;
      const b = `items.${i}`;
      d.path(rect(x + 40, y, w - 40, h, 12), { fill: d.tint(i, 0.9), stroke: d.st.look === "outline" ? d.color(i) : null, sw: d.st.sw, el: `c${i}` });
      d.shape(poly([[x, y], [x + 96, y], [x + 96 + 20, y + h / 2], [x + 96, y + h], [x, y + h]], 8), i);
      d.icon(`${b}.icon`, x + 52, y + h / 2, 36, d.on(i));
      d.label(b, i, x + 138, y + h / 2, { w: w - 170, anchor: "start", valign: "middle", detailFill: d.st.ink });
    });
    y += h + 14;
  }
}

function hexes(d) {
  const [R, dx, dy] = [68, 118, 36];
  each(d, (it, i, b) => {
    const [x, y] = [i * dx, i % 2 ? dy : -dy];
    const pts = [0, 1, 2, 3, 4, 5].map((k) => polar(x, y, R, k * 60));
    d.shape(poly(pts, 10), i);
    d.icon(`${b}.icon`, x, y, 46, d.on(i));
    const up = i % 2 === 0;
    const ey = y + (up ? -1 : 1) * R * 0.87;
    d.line([[x, ey], [x, ey + (up ? -16 : 16)]], { stroke: d.color(i), sw: 1.5 });
    d.label(b, i, x, ey + (up ? -24 : 24), { w: dx * 2 - 40, valign: up ? "bottom" : "top" });
  });
}

function temple(d) {
  const n = d.data.items.length;
  const [w, gap, H] = [n > 4 ? 124 : 144, 26, 190];
  const W = n * w + (n - 1) * gap;
  const c = d.st.muted;
  const base = { fill: d.st.panel, stroke: c, sw: d.st.sw };
  d.path(poly([[-26, -22], [W / 2, -22 - Math.min(130, W * 0.2)], [W + 26, -22]], 5), base);
  d.path(rect(-26, -22, W + 52, 22, 3), base);
  if (d.data.centre) d.text("centre", W / 2, -30, { w: W * 0.46, size: 19, weight: 700, valign: "bottom", max: 2, maxH: 54 });
  each(d, (it, i, b) => {
    const x = i * (w + gap);
    d.shape(rect(x + 10, 14, w - 20, H - 28, 0), i, { angle: 0 });
    d.shape(rect(x, 0, w, 14, 3), i);
    d.shape(rect(x, H - 14, w, 14, 3), i);
    const flute = d.st.look === "solid" || d.st.look === "gradient" ? mix(d.color(i), onFill(d.color(i)), 0.28) : d.color(i);
    [0.2, 0.8].forEach((k) => d.line([[x + 10 + (w - 20) * k, 26], [x + 10 + (w - 20) * k, H - 26]], { stroke: flute, sw: 1.5, op: 0.7 }));
    d.icon(`${b}.icon`, x + w / 2, H / 2, 46, d.on(i));
    d.label(b, i, x + w / 2, H + 40, { w: w + 10 });
  });
  d.path(rect(-14, H, W + 28, 12, 2), base);
  d.path(rect(-28, H + 12, W + 56, 12, 2), base);
}

function gears(d) {
  const [R, dx, dy] = [70, 126, 52];
  const teeth = 12;
  each(d, (it, i, b) => {
    const [x, y] = [i * dx, i % 2 ? dy : -dy];
    const pts = [];
    const turn = i % 2 ? 15 : 0;
    for (let k = 0; k < teeth; k += 1) {
      const a = turn + (k * 360) / teeth - 22.4;
      pts.push(polar(x, y, R - 10, a - 8.5), polar(x, y, R + 5, a - 4.6), polar(x, y, R + 5, a + 4.6), polar(x, y, R - 10, a + 8.5));
    }
    d.shape(poly(pts, 2.5), i);
    d.path(ellipse(x, y, 40), { fill: d.st.bg, stroke: d.st.look === "tint" || d.st.look === "outline" ? d.color(i) : null, sw: d.st.sw });
    d.icon(`${b}.icon`, x, y, 38, d.text4(i));
    const up = i % 2 === 0;
    d.label(b, i, x, y + (up ? -R - 16 : R + 16), { w: dx * 2 - 46, valign: up ? "bottom" : "top" });
  });
}

// ---- in order ----
function chevrons(d) {
  const n = d.data.items.length;
  const w = n > 5 ? 128 : 152;
  const h = 86;
  each(d, (it, i, b) => {
    const x = i * (w + 6);
    d.shape(poly([[x, 0], [x + w - 4, 0], [x + w + 24, h / 2], [x + w - 4, h], [x, h], ...(i ? [[x + 28, h / 2]] : [])], 5), i, { angle: 0 });
    d.icon(`${b}.icon`, x + w / 2 + (i ? 14 : 6), h / 2, 40, d.on(i));
    const m = x + w / 2 + 6;
    d.circle(m, h + 24, 12, { fill: d.tint(i, 0.8) });
    d.text(`n${i}`, m, h + 24, { value: String(i + 1), size: 13, weight: 700, valign: "middle", fill: d.text4(i) });
    d.label(b, i, m, h + 44, { w: w - 6 });
  });
}

function road(d) {
  const step = 104;
  const X = 74;
  const n = d.data.items.length;
  const p = (i) => [i % 2 ? X : -X, i * step];
  const path = [["M", 0, -64], ["C", 0, -40, -X, -46, ...p(0)]];
  for (let i = 1; i < n; i += 1) { const [x0, y0] = p(i - 1); const [x1, y1] = p(i); path.push(["C", x0, y0 + step * 0.55, x1, y1 - step * 0.55, x1, y1]); }
  const [lx, ly] = p(n - 1);
  path.push(["C", lx, ly + 44, 0, ly + 40, 0, ly + 72]);
  const tar = d.st.dark ? mix(d.st.bg, "#ffffff", 0.22) : mix(d.st.ink, d.st.bg, 0.18);
  d.path(path, { stroke: tar, sw: 50 });
  d.path(path, { stroke: d.st.dark ? d.st.ink : lighten(d.st.bg, 0.6), sw: 2.5, dash: [12, 11] });
  each(d, (it, i, b) => {
    const [x, y] = p(i);
    d.circle(x, y, 34, { fill: d.st.bg });
    d.shape(ellipse(x, y, 29), i);
    d.icon(`${b}.icon`, x, y, 30, d.on(i));
    const s = i % 2 ? 1 : -1;
    d.label(b, i, x + s * 52, y, { w: 230, anchor: s > 0 ? "start" : "end", valign: "middle" });
  });
}

function stairs(d) {
  const n = d.data.items.length;
  const w = n > 5 ? 128 : 150;
  const rise = 46;
  each(d, (it, i, b) => {
    const h = 74 + i * rise;
    d.shape(rect(i * w, -h, w - 5, h, 5), i);
    d.icon(`${b}.icon`, i * w + w / 2 - 2, -h + 38, 38, d.on(i));
    d.label(b, i, i * w + w / 2 - 2, -h - 14, { w: w - 12, valign: "bottom" });
  });
  d.line([[-14, 2], [n * w + 8, 2]], { stroke: d.st.muted });
}

function timeline(d) {
  const n = d.data.items.length;
  const step = n > 5 ? 128 : 150;
  d.line([[-step * 0.45, 0], [(n - 1) * step + step * 0.45, 0]], { stroke: d.st.faint, sw: 8 });
  each(d, (it, i, b) => {
    const x = i * step;
    const up = i % 2 === 0;
    const s = up ? -1 : 1;
    d.line([[x, s * 30], [x, s * 58]], { stroke: d.color(i), sw: 2 });
    d.circle(x, 0, 36, { fill: d.st.bg });
    d.shape(ellipse(x, 0, 30), i);
    d.icon(`${b}.icon`, x, 0, 30, d.on(i));
    let y = s * 68;
    if (it.value) {
      const m = d.measure(it.value, 130, 13, 700);
      const top = up ? y - m.h - 10 : y;
      d.path(rect(x - m.w / 2 - 12, top, m.w + 24, m.h + 10, 13), { fill: d.tint(i, 0.78), el: `c${i}` });
      d.text(`${b}.value`, x, top + 5, { w: 130, size: 13, weight: 700, fill: d.text4(i) });
      y += s * (m.h + 20);
    }
    d.label(b, i, x, y, { w: step * 2 - 40, valign: up ? "bottom" : "top" });
  });
}

function plants(d) {
  const n = d.data.items.length;
  const step = 168;
  each(d, (it, i, b) => {
    const x = i * step;
    const H = 34 + (i * 150) / Math.max(1, n - 1);
    const leaf = d.st.ramp || d.st.look === "outline" ? d.color(i) : mix(d.color(i), "#2f9e58", 0.35);
    d.path([["M", x, 0], ["C", x + 5, -H * 0.35, x - 5, -H * 0.7, x, -H]], { stroke: leaf, sw: 4, el: `c${i}` });
    const pairs = i + 1;
    for (let k = 0; k < pairs; k += 1) {
      const y = -H + (k * (H - 14)) / Math.max(1, pairs) + 4;
      const L = Math.min(46, 26 + i * 3 + k * 4);
      [-1, 1].forEach((s) => d.path([["M", x, y + 5], ["C", x + s * L * 0.2, y - L * 0.55, x + s * L * 0.75, y - L * 0.6, x + s * L, y - L * 0.42],
        ["C", x + s * L * 0.95, y + 1, x + s * L * 0.5, y + 10, x, y + 5], ["Z"]], { ...d.paint(i, { color: leaf }), el: `c${i}` }));
    }
    d.shape(poly([[x - 40, 14], [x + 40, 14], [x + 30, 80], [x - 30, 80]], 6), i);
    d.shape(rect(x - 46, 0, 92, 17, 4), i);
    d.icon(`${b}.icon`, x, 48, 32, d.on(i));
    d.label(b, i, x, 100, { w: step - 18 });
  });
}

function cycle(d) {
  const n = d.data.items.length;
  const [R, r] = [168, 96];
  const step = 360 / n;
  const pts = [];
  each(d, (it, i, b) => {
    const a0 = -90 + i * step + 1.5;
    const a1 = a0 + step - 3;
    const tip = 11;
    const mid = (R + r) / 2;
    d.shape([["M", ...polar(0, 0, R, a0)], ...arc(0, 0, R, R, a0, a1), ["L", ...polar(0, 0, mid, a1 + tip)], ["L", ...polar(0, 0, r, a1)],
      ...arc(0, 0, r, r, a1, a0), ["L", ...polar(0, 0, mid, a0 + tip)], ["Z"]], i);
    const m = (a0 + a1) / 2 + tip / 2;
    d.icon(`${b}.icon`, ...polar(0, 0, mid, m), 40, d.on(i));
    const cos = Math.cos((m * Math.PI) / 180);
    const side = Math.abs(cos) < 0.12 ? (Math.sin((m * Math.PI) / 180) < 0 ? "top" : "bottom") : cos < 0 ? "left" : "right";
    const [ax, ay] = polar(0, 0, R + 6, m);
    pts.push({ base: b, i, side, ax, ay });
  });
  if (d.data.centre) d.text("centre", 0, 0, { w: r * 1.45, size: 19, weight: 700, valign: "middle", max: 4, maxH: 100 });
  else d.icon("centre_icon", 0, 0, 56, d.st.muted, d.data.centre_icon || "refresh-cw");
  d.callouts(pts, { xl: -R - 46, xr: R + 46, w: 190 });
}

function bridge(d) {
  const n = d.data.items.length;
  const span = Math.max(190, 640 / n);
  const W = n * span;
  const rock = { fill: d.st.dark ? mix(d.st.bg, "#ffffff", 0.14) : mix(d.st.ink, d.st.bg, 0.82), stroke: d.st.look === "solid" ? null : d.st.muted, sw: d.st.sw };
  const water = d.st.ramp || d.st.palette[0];
  d.path([["M", 0, 168], ["C", W * 0.25, 156, W * 0.25, 180, W * 0.5, 168], ["C", W * 0.75, 156, W * 0.75, 180, W, 168], ["L", W, 214], ["L", 0, 214], ["Z"]], { fill: mix(water, d.st.bg, 0.72) });
  d.path(poly([[-210, 14], [4, 14], [16, 80], [-2, 140], [14, 214], [-210, 214]], 8), rock);
  d.path(poly([[W + 210, 14], [W - 4, 14], [W - 16, 80], [W + 2, 140], [W - 14, 214], [W + 210, 214]], 8), rock);
  const lab = { w: 176, size: 17, weight: 700, max: 3, valign: "middle", fill: d.st.ink };
  d.text("before", -106, 114, lab);
  d.text("after", W + 106, 114, lab);
  each(d, (it, i, b) => {
    const x = i * span;
    d.path([["M", x, 14], ["L", x + span, 14], ["L", x + span, 40], ["C", x + span - 14, 40, x + span * 0.86, 44, x + span / 2 + 22, 62], ["L", x + span / 2 + 22, 206], ["L", x + span / 2 - 22, 206],
      ["L", x + span / 2 - 22, 62], ["C", x + span * 0.14, 44, x + 14, 40, x, 40], ["Z"]], { ...d.paint(i), el: `c${i}` });
    d.icon(`${b}.icon`, x + span / 2, 98, 32, d.on(i));
    d.label(b, i, x + span / 2, -8, { w: span - 22, valign: "bottom" });
  });
  d.path(rect(-6, 6, W + 12, 9, 2), { fill: d.st.muted });
}

// ---- levels ----
function pyramid(d) {
  const n = d.data.items.length;
  const lv = 78;
  const [H, W] = [n * lv, 420];
  const pts = [];
  each(d, (it, i, b) => {
    const [t, m] = [i * lv + (i ? 3 : 0), (i + 1) * lv - 3];
    const x = (y) => (W * y) / H / 2;
    d.shape(poly(i ? [[-x(t), t], [x(t), t], [x(m), m], [-x(m), m]] : [[0, t], [x(m), m], [-x(m), m]], 4), i);
    d.icon(`${b}.icon`, 0, i ? (t + m) / 2 : m - 24, i ? 38 : 28, d.on(i));
    pts.push({ base: b, i, side: "right", ax: x((t + m) / 2) + 5, ay: (t + m) / 2 });
  });
  d.callouts(pts, { xl: 0, xr: W / 2 + 62, w: 270, gap: 12 });
}

function layers(d) {
  const [rx, ry, th, gap] = [170, 66, 20, 78];
  const n = d.data.items.length;
  const pts = [];
  for (let i = n - 1; i >= 0; i -= 1) {                  // bottom slab first: each one sits on the one below
    const y = i * gap;
    const b = `items.${i}`;
    d.path([["M", -rx, y], ["L", 0, y + ry], ["L", 0, y + ry + th], ["L", -rx, y + th], ["Z"]], { ...d.side(i, 0.18), el: `c${i}` });
    d.path([["M", rx, y], ["L", 0, y + ry], ["L", 0, y + ry + th], ["L", rx, y + th], ["Z"]], { ...d.side(i, 0.32), el: `c${i}` });
    d.shape(poly([[-rx, y], [0, y - ry], [rx, y], [0, y + ry]], 0), i);
    if (i === 0) d.icon(`${b}.icon`, 0, y, 50, d.on(i));
    const s = i % 2 ? 1 : -1;
    pts.push({ base: b, i, side: s > 0 ? "right" : "left", ax: s * (rx - 4), ay: y + th / 2 });
  }
  d.callouts(pts, { xl: -rx - 50, xr: rx + 50, w: 210 });
}

function rings(d) {
  const n = d.data.items.length;
  const R = 190;
  const pts = [];
  each(d, (it, i, b) => {                                // first = outermost
    const r = R * (1 - (i * 0.78) / n);
    const cy = R - r;
    d.shape(ellipse(0, cy, r), i);
    const top = cy - r;
    const next = i < n - 1 ? 2 * R * ((0.78) / n) : 2 * r;
    d.icon(`${b}.icon`, 0, i < n - 1 ? top + next / 2 : cy, Math.min(34, next * 0.62), d.on(i));
    const a = -52 + i * 9;
    pts.push({ base: b, i, side: "right", ax: polar(0, cy, r - 5, a)[0], ay: polar(0, cy, r - 5, a)[1] });
  });
  d.callouts(pts, { xl: 0, xr: R + 58, w: 270 });
}

function funnel(d) {
  const n = d.data.items.length;
  const lv = 74;
  const [top, bot] = [210, 58];
  const x = (k) => top - ((top - bot) * k) / n;
  const pts = [];
  each(d, (it, i, b) => {
    const [y0, y1] = [i * lv, (i + 1) * lv - 7];
    const [a, c] = [x(i), x(i + 0.9)];
    const e = 13;
    d.shape([["M", -a, y0], ...arc(0, y0, a, e, 180, 0), ["L", c, y1], ...arc(0, y1, c, e, 0, 180), ["Z"]], i, { angle: 0 });
    if (i === 0) d.path(ellipse(0, y0, a, e), { fill: d.st.look === "outline" ? d.st.bg : darken(d.color(0), 0.2), stroke: d.st.look === "solid" || d.st.look === "gradient" ? null : d.color(0), sw: d.st.sw });
    const m = (y0 + y1) / 2 + e;
    if (it.value) d.text(`${b}.value`, 0, m, { w: c * 1.7, size: 25, weight: 700, valign: "middle", max: 1, fill: d.on(i) });
    else d.icon(`${b}.icon`, 0, m, 36, d.on(i));
    pts.push({ base: b, i, side: "right", ax: (a + c) / 2 + 5, ay: m });
  });
  d.arrow(0, n * lv + 14, 0, n * lv + 52, { stroke: d.color(n - 1), sw: 4, size: 12 });
  d.callouts(pts, { xl: 0, xr: top + 60, w: 270, gap: 10 });
}

// ---- many to one, one to many ----
function goalDot(d, x, y, r = 58) {
  const c = d.st.ink;
  d.circle(x, y, r, { fill: d.st.look === "outline" ? d.st.bg : d.st.panel, stroke: c, sw: d.st.sw });
  if (d.data.centre) d.text("centre", x, y, { w: r * 1.55, size: 17, weight: 700, valign: "middle", max: 4, maxH: r * 1.4 });
  else d.icon("centre_icon", x, y, r * 0.9, c, d.data.centre_icon || "target");
}

function rowsY(d, w, gap = 30, min = 60) {
  const hs = d.data.items.map((_, i) => Math.max(min, d.labelSize(`items.${i}`, w).h));
  const tot = hs.reduce((a, h) => a + h + gap, -gap);
  let y = -tot / 2;
  return hs.map((h) => { const m = y + h / 2; y += h + gap; return m; });
}

function converge(d) {
  const ys = rowsY(d, 230);
  const H = Math.max(150, ys[ys.length - 1] + 62);
  each(d, (it, i, b) => {
    const y = ys[i];
    d.path([["M", 34, y], ["L", 150, y], ["C", 215, y, 235, y * 0.12, 322, y * 0.12]], { stroke: d.color(i), sw: 3 });
  });
  d.path(ellipse(150, 0, 30, H), { fill: mix(d.st.ink, d.st.bg, 0.86), stroke: d.st.muted, sw: d.st.sw, op: 0.82 });
  d.path([["M", 150, -H], ...arc(150, 0, 14, H, -90, 90)], { stroke: d.st.muted, sw: 1.25, op: 0.7 });
  each(d, (it, i, b) => {
    d.shape(ellipse(0, ys[i], 30), i);
    d.icon(`${b}.icon`, 0, ys[i], 30, d.on(i));
    d.label(b, i, -46, ys[i], { w: 230, anchor: "end", valign: "middle" });
  });
  d.head(338, 0, 0, d.st.ink, 13);
  goalDot(d, 416, 0, 70);
}

function diverge(d) {
  const ys = rowsY(d, 240);
  const x = 280;
  goalDot(d, -230, 0, 70);
  d.line([[-158, 0], [-22, 0]], { stroke: d.st.ink, sw: 4 });
  const tri = [[-70, 78], [0, -84], [70, 78]];
  d.path(poly([[0, -84], [28, -98], [98, 60], [70, 78]], 0), { fill: mix(d.st.ink, d.st.bg, 0.78), stroke: d.st.muted, sw: d.st.sw });
  d.path(poly(tri, 0), { fill: mix(d.st.ink, d.st.bg, 0.9), stroke: d.st.muted, sw: d.st.sw, op: 0.94 });
  each(d, (it, i) => {
    const k = ys[i] / (Math.max(1, ys[ys.length - 1]));
    const [sx, sy] = [44, k * 34 + 6];
    d.line([[-22, 0], [sx, sy]], { stroke: d.color(i), sw: 2.5 });
    d.arrow(sx, sy, x - 40, ys[i], { stroke: d.color(i), sw: 2.5 });
  });
  each(d, (it, i, b) => {
    d.shape(ellipse(x, ys[i], 30), i);
    d.icon(`${b}.icon`, x, ys[i], 30, d.on(i));
    d.label(b, i, x + 46, ys[i], { w: 240, anchor: "start", valign: "middle" });
  });
}

function fishbone(d) {
  const n = d.data.items.length;
  const pairs = Math.ceil(n / 2);
  const step = 212;
  const L = pairs * step;
  d.line([[-34, 0], [L + 20, 0]], { stroke: d.st.ink, sw: 5 });
  d.path(poly([[-34, 0], [-78, -36], [-66, 0], [-78, 36]], 4), { fill: d.st.look === "outline" ? d.st.bg : d.st.panel, stroke: d.st.ink, sw: d.st.sw });
  each(d, (it, i, b) => {
    const p = Math.floor(i / 2);
    const s = i % 2 ? 1 : -1;
    const [x0, x1] = [p * step + 18, p * step + 112];
    d.line([[x0, s * 118], [x1, 0]], { stroke: d.color(i), sw: 3.5 });
    d.shape(ellipse(x0, s * 118, 28), i);
    d.icon(`${b}.icon`, x0, s * 118, 28, d.on(i));
    d.label(b, i, x0, s * 158, { w: step - 24, valign: s < 0 ? "bottom" : "top" });
  });
  d.path([["M", L + 20, -62], ["C", L + 80, -60, L + 150, -30, L + 182, 0], ["C", L + 150, 30, L + 80, 60, L + 20, 62], ["C", L + 34, 22, L + 34, -22, L + 20, -62], ["Z"]],
    { fill: d.st.look === "outline" ? d.st.bg : d.st.panel, stroke: d.st.ink, sw: d.st.sw });
  if (d.data.centre) d.text("centre", L + 92, 0, { w: 108, size: 16, weight: 700, valign: "middle", max: 4, maxH: 80 });
  else d.icon("centre_icon", L + 90, 0, 44, d.st.ink, d.data.centre_icon || "circle-alert");
}

// ---- numbers ----
function stats(d) {
  const n = d.data.items.length;
  const cols = n > 4 ? 3 : n;
  const [w, gap] = [n > 4 || n < 4 ? 220 : 190, 20];
  let y = 0;
  for (let r = 0; r * cols < n; r += 1) {
    const row = d.data.items.map((_, i) => i).slice(r * cols, (r + 1) * cols);
    const h = Math.max(...row.map((i) => d.labelSize(`items.${i}`, w - 36).h)) + 128;
    const off = ((cols - row.length) * (w + gap)) / 2;
    row.forEach((i, c) => {
      const x = off + c * (w + gap);
      const b = `items.${i}`;
      d.path(rect(x, y, w, h, 14), { ...d.paint(i), el: `c${i}` });
      d.icon(`${b}.icon`, x + 34, y + 34, 32, d.on(i));
      d.text(`${b}.value`, x + 18, y + 60, { w: w - 34, size: 40, weight: 700, anchor: "start", max: 1, fill: d.on(i) });
      const on = d.st.look === "solid" || d.st.look === "gradient" ? d.on(i) : d.st.ink;
      d.label(b, i, x + 18, y + 114, { w: w - 36, anchor: "start", fill: on, detailFill: on });
    });
    y += h + gap;
  }
}
export const pct = (v) => { const m = /^\s*(\d+(?:\.\d+)?)\s*%/.exec(v || ""); return m && Number(m[1]) <= 100 ? Number(m[1]) : null; };

function gauges(d) {
  const step = 190;
  each(d, (it, i, b) => {
    const x = i * step;
    const v = pct(it.value) ?? 0;
    const [a0, sweep] = [150, 240];
    const [R, r] = [72, 50];
    d.path(wedge(x, 0, R, r, a0, a0 + sweep), { fill: d.tint(i, 0.76) });
    if (v > 0) d.path(wedge(x, 0, R, r, a0, a0 + (sweep * v) / 100), { fill: d.color(i), el: `c${i}` });
    d.icon(`${b}.icon`, x, -12, 34, d.text4(i));
    d.text(`${b}.value`, x, 42, { w: 110, size: 24, weight: 700, valign: "middle", max: 1, fill: d.text4(i) });
    d.label(b, i, x, 76, { w: step - 20 });
  });
}

const L = (key, name, fn, min, max, families, need) => ({ key, name, fn, min, max, families, need, shape: "items" });
const allValues = (data) => data.items.every((x) => x.value);
export const ITEM_LAYOUTS = [
  L("fan", "Fan", fan, 3, 7, ["list", "outcomes"]), L("chain", "Chain links", chain, 3, 7, ["list", "steps"]), L("hub", "Hub", hub, 3, 8, ["list", "causes", "outcomes"]),
  L("columns", "Cards", columns, 2, 6, ["list"]), L("hexes", "Honeycomb", hexes, 3, 7, ["list", "steps"]), L("temple", "Pillars", temple, 3, 5, ["list", "levels"]),
  L("ribbons", "Ribbons", ribbons, 2, 8, ["list", "steps", "outcomes"]), L("gears", "Gears", gears, 2, 5, ["list", "cycle"]),
  L("chevrons", "Arrows", chevrons, 3, 7, ["steps"]), L("road", "Road", road, 3, 8, ["steps"]), L("stairs", "Stairs", stairs, 3, 6, ["steps", "growth"]),
  L("timeline", "Timeline", timeline, 3, 7, ["steps"]), L("plants", "Growth", plants, 3, 5, ["growth"]), L("cycle", "Cycle", cycle, 3, 7, ["cycle"]),
  L("bridge", "Bridge", bridge, 2, 5, ["bridge"], (x) => x.before && x.after),
  L("pyramid", "Pyramid", pyramid, 3, 6, ["levels"]), L("layers", "Layers", layers, 3, 6, ["levels"]), L("rings", "Rings", rings, 2, 5, ["levels"]),
  L("funnel", "Funnel", funnel, 3, 6, ["funnel"]),
  L("converge", "Lens", converge, 2, 6, ["causes"]), L("diverge", "Prism", diverge, 2, 6, ["outcomes"]), L("fishbone", "Fishbone", fishbone, 3, 8, ["causes"]),
  L("stats", "Big numbers", stats, 2, 6, ["numbers"], allValues), L("gauges", "Dials", gauges, 2, 5, ["numbers"], (x) => x.items.every((it) => pct(it.value) !== null)),
];
