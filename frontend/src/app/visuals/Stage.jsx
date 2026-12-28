// The reveal: the ideas for one text, each drawn full screen, one after the other. "Make it mine" puts the member's
// name and one style on all of them. Then every picture together, to save or to change in the page editor.
import { useEffect, useMemo, useRef, useState } from "react";
import { useNavigate } from "react-router-dom";
import { useQueryClient } from "@tanstack/react-query";
import { Check, ChevronLeft, Download, PenLine, Play } from "lucide-react";
import { useAuth } from "@/context/AuthContext";
import { apiError } from "@/lib/api";
import { track } from "@/lib/attribution";
import { qk } from "@/services/queryKeys";
import { useVisualStart, visualDocsApi } from "@/services/visualDocs";
import { BackLink } from "../components/common";
import ProgramButton from "../components/ProgramButton";
import { Button, Card, ErrorLine } from "../components/ui";
import { uid } from "./edit";
import { fileName, pngBlob, save } from "./exportScene";
import { optionsOf } from "./editor/IdeasPanel";
import { PHONE_BEST, PHONE_LAYOUTS } from "./layouts-phone";
import Reveal, { usePhone } from "./Reveal";
import { buildScene, layoutsFor } from "./scene";
import { STYLES, brandStyle } from "./styles";

const MINE = ["daybreak", "desk", "lagoon", "terracotta", "midnight"];

// One picture for each idea. On a phone, a layout that has a portrait version comes first.
export function picturesOf(set, phone) {
  const all = optionsOf(set);
  const out = set.ideas.map((idea, n) => {
    const best = phone && layoutsFor(idea).find((l) => l.key === PHONE_BEST[idea.family]);
    if (best) return { key: `${n}-${best.key}`, visual: { ...idea, layout: best.key } };
    const mine = all.filter((o) => o.key.startsWith(`${n}-`));
    return (phone && mine.find((o) => PHONE_LAYOUTS[o.visual.layout])) || mine[0];
  }).filter(Boolean).slice(0, 5);
  return out.map((o, i) => ({ ...o, visual: { ...o.visual, style: all[i % all.length].visual.style } }));
}

export function SellCard({ program, plan }) {
  const u = plan?.limits?.visuals;
  if (!program || program.in_program || !u || u.used < 2) return null;
  return (
    <Card className="border-bz-gold" data-testid="visual-program">
      <p className="font-display text-[26px] leading-tight">You've made it clear. Now learn to sell it.</p>
      <p className="mt-1.5 text-[15px] text-bz-muted">{program.title}: your offer, your fee and your client conversations, with a coach beside you.</p>
      <ProgramButton program={program} surface="visuals" className="mt-4" />
    </Card>
  );
}

function MineBar({ me, brand, mine, onMine }) {
  const styles = [...(brand ? [brandStyle(brand)] : []), ...MINE.map((k) => STYLES.find((s) => s.key === k))];
  const named = me?.name || me?.title;
  if (!mine) return <Button variant="secondary" className="!bg-bz-card" onClick={() => onMine(styles[0].key)} data-testid="make-mine"><PenLine className="w-4 h-4" aria-hidden /> Make it mine</Button>;
  return (
    <div className="flex flex-wrap items-center sm:gap-1" data-testid="mine-bar">
      {styles.map((s) => {
        const c = (s.palette || [s.ramp])[0];
        return (
          <button key={s.key} type="button" onClick={() => onMine(s.key)} aria-label={s.name} aria-pressed={mine === s.key} title={s.name} data-testid={`mine-${s.key}`} className="w-11 h-11 grid place-items-center">
            <span className={`w-8 h-8 rounded-full border-2 grid place-items-center ${mine === s.key ? "border-bz-gold" : "border-bz-line"}`} style={{ background: s.bg }}><span className="w-4 h-4 rounded-full" style={{ background: c }} /></span>
          </button>
        );
      })}
      <button type="button" className="min-h-[44px] px-2 text-[14px] font-semibold text-bz-gold" onClick={() => onMine("")} aria-label={named ? "Take my name off" : "Mixed styles"} data-testid="mine-off"><span className="sm:hidden">Undo</span><span className="hidden sm:inline">{named ? "Take my name off" : "Mixed styles"}</span></button>
    </div>
  );
}

