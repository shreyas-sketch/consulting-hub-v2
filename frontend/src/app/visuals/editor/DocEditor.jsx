// One Visual Builder page: the member's text with visuals between the paragraphs. Saves itself.
import { useCallback, useEffect, useLayoutEffect, useMemo, useRef, useState } from "react";
import { useNavigate } from "react-router-dom";
import { useQueryClient } from "@tanstack/react-query";
import { ChevronDown, ChevronUp, Copy, Download, Redo2, Sparkles, Trash2, Undo2, X } from "lucide-react";
import { useAuth } from "@/context/AuthContext";
import { apiError } from "@/lib/api";
import { visualDocsApi } from "@/services/visualDocs";
import { qk } from "@/services/queryKeys";
import { BackLink } from "../../components/common";
import { ErrorLine, Note } from "../../components/ui";
import { uid } from "../edit";
import { buildScene } from "../scene";
import { tool } from "./bits";
import Canvas from "./Canvas";
import EditPanel from "./EditPanel";
import IdeasPanel from "./IdeasPanel";
import { BrandSheet, ExportSheet } from "./Sheets";

const MIN = 12;
const newText = (text = "") => ({ id: uid(), type: "text", text });

function TextBlock({ b, first, focus, busy, hasSet, onText, onKey, onPaste, onDraw, onShowSet }) {
  const ref = useRef(null);
  const [range, setRange] = useState("");
  useLayoutEffect(() => { const t = ref.current; t.style.height = "0px"; t.style.height = `${t.scrollHeight}px`; }, [b.text]);
  useEffect(() => {
    const t = ref.current;
    const ro = new ResizeObserver(() => { t.style.height = "0px"; t.style.height = `${t.scrollHeight}px`; });
    ro.observe(t.parentElement);
    return () => ro.disconnect();
  }, []);
  useEffect(() => { if (focus) { ref.current.focus(); const at = focus.at ?? ref.current.value.length; ref.current.setSelectionRange(at, at); } }, [focus]);
  // The browser's own event: on a phone, the selection handles send no key or mouse event.
  useEffect(() => {
    const h = () => { const t = ref.current; if (t && document.activeElement === t) setRange(t.value.slice(t.selectionStart, t.selectionEnd).trim()); };
    document.addEventListener("selectionchange", h);
    return () => document.removeEventListener("selectionchange", h);
  }, []);
  const part = range.length >= MIN && range !== b.text.trim();
  const can = b.text.trim().length >= MIN;
  const title = /^#{1,3} /.test(b.text);
  return (
    <div className="group relative -mx-3 px-3 rounded-bzcard hover:bg-bz-card/70 focus-within:bg-bz-card">
      <textarea ref={ref} value={b.text} rows={1} maxLength={12000} aria-label="Paragraph" data-testid="text-block" placeholder="Type or paste your text here"
        onChange={(e) => onText(e.target.value)} onKeyDown={onKey} onPaste={onPaste}
        className={`block w-full resize-none overflow-hidden bg-transparent outline-none py-2 placeholder:text-bz-faint ${title ? "font-display text-[24px] leading-tight" : "text-[16.5px] leading-[1.65]"}`} />
      {can && (
        <div className={`flex flex-wrap gap-2 pb-2 ${first ? "" : "lg:opacity-0"} lg:group-hover:opacity-100 group-focus-within:opacity-100 transition-opacity duration-150`}>
          {/* mousedown would take the focus and drop the member's selection */}
          <button type="button" disabled={busy} onMouseDown={(e) => e.preventDefault()} onClick={() => onDraw(part ? range : b.text)} data-testid="draw"
            className="inline-flex items-center gap-1.5 min-h-[40px] px-3.5 rounded-bzbtn bg-bz-teal text-bz-teal-ink text-[13.5px] font-semibold disabled:opacity-50"><Sparkles className="w-4 h-4" aria-hidden /> {part ? "Draw the selected text" : "Turn into a visual"}</button>
          {hasSet && <button type="button" onClick={onShowSet} className={tool} data-testid="show-set">See the options again</button>}
        </div>
      )}
    </div>
  );
}

