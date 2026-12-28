// /app/practice — Practice in Pictures: the niche, score and goal a person saved today, drawn one picture at a time,
// ending with the bridge from today to their goal and the part of the program that works on each gap.
import { useEffect, useMemo, useRef, useState } from "react";
import { Link } from "react-router-dom";
import { useQueryClient } from "@tanstack/react-query";
import { ArrowRight, Download, Play } from "lucide-react";
import { track } from "@/lib/attribution";
import { practiceApi, usePractice } from "@/services/practice";
import { qk } from "@/services/queryKeys";
import { Gate } from "../components/common";
import { Button, Card, ErrorLine, Label, LinkButton, Loadable, Note, PageHeader, RowLink, Select, Spinner } from "../components/ui";
import { fileName, pngBlob, save } from "../visuals/exportScene";
import Reveal from "../visuals/Reveal";
import { buildScene } from "../visuals/scene";
import { Glyph } from "../visuals/editor/bits";
import { STYLES } from "../visuals/styles";
import { useFonts } from "../visuals/text";

const HEADER = <PageHeader kicker="Practice in Pictures" title="The practice" accent="you're building." sub="Drawn from your own answers. Nothing to type." />;
const SEEN = "practice-seen";
const seenBefore = () => { try { return localStorage.getItem(SEEN) === "1"; } catch { return false; } };
const markSeen = () => { try { localStorage.setItem(SEEN, "1"); } catch { /* private window */ } };

const PHONE = "(max-width: 639px)";
function usePhone() {
  const [on, setOn] = useState(() => window.matchMedia(PHONE).matches);
  useEffect(() => { const m = window.matchMedia(PHONE); const f = () => setOn(m.matches); m.addEventListener("change", f); return () => m.removeEventListener("change", f); }, []);
  return on;
}

function Program({ d }) {
  const p = d.program;
  const inside = p.link
    ? <a href={p.link} target="_blank" rel="noopener noreferrer" onClick={() => track("program_clicked", { surface: "practice" })} data-testid="program-button"
      className="mt-5 w-full sm:w-auto inline-flex items-center justify-center gap-2 min-h-[52px] px-6 rounded-bzbtn bg-bz-gold text-bz-on-accent font-bold text-[16px]">{p.label} <ArrowRight className="w-4 h-4" aria-hidden /></a>
    : <LinkButton to="/app/plans?plan=l1&from=practice" onClick={() => track("program_clicked", { surface: "practice" })} className="mt-5 w-full sm:w-auto" data-testid="program-button">{p.label}</LinkButton>;
  return (
    <Card className="border-bz-gold" data-testid="program">
      <p className="font-display text-[26px] leading-tight">{p.in_program ? "Your program works on each of these" : p.title}</p>
      <p className="mt-1.5 text-[15px] text-bz-muted">{p.in_program ? "Pick the first gap and start there." : "Each piece of your bridge has a part of the program that works on it."}</p>
      <ul className="mt-4 divide-y divide-bz-line">
        {d.gaps.map((g) => (
          <li key={g.key} className="py-3 flex items-start gap-3">
            <span className="w-10 h-10 shrink-0 rounded-full grid place-items-center bg-bz-gold-tint text-bz-gold"><Glyph name={g.icon} size={20} /></span>
            <div className="min-w-0"><p className="text-[13.5px] text-bz-muted">{g.label}</p><p className="text-[16px] font-semibold">{g.part}</p><p className="text-[14px] text-bz-muted">{g.gives}</p></div>
          </li>
        ))}
      </ul>
      {p.in_program ? <LinkButton to="/app/program" className="mt-5 w-full sm:w-auto" data-testid="program-button">Open your program</LinkButton> : inside}
    </Card>
  );
}

