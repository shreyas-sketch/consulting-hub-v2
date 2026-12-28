// Path building blocks. Every path is a list of absolute commands [["M",x,y],["L",x,y],["C",x1,y1,x2,y2,x,y],["Z"]]:
// the browser, PowerPoint and PDF can all draw exactly these four.
export const rad = (d) => (d * Math.PI) / 180;
export const polar = (cx, cy, r, deg, ry = r) => [cx + r * Math.cos(rad(deg)), cy + ry * Math.sin(rad(deg))];

// Cubic pieces of an elliptical arc from a0 to a1 (degrees, clockwise on screen); the start point is not included.
export function arc(cx, cy, rx, ry, a0, a1) {
  const n = Math.max(1, Math.ceil(Math.abs(a1 - a0) / 90 - 1e-9));
  const st = rad(a1 - a0) / n;
  const k = (4 / 3) * Math.tan(st / 4);
  const out = [];
  for (let i = 0; i < n; i += 1) {
    const p = rad(a0) + i * st;
    const q = p + st;
    const [c0, s0, c1, s1] = [Math.cos(p), Math.sin(p), Math.cos(q), Math.sin(q)];
    out.push(["C", cx + rx * (c0 - k * s0), cy + ry * (s0 + k * c0), cx + rx * (c1 + k * s1), cy + ry * (s1 - k * c1), cx + rx * c1, cy + ry * s1]);
  }
  return out;
}
export const ellipse = (cx, cy, rx, ry = rx) => [["M", cx + rx, cy], ...arc(cx, cy, rx, ry, 0, 360), ["Z"]];

export function rect(x, y, w, h, r = 0) {
  const q = Math.min(r, w / 2, h / 2);
  if (q <= 0) return [["M", x, y], ["L", x + w, y], ["L", x + w, y + h], ["L", x, y + h], ["Z"]];
  return [["M", x + q, y], ["L", x + w - q, y], ...arc(x + w - q, y + q, q, q, -90, 0), ["L", x + w, y + h - q],
    ...arc(x + w - q, y + h - q, q, q, 0, 90), ["L", x + q, y + h], ...arc(x + q, y + h - q, q, q, 90, 180), ["L", x, y + q],
    ...arc(x + q, y + q, q, q, 180, 270), ["Z"]];
}

export const line = (...pts) => pts.map(([x, y], i) => [i ? "L" : "M", x, y]);

// Closed polygon, corners rounded by r.
export function poly(pts, r = 0) {
  if (!r) return [...line(...pts), ["Z"]];
  const n = pts.length;
  const out = [];
  pts.forEach((p, i) => {
    const near = (q) => {
      const len = Math.hypot(q[0] - p[0], q[1] - p[1]) || 1;
      const k = Math.min(r, len / 2) / len;
      return [p[0] + (q[0] - p[0]) * k, p[1] + (q[1] - p[1]) * k];
    };
    const a = near(pts[(i + n - 1) % n]);
    const b = near(pts[(i + 1) % n]);
    const c = (s) => [s[0] + (p[0] - s[0]) * 0.6, s[1] + (p[1] - s[1]) * 0.6];
    out.push([i ? "L" : "M", ...a], ["C", ...c(a), ...c(b), ...b]);
  });
  return [...out, ["Z"]];
}

export function wedge(cx, cy, rOut, rIn, a0, a1) {
  return [["M", ...polar(cx, cy, rOut, a0)], ...arc(cx, cy, rOut, rOut, a0, a1), ["L", ...polar(cx, cy, rIn, a1)],
    ...(rIn > 0 ? arc(cx, cy, rIn, rIn, a1, a0) : []), ["Z"]];
}

// S-curve between two points, leaving horizontally (or vertically).
export function scurve(x1, y1, x2, y2, vertical = false) {
  const [mx, my] = [(x1 + x2) / 2, (y1 + y2) / 2];
  return [["M", x1, y1], vertical ? ["C", x1, my, x2, my, x2, y2] : ["C", mx, y1, mx, y2, x2, y2]];
}

export const toD = (cmds) => cmds.map(([c, ...n]) => c + n.map((v) => Math.round(v * 100) / 100).join(" ")).join("");

export function bbox(cmds) {
  let [x0, y0, x1, y1] = [Infinity, Infinity, -Infinity, -Infinity];
  const add = (x, y) => { x0 = Math.min(x0, x); y0 = Math.min(y0, y); x1 = Math.max(x1, x); y1 = Math.max(y1, y); };
  let [px, py] = [0, 0];
  cmds.forEach((c) => {
    if (c[0] === "Z") return;
    if (c[0] === "C") {                                          // sample the curve: control points overstate the box
      for (let k = 1; k < 8; k += 1) {
        const t = k / 8; const u = 1 - t;
        add(u ** 3 * px + 3 * u * u * t * c[1] + 3 * u * t * t * c[3] + t ** 3 * c[5],
          u ** 3 * py + 3 * u * u * t * c[2] + 3 * u * t * t * c[4] + t ** 3 * c[6]);
      }
    }
    [px, py] = c.slice(-2);
    add(px, py);
  });
  return [x0, y0, x1, y1];
}

export const shift = (cmds, dx, dy) => cmds.map((c) => (c.length === 1 ? c : [c[0], ...c.slice(1).map((v, i) => v + (i % 2 ? dy : dx))]));

// Small seeded random, so a hand-drawn visual looks the same every time it is drawn.
export function rng(seed) {
  let s = seed >>> 0 || 1;
  return () => { s = (s + 0x6d2b79f5) >>> 0; let t = s; t = Math.imul(t ^ (t >>> 15), t | 1); t ^= t + Math.imul(t ^ (t >>> 7), t | 61); return ((t ^ (t >>> 14)) >>> 0) / 4294967296; };
}

// A hand-drawn version: long lines bow a little and points wander.
export function sketch(cmds, seed, amp = 1.5) {
  const r = rng(seed);
  const j = (k = 1) => (r() - 0.5) * 2 * amp * k;
  let [px, py] = [0, 0];
  let start = [0, 0];
  const out = [];
  const to = (x, y) => {
    const len = Math.hypot(x - px, y - py);
    const k = Math.min(1.6, 0.35 + len / 160);
    const [ex, ey] = [x + j(0.6), y + j(0.6)];
    out.push(["C", px + (x - px) * 0.33 + j(k), py + (y - py) * 0.33 + j(k), px + (x - px) * 0.66 + j(k), py + (y - py) * 0.66 + j(k), ex, ey]);
    [px, py] = [ex, ey];
  };
  cmds.forEach((c) => {
    if (c[0] === "M") { [px, py] = [c[1] + j(0.6), c[2] + j(0.6)]; start = [px, py]; out.push(["M", px, py]); }
    else if (c[0] === "L") to(c[1], c[2]);
    else if (c[0] === "C") { const e = [c[5] + j(0.5), c[6] + j(0.5)]; out.push(["C", c[1] + j(), c[2] + j(), c[3] + j(), c[4] + j(), ...e]); [px, py] = e; }
    else { to(...start); out.push(["Z"]); }
  });
  return out;
}