export default function Stage({ doc }) {
  const { plan } = useAuth();
  const nav = useNavigate();
  const qc = useQueryClient();
  const start = useVisualStart();
  const phone = usePhone();
  const set = doc.sets[0];
  const [mine, setMine] = useState("");
  const [i, setI] = useState(0);
  const [all, setAll] = useState(false);
  const [busy, setBusy] = useState("");
  const [err, setErr] = useState("");
  const me = start.data?.me;
  const pictures = useMemo(() => picturesOf(set, phone).map((p) => ({ ...p, visual: mine ? { ...p.visual, style: mine, sign: me } : p.visual })), [set, phone, mine, me]);
  const scenes = useMemo(() => pictures.map((p) => buildScene({ ...p.visual, phone }, doc.brand)), [pictures, phone, doc.brand]);

  // ---- the page keeps the first picture, and every one saved or opened for editing ----
  const kept = useRef({});
  const base = useRef(doc.blocks);
  const chain = useRef(Promise.resolve());
  const latest = useRef(null);
  const keep = (n) => {
    const id = kept.current[n]?.id || uid();
    kept.current[n] = { id, type: "visual", visual: pictures[n].visual, from: set.block_id };
    const blocks = [...base.current, ...Object.keys(kept.current).sort((a, b) => a - b).map((k) => kept.current[k])];
    const title = doc.title || pictures[0].visual.data.title;
    latest.current = { title, blocks };
    chain.current = chain.current.catch(() => {}).then(() => visualDocsApi.save(doc.id, title, blocks));
    return chain.current;
  };
  const once = useRef(false);
  useEffect(() => {
    if (once.current || doc.blocks.some((b) => b.type === "visual")) return;
    once.current = true;
    keep(0).then(() => qc.invalidateQueries({ queryKey: qk.visualDocs.all })).catch(() => {});       // saved again with the next one
  }, []); // eslint-disable-line react-hooks/exhaustive-deps

  const next = useRef(null);
  useEffect(() => { window.scrollTo({ top: 0 }); next.current?.focus({ preventScroll: true }); }, [i, all]);
  const download = async (n) => {
    setErr(""); setBusy(`save-${n}`);
    try { save(await pngBlob(scenes[n]), fileName(pictures[n].visual.data.title, "png")); track("visual_saved", { kind: pictures[n].visual.family, mine: !!mine }); keep(n).catch(() => {}); }
    catch { setErr("This picture couldn't be saved on this device. Take a screenshot instead."); } finally { setBusy(""); }
  };
  const edit = async (n) => {
    setErr(""); setBusy(`edit-${n}`);
    try { await keep(n); qc.setQueryData(qk.visualDocs.detail(doc.id), (d) => ({ ...d, ...latest.current })); nav(`/app/visuals/${doc.id}`, { replace: true }); } catch (e) { setErr(apiError(e)); setBusy(""); }
  };
  const bar = <MineBar me={me} brand={doc.brand} mine={mine} onMine={setMine} />;

  if (!all) {
    const p = pictures[i];
    const last = i === pictures.length - 1;
    return (
      <div data-testid="stage">
        <div className="flex items-center gap-1.5 mb-4" role="img" aria-label={`Picture ${i + 1} of ${pictures.length}`}>
          {pictures.map((x, n) => <span key={x.key} className={`h-1.5 flex-1 rounded-full ${n <= i ? "bg-bz-gold" : "bg-bz-line"}`} />)}
        </div>
        <div className="rounded-bzframe border border-bz-line overflow-hidden shadow-bzframe" style={{ background: scenes[i].bg }} data-testid={`stage-${i}`}>
          <Reveal key={`${i}-${mine}`} scene={scenes[i]} title={p.visual.data.title} className="block w-full h-auto sm:max-h-[66vh]" />
        </div>
        <ErrorLine>{err}</ErrorLine>
        <div className="mt-4 space-y-2 lg:space-y-3 sticky bottom-[calc(68px+env(safe-area-inset-bottom))] lg:static z-10 rounded-bzcard lg:rounded-none bg-bz-card lg:bg-transparent border lg:border-0 border-bz-line p-2 lg:p-0">
          {(mine || !phone) && bar}
          <div className="flex items-center gap-2">
            {i > 0 && <Button variant="secondary" className="!bg-bz-card !px-3" aria-label="Previous picture" onClick={() => setI(i - 1)} data-testid="stage-back"><ChevronLeft className="w-5 h-5" aria-hidden /></Button>}
            {!mine && phone && bar}
            <Button ref={next} onClick={() => (last ? setAll(true) : setI(i + 1))} className="flex-1 lg:flex-none" data-testid="stage-next">{last ? "See all" : "Next"}</Button>
          </div>
        </div>
      </div>
    );
  }
  return (
    <div className="space-y-5" data-testid="stage-all">
      <BackLink to="/app/visuals">All pages</BackLink>
      <h1 className="font-display text-[32px] sm:text-[42px] font-[450] leading-tight tracking-[-0.015em]">Your words, {pictures.length} {pictures.length === 1 ? "way" : "ways"}.</h1>
      <div className="flex flex-wrap items-center gap-2">
        {bar}
        <Button variant="secondary" onClick={() => { setI(0); setAll(false); }} data-testid="stage-again"><Play className="w-4 h-4" aria-hidden /> Play again</Button>
      </div>
      <ErrorLine>{err}</ErrorLine>
      <div className="grid gap-4 lg:grid-cols-2 items-start">
        {pictures.map((p, n) => (
          <figure key={p.key} className="rounded-bzframe border border-bz-line overflow-hidden bg-bz-card" data-testid={`made-${n}`}>
            <div style={{ background: scenes[n].bg }}><Reveal scene={scenes[n]} title={p.visual.data.title} play={false} className="block w-full h-auto sm:max-h-[440px]" /></div>
            <figcaption className="flex items-center gap-2 px-3 py-2.5 border-t border-bz-line">
              <Button loading={busy === `save-${n}`} disabled={!!busy} onClick={() => download(n)} className="flex-1" data-testid={`stage-save-${n}`}><Download className="w-4 h-4" aria-hidden /> Save image</Button>
              <Button variant="secondary" loading={busy === `edit-${n}`} disabled={!!busy} onClick={() => edit(n)} data-testid={`stage-edit-${n}`}>Edit</Button>
            </figcaption>
          </figure>
        ))}
      </div>
      <p className="flex items-center gap-2 text-[14px] text-bz-muted"><Check className="w-4 h-4 text-bz-gold" aria-hidden /> The pictures you save or edit are kept on this page.</p>
      <SellCard program={start.data?.program} plan={plan} />
      <Button variant="secondary" onClick={() => nav("/app/visuals")} data-testid="stage-more">Turn more words into pictures</Button>
    </div>
  );
}
