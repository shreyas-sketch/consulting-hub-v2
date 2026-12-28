// Everything the member can change on a visual: style, layout, words, added parts, and the part they clicked.
import { useMemo, useState } from "react";
import { ArrowDown, ArrowUp, Circle, Minus, MoveRight, Plus, Square, Trash2, Type } from "lucide-react";
import { Input, Note, Segmented, Select } from "../../components/ui";
import { LIMITS, LIST, getIn, reorder, setData, setEl, setExtra, setLayout, setStyle, uid } from "../edit";
import { SIZES, layoutsFor } from "../scene";
import { GROUPS, LOOKS, STYLES } from "../styles";
import { FONTS } from "../text";
import { ColorInput, Glyph, IconSearch, Swatches, Thumb, tool } from "./bits";

const Head = ({ children }) => <p className="text-[13px] font-semibold text-bz-muted mt-5 mb-2 first:mt-0">{children}</p>;
const GRID = "grid grid-cols-2 items-start gap-2";

function StyleTab({ v, brand, onChange, onBrand, scene }) {
  const content = useMemo(() => ({ family: v.family, shape: v.shape, data: v.data, layout: v.layout }), [v.family, v.shape, v.data, v.layout]);
  const thumbs = useMemo(() => Object.fromEntries([...STYLES.map((s) => s.key), "brand"].map((k) => [k, { ...content, style: k }])), [content]);
  const drop = (k) => { const { [k]: _, ...rest } = v; return rest; };
  return (
    <>
      <Head>Shapes</Head>
      <Segmented label="Shapes" value={scene.style.look} onChange={(look) => onChange({ ...v, look })} options={Object.entries(LOOKS).map(([value, label]) => ({ value, label }))} testid="look" />
      <Head>Letters</Head>
      <Segmented label="Letters" value={scene.style.font} onChange={(font) => onChange({ ...v, font })} options={Object.entries(FONTS).map(([value, f]) => ({ value, label: f.name }))} testid="font" />
      <Head>Background</Head>
      <div className="flex flex-wrap items-center gap-2">
        <Segmented label="Light or dark" value={v.bg ? "" : scene.style.dark ? "dark" : "light"} onChange={(mode) => onChange({ ...drop("bg"), mode })} options={[{ value: "light", label: "Light" }, { value: "dark", label: "Dark" }]} testid="mode" />
        <ColorInput value={scene.bg} onChange={(bg) => onChange({ ...v, bg })} />
      </div>
      <Head>Shape of the picture</Head>
      <Select value={v.size || "auto"} onChange={(e) => onChange({ ...v, size: e.target.value })} aria-label="Shape of the picture" data-testid="size">{Object.entries(SIZES).map(([k, s]) => <option key={k} value={k}>{s.name}</option>)}</Select>
      <Head>Your brand</Head>
      {brand && <div className="mb-2"><Thumb visual={thumbs.brand} brand={brand} label={brand.name} on={v.style === "brand"} onClick={() => onChange(setStyle(v, "brand"))} testid="style-brand" /></div>}
      <button type="button" className={`${tool} w-full`} onClick={onBrand} data-testid="brand-open">{brand ? "Change your brand style" : "Set your brand colours and font"}</button>
      {GROUPS.map((g) => (
        <div key={g} className="mt-5">
          <Head>{g}</Head>
          <div className={GRID}>{STYLES.filter((s) => s.group === g).map((s) => <Thumb key={s.key} visual={thumbs[s.key]} label={s.name} on={v.style === s.key} onClick={() => onChange(setStyle(v, s.key))} testid={`style-${s.key}`} />)}</div>
        </div>
      ))}
    </>
  );
}

