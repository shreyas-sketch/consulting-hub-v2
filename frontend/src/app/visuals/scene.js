// A visual → a scene. visual = {shape, family, layout, style, data, mode?, look?, font?, bg?, colors?, el?, extras?, size?, sign?, phone?}
//   sign    {name, title}              whose work it is, written under the drawing
//   phone   draw the portrait version for a phone screen, where the layout has one
//   colors  {item number: hex}         the member's own colour for an item
//   el      {element: {dx, dy, k, fill, hide}}   moved, resized, recoloured or hidden words and icons
//   extras  [{id, type: icon|text|rect|circle|arrow, x, y, w, h, name?, text?, color}]   added by the member
import { legible } from "./color";
import { boxOf, Draw } from "./draw";
import { ITEM_LAYOUTS } from "./layouts-items";
import { MORE_LAYOUTS } from "./layouts-more";
import { PHONE_LAYOUTS } from "./layouts-phone";
import { ellipse, rect, shift, sketch } from "./path";
import { resolveStyle } from "./styles";

export const LAYOUTS = [...ITEM_LAYOUTS, ...MORE_LAYOUTS];
export const layoutOf = (key) => LAYOUTS.find((l) => l.key === key);

// Layouts that can draw this data. The ones made for its kind of idea come first.
export function layoutsFor(v) {
  const n = v.data.items?.length || 0;
  const ok = LAYOUTS.filter((l) => l.shape === v.shape && (l.shape !== "items" || (n >= l.min && n <= l.max)) && (!l.need || l.need(v.data)));
  const mine = (l) => l.families.includes(v.family);
  return [...ok.filter(mine), ...ok.filter((l) => !mine(l))];
}

export const SIZES = { auto: { name: "Fit" }, wide: { name: "Slide 16:9", r: 16 / 9 }, square: { name: "Square post", r: 1 }, tall: { name: "Portrait 4:5", r: 4 / 5 } };
const PAD = 52;
const hash = (s) => [...s].reduce((h, c) => (Math.imul(h, 31) + c.charCodeAt(0)) | 0, 7);

function addExtra(d, x) {
  const el = `x.${x.id}`;
  const color = x.color || d.st.palette[0];
  if (x.type === "icon") d.items.push({ t: "icon", name: x.name, x: x.x, y: x.y, size: x.w, color, sw: 1.8, el });
  else if (x.type === "text") { d.text(el, x.x, x.y, { value: x.text || "Text", w: Math.max(40, x.w), size: x.size || 16, weight: 700, anchor: "start", fill: x.color || d.st.ink }); }
  else if (x.type === "arrow") { const k = d.items.length; d.arrow(x.x, x.y, x.x + x.w, x.y + x.h, { stroke: color, sw: 3, size: 11 }); d.items.slice(k).forEach((it) => { it.el = el; }); }
  else {
    const p = x.type === "circle" ? ellipse(x.x + x.w / 2, x.y + x.h / 2, x.w / 2, x.h / 2) : rect(x.x, x.y, x.w, x.h, 10);
    d.path(p, { ...d.paint(0, { color }), el });
  }
}

function adjust(it, o) {
  if (!o) return it;
  const out = { ...it };
  const [dx, dy] = [o.dx || 0, o.dy || 0];
  if (it.t === "path") { out.d = shift(it.d, dx, dy); return out; }
  if (o.fill) out[it.t === "icon" ? "color" : "fill"] = o.fill;
  const k = o.k || 1;
  if (it.t === "icon") { out.size = it.size * k; out.x = it.x + dx - (out.size - it.size) / 2; out.y = it.y + dy - (out.size - it.size) / 2; }
  else { out.size = it.size * k; out.lh = it.lh * k; out.w = it.w * k; out.x = it.x + dx; out.y = it.y + dy + ((out.size - it.size) * 0.5); }
  return out;
}

