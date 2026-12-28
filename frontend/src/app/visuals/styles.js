// Styles: a background, inks, a palette, a font and a way of filling shapes. Any visual can wear any style.
// look: tint (soft fill + coloured outline) | solid | gradient | outline (no fill). sketch = hand-drawn lines.
import { darken, isDark, lighten, mix } from "./color";

const S = (key, name, group, o) => ({ key, name, group, look: "tint", font: "sans", sw: 2, ink: "#23283a", ...o });

export const STYLES = [
  S("desk", "Desk Cobalt", "Formal", { bg: "#ffffff", ink: "#13213a", palette: ["#1d4ed8", "#0f766e", "#3b6299", "#7c5cc4", "#0e7fb0", "#b4632a"] }),
  S("festival", "Festival", "Colourful", { bg: "#ffffff", palette: ["#3b82f6", "#e5484d", "#f0a114", "#12a594", "#8e4ec6", "#e4589c", "#5b9a3c"] }),
  S("daybreak", "Daybreak", "Colourful", { bg: "#fffaeb", look: "gradient", palette: ["#f97316", "#ec4878", "#a855f7", "#0ea5b7", "#eab308", "#4f7df0"] }),
  S("lagoon", "Lagoon", "Colourful", { bg: "#e9f8fd", look: "solid", palette: ["#0e7fb0", "#16a394", "#f2994a", "#5661d8", "#e05c6e", "#7ba428"] }),
  S("nightmarket", "Night Market", "Colourful", { bg: "#1c2130", ink: "#eef1f8", palette: ["#5aa9ff", "#ff7d8a", "#ffc857", "#4bd8b9", "#c08cff", "#ff9d5c"] }),
  S("orchard", "Orchard", "Casual", { bg: "#eefbf3", look: "solid", palette: ["#2f9e6b", "#e2a93b", "#d9683c", "#4f9aa8", "#8aa63a", "#a86a8f"] }),
  S("terracotta", "Terracotta", "Casual", { bg: "#fdf3ea", ink: "#4a2f25", look: "gradient", palette: ["#c8553d", "#e09f3e", "#6b8f71", "#8d5b4c", "#d17a5c", "#547f8f"] }),
  S("whiteboard", "Whiteboard", "Hand-drawn", { bg: "#ffffff", font: "hand", sketch: true, palette: ["#2563eb", "#dc2f3c", "#14915b", "#e07a10", "#7b3fd1", "#0b8a9a"] }),
  S("notebook", "Notebook", "Hand-drawn", { bg: "#fbf8ef", ink: "#2b2b33", font: "hand", sketch: true, look: "outline", palette: ["#2b2b33", "#3557b7", "#b7433b", "#3d7a54"] }),
  S("blueprint", "Drawing Board", "Hand-drawn", { bg: "#173f73", ink: "#f3f8ff", font: "hand", sketch: true, look: "outline", palette: ["#ffffff", "#a8d4ff", "#ffe08a", "#b7f0d6"] }),
  S("boardroom", "Boardroom", "Formal", { bg: "#f7f5f0", ink: "#2e2a24", font: "serif", look: "solid", palette: ["#8a6d3b", "#45526b", "#a58b63", "#6f7d78", "#7a4b3a", "#59657e"] }),
  S("ledger", "Ledger", "Formal", { bg: "#ffffff", ink: "#22252b", font: "serif", look: "outline", sw: 1.75, palette: ["#22252b", "#6b7280", "#414856", "#8b93a1"] }),
  S("midnight", "Midnight", "Formal", { bg: "#0f2747", ink: "#f2f6fc", palette: ["#9ec0ff", "#5ed3c3", "#f5c97a", "#c7b2ff", "#8fd0f0", "#ffab9a"] }),
  S("inkblue", "One Blue", "Single colour", { bg: "#f3f7ff", ink: "#16233f", look: "solid", ramp: "#1d4ed8" }),
  S("plum", "One Plum", "Single colour", { bg: "#fbf4f8", ink: "#3a1730", look: "solid", ramp: "#8a2f66" }),
  S("graphite", "Graphite", "Single colour", { bg: "#f4f4f5", ink: "#202226", look: "solid", ramp: "#3c4048" }),
];
export const GROUPS = ["Colourful", "Casual", "Hand-drawn", "Formal", "Single colour"];
export const LOOKS = { tint: "Soft", solid: "Solid", gradient: "Gradient", outline: "Outline" };

export function brandStyle(b) {
  if (!b?.colors?.length) return null;
  return S("brand", b.name || "My brand", "Mine", { bg: b.bg || "#ffffff", ink: isDark(b.bg || "#ffffff") ? "#f4f6fa" : "#1f2430",
    palette: b.colors, font: b.font || "sans", look: b.look || "solid" });
}

// The style as drawn: saved changes (look, font, background) and light/dark applied, ramps turned into palettes.
export function resolveStyle(v, brand) {
  const base = (v.style === "brand" && brandStyle(brand)) || STYLES.find((s) => s.key === v.style) || STYLES[0];
  const s = { ...base, ...(v.look ? { look: v.look } : {}), ...(v.font ? { font: v.font } : {}) };
  const accent = s.ramp || s.palette[0];
  if (v.bg) {
    s.bg = v.bg;
    s.ink = isDark(v.bg) ? "#f4f6fa" : isDark(s.ink) ? s.ink : "#23283a";
  } else if (v.mode && (v.mode === "dark") !== isDark(s.bg)) {
    s.bg = v.mode === "dark" ? mix("#171b26", isDark(accent) ? lighten(accent, 0.3) : accent, 0.08) : "#ffffff";
    s.ink = v.mode === "dark" ? "#f2f5fb" : "#23283a";
  }
  const dark = isDark(s.bg);
  let palette = s.ramp ? [0, 0.13, 0.25, 0.35, 0.43].map((k) => mix(s.ramp, dark ? "#ffffff" : s.bg, dark ? k + 0.25 : k)) : s.palette;
  palette = palette.map((c) => (dark && isDark(c) ? lighten(c, 0.45) : !dark && c.toLowerCase() === "#ffffff" ? "#23406b" : c));
  return { ...s, dark, palette, muted: mix(s.ink, s.bg, 0.3), faint: mix(s.ink, s.bg, 0.78), panel: mix(s.bg, dark ? "#ffffff" : darken(accent, 0.1), 0.06) };
}
