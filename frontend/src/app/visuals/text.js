// Fonts and text fitting. Widths are measured with the real font, so words never run out of their shape or into a label.
import { useEffect, useState } from "react";
import kalamB from "./fonts/Kalam-Bold.woff2";
import kalamR from "./fonts/Kalam-Regular.woff2";
import manropeB from "./fonts/Manrope-Bold.woff2";
import manropeR from "./fonts/Manrope-Regular.woff2";
import newsreaderB from "./fonts/Newsreader-SemiBold.woff2";
import newsreaderR from "./fonts/Newsreader-Regular.woff2";

export const FONTS = {
  sans: { name: "Clean", family: "VB Manrope", fallback: "Manrope, Arial, sans-serif", files: { 400: manropeR, 700: manropeB } },
  serif: { name: "Classic", family: "VB Newsreader", fallback: "Newsreader, Georgia, serif", files: { 400: newsreaderR, 700: newsreaderB } },
  hand: { name: "Handwritten", family: "VB Kalam", fallback: "Kalam, 'Comic Sans MS', cursive", files: { 400: kalamR, 700: kalamB } },
};
export const familyOf = (font) => { const f = FONTS[font] || FONTS.sans; return `'${f.family}', ${f.fallback}`; };

let loading = null;
export function loadFonts() {
  if (!loading) {
    loading = Promise.all(Object.values(FONTS).flatMap((f) => Object.entries(f.files).map(async ([weight, url]) => {
      const face = new FontFace(f.family, `url(${url})`, { weight });
      document.fonts.add(await face.load());
    }))).then(() => { cache.clear(); }).catch(() => { loading = null; });       // offline: the fallback fonts still draw
  }
  return loading;
}

// Layouts measure words with the real fonts, so a page draws nothing before they are in.
export function useFonts() {
  const [ready, setReady] = useState(false);
  useEffect(() => { let on = true; loadFonts().finally(() => on && setReady(true)); return () => { on = false; }; }, []);
  return ready;
}

const cache = new Map();
let ctx = null;
export function widthOf(s, size, weight = 400, font = "sans") {
  const key = `${font}|${weight}|${s}`;
  let w = cache.get(key);
  if (w === undefined) {
    ctx = ctx || document.createElement("canvas").getContext("2d");
    ctx.font = `${weight} 100px ${familyOf(font)}`;
    w = ctx.measureText(s).width / 100;
    if (cache.size > 8000) cache.clear();
    cache.set(key, w);
  }
  return w * size;
}

// Break text into lines no wider than max. A word longer than the line is split.
export function wrap(text, max, size, weight, font) {
  const fits = (s) => widthOf(s, size, weight, font) <= max;
  const lines = [];
  let cur = "";
  String(text || "").split(/\s+/).filter(Boolean).forEach((word) => {
    let w = word;
    if (cur && fits(`${cur} ${w}`)) { cur += ` ${w}`; return; }
    if (cur) lines.push(cur);
    while (!fits(w) && w.length > 1) {
      let n = w.length - 1;
      while (n > 1 && !fits(w.slice(0, n))) n -= 1;
      lines.push(w.slice(0, n)); w = w.slice(n);
    }
    cur = w;
  });
  if (cur) lines.push(cur);
  return lines;
}

// Same number of lines, but as even as possible: "Outstanding / Debts", never a lone word under a long line.
export function balance(text, max, size, weight, font) {
  const lines = wrap(text, max, size, weight, font);
  if (lines.length < 2 || lines.length > 5) return lines;
  let [lo, hi] = [max * 0.35, max];
  for (let i = 0; i < 9; i += 1) {
    const mid = (lo + hi) / 2;
    if (wrap(text, mid, size, weight, font).length <= lines.length) hi = mid; else lo = mid;
  }
  const even = wrap(text, hi, size, weight, font);
  return even.join(" ") === lines.join(" ") ? even : lines;     // never split a word just to even the lines
}
