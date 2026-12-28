// Colour maths for the visual engine (hex in, hex out). Exports can't read CSS variables, so everything is a real hex.
export const HEX = /^#[0-9a-f]{6}$/i;
const rgb = (h) => [1, 3, 5].map((i) => parseInt(h.slice(i, i + 2), 16));
const hex = (a) => `#${a.map((v) => Math.max(0, Math.min(255, Math.round(v))).toString(16).padStart(2, "0")).join("")}`;

// k = 0 → a, 1 → b
export const mix = (a, b, k) => { const [x, y] = [rgb(a), rgb(b)]; return hex(x.map((v, i) => v + (y[i] - v) * k)); };
export const lighten = (h, k) => mix(h, "#ffffff", k);
export const darken = (h, k) => mix(h, "#000000", k);

const lum = (h) => {
  const [r, g, b] = rgb(h).map((v) => { const c = v / 255; return c <= 0.03928 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4; });
  return 0.2126 * r + 0.7152 * g + 0.0722 * b;
};
export const contrast = (a, b) => { const [x, y] = [lum(a), lum(b)].sort((p, q) => q - p); return (x + 0.05) / (y + 0.05); };
export const isDark = (h) => lum(h) < 0.2;

// The same hue, moved away from the background until it can be read on it.
export function legible(c, bg, min = 4.5) {
  const to = isDark(bg) ? "#ffffff" : "#000000";
  let out = c;
  for (let k = 0.08; contrast(out, bg) < min && k <= 1; k += 0.08) out = mix(c, to, k);
  return out;
}
// Icon or text on a filled shape: white when it reads, else near-black.
export const onFill = (fill) => (contrast("#ffffff", fill) >= 2.9 ? "#ffffff" : "#1b1f2a");
