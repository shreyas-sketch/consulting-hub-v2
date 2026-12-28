// The drawing surface a layout works on. It collects a scene: a flat list of paths, icons and text blocks that the
// screen, SVG, PNG, PowerPoint and PDF all draw from.
//   path {t, d, fill: hex | {from, to, angle} | null, stroke, sw, dash, op, el}
//   icon {t, name, x, y, size, color, sw, el, ref}      (x, y = top left)
//   text {t, x, y, lines, size, lh, weight, font, fill, anchor, el, ref}      (y = first baseline)
// el names what a click selects; ref is the place in the visual's data that the words or icon come from.
import { darken, legible, lighten, mix, onFill } from "./color";
import { bbox, ellipse, line, poly, polar, rect, scurve } from "./path";
import { balance, widthOf } from "./text";

export class Draw {
  constructor(style, data, colors = {}) {
    this.st = style;
    this.data = data;
    this.colors = colors;
    this.items = [];
  }

  // ---- colour ----
  color(i) { return this.colors[i] || this.st.palette[((i % this.st.palette.length) + this.st.palette.length) % this.st.palette.length]; }

  tint(i, k = 0.84) { return mix(this.color(i), this.st.bg, k); }

  // Words and line icons in item i's colour, dark or light enough to read on the background.
  text4(i) { return legible(this.color(i), this.st.bg, 4.5); }

  // Bars and slices need a fill to be told apart, so a chart in an outline style is drawn solid.
  look() { return this.st.look === "outline" && this.data.series ? "solid" : this.st.look; }

  // The colour a shape is filled with. Pale palette colours go a little deeper so that white icons read on all of
  // them; a colour the member picked is used exactly as picked.
  base(i, o = {}) {
    const c = o.color || this.color(i);
    return ["solid", "gradient"].includes(this.look()) && !this.colors[i] && !this.st.dark ? legible(c, "#ffffff", 2.9) : c;
  }

  // How this style fills a shape of item i.
  paint(i, o = {}) {
    const c = this.base(i, o);
    const { sw, bg, dark } = this.st;
    const look = this.look();
    if (look === "solid") return { fill: c };
    if (look === "gradient") return { fill: { from: lighten(c, 0.16), to: darken(c, 0.1), angle: o.angle ?? 90 } };
    if (look === "outline") return { fill: bg, stroke: c, sw };
    return { fill: mix(c, bg, dark ? 0.76 : 0.84), stroke: c, sw };
  }

  // Icon or text colour on such a shape.
  on(i, o = {}) {
    const c = this.base(i, o);
    if (["solid", "gradient"].includes(this.look())) return onFill(c);
    return legible(c, this.paint(i, o).fill, 3.6);
  }

  side(i, k) { const c = this.color(i); return this.st.look === "outline" ? { fill: this.st.bg, stroke: c, sw: this.st.sw } : { fill: darken(c, k), stroke: this.st.look === "tint" ? c : null, sw: this.st.sw }; }

  // ---- shapes ----
  // Every outline gets a width: a browser would fall back to 1, but the PowerPoint and PDF files need the number.
  path(d, o = {}) { this.items.push({ t: "path", d, fill: null, ...o, ...(o.stroke && o.sw == null ? { sw: this.st.sw } : {}) }); return this; }

  shape(d, i, o = {}) { return this.path(d, { ...this.paint(i, o), el: `c${i}`, ...o.over }); }

  rect(x, y, w, h, r, o) { return this.path(rect(x, y, w, h, r), o); }

  circle(cx, cy, r, o) { return this.path(ellipse(cx, cy, r), o); }

  line(pts, o = {}) { return this.path(line(...pts), { stroke: this.st.muted, sw: this.st.sw, ...o }); }

  link(x1, y1, x2, y2, o = {}) { return this.path(scurve(x1, y1, x2, y2, o.vertical), { stroke: this.st.muted, sw: this.st.sw, ...o }); }

  head(x, y, deg, color, size = 9) {
    const p = (a, r) => polar(x, y, r, deg + a);
    return this.path(poly([[x, y], p(152, size * 1.35), p(-152, size * 1.35)]), { fill: color, stroke: color, sw: 1 });
  }

  arrow(x1, y1, x2, y2, o = {}) {
    const color = o.stroke || this.st.muted;
    const deg = (Math.atan2(y2 - y1, x2 - x1) * 180) / Math.PI;
    const [ex, ey] = polar(x2, y2, -7, deg);
    this.line([[x1, y1], [ex, ey]], { ...o, stroke: color });
    return this.head(x2, y2, deg, color, o.size || 9);
  }

  // ---- icons and words ----
  icon(ref, cx, cy, size, color, name) {
    const n = name || this.get(ref) || "circle";
    this.items.push({ t: "icon", name: n, x: cx - size / 2, y: cy - size / 2, size, color, sw: this.st.sketch ? 2.1 : 1.8, el: ref, ref });
    return this;
  }

  get(ref) { return ref.split(".").reduce((o, k) => (o == null ? o : o[k]), this.data); }

