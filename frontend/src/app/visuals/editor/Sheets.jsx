// Download options and the member's brand style.
import { useEffect, useMemo, useState } from "react";
import { X } from "lucide-react";
import { apiError } from "@/lib/api";
import { visualDocsApi } from "@/services/visualDocs";
import { Button, ErrorLine, Field, Input, Label, Note, OkLine, Segmented, Sheet } from "../../components/ui";
import { fileName, pngBlob, save, serverFile, svgText } from "../exportScene";
import { SIZES, buildScene } from "../scene";
import SceneSvg from "../SceneSvg";
import { LOOKS, STYLES } from "../styles";
import { FONTS } from "../text";
import { ColorInput, Thumb, tool } from "./bits";

function useEscape(onClose) {
  useEffect(() => {
    const h = (e) => { if (e.key === "Escape") onClose(); };
    window.addEventListener("keydown", h);
    return () => window.removeEventListener("keydown", h);
  }, [onClose]);
}

export function ExportSheet({ visuals, title, brand, onClose }) {
  useEscape(onClose);
  const many = visuals.length > 1;
  const [kind, setKind] = useState(many ? "pptx" : "png");
  const [mode, setMode] = useState("");
  const [bg, setBg] = useState("yes");
  const [size, setSize] = useState("");
  const [scale, setScale] = useState(2);
  const [busy, setBusy] = useState("");
  const [err, setErr] = useState("");
  const [ok, setOk] = useState("");
  const scenes = useMemo(() => visuals.map((v) => { const { bg: own, ...rest } = v; return buildScene({ ...(mode ? { ...rest, mode } : v), ...(size && { size }) }, brand); }), [visuals, mode, size, brand]);
  const clear = bg === "no";
  const name = (ext) => fileName(many ? title : visuals[0].data.title, ext);
  const run = async (what, fn) => { setErr(""); setOk(""); setBusy(what); try { await fn(); } catch (e) { setErr(e?.response ? apiError(e) : "This couldn't be made on this device. Try another file type."); } finally { setBusy(""); } };
  const download = () => run("file", async () => {
    if (kind === "png") save(await pngBlob(scenes[0], { scale, transparent: clear }), name("png"));
    else if (kind === "svg") save(new Blob([await svgText(scenes[0], clear)], { type: "image/svg+xml" }), name("svg"));
    else save(await serverFile(kind, scenes, many ? title : visuals[0].data.title, clear), name(kind));
    setOk("Downloaded.");
  });
  const copy = () => run("copy", async () => { await navigator.clipboard.write([new ClipboardItem({ "image/png": pngBlob(scenes[0], { scale: 2, transparent: clear }) })]); setOk("Copied. Paste it into your slide, document or post."); });
  return (
    <Sheet open onClose={onClose} title={many ? `Download ${visuals.length} visuals` : "Download"} wide>
      <div className="grid gap-5 sm:grid-cols-[1fr_1.1fr]">
        <div>
          <div className="rounded-bzcard border border-bz-line overflow-hidden" style={clear ? { background: "repeating-conic-gradient(#e6ebf3 0 25%, #fff 0 50%) 0 0/18px 18px" } : undefined}>
            <SceneSvg scene={scenes[0]} title="" className={`block w-full h-auto max-h-[340px] ${clear ? "[&>rect[data-el=bg]]:hidden" : ""}`} />
          </div>
          {many && <Note className="mt-2">One {kind === "pdf" ? "page" : "slide"} for each visual.</Note>}
        </div>
        <div className="space-y-4">
          <div><Label tone="muted">File type</Label><Segmented label="File type" value={kind} onChange={setKind} testid="export" options={[...(many ? [] : [{ value: "png", label: "PNG" }, { value: "svg", label: "SVG" }]), { value: "pptx", label: "PowerPoint" }, { value: "pdf", label: "PDF" }]} />
            <Note className="mt-2">{{ png: "A picture for posts, documents and WhatsApp.", svg: "Stays sharp at any size. For designers and websites.", pptx: "Every shape and word can be edited in PowerPoint or Google Slides.", pdf: "Sharp at any size, ready to print." }[kind]}</Note></div>
          <div><Label tone="muted">Colours</Label><Segmented label="Colours" value={mode} onChange={setMode} options={[{ value: "", label: "As shown" }, { value: "light", label: "Light" }, { value: "dark", label: "Dark" }]} testid="export-mode" /></div>
          <div><Label tone="muted">Background</Label><Segmented label="Background" value={bg} onChange={setBg} options={[{ value: "yes", label: "Filled" }, { value: "no", label: "See-through" }]} testid="export-bg" />
            {clear && scenes.some((s) => s.style.dark) && <Note className="mt-2">Light letters disappear on a white page. Choose Light colours, or use it on a dark one.</Note>}</div>
          <div><Label tone="muted">Shape</Label><Segmented label="Shape" value={size} onChange={setSize} options={[{ value: "", label: "As shown" }, ...Object.entries(SIZES).filter(([k]) => k !== "auto").map(([value, s]) => ({ value, label: s.name }))]} testid="export-size" /></div>
          {kind === "png" && <div><Label tone="muted">Size</Label><Segmented label="Size" value={scale} onChange={setScale} options={[1, 2, 4].map((n) => ({ value: n, label: `${Math.round(scenes[0].w * n).toLocaleString("en-IN")} px` }))} testid="export-scale" /></div>}
          <Button className="w-full" loading={busy === "file"} onClick={download} data-testid="export-run">Download</Button>
          {!many && typeof window.ClipboardItem !== "undefined" && <Button variant="secondary" className="w-full" loading={busy === "copy"} onClick={copy} data-testid="export-copy">Copy as a picture</Button>}
          {kind === "pptx" && <Note>On a computer without this font, PowerPoint uses a similar one.</Note>}
          <ErrorLine>{err}</ErrorLine><OkLine>{ok}</OkLine>
        </div>
      </div>
    </Sheet>
  );
}

