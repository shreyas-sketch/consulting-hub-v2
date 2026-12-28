// A scene as SVG. sceneMarkup() writes the drawing once, as text: the canvas, the option thumbnails and the exported
// files all use it, so what the member sees is what they download.
import { useId, useMemo } from "react";
import { iconPaths } from "./icons";
import { toD } from "./path";
import { familyOf } from "./text";

const esc = (s) => String(s).replace(/[&<>"']/g, (c) => `&#${c.charCodeAt(0)};`);
const n = (v) => Math.round(v * 100) / 100;

function itemMarkup(it, id) {
  const el = it.el ? ` data-el="${esc(it.el)}"` : "";
  if (it.t === "icon") {
    return `<g transform="translate(${n(it.x)} ${n(it.y)}) scale(${n((it.size / 24) * 100) / 100})" fill="none" stroke="${esc(it.color)}" stroke-width="${it.sw}" stroke-linecap="round" stroke-linejoin="round"${el}>`
      + `<path d="M0 0H24V24H0Z" fill="#000" fill-opacity="0" stroke="none"/><path d="${iconPaths(it.name).join("")}"/></g>`;
  }
  if (it.t === "text") {
    const lines = it.lines.map((l, j) => `<tspan x="${n(it.x)}" dy="${j ? n(it.lh) : 0}">${esc(l)}</tspan>`).join("");
    return `<text x="${n(it.x)}" y="${n(it.y)}" fill="${esc(it.fill)}" font-size="${n(it.size)}" font-weight="${it.weight}" font-family="${esc(familyOf(it.font))}" text-anchor="${it.anchor}"${el}${it.ref ? ` data-ref="${esc(it.ref)}"` : ""}>${lines}</text>`;
  }
  let fill = it.fill || "none";
  let defs = "";
  if (typeof fill === "object") {
    const a = (fill.angle * Math.PI) / 180;
    defs = `<linearGradient id="${id}" x1="0" y1="0" x2="${n(Math.cos(a))}" y2="${n(Math.sin(a))}"><stop offset="0" stop-color="${esc(fill.from)}"/><stop offset="1" stop-color="${esc(fill.to)}"/></linearGradient>`;
    fill = `url(#${id})`;
  }
  const line = it.stroke ? ` stroke="${esc(it.stroke)}" stroke-width="${n(it.sw)}" stroke-linejoin="round" stroke-linecap="${it.dash ? "butt" : "round"}"${it.dash ? ` stroke-dasharray="${it.dash.join(" ")}"` : ""}` : "";
  return `${defs}<path d="${toD(it.d)}" fill="${esc(fill)}"${line}${it.op != null && it.op < 1 ? ` opacity="${it.op}"` : ""}${el}/>`;
}

export function sceneMarkup(scene, id = "g", transparent = false) {
  const bg = transparent ? "" : `<rect width="${scene.w}" height="${scene.h}" fill="${esc(scene.bg)}" data-el="bg"/>`;
  return bg + scene.items.map((it, i) => itemMarkup(it, `${id}-${i}`)).join("");
}

export default function SceneSvg({ scene, title, ...rest }) {
  const id = useId().replace(/[^a-z0-9]/gi, "");
  const html = useMemo(() => ({ __html: sceneMarkup(scene, id) }), [scene, id]);
  return <svg xmlns="http://www.w3.org/2000/svg" viewBox={`0 0 ${scene.w} ${scene.h}`} role="img" aria-label={title} dangerouslySetInnerHTML={html} {...rest} />;
}