function LayoutTab({ v, brand, onChange }) {
  const list = layoutsFor(v);
  const plain = useMemo(() => { const { extras, el, size, ...rest } = v; return rest; }, [v]);
  const thumbs = useMemo(() => Object.fromEntries(list.map((l) => [l.key, { ...plain, layout: l.key }])), [plain]);  // eslint-disable-line react-hooks/exhaustive-deps
  return (
    <>
      <Note className="mb-3">Same words, drawn another way.</Note>
      <div className={GRID}>{list.map((l) => <Thumb key={l.key} visual={thumbs[l.key]} brand={brand} label={l.name} on={v.layout === l.key} onClick={() => onChange(setLayout(v, l.key))} testid={`layout-${l.key}`} />)}</div>
    </>
  );
}

function T({ v, at, onChange, label, max = 120, className = "" }) {
  return <Input value={getIn(v.data, at) ?? ""} maxLength={max} placeholder={label} aria-label={label} onChange={(e) => onChange(setData(v, at, e.target.value), at)} data-testid={`w-${at}`} className={`!min-h-[42px] !py-1.5 !text-[15px] ${className}`} />;
}
function Num({ value, onChange, label }) {
  const [t, setT] = useState(String(value));
  const [last, setLast] = useState(value);
  if (value !== last) { setLast(value); if (Number(t) !== value) setT(String(value)); }
  return <Input type="number" step="any" inputMode="decimal" value={t} aria-label={label} onChange={(e) => { setT(e.target.value); const n = Number(e.target.value); if (e.target.value !== "" && Number.isFinite(n)) onChange(n); }} className="!min-h-[42px] !py-1.5 !text-[15px]" />;
}

// A short list inside an item (points, leaves).
function Sub({ v, at, fields, blank, max, onChange, what }) {
  const rows = getIn(v.data, at) || [];
  return (
    <div className="pl-3 border-l-2 border-bz-line space-y-1.5">
      {rows.map((_, i) => (
        <div key={i} className="flex gap-1.5">
          <div className="flex-1 min-w-0 space-y-1">{fields.map(([f, l, m]) => <T key={f} v={v} at={`${at}.${i}.${f}`} label={l} max={m} onChange={onChange} />)}</div>
          <button type="button" className={tool} aria-label={`Remove ${what} ${i + 1}`} onClick={() => onChange(setData(v, at, rows.filter((__, j) => j !== i)))}><Trash2 className="w-4 h-4" aria-hidden /></button>
        </div>
      ))}
      {rows.length < max && <button type="button" className="text-[13px] font-semibold text-bz-gold min-h-[36px]" onClick={() => onChange(setData(v, at, [...rows, blank]))}>Add a {what}</button>}
    </div>
  );
}

