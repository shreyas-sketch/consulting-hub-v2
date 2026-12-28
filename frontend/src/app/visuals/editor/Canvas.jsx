// The live visual. Click a part to select it; click words again (or press Enter) to type in place; drag words, icons and
// added shapes to move them; arrow keys nudge; Tab goes to the next part; Delete hides a part.
import { useEffect, useMemo, useRef, useState } from "react";
import { getIn, setData, setEl, setExtra } from "../edit";
import { elementBox } from "../scene";
import SceneSvg from "../SceneSvg";
import { familyOf } from "../text";

const movable = (el) => el && el !== "bg" && !/^c\d+$/.test(el);

export default function Canvas({ visual, scene, selected, onSelect, onChange, active, onActivate }) {
  const box = useRef(null);
  const drag = useRef(null);
  const [typing, setTyping] = useState(null);
  const [offset, setOffset] = useState(null);
  const [width, setWidth] = useState(0);
  const k = width / scene.w || 1;
  const sel = active && selected ? elementBox(scene, selected) : null;
  const isExtra = selected?.startsWith("x.");
  const extra = isExtra ? visual.extras?.find((x) => `x.${x.id}` === selected) : null;

  useEffect(() => {
    const ro = new ResizeObserver(([e]) => setWidth(e.contentRect.width));
    ro.observe(box.current);
    return () => ro.disconnect();
  }, []);
  useEffect(() => { if (!active) setTyping(null); }, [active]);

  const order = useMemo(() => [...new Set(scene.items.map((it) => it.el).filter(movable))], [scene]);
  const textOf = (el) => {
    if (el?.startsWith("x.")) { const x = visual.extras?.find((q) => `x.${q.id}` === el); return x?.type === "text" ? x.text : null; }
    const it = scene.items.find((q) => q.el === el && q.t === "text" && q.ref);
    return it ? getIn(visual.data, el) : null;
  };
  const startTyping = (el) => { const v = textOf(el); if (typeof v === "string") setTyping({ el, value: v }); };
  const finish = (keep) => {
    if (typing && keep && typing.value !== textOf(typing.el)) {
      const value = typing.value.replace(/\s+/g, " ").trim();
      onChange(typing.el.startsWith("x.") ? setExtra(visual, typing.el.slice(2), { text: value }) : setData(visual, typing.el, value));
    }
    setTyping(null);
  };
  const move = (el, dx, dy) => {
    if (el.startsWith("x.")) { const x = visual.extras.find((q) => `x.${q.id}` === el); onChange(setExtra(visual, x.id, { x: x.x + dx, y: x.y + dy })); }
    else { const o = visual.el?.[el] || {}; onChange(setEl(visual, el, { dx: (o.dx || 0) + dx, dy: (o.dy || 0) + dy })); }
  };
  const remove = (el) => { onChange(el.startsWith("x.") ? { ...visual, extras: visual.extras.filter((x) => `x.${x.id}` !== el) } : setEl(visual, el, { hide: true })); onSelect(null); };

  const down = (e) => {
    if (typing) return;
    if (!active) { onActivate(); return; }
    const el = e.target.closest?.("[data-el]")?.getAttribute("data-el");
    if (!el || el === "bg") { onSelect(null); return; }
    const again = el === selected;
    onSelect(el);
    if (movable(el)) { drag.current = { el, x: e.clientX, y: e.clientY, again, moved: false }; e.currentTarget.setPointerCapture?.(e.pointerId); }
  };
  const over = (e) => {
    const d = drag.current;
    if (!d) return;
    const [dx, dy] = [(e.clientX - d.x) / k, (e.clientY - d.y) / k];
    if (!d.moved && Math.hypot(dx * k, dy * k) < 4) return;
    d.moved = true;
    if (d.resize) { setOffset({ el: d.el, resize: [dx, dy] }); return; }
    setOffset({ el: d.el, dx, dy });
    box.current.querySelectorAll(`[data-el="${CSS.escape(d.el)}"]`).forEach((n) => { n.style.translate = `${dx}px ${dy}px`; });
  };
  const up = () => {
    const d = drag.current;
    drag.current = null;
    if (!d) return;
    if (offset?.resize) applyResize(d.el, ...offset.resize);
    else if (d.moved && offset) {
      box.current.querySelectorAll(`[data-el="${CSS.escape(d.el)}"]`).forEach((n) => { n.style.translate = ""; });
      move(d.el, offset.dx, offset.dy);
    } else if (d.again && !d.resize) startTyping(d.el);
    setOffset(null);
  };
  const applyResize = (el, dx, dy) => {
    const [x0, y0, x1, y1] = sel;
    if (extra && ["rect", "circle", "arrow"].includes(extra.type)) { onChange(setExtra(visual, extra.id, extra.type === "arrow" ? { w: extra.w + dx, h: extra.h + dy } : { w: Math.max(16, extra.w + dx), h: Math.max(16, extra.h + dy) })); return; }
    const f = Math.max(0.3, Math.min(4, 1 + Math.max(dx / Math.max(12, x1 - x0), dy / Math.max(12, y1 - y0))));
    if (extra) onChange(setExtra(visual, extra.id, extra.type === "icon" ? { w: Math.max(12, extra.w * f) } : { size: Math.max(8, Math.min(80, extra.size * f)), w: extra.w * f }));
    else onChange(setEl(visual, el, { k: Math.max(0.3, Math.min(5, (visual.el?.[el]?.k || 1) * f)) }));
  };
  const startResize = (e) => { e.stopPropagation(); drag.current = { el: selected, x: e.clientX, y: e.clientY, resize: true }; box.current.setPointerCapture?.(e.pointerId); };

  const keys = (e) => {
    if (typing || !active) { if (!active && e.key === "Enter") onActivate(); return; }
    if (e.key === "Escape") { onSelect(null); return; }
    if (e.key === "Tab" && selected) {
      const i = order.indexOf(selected) + (e.shiftKey ? -1 : 1);
      if (i >= 0 && i < order.length) { e.preventDefault(); onSelect(order[i]); }
      return;
    }
    if (!selected || !movable(selected)) return;
    const step = e.shiftKey ? 10 : 2;
    const by = { ArrowLeft: [-step, 0], ArrowRight: [step, 0], ArrowUp: [0, -step], ArrowDown: [0, step] }[e.key];
    if (by) { e.preventDefault(); move(selected, ...by); }
    else if (e.key === "Delete" || e.key === "Backspace") { e.preventDefault(); remove(selected); }
    else if (e.key === "Enter") { e.preventDefault(); startTyping(selected); }
  };

  const b = sel && [sel[0] + (offset?.dx || 0), sel[1] + (offset?.dy || 0), sel[2] + (offset?.dx || offset?.resize?.[0] || 0), sel[3] + (offset?.dy || offset?.resize?.[1] || 0)];
  const t = typing && scene.items.find((it) => it.el === typing.el && it.t === "text");
  const tb = typing && elementBox(scene, typing.el);
  return (
    <div ref={box} tabIndex={0} role="group" aria-label={`Visual: ${visual.data.title || "untitled"}`} data-testid="visual-canvas" onKeyDown={keys}
      onPointerDown={down} onPointerMove={over} onPointerUp={up} onPointerCancel={() => { drag.current = null; setOffset(null); }}
      className={`relative select-none outline-none rounded-bzcard focus-visible:ring-2 focus-visible:ring-bz-gold ${active ? "" : "cursor-pointer"}`} style={{ touchAction: active && selected ? "none" : "manipulation" }}>
      <SceneSvg scene={scene} title={visual.data.title} className="block w-full h-auto rounded-bzcard [&_[data-el]]:cursor-pointer" />
      {b && !typing && (
        <div className="absolute pointer-events-none border-[1.5px] border-bz-gold rounded-[3px]" style={{ left: b[0] * k - 4, top: b[1] * k - 4, width: Math.max(8, (b[2] - b[0]) * k + 8), height: Math.max(8, (b[3] - b[1]) * k + 8) }}>
          {movable(selected) && <span role="presentation" onPointerDown={startResize} data-testid="resize-handle" className="absolute -right-[13px] -bottom-[13px] w-[26px] h-[26px] grid place-items-center pointer-events-auto cursor-nwse-resize"><span className="w-[11px] h-[11px] rounded-[2px] bg-bz-card border-2 border-bz-gold" /></span>}
        </div>
      )}
      {t && tb && (
        <textarea autoFocus value={typing.value} maxLength={200} aria-label="Edit the words" data-testid="inline-edit" onFocus={(e) => e.target.select()}
          onPointerDown={(e) => e.stopPropagation()} onChange={(e) => setTyping({ ...typing, value: e.target.value })} onBlur={() => finish(true)}
          onKeyDown={(e) => { e.stopPropagation(); if (e.key === "Enter") { e.preventDefault(); finish(true); box.current.focus(); } if (e.key === "Escape") { finish(false); box.current.focus(); } }}
          className="absolute z-10 resize-none rounded-[4px] border-2 border-bz-gold p-1 leading-tight outline-none select-text shadow-bzframe"
          style={{ ...place(tb, k, width), background: scene.bg, color: t.fill === scene.bg ? scene.style.ink : contrastInk(t.fill, scene), fontFamily: familyOf(t.font), fontWeight: t.weight, fontSize: Math.max(16, t.size * k), textAlign: { start: "left", middle: "center", end: "right" }[t.anchor] }} />
      )}
    </div>
  );
}

// Words on a filled shape are light; the typing box has the visual's background, so use the normal ink there.
const contrastInk = (fill, scene) => (fill === "#ffffff" || fill === "#1b1f2a" ? scene.style.ink : fill);
function place(b, k, width) {
  const w = Math.min(width, Math.max(190, (b[2] - b[0]) * k + 40));
  const h = Math.max(64, (b[3] - b[1]) * k + 26);
  return { left: Math.max(0, Math.min(width - w, ((b[0] + b[2]) / 2) * k - w / 2)), top: ((b[1] + b[3]) / 2) * k - h / 2, width: w, height: h };
}