export function buildScene(v, brand) {
  const st = resolveStyle(v, brand);
  const d = new Draw(st, v.data, v.colors || {});
  const lay = layoutsFor(v).find((l) => l.key === v.layout) || layoutsFor(v)[0];
  const phone = v.phone && PHONE_LAYOUTS[lay?.key];
  if (lay) (phone || lay.fn)(d);
  const base = d.bounds();
  const cx = (base[0] + base[2]) / 2;
  const w = Math.max(phone ? 340 : 460, base[2] - base[0]);
  let top = base[1] - (phone ? 24 : 34);
  // On a phone the name sits under the title, where it is seen without scrolling.
  if (phone && v.sign?.title) top -= d.text("sign.title", cx, top, { value: v.sign.title, w, size: 14.5, valign: "bottom", fill: st.muted }) + 1;
  if (phone && v.sign?.name) top -= d.text("sign.name", cx, top, { value: v.sign.name, w, size: 16.5, weight: 700, valign: "bottom", fill: legible(st.palette[0], st.bg, 4.5) }) + 8;
  if (v.data.note) top -= d.text("note", cx, top, { w: Math.min(640, w), size: phone ? 15 : 14.5, valign: "bottom", fill: st.muted }) + 8;
  d.text("title", cx, top, { w: phone ? w : Math.max(480, Math.min(w, 760)), size: phone ? 25 : 27, weight: 700, valign: "bottom" });
  if (!phone && (v.sign?.name || v.sign?.title)) {
    const y = base[3] + 36;
    d.path(rect(cx - 22, y, 44, 4, 2), { fill: st.palette[0], el: "sign.bar" });
    const h = d.text("sign.name", cx, y + 14, { value: v.sign.name, w: Math.min(w, 520), size: 18, weight: 700 });
    d.text("sign.title", cx, y + 16 + h, { value: v.sign.title, w: Math.min(w, 520), size: 14.5, fill: st.muted });
  }
  (v.extras || []).forEach((x) => addExtra(d, x));

  let items = d.items.filter((it) => !(v.el?.[it.el]?.hide)).map((it) => adjust(it, v.el?.[it.el]));
  const [x0, y0, x1, y1] = d.bounds(items);
  const pad = phone ? 22 : PAD;
  let [W, H] = [Math.max(phone ? 0 : 560, x1 - x0) + pad * 2, y1 - y0 + pad * 2];
  const r = phone ? null : SIZES[v.size]?.r;
  if (r) { if (W / H < r) W = H * r; else H = W / r; }
  const [ox, oy] = [(W - (x1 - x0)) / 2 - x0, (H - (y1 - y0)) / 2 - y0];
  if (st.sketch) {
    const seed = hash(v.layout || "");
    items = items.flatMap((it, i) => {
      if (it.t !== "path") return [it];
      const wild = it.sw > 8 ? 0.6 : 1.5;
      const a = { ...it, d: sketch(it.d, seed + i * 7, wild) };
      return it.stroke && it.sw <= 8 && !it.dash && it.fill !== it.stroke ? [a, { ...it, fill: null, sw: it.sw * 0.6, d: sketch(it.d, seed + i * 7 + 3, 1.9) }] : [a];
    });
  }
  items = items.map((it) => (it.t === "path" ? { ...it, d: shift(it.d, ox, oy) } : { ...it, x: it.x + ox, y: it.y + oy }));
  return { w: Math.round(W), h: Math.round(H), bg: st.bg, items, style: st, layout: lay?.key, ox, oy };
}

// The box round everything that belongs to one element (for the selection outline).
export function elementBox(scene, el) {
  const boxes = scene.items.filter((it) => it.el === el).map(boxOf);
  if (!boxes.length) return null;
  return [Math.min(...boxes.map((b) => b[0])), Math.min(...boxes.map((b) => b[1])), Math.max(...boxes.map((b) => b[2])), Math.max(...boxes.map((b) => b[3]))];
}