export function BrandSheet({ brand, sample, onSaved, onClose }) {
  useEscape(onClose);
  const [b, setB] = useState(brand || { name: "My brand", colors: STYLES[0].palette.slice(0, 3), bg: "#ffffff", font: "sans", look: "solid" });
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState("");
  const set = (p) => setB((x) => ({ ...x, ...p }));
  const visual = useMemo(() => ({ family: sample.family, shape: sample.shape, data: sample.data, layout: sample.layout, style: "brand" }), [sample]);
  const submit = async () => { setErr(""); setBusy(true); try { onSaved(await visualDocsApi.saveBrand(b)); } catch (e) { setErr(apiError(e)); } finally { setBusy(false); } };
  return (
    <Sheet open onClose={onClose} title="Your brand style" wide>
      <div className="grid gap-5 sm:grid-cols-[1fr_1.1fr]">
        <Thumb visual={visual} brand={b} label="How it will look" onClick={() => {}} />
        <div className="space-y-4">
          <Field label="Name"><Input value={b.name} maxLength={40} onChange={(e) => set({ name: e.target.value })} data-testid="brand-name" /></Field>
          <div><Label tone="muted">Colours</Label>
            <div className="flex flex-wrap gap-2">
              {b.colors.map((c, i) => <span key={i} className="inline-flex items-center"><ColorInput value={c} onChange={(v) => set({ colors: b.colors.map((x, j) => (j === i ? v : x)) })} />
                {b.colors.length > 1 && <button type="button" aria-label={`Remove colour ${i + 1}`} className="w-9 h-9 grid place-items-center text-bz-muted" onClick={() => set({ colors: b.colors.filter((_, j) => j !== i) })}><X className="w-4 h-4" aria-hidden /></button>}</span>)}
              {b.colors.length < 6 && <button type="button" className={tool} onClick={() => set({ colors: [...b.colors, STYLES[0].palette[b.colors.length % 6]] })}>Add a colour</button>}
            </div></div>
          <div><Label tone="muted">Background</Label><ColorInput value={b.bg} onChange={(bg) => set({ bg })} /></div>
          <div><Label tone="muted">Letters</Label><Segmented label="Letters" value={b.font} onChange={(font) => set({ font })} options={Object.entries(FONTS).map(([value, f]) => ({ value, label: f.name }))} testid="brand-font" /></div>
          <div><Label tone="muted">Shapes</Label><Segmented label="Shapes" value={b.look} onChange={(look) => set({ look })} options={Object.entries(LOOKS).map(([value, label]) => ({ value, label }))} testid="brand-look" /></div>
          <Button className="w-full" loading={busy} onClick={submit} data-testid="brand-save">Save and use it</Button>
          <ErrorLine>{err}</ErrorLine>
        </div>
      </div>
    </Sheet>
  );
}