  measure(text, w, size, weight = 400, font = this.st.font) {
    const lines = balance(text, w, size, weight, font);
    return { lines, h: lines.length * size * 1.28, w: Math.max(0, ...lines.map((l) => widthOf(l, size, weight, font))) };
  }

  // Text in a column of width w. y is the top, middle or bottom of the block (valign). Returns its height.
  text(ref, x, y, o = {}) {
    const { w = 200, size = 14, weight = 400, fill = this.st.ink, anchor = "middle", valign = "top" } = o;
    const value = o.value ?? this.get(ref);
    if (value === undefined || value === null || value === "") return 0;
    let s = size;
    let m = this.measure(value, w, s, weight);
    while (o.max && (m.lines.length > o.max || (o.maxH && m.h > o.maxH)) && s > size * 0.62) { s -= 0.5; m = this.measure(value, w, s, weight); }
    const top = valign === "middle" ? y - m.h / 2 : valign === "bottom" ? y - m.h : y;
    this.items.push({ t: "text", x, y: top + s * 0.98, lines: m.lines, size: s, lh: s * 1.28, weight, font: this.st.font, fill, anchor, w: m.w, el: ref, ref: o.value === undefined ? ref : undefined });
    return m.h;
  }

  // The standard label of an item: heading in its colour, a line of detail under it.
  labelSize(base, w, o = {}) {
    const { hs = 17, ds = 13.5 } = o;
    const a = this.measure(this.get(`${base}.label`) || "", w, hs, 700);
    const det = o.detail === false ? "" : this.get(`${base}.detail`) || "";
    const b = this.measure(det, w, ds);
    return { a, b, h: a.h + (det ? b.h + 3 : 0) };
  }

  label(base, i, x, y, o = {}) {
    const { w = 180, anchor = "middle", valign = "top", hs = 17, ds = 13.5 } = o;
    const m = this.labelSize(base, w, o);
    let top = valign === "middle" ? y - m.h / 2 : valign === "bottom" ? y - m.h : y;
    top += this.text(`${base}.label`, x, top, { w, size: hs, weight: 700, anchor, fill: o.fill || this.text4(i) }) + 3;
    if (o.detail !== false) this.text(`${base}.detail`, x, top, { w, size: ds, anchor, fill: o.detailFill || this.st.muted });
    return m.h;
  }

  // Labels round a drawing: {base, i, ax, ay, side: left|right|top|bottom}. Those on one side are stacked so that none
  // overlap, each joined to its anchor by a thin line.
  callouts(pts, o = {}) {
    const { xl, xr, w = 190, gap = 18, top = 14, lines = true } = o;
    ["left", "right"].forEach((side) => {
      const list = pts.filter((p) => p.side === side).sort((a, b) => a.ay - b.ay).map((p) => ({ ...p, h: this.labelSize(p.base, w).h }));
      if (!list.length) return;
      list.forEach((p) => { p.y = p.ay - p.h / 2; });
      for (let k = 0; k < 40; k += 1) {
        let moved = false;
        for (let j = 1; j < list.length; j += 1) {
          const need = list[j - 1].y + list[j - 1].h + gap - list[j].y;
          if (need > 0.5) { list[j - 1].y -= need / 2; list[j].y += need / 2; moved = true; }
        }
        if (!moved) break;
      }
      const left = side === "left";
      const x = left ? xl : xr;
      list.forEach((p) => {
        const ly = p.y + p.h / 2;
        if (lines) {
          const ex = left ? x + 10 : x - 10;
          const kx = p.kx ?? (left ? ex + 16 : ex - 16);
          this.line([[ex, ly], [kx, ly], [p.ax, p.ay]], { stroke: this.color(p.i), sw: 1.5, op: 0.75 });
          this.circle(p.ax, p.ay, 3, { fill: this.color(p.i) });
        }
        this.label(p.base, p.i, x, ly, { w, anchor: left ? "end" : "start", valign: "middle" });
      });
    });
    pts.filter((p) => p.side === "top" || p.side === "bottom").forEach((p) => {
      const up = p.side === "top";
      this.label(p.base, p.i, p.ax, p.ay + (up ? -top : top), { w, valign: up ? "bottom" : "top" });
    });
    return this;
  }

  bounds(items = this.items) {
    let [x0, y0, x1, y1] = [Infinity, Infinity, -Infinity, -Infinity];
    items.forEach((it) => {
      const [a, b, c, d] = boxOf(it);
      x0 = Math.min(x0, a); y0 = Math.min(y0, b); x1 = Math.max(x1, c); y1 = Math.max(y1, d);
    });
    return Number.isFinite(x0) ? [x0, y0, x1, y1] : [0, 0, 100, 100];
  }
}

export function boxOf(it) {
  if (it.t === "icon") return [it.x, it.y, it.x + it.size, it.y + it.size];
  if (it.t === "text") {
    const x = it.anchor === "middle" ? it.x - it.w / 2 : it.anchor === "end" ? it.x - it.w : it.x;
    const y = it.y - it.size * 0.98;
    return [x, y, x + it.w, y + it.lines.length * it.lh];
  }
  const p = (it.stroke ? it.sw || 0 : 0) / 2;
  const [a, b, c, d] = bbox(it.d);
  return [a - p, b - p, c + p, d + p];
}

