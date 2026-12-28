// Downloads. SVG and PNG are made here with the fonts inside the file, so they look the same on any computer.
// PowerPoint and PDF are made by the server from the same scene (native shapes and editable text; vector PDF).
import { api } from "@/lib/api";
import { fileName } from "../components/visuals/exportSvg";
import { iconPaths } from "./icons";
import { toD } from "./path";
import { sceneMarkup } from "./SceneSvg";
import { FONTS } from "./text";

export { fileName };

export function save(blob, name) {
  const url = URL.createObjectURL(blob);
  const a = Object.assign(document.createElement("a"), { href: url, download: name });
  document.body.appendChild(a);
  a.click();
  a.remove();
  setTimeout(() => URL.revokeObjectURL(url), 4000);
}

const dataUrl = (blob) => new Promise((ok, bad) => { const r = new FileReader(); r.onload = () => ok(r.result); r.onerror = bad; r.readAsDataURL(blob); });
const fontCss = {};
async function fontFaces(scene) {
  const used = [...new Set(scene.items.filter((it) => it.t === "text").map((it) => it.font))];
  const css = await Promise.all(used.map((k) => {
    const f = FONTS[k];
    fontCss[k] = fontCss[k] || Promise.all(Object.entries(f.files).map(async ([w, url]) => {
      const blob = await (await fetch(url)).blob();
      return `@font-face{font-family:'${f.family}';font-weight:${w};src:url(${await dataUrl(new Blob([blob], { type: "font/woff2" }))}) format('woff2')}`;
    })).then((x) => x.join("")).catch(() => { delete fontCss[k]; return ""; });
    return fontCss[k];
  }));
  return css.join("");
}

export async function svgText(scene, transparent = false) {
  return `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 ${scene.w} ${scene.h}" width="${scene.w}" height="${scene.h}"><style>${await fontFaces(scene)}</style>${sceneMarkup(scene, "g", transparent)}</svg>`;
}

export async function pngBlob(scene, { scale = 2, transparent = false } = {}) {
  const img = new Image();
  img.src = `data:image/svg+xml;charset=utf-8,${encodeURIComponent(await svgText(scene, transparent))}`;
  await img.decode();
  const k = Math.min(scale, 8000 / Math.max(scene.w, scene.h));               // phones refuse larger canvases
  const canvas = Object.assign(document.createElement("canvas"), { width: Math.round(scene.w * k), height: Math.round(scene.h * k) });
  const ctx = canvas.getContext("2d");
  ctx.drawImage(img, 0, 0, canvas.width, canvas.height);
  // Safari draws embedded fonts only from the second time on
  await new Promise((ok) => { setTimeout(ok, 60); });
  ctx.clearRect(0, 0, canvas.width, canvas.height);
  ctx.drawImage(img, 0, 0, canvas.width, canvas.height);
  return new Promise((ok, bad) => { canvas.toBlob((b) => (b ? ok(b) : bad(new Error("png"))), "image/png"); });
}

export function wire(scene, transparent) {
  return {
    w: scene.w, h: scene.h, bg: transparent ? null : scene.bg,
    items: scene.items.map((it) => {
      if (it.t === "text") return { t: "text", x: it.x, y: it.y, w: it.w, lines: it.lines, size: it.size, lh: it.lh, weight: it.weight, font: it.font, fill: it.fill, anchor: it.anchor };
      if (it.t === "icon") return { t: "path", d: iconPaths(it.name).join(""), x: it.x, y: it.y, k: it.size / 24, stroke: it.color, sw: (it.sw * it.size) / 24 };
      return { t: "path", d: toD(it.d), fill: it.fill || null, stroke: it.stroke || null, sw: it.stroke ? it.sw : 0, dash: !!it.dash, op: it.op ?? 1 };
    }),
  };
}

// A PDF of pictures, for letters the PDF fonts don't have (Hindi and other scripts).
async function picturePdf(scenes) {
  const { jsPDF } = await import("jspdf");
  let pdf = null;
  for (const s of scenes) {
    const [w, h] = [s.w * 0.75, s.h * 0.75];
    const o = { unit: "pt", format: [w, h], orientation: w > h ? "landscape" : "portrait" };
    if (pdf) pdf.addPage(o.format, o.orientation); else pdf = new jsPDF({ ...o, compress: true });
    pdf.addImage(await dataUrl(await pngBlob(s, { scale: 3 })), "PNG", 0, 0, w, h);
  }
  return pdf.output("blob");
}

export async function serverFile(kind, scenes, title, transparent = false) {
  try {
    return (await api.post("/visual-docs/export", { kind, title, scenes: scenes.map((s) => wire(s, transparent)) }, { responseType: "blob", timeout: 90000 })).data;
  } catch (e) {
    const body = e?.response?.data;                                             // an error answer also comes as a blob
    if (body instanceof Blob) { try { e.response.data = JSON.parse(await body.text()); } catch { /* keep the blob */ } }
    if (kind === "pdf" && e?.response?.data?.detail?.code === "glyphs") return picturePdf(scenes);
    throw e;
  }
}