function VisualBlock({ b, brand, active, selected, onSelect, onActivate, onChange, onMove, onCopy, onRemove, onExport }) {
  const scene = useMemo(() => buildScene(b.visual, brand), [b.visual, brand]);
  return (
    <figure className={`my-4 rounded-bzcard border bg-bz-card ${active ? "border-bz-gold shadow-bzframe" : "border-bz-line"}`} data-testid="visual-block">
      <Canvas visual={b.visual} scene={scene} active={active} selected={selected} onSelect={onSelect} onActivate={onActivate} onChange={onChange} />
      <figcaption className="flex flex-wrap items-center gap-1.5 p-2 border-t border-bz-line">
        <button type="button" className={`${tool} !bg-bz-gold !text-bz-on-accent !border-bz-gold`} onClick={onExport} data-testid="visual-export"><Download className="w-4 h-4" aria-hidden /> Download</button>
        {!active && <button type="button" className={tool} onClick={onActivate} data-testid="visual-edit">Edit</button>}
        <span className="flex-1" />
        <button type="button" className={tool} aria-label="Move visual up" onClick={() => onMove(-1)}><ChevronUp className="w-4 h-4" aria-hidden /></button>
        <button type="button" className={tool} aria-label="Move visual down" onClick={() => onMove(1)}><ChevronDown className="w-4 h-4" aria-hidden /></button>
        <button type="button" className={tool} aria-label="Copy visual" onClick={onCopy} data-testid="visual-copy"><Copy className="w-4 h-4" aria-hidden /></button>
        <button type="button" className={tool} aria-label="Delete visual" onClick={onRemove} data-testid="visual-remove"><Trash2 className="w-4 h-4" aria-hidden /></button>
      </figcaption>
    </figure>
  );
}

