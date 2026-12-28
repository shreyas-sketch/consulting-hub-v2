// Small controls shared by the Visual Builder panels.
import { useEffect, useMemo, useRef, useState } from "react";
import { Search } from "lucide-react";
import { inputCls } from "../../components/ui";
import { iconPaths, searchIcons } from "../icons";
import { buildScene } from "../scene";
import SceneSvg from "../SceneSvg";

export const tool = "inline-flex items-center justify-center gap-1.5 min-h-[40px] min-w-[40px] px-2.5 rounded-bzbtn border border-bz-line bg-bz-card text-[13px] font-semibold text-bz-ink hover:border-bz-line-strong hover:bg-bz-raised disabled:opacity-40 disabled:cursor-not-allowed";

export function Glyph({ name, size = 22, className = "" }) {
  return <svg viewBox="0 0 24 24" width={size} height={size} fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" className={className} aria-hidden><path d={iconPaths(name).join("")} /></svg>;
}

// Draws only once it is near the screen: a panel can hold thirty of these.
export function Thumb({ visual, brand, on, label, onClick, testid }) {
  const ref = useRef(null);
  const [seen, setSeen] = useState(false);
  useEffect(() => {
    if (!("IntersectionObserver" in window)) { setSeen(true); return undefined; }
    const io = new IntersectionObserver(([e]) => { if (e.isIntersecting) { setSeen(true); io.disconnect(); } }, { rootMargin: "300px" });
    io.observe(ref.current);
    return () => io.disconnect();
  }, []);
  const scene = useMemo(() => (seen ? buildScene(visual, brand) : null), [seen, visual, brand]);
  return (
    <button ref={ref} type="button" onClick={onClick} aria-pressed={!!on} aria-label={label} data-testid={testid}
      className={`block w-full text-left rounded-bzcard border overflow-hidden bg-bz-card transition-[border-color,box-shadow] duration-150 ${on ? "border-bz-gold ring-2 ring-bz-gold/30" : "border-bz-line hover:border-bz-gold"}`}>
      <span className="block" style={{ background: scene?.bg }}>{scene ? <SceneSvg scene={scene} title="" className="block w-full h-auto max-h-[300px]" /> : <span className="block skeleton h-36" />}</span>
      <span className="block px-3 py-1.5 border-t border-bz-line text-[12.5px] font-semibold text-bz-muted">{label}</span>
    </button>
  );
}

export function Swatches({ colors, value, onPick, onClear, clearLabel = "Style colour" }) {
  return (
    <div className="flex flex-wrap items-center gap-1.5">
      {[...new Set(colors)].map((c) => (
        <button key={c} type="button" onClick={() => onPick(c)} aria-label={`Colour ${c}`} aria-pressed={value === c}
          className={`w-9 h-9 rounded-full border-2 ${value === c ? "border-bz-gold" : "border-bz-line"}`} style={{ background: c }} />
      ))}
      <ColorInput value={value || colors[0]} onChange={onPick} />
      {value && onClear && <button type="button" className="text-[12.5px] font-semibold text-bz-gold min-h-[36px] px-1.5" onClick={onClear}>{clearLabel}</button>}
    </div>
  );
}

// A colour of your own: the picker, or its code typed in.
export function ColorInput({ value, onChange }) {
  const [text, setText] = useState(value);
  useEffect(() => { setText(value); }, [value]);
  return (
    <span className="inline-flex items-center h-9 rounded-bzbtn border border-bz-line-strong bg-bz-card overflow-hidden">
      <input type="color" value={/^#[0-9a-f]{6}$/i.test(value) ? value : "#1d4ed8"} onChange={(e) => onChange(e.target.value)} aria-label="Pick a colour" className="w-9 h-9 p-1 bg-transparent cursor-pointer" />
      <input value={text} maxLength={7} aria-label="Colour code" spellCheck={false} className="w-[74px] h-9 text-[13px] bg-transparent outline-none"
        onChange={(e) => { const t = e.target.value; setText(t); const h = t.startsWith("#") ? t : `#${t}`; if (/^#[0-9a-f]{6}$/i.test(h)) onChange(h.toLowerCase()); }} />
    </span>
  );
}

export function IconSearch({ onPick, hint = "" }) {
  const [q, setQ] = useState(hint);
  const found = searchIcons(q, 72);
  return (
    <div>
      <label className="relative block">
        <Search className="absolute left-3 top-1/2 -translate-y-1/2 w-4 h-4 text-bz-muted" aria-hidden />
        <input className={`${inputCls} pl-9`} value={q} onChange={(e) => setQ(e.target.value)} placeholder="Search icons: money, team, growth" aria-label="Search icons" data-testid="icon-search" />
      </label>
      <div className="mt-2 grid grid-cols-6 gap-1 max-h-[230px] overflow-y-auto">
        {found.map((n) => (
          <button key={n} type="button" title={n.replace(/-/g, " ")} aria-label={n.replace(/-/g, " ")} onClick={() => onPick(n)} data-testid={`icon-${n}`}
            className="aspect-square min-h-[44px] grid place-items-center rounded-bzbtn text-bz-ink hover:bg-bz-gold-tint hover:text-bz-gold"><Glyph name={n} /></button>
        ))}
      </div>
      {!found.length && <p className="text-[13px] text-bz-muted py-3">No icon for that. Try a simpler word.</p>}
    </div>
  );
}