function Show({ d, scenes, drawing, onDone }) {
  const [i, setI] = useState(0);
  const [enough, setEnough] = useState(false);
  const last = i === d.pictures.length - 1;
  const p = d.pictures[i];
  const wait = p.key === "method" && drawing && !enough;
  // Nobody in a full room waits long: the standard steps are shown, and their own take over if they arrive.
  useEffect(() => { if (!wait) return undefined; const t = setTimeout(() => setEnough(true), 8000); return () => clearTimeout(t); }, [wait]);
  const next = useRef(null);
  useEffect(() => { window.scrollTo({ top: 0 }); next.current?.focus({ preventScroll: true }); }, [i]);
  return (
    <div data-testid="practice-show">
      <div className="flex items-center gap-1.5 mb-4" role="img" aria-label={`Picture ${i + 1} of ${d.pictures.length}`}>
        {d.pictures.map((x, n) => <span key={x.key} className={`h-1.5 flex-1 rounded-full ${n <= i ? "bg-bz-gold" : "bg-bz-line"}`} />)}
      </div>
      <h1 className="font-display text-[30px] sm:text-[40px] font-[450] leading-tight tracking-[-0.015em]">{p.kicker}</h1>
      <p className="mt-2 text-[16.5px] text-bz-muted max-w-[60ch]" aria-live="polite">{p.say}</p>
      <div className="mt-5 rounded-bzframe border border-bz-line overflow-hidden shadow-bzframe bg-bz-card" style={wait ? undefined : { background: scenes[i].bg }} data-testid={`show-${p.key}`}>
        {wait ? <div className="min-h-[300px] grid place-items-center"><div className="text-center"><Spinner /><p className="mt-3 text-[15px] text-bz-muted">Drawing how you work</p></div></div>
          : <Reveal key={p.key} scene={scenes[i]} title={p.visual.data.title} className="block w-full h-auto sm:max-h-[62vh]" />}
      </div>
      <div className="mt-5 flex items-center gap-3 sticky bottom-[calc(76px+env(safe-area-inset-bottom))] lg:static z-10">
        <Button ref={next} disabled={wait} onClick={() => (last ? onDone() : setI(i + 1))} className="flex-1 sm:flex-none" data-testid="show-next">{last ? "See how to get there" : "Next"}</Button>
        {i > 0 && <Button variant="secondary" className="!bg-bz-card" onClick={() => setI(i - 1)}>Back</Button>}
      </div>
    </div>
  );
}

function All({ d, scenes, style, onStyle, onPlay }) {
  const [busy, setBusy] = useState("");
  const [err, setErr] = useState("");
  const download = async (p, scene) => {
    setErr(""); setBusy(p.key);
    try { save(await pngBlob(scene), fileName(p.visual.data.title, "png")); track("practice_saved", { picture: p.key }); }
    catch { setErr("This picture couldn't be saved on this device. Take a screenshot instead."); } finally { setBusy(""); }
  };
  return (
    <div className="space-y-6" data-testid="practice-all">
      <Program d={d} />
      <div className="flex flex-wrap items-center gap-3">
        <h2 className="flex-1 font-display text-[26px]">Your pictures</h2>
        <Button variant="secondary" onClick={onPlay} data-testid="play-again"><Play className="w-4 h-4" aria-hidden /> Play again</Button>
        <Select value={style} onChange={(e) => onStyle(e.target.value)} aria-label="Style" className="!w-auto" data-testid="practice-style">{STYLES.map((s) => <option key={s.key} value={s.key}>{s.name}</option>)}</Select>
      </div>
      <ErrorLine>{err}</ErrorLine>
      {d.pictures.map((p, i) => (
        <figure key={p.key} className="rounded-bzframe border border-bz-line overflow-hidden bg-bz-card" data-testid={`picture-${p.key}`}>
          <Reveal scene={scenes[i]} title={p.visual.data.title} play={false} className="block w-full h-auto" />
          <figcaption className="flex items-center gap-3 px-4 py-2.5 border-t border-bz-line">
            <span className="flex-1 text-[14px] text-bz-muted">{p.kicker}</span>
            <Button variant="secondary" loading={busy === p.key} disabled={!!busy} onClick={() => download(p, scenes[i])} data-testid={`save-${p.key}`}><Download className="w-4 h-4" aria-hidden /> Save</Button>
          </figcaption>
        </figure>
      ))}
      {d.missing.length > 0 && <Card><Label>Add more pictures</Label>{d.missing.map((m) => <RowLink key={m.key} to={m.to} title={m.label} sub="Then come back here" testid={`need-${m.key}`} />)}</Card>}
    </div>
  );
}