function WordsTab({ v, onChange }) {
  const key = LIST[v.shape];
  const rows = v.data[key];
  const [lo, hi] = LIMITS[v.shape];
  const idx = rows.map((_, i) => i);
  const swap = (i, j) => { const o = [...idx]; [o[i], o[j]] = [o[j], o[i]]; onChange(reorder(v, o)); };
  const many = v.shape === "matrix" ? ["Top left", "Top right", "Bottom left", "Bottom right"] : null;
  return (
    <div className="space-y-2">
      <T v={v} at="title" label="Title" max={90} onChange={onChange} />
      <T v={v} at="note" label="Line under the title (optional)" max={160} onChange={onChange} />
      {["items", "sides", "map"].includes(v.shape) && <T v={v} at="centre" label="Centre idea" max={48} onChange={onChange} />}
      {v.family === "bridge" && <><T v={v} at="before" label="Before" max={70} onChange={onChange} /><T v={v} at="after" label="After" max={70} onChange={onChange} /></>}
      {v.shape === "matrix" && ["x_axis", "y_axis"].map((a) => <div key={a} className="grid grid-cols-3 gap-1.5"><T v={v} at={`${a}.low`} label="Low end" max={18} onChange={onChange} /><T v={v} at={`${a}.label`} label={a === "x_axis" ? "Across" : "Up"} max={24} onChange={onChange} /><T v={v} at={`${a}.high`} label="High end" max={18} onChange={onChange} /></div>)}
      {v.shape === "chart" && <><T v={v} at="unit" label="Unit, like ₹ lakh or %" max={16} onChange={onChange} />
        {v.data.series.length > 1 && v.data.series.map((_, k) => <T key={k} v={v} at={`series.${k}.name`} label={`Series ${k + 1}`} max={32} onChange={onChange} />)}</>}
      {rows.map((row, i) => (
        <div key={v.shape === "flow" ? row.id : i} className="rounded-bzcard border border-bz-line p-2.5 space-y-1.5">
          <div className="flex items-center gap-1">
            <span className="flex-1 text-[13px] font-semibold text-bz-muted">{many ? many[i] : i + 1}</span>
            <button type="button" className={tool} disabled={!i} aria-label="Move up" onClick={() => swap(i, i - 1)}><ArrowUp className="w-4 h-4" aria-hidden /></button>
            <button type="button" className={tool} disabled={i === rows.length - 1} aria-label="Move down" onClick={() => swap(i, i + 1)}><ArrowDown className="w-4 h-4" aria-hidden /></button>
            {!many && <button type="button" className={tool} disabled={rows.length <= lo} aria-label={`Remove ${i + 1}`} data-testid={`row-remove-${i}`} onClick={() => onChange(reorder(v, idx.filter((j) => j !== i)))}><Trash2 className="w-4 h-4" aria-hidden /></button>}
          </div>
          {v.shape === "chart" ? (
            <>
              <T v={v} at={`labels.${i}`} label="Label" max={28} onChange={onChange} />
              <div className="grid grid-cols-2 gap-1.5">{v.data.series.map((s, k) => <Num key={k} value={s.values[i]} label={`${s.name}, ${row}`} onChange={(n) => onChange(setData(v, `series.${k}.values.${i}`, n), `s${k}.${i}`)} />)}</div>
            </>
          ) : <T v={v} at={`${key}.${i}.label`} label="Heading" max={v.shape === "flow" ? 60 : 48} onChange={onChange} />}
          {(v.shape === "items" || v.shape === "matrix") && <T v={v} at={`${key}.${i}.detail`} label="Detail (optional)" onChange={onChange} />}
          {v.shape === "items" && <T v={v} at={`${key}.${i}.value`} label="Number or date (optional)" max={20} onChange={onChange} />}
          {v.shape === "sides" && <Sub v={v} at={`sides.${i}.points`} fields={[["label", "Point", 60], ["detail", "Detail (optional)", 110]]} blank={{ label: "New point", detail: "" }} max={6} what="point" onChange={onChange} />}
          {v.shape === "map" && <Sub v={v} at={`branches.${i}.leaves`} fields={[["label", "Detail", 60]]} blank={{ label: "New detail" }} max={5} what="detail" onChange={onChange} />}
          {v.shape === "flow" && <Select value={row.type} aria-label="Kind of step" onChange={(e) => onChange(setData(v, `nodes.${i}.type`, e.target.value))} className="!min-h-[42px] !py-1.5 !text-[15px]"><option value="start">Start</option><option value="step">Step</option><option value="decision">Decision</option><option value="end">End</option></Select>}
        </div>
      ))}
      {rows.length < hi && <button type="button" className={`${tool} w-full`} onClick={() => onChange(reorder(v, [...idx, -1]))} data-testid="row-add"><Plus className="w-4 h-4" aria-hidden /> Add one more</button>}
      {v.shape === "flow" && <Arrows v={v} onChange={onChange} />}
    </div>
  );
}