export default function DocEditor({ doc }) {
  const { plan, refreshMe } = useAuth();
  const nav = useNavigate();
  const qc = useQueryClient();
  const usage = plan?.limits?.visuals;
  const canRun = !usage || usage.limit == null || usage.used < usage.limit;

  // ---- the page and its undo history ----
  const [page, setPage] = useState(() => ({ title: doc.title, blocks: doc.blocks.length ? doc.blocks : [newText()] }));
  const past = useRef([]);
  const next = useRef([]);
  const lastTag = useRef({ tag: null, at: 0 });
  const [, tick] = useState(0);
  // tag: changes with the same tag made close together (typing, dragging a colour) undo as one step
  const change = useCallback((fn, tag = null) => {
    setPage((p) => {
      const n = fn(p);
      if (n === p) return p;
      const now = Date.now();
      if (!(tag && lastTag.current.tag === tag && now - lastTag.current.at < 1200) && past.current[past.current.length - 1] !== p) past.current = [...past.current.slice(-79), p];
      lastTag.current = { tag, at: now };
      next.current = [];
      return n;
    });
  }, []);
  const step = useCallback((from, to) => {
    if (!from.current.length) return;
    const p = from.current[from.current.length - 1];
    from.current = from.current.slice(0, -1);
    to.current = [...to.current, latest.current];
    lastTag.current = { tag: null, at: 0 };
    setPage(p);
    tick((n) => n + 1);
  }, []);
  const latest = useRef(page);
  latest.current = page;
  const undo = useCallback(() => step(past, next), [step]);
  const redo = useCallback(() => step(next, past), [step]);
  useEffect(() => {
    const h = (e) => {
      if (!(e.metaKey || e.ctrlKey) || e.key.toLowerCase() !== "z" || /^(input|textarea|select)$/i.test(e.target.tagName)) return;
      e.preventDefault();
      if (e.shiftKey) redo(); else undo();
    };
    window.addEventListener("keydown", h);
    return () => window.removeEventListener("keydown", h);
  }, [undo, redo]);

  // ---- saving: one request at a time, always ending with the newest version ----
  const saved = useRef(page);
  const saving = useRef(null);
  const [status, setStatus] = useState("saved");
  const [saveErr, setSaveErr] = useState("");
  const flush = useCallback(async () => {
    if (saving.current) { await saving.current; }
    if (saved.current === latest.current) return true;
    const p = latest.current;
    setStatus("saving");
    saving.current = visualDocsApi.save(doc.id, p.title, p.blocks).then(() => { saved.current = p; setSaveErr(""); setStatus(latest.current === p ? "saved" : "waiting"); return true; },
      (e) => { setSaveErr(apiError(e)); setStatus("failed"); return false; });
    const ok = await saving.current;
    saving.current = null;
    return ok;
  }, [doc.id]);
  useEffect(() => {
    if (saved.current === page) return undefined;
    setStatus("waiting");
    const t = setTimeout(flush, 900);
    return () => clearTimeout(t);
  }, [page, flush]);
  useEffect(() => {
    const warn = (e) => { if (saved.current !== latest.current) { flush(); e.preventDefault(); } };
    window.addEventListener("beforeunload", warn);
    return () => { window.removeEventListener("beforeunload", warn); if (!removed.current) flush().then(() => qc.invalidateQueries({ queryKey: qk.visualDocs.all })); };
  }, [flush, qc]);
  const removed = useRef(false);

  // ---- panel, selection, ideas ----
  const [sets, setSets] = useState(() => Object.fromEntries([...doc.sets].reverse().map((s) => [s.block_id, s])));
  const [brand, setBrand] = useState(doc.brand);
  const [panel, setPanel] = useState(null);                  // {type: "ideas", block} | {type: "edit", block}
  const [tab, setTab] = useState("style");
  const [selected, setSelected] = useState(null);
  const [busy, setBusy] = useState("");
  const [err, setErr] = useState("");
  const [focus, setFocus] = useState(null);
  const [exporting, setExporting] = useState(null);
  const [brandOpen, setBrandOpen] = useState(false);
  const alive = useRef(true);
  useEffect(() => { alive.current = true; return () => { alive.current = false; }; }, []);

  const { blocks } = page;
  const current = panel?.type === "edit" ? blocks.find((b) => b.id === panel.block) : null;
  const setBlocks = (fn, tag) => change((p) => { const n = fn(p.blocks); return n === p.blocks ? p : { ...p, blocks: n }; }, tag);
  const setVisual = (id, visual, tag) => setBlocks((bs) => bs.map((b) => (b.id === id ? { ...b, visual } : b)), tag ? `${id}:${tag}` : null);
  // The panel covers the lower half of a phone: bring what is being changed into the free half.
  const show = (id) => setTimeout(() => document.getElementById(`b-${id}`)?.scrollIntoView({ block: "start", behavior: "smooth" }), 60);
  const open = (id, t = "style") => { setPanel({ type: "edit", block: id }); setTab(t); setSelected(null); if (window.innerWidth < 1024) show(id); };
  const close = () => { setPanel(null); setSelected(null); };
  const visuals = blocks.filter((b) => b.type === "visual").map((b) => b.visual);

  const draw = async (block, text, want = "") => {
    if (busy) return;
    setErr(""); setSelected(null); setPanel({ type: "ideas", block: block.id }); setBusy(block.id);
    try {
      const i = blocks.findIndex((b) => b.id === block.id);
      const near = (list) => list.filter((b) => b.type === "text").map((b) => b.text.trim()).filter(Boolean).join("\n");
      const whole = text.trim() === block.text.trim();
      const set = await visualDocsApi.ideas(doc.id, { block_id: block.id, text: text.trim().slice(0, 6000), want: want || null,
        before: near(blocks.slice(Math.max(0, i - 3), i)).slice(-1500), after: (whole ? near(blocks.slice(i + 1, i + 3)) : block.text).slice(0, 1500) });
      if (!alive.current) return;
      setSets((s) => ({ ...s, [block.id]: set }));
    } catch (e) {
      if (!alive.current) return;
      setPanel((p) => (p?.type === "ideas" && !sets[block.id] ? null : p));
      if (![402, 403].includes(e?.response?.status)) setErr(apiError(e));
    } finally { refreshMe(); if (alive.current) setBusy(""); }
  };
  const insert = (after, visual) => {
    const id = uid();
    setBlocks((bs) => { const i = bs.findIndex((b) => b.id === after); return [...bs.slice(0, i + 1), { id, type: "visual", visual, from: after }, ...bs.slice(i + 1), ...(i === bs.length - 1 ? [newText()] : [])]; });
    open(id);
    show(id);
  };

  const keys = (b, i) => (e) => {
    const t = e.target;
    if (e.key === "Enter" && !e.shiftKey && !e.nativeEvent.isComposing) {
      e.preventDefault();
      const n = newText(t.value.slice(t.selectionEnd));
      const head = t.value.slice(0, t.selectionStart);
      setBlocks((bs) => [...bs.slice(0, i), { ...b, text: head }, n, ...bs.slice(i + 1)]);
      setFocus({ id: n.id, at: 0 });
    } else if (e.key === "Backspace" && t.selectionStart === 0 && t.selectionEnd === 0 && i > 0) {
      const prev = blocks[i - 1];
      if (prev.type === "text") { e.preventDefault(); setBlocks((bs) => [...bs.slice(0, i - 1), { ...prev, text: prev.text + b.text }, ...bs.slice(i + 1)]); setFocus({ id: prev.id, at: prev.text.length }); }
      else if (!b.text && blocks.length > 1) { e.preventDefault(); setBlocks((bs) => bs.filter((x) => x.id !== b.id)); }
    }
  };
  const paste = (b, i) => (e) => {
    const parts = e.clipboardData.getData("text/plain").replace(/\r/g, "").split(/\n\s*\n+/).map((s) => s.trim()).filter(Boolean);
    if (parts.length < 2) return;                             // one paragraph: the browser's own paste
    e.preventDefault();
    const t = e.target;
    const rows = parts.slice(0, 150).map((p) => newText(p));
    rows[0] = { ...b, text: t.value.slice(0, t.selectionStart) + rows[0].text };
    const last = rows[rows.length - 1];
    const at = last.text.length;
    last.text += t.value.slice(t.selectionEnd);
    setBlocks((bs) => [...bs.slice(0, i), ...rows, ...bs.slice(i + 1)]);
    setFocus({ id: last.id, at });
  };
  const moveBlock = (id, by) => setBlocks((bs) => { const i = bs.findIndex((b) => b.id === id); const j = i + by; if (j < 0 || j >= bs.length) return bs; const o = [...bs]; [o[i], o[j]] = [o[j], o[i]]; return o; });
  const removePage = async () => {
    if (!window.confirm("Delete this page and its visuals? This cannot be undone.")) return;
    removed.current = true;
    try { await visualDocsApi.remove(doc.id); qc.invalidateQueries({ queryKey: qk.visualDocs.all }); nav("/app/visuals"); } catch (e) { removed.current = false; setErr(apiError(e)); }
  };

  const ideaBlock = panel?.type === "ideas" ? blocks.find((b) => b.id === panel.block) : null;
  const showPanel = (panel?.type === "ideas" && (busy || sets[panel.block]) && ideaBlock) || current;
  const scene = useMemo(() => (current ? buildScene(current.visual, brand) : null), [current, brand]);

  // Beside the visual while it is being edited (on a phone the top of the page is far away), else at the top.
  const steps = (
    <>
      <button type="button" className={tool} aria-label="Undo" disabled={!past.current.length} onClick={undo} data-testid="undo"><Undo2 className="w-4 h-4" aria-hidden /></button>
      <button type="button" className={tool} aria-label="Redo" disabled={!next.current.length} onClick={redo} data-testid="redo"><Redo2 className="w-4 h-4" aria-hidden /></button>
    </>
  );

  return (
    <div className={showPanel ? "lg:-mx-10 lg:grid lg:grid-cols-[minmax(0,1fr)_380px] lg:gap-6 pb-[60vh] lg:pb-0" : ""}>
      <div className={showPanel ? "min-w-0" : "max-w-[800px] mx-auto"}>
        <div className="flex flex-wrap items-center gap-2 mb-4">
          <div className="flex-1 min-w-[120px]"><BackLink to="/app/visuals">All pages</BackLink></div>
          <span className={`text-[13px] ${status === "failed" ? "text-bz-miss" : "text-bz-muted"}`} role="status" data-testid="save-status">{{ saved: "Saved", saving: "Saving", waiting: "Saving", failed: "Not saved" }[status]}</span>
          {!current && steps}
          {visuals.length > 1 && <button type="button" className={tool} onClick={() => setExporting(visuals.slice(0, 40))} data-testid="export-all"><Download className="w-4 h-4" aria-hidden /> All visuals</button>}
          <button type="button" className={tool} aria-label="Delete page" onClick={removePage} data-testid="page-delete"><Trash2 className="w-4 h-4" aria-hidden /></button>
        </div>
        {status === "failed" && <p className="text-sm text-bz-miss mb-3" role="alert">{saveErr} <button type="button" className="font-semibold underline min-h-[40px]" onClick={flush}>Try again</button></p>}
        <input value={page.title} maxLength={120} placeholder="Page title" aria-label="Page title" data-testid="page-title" onChange={(e) => { const title = e.target.value; change((p) => ({ ...p, title }), "title"); }}
          className="font-display w-full bg-transparent outline-none text-[30px] sm:text-[38px] font-[450] leading-tight tracking-[-0.015em] placeholder:text-bz-faint mb-3" />
        <ErrorLine>{err}</ErrorLine>
        {!visuals.length && !panel && <Note className="mb-2">Point at a paragraph and press “Turn into a visual”. To draw only part of it, select those words first.</Note>}
        {blocks.map((b, i) => (
          <div key={b.id} id={`b-${b.id}`} className="scroll-mt-[68px] lg:scroll-mt-6">
            {b.type === "text"
              ? <TextBlock b={b} first={!visuals.length && !panel && b.id === blocks.find((x) => x.type === "text" && x.text.trim())?.id} focus={focus?.id === b.id ? focus : null} busy={!!busy} hasSet={!!sets[b.id]} onText={(text) => setBlocks((bs) => bs.map((x) => (x.id === b.id ? { ...x, text } : x)), `t:${b.id}`)}
                onKey={keys(b, i)} onPaste={paste(b, i)} onDraw={(text) => draw(b, text)} onShowSet={() => { setSelected(null); setPanel({ type: "ideas", block: b.id }); }} />
              : <VisualBlock b={b} brand={brand} active={current?.id === b.id} selected={selected} onSelect={setSelected} onActivate={() => open(b.id)} onChange={(v, tag) => setVisual(b.id, v, tag)} onMove={(by) => moveBlock(b.id, by)}
                onCopy={() => { const id = uid(); setBlocks((bs) => [...bs.slice(0, i + 1), { ...b, id }, ...bs.slice(i + 1)]); open(id); }}
                onRemove={() => { setBlocks((bs) => { const o = bs.filter((x) => x.id !== b.id); return o.length ? o : [newText()]; }); if (current?.id === b.id) close(); }} onExport={() => setExporting([b.visual])} />}
          </div>
        ))}
        {blocks[blocks.length - 1].type === "visual" && <button type="button" className={tool} onClick={() => { const n = newText(); setBlocks((bs) => [...bs, n]); setFocus({ id: n.id }); }}>Add text</button>}
      </div>
      {showPanel && (
        <aside data-testid="visual-panel" aria-label={current ? "Edit the visual" : "Options"}
          className="fixed inset-x-0 bottom-0 z-40 h-[52vh] rounded-t-[14px] shadow-bzsheet lg:shadow-none lg:static lg:z-auto lg:h-auto lg:rounded-none">
          <div className="h-full lg:h-[calc(100vh-48px)] lg:sticky lg:top-6 flex flex-col bg-bz-card border border-bz-line rounded-t-[14px] lg:rounded-bzframe overflow-hidden">
            <div className="flex items-center gap-1.5 pl-4 pr-2 py-2 border-b border-bz-line shrink-0">
              <p className="flex-1 font-display text-[20px]">{current ? "Edit" : "Options"}</p>
              {current && steps}
              <button type="button" onClick={close} aria-label="Close panel" className="w-11 h-11 grid place-items-center rounded-bzbtn text-bz-muted hover:bg-bz-raised" data-testid="panel-close"><X className="w-5 h-5" aria-hidden /></button>
            </div>
            <div className="flex-1 min-h-0 overflow-y-auto overscroll-contain" key={current ? `e-${current.id}` : `i-${panel.block}`}>
              {current
                ? <EditPanel v={current.visual} scene={scene} brand={brand} selected={selected} onSelect={setSelected} onChange={(v, tag) => setVisual(current.id, v, tag)} onBrand={() => setBrandOpen(true)} tab={tab} onTab={setTab} />
                : <IdeasPanel key={sets[panel.block]?.id} set={sets[panel.block]} busy={busy === panel.block} brand={brand} usage={usage} canRun={canRun && !busy} onPick={(v) => insert(panel.block, v)} onAgain={(want) => draw(ideaBlock, sets[panel.block].text, want)} />}
            </div>
          </div>
        </aside>
      )}
      {exporting && <ExportSheet visuals={exporting} title={page.title || "Visuals"} brand={brand} onClose={() => setExporting(null)} />}
      {brandOpen && current && <BrandSheet brand={brand} sample={current.visual} onClose={() => setBrandOpen(false)} onSaved={(b) => { setBrand(b); setBrandOpen(false); const { look, font, bg, mode, colors, ...v } = current.visual; setVisual(current.id, { ...v, style: "brand" }); }} />}
    </div>
  );
}