function Practice({ d }) {
  const qc = useQueryClient();
  const [view, setView] = useState(() => (seenBefore() ? "all" : "intro"));
  const [style, setStyle] = useState("daybreak");
  const phone = usePhone();
  const [drawing, setDrawing] = useState(!d.method_ready);
  // "How I work" is written while the first pictures play. If that fails, the standard steps are already there.
  useEffect(() => {
    if (d.method_ready) { setDrawing(false); return undefined; }
    let on = true;
    practiceApi.method().then((m) => { if (on) qc.setQueryData(qk.practice, (o) => o && { ...o, pictures: o.pictures.map((p) => (p.key === "method" ? m : p)) }); }).catch(() => {}).finally(() => on && setDrawing(false));
    return () => { on = false; };
  }, [d.method_ready, qc]);
  const scenes = useMemo(() => d.pictures.map((p) => buildScene({ ...p.visual, style, phone })), [d.pictures, style, phone]);
  const first = d.name.split(" ")[0];
  if (view === "show") return <Show d={d} scenes={scenes} drawing={drawing} onDone={() => { markSeen(); track("practice_seen", { pictures: d.pictures.length }); setView("all"); window.scrollTo({ top: 0 }); }} />;
  if (view === "intro") {
    return (
      <div className="min-h-[56vh] flex flex-col justify-center" data-testid="practice-intro">
        <h1 className="font-display text-[40px] sm:text-[60px] font-[450] leading-[1.04] tracking-[-0.02em] max-w-[14ch]">{first ? `${first}, this is` : "This is"} the practice you're building.</h1>
        <p className="mt-4 text-[17px] text-bz-muted max-w-[52ch]">{d.pictures.length} pictures, drawn from the answers you gave.</p>
        <div className="mt-7"><Button onClick={() => setView("show")} data-testid="practice-start"><Play className="w-4 h-4" aria-hidden /> Show me</Button></div>
        {d.missing.length > 0 && <Note className="mt-5">Want more in it? {d.missing.map((m, i) => <span key={m.key}>{i > 0 && ", "}<Link to={m.to} className="font-semibold text-bz-gold underline">{m.label.toLowerCase()}</Link></span>)} first.</Note>}
      </div>
    );
  }
  return <div className="space-y-6">{HEADER}<All d={d} scenes={scenes} style={style} onStyle={setStyle} onPlay={() => setView("show")} /></div>;
}

export default function PracticePage() {
  const ready = useFonts();
  return <Gate feature="practice" header={HEADER}><Content ready={ready} /></Gate>;
}

function Content({ ready }) {
  const q = usePractice();
  if (!ready) return <Spinner />;
  return (
    <Loadable q={q} what="your practice" lines={8}>
      {(d) => (d.pictures.length ? <Practice d={d} /> : (
        <div className="space-y-5">{HEADER}
          <Card data-testid="practice-empty"><p className="font-display text-[22px]">Do these first, and your pictures draw themselves.</p>
            <div className="mt-2">{d.missing.map((m) => <RowLink key={m.key} to={m.to} title={m.label} sub={m.key === "niche" ? "Needed to start" : "Adds a picture"} testid={`need-${m.key}`} />)}</div></Card>
        </div>
      ))}
    </Loadable>
  );
}