function Arrows({ v, onChange }) {
  const { nodes, edges } = v.data;
  const pick = (k, end) => <Select value={edges[k][end]} aria-label={end === "from" ? "From" : "To"} onChange={(e) => onChange(setData(v, `edges.${k}.${end}`, e.target.value))} className="!min-h-[42px] !py-1.5 !text-[14px]">{nodes.map((n) => <option key={n.id} value={n.id} disabled={n.id === edges[k][end === "from" ? "to" : "from"]}>{n.label}</option>)}</Select>;
  return (
    <>
      <Head>Arrows</Head>
      {edges.map((e, k) => (
        <div key={k} className="rounded-bzcard border border-bz-line p-2.5 space-y-1.5">
          {pick(k, "from")}{pick(k, "to")}
          <div className="flex gap-1.5"><T v={v} at={`edges.${k}.label`} label="Label, like Yes" max={24} onChange={onChange} />
            <button type="button" className={tool} aria-label={`Remove arrow ${k + 1}`} onClick={() => onChange(setData(v, "edges", edges.filter((_, j) => j !== k)))}><Trash2 className="w-4 h-4" aria-hidden /></button></div>
        </div>
      ))}
      <button type="button" className={`${tool} w-full`} onClick={() => onChange(setData(v, "edges", [...edges, { from: nodes[0].id, to: nodes[nodes.length - 1].id, label: "" }]))}><Plus className="w-4 h-4" aria-hidden /> Add an arrow</button>
    </>
  );
}

function AddTab({ v, scene, onChange, onSelect }) {
  const add = (type, more = {}) => {
    const id = uid();
    const n = (v.extras?.length || 0) % 6;
    onChange({ ...v, extras: [...(v.extras || []), { id, type, x: 20 - scene.ox + n * 16, y: 20 - scene.oy + n * 46, w: 110, h: 70, ...more }] });
    onSelect(`x.${id}`);
  };
  return (
    <>
      <Head>Words and shapes</Head>
      <div className="grid grid-cols-2 gap-2">
        <button type="button" className={tool} onClick={() => add("text", { text: "Your text", w: 200, size: 18 })} data-testid="add-text"><Type className="w-4 h-4" aria-hidden /> Text</button>
        <button type="button" className={tool} onClick={() => add("arrow", { h: 0 })} data-testid="add-arrow"><MoveRight className="w-4 h-4" aria-hidden /> Arrow</button>
        <button type="button" className={tool} onClick={() => add("rect")} data-testid="add-rect"><Square className="w-4 h-4" aria-hidden /> Box</button>
        <button type="button" className={tool} onClick={() => add("circle", { h: 110 })} data-testid="add-circle"><Circle className="w-4 h-4" aria-hidden /> Circle</button>
      </div>
      <Head>Icons</Head>
      <IconSearch onPick={(name) => add("icon", { name, w: 48, h: 48 })} />
      <Note className="mt-3">Drag what you add to where you want it.</Note>
    </>
  );
}

// The part the member clicked.
function Part({ v, scene, selected, onChange, onSelect }) {
  const it = scene.items.find((x) => x.el === selected);
  const item = selected.match(/^c(\d+)$/)?.[1];
  const extra = v.extras?.find((x) => `x.${x.id}` === selected);
  const [icons, setIcons] = useState(false);
  if (!it) return null;
  const palette = [...scene.style.palette, scene.style.ink];
  const kind = extra ? { text: "Text", icon: "Icon", rect: "Box", circle: "Circle", arrow: "Arrow" }[extra.type] : item ? "Shape" : it.t === "icon" ? "Icon" : "Words";
  const size = (f) => onChange(extra ? setExtra(v, extra.id, extra.type === "text" ? { size: Math.max(8, Math.min(80, extra.size * f)), w: extra.w * f } : { w: extra.w * f, h: extra.h * f }) : setEl(v, selected, { k: Math.max(0.3, Math.min(5, (v.el?.[selected]?.k || 1) * f)) }));
  const paint = (c) => {
    if (extra) onChange(setExtra(v, extra.id, { color: c }), `color-${selected}`);
    else if (item) { const { [item]: _, ...rest } = v.colors || {}; onChange({ ...v, colors: c ? { ...rest, [item]: c } : rest }, `color-${selected}`); }
    else onChange(setEl(v, selected, { fill: c || undefined }), `color-${selected}`);
  };
  const value = extra ? extra.color : item ? v.colors?.[item] : v.el?.[selected]?.fill;
  const isIcon = it.t === "icon" && (extra || it.ref);
  return (
    <section className="p-4 border-b border-bz-line bg-bz-gold-tint" data-testid="part-panel">
      <div className="flex items-center gap-1.5 mb-2.5">
        <p className="flex-1 text-[14px] font-semibold">{kind}</p>
        {!item && <><button type="button" className={tool} aria-label="Smaller" onClick={() => size(1 / 1.12)}><Minus className="w-4 h-4" aria-hidden /></button>
          <button type="button" className={tool} aria-label="Bigger" onClick={() => size(1.12)} data-testid="part-bigger"><Plus className="w-4 h-4" aria-hidden /></button>
          <button type="button" className={tool} aria-label="Remove" data-testid="part-remove" onClick={() => { onChange(extra ? { ...v, extras: v.extras.filter((x) => x.id !== extra.id) } : setEl(v, selected, { hide: true })); onSelect(null); }}><Trash2 className="w-4 h-4" aria-hidden /></button></>}
      </div>
      <Swatches colors={palette} value={value} onPick={paint} onClear={() => paint("")} />
      {isIcon && <button type="button" className={`${tool} w-full mt-2.5`} aria-expanded={icons} onClick={() => setIcons(!icons)} data-testid="part-icon"><Glyph name={it.name} size={18} /> Change icon</button>}
      {isIcon && icons && <div className="mt-2"><IconSearch hint={!extra ? String(getIn(v.data, selected.replace(/icon$/, "label")) || "") : ""} onPick={(name) => { onChange(extra ? setExtra(v, extra.id, { name }) : setData(v, selected, name)); setIcons(false); }} /></div>}
      {it.t === "text" && it.ref && <Note className="mt-2">Click the words again to type. Drag to move them.</Note>}
    </section>
  );
}

const TABS = [["style", "Style"], ["layout", "Layout"], ["words", "Words"], ["add", "Add"]];
export default function EditPanel({ v, scene, brand, selected, onSelect, onChange, onBrand, tab, onTab }) {
  const hidden = Object.entries(v.el || {}).filter(([, o]) => o.hide);
  return (
    <>
      {selected && <Part key={selected} v={v} scene={scene} selected={selected} onChange={onChange} onSelect={onSelect} />}
      <div className="flex border-b border-bz-line sticky top-0 bg-bz-card z-10" role="tablist">
        {TABS.map(([k, n]) => <button key={k} type="button" role="tab" aria-selected={tab === k} onClick={() => onTab(k)} data-testid={`tab-${k}`} className={`flex-1 min-h-[46px] text-[14px] font-semibold border-b-2 -mb-px ${tab === k ? "border-bz-gold text-bz-gold" : "border-transparent text-bz-muted hover:text-bz-ink"}`}>{n}</button>)}
      </div>
      <div className="p-4">
        {tab === "style" && <StyleTab v={v} brand={brand} onChange={onChange} onBrand={onBrand} scene={scene} />}
        {tab === "layout" && <LayoutTab v={v} brand={brand} onChange={onChange} />}
        {tab === "words" && <WordsTab v={v} onChange={onChange} />}
        {tab === "add" && <AddTab v={v} scene={scene} onChange={onChange} onSelect={onSelect} />}
        {hidden.length > 0 && <button type="button" className={`${tool} w-full mt-4`} data-testid="show-hidden" onClick={() => onChange({ ...v, el: Object.fromEntries(Object.entries(v.el).map(([k, { hide, ...o }]) => [k, o]).filter(([, o]) => Object.keys(o).length)) })}>Bring back {hidden.length} removed {hidden.length === 1 ? "part" : "parts"}</button>}
      </div>
    </>
  );
}
