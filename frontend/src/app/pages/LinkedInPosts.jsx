// /app/linkedin-posts — LinkedIn Posts: one week of value posts (Monday to Sunday) written around the member's niche.
// Each day: the image (download), the post exactly as it is pasted (hook, caption, closing question, hashtags) with a
// copy button, what to add from their own experience, a first comment, alt text and the best time to post. Wednesday
// is a carousel, posted on LinkedIn as a PDF document. The member can edit the words and tick each post as posted.
import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { Check, Copy, Download, FileText, Image as ImageIcon, Pencil } from "lucide-react";
import { api, apiError, API_BASE } from "@/lib/api";
import { useAuth } from "@/context/AuthContext";
import { UsageLine } from "../components/common";
import { AiFrame, Button, Card, Chip, ErrorLine, Field, Input, Label, Loadable, Note, PageHeader, Textarea, Thinking } from "../components/ui";

const ORIGIN = API_BASE.replace(/\/api$/, "");
const short = (iso) => {
  try { return new Date(`${iso}T00:00:00+05:30`).toLocaleDateString("en-IN", { day: "numeric", month: "short", timeZone: "Asia/Kolkata" }); }
  catch { return iso; }
};

function CopyPost({ week, p }) {
  const [ok, setOk] = useState(false);
  const copy = async () => {
    try {
      await navigator.clipboard.writeText(p.text);
      setOk(true); setTimeout(() => setOk(false), 1800);
      api.post(`/li-posts/${week.id}/posts/${p.n}/copied`).catch(() => {});
    } catch { /* blocked by the browser */ }
  };
  return (
    <Button variant={ok ? "secondary" : "primary"} onClick={copy} data-testid={`lip-copy-${p.n}`}>
      {ok ? <Check className="w-4 h-4" aria-hidden /> : <Copy className="w-4 h-4" aria-hidden />}{ok ? "Copied" : "Copy post"}
    </Button>
  );
}

function Editor({ week, p, onSaved, onClose }) {
  const [f, setF] = useState({ hook: p.hook, caption: p.caption, question: p.question || "", hashtags: (p.hashtags || []).join(" ") });
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState("");
  const save = async () => {
    setBusy(true); setErr("");
    try {
      const body = { hook: f.hook, caption: f.caption, question: f.question, hashtags: f.hashtags.split(/[\s,]+/).filter(Boolean) };
      onSaved((await api.patch(`/li-posts/${week.id}/posts/${p.n}`, body)).data); onClose();
    } catch (e) { setErr(apiError(e)); } finally { setBusy(false); }
  };
  return (
    <div className="space-y-3 mt-3" data-testid={`lip-editor-${p.n}`}>
      <Field label="First line (what people see before “…more”)"><Input value={f.hook} maxLength={180} onChange={(e) => setF({ ...f, hook: e.target.value })} /></Field>
      <Field label="The post"><Textarea rows={12} value={f.caption} maxLength={1800} onChange={(e) => setF({ ...f, caption: e.target.value })} /></Field>
      <Field label="Closing question"><Input value={f.question} maxLength={200} onChange={(e) => setF({ ...f, question: e.target.value })} /></Field>
      <Field label="Hashtags" hint="3 to 5, separated by spaces."><Input value={f.hashtags} onChange={(e) => setF({ ...f, hashtags: e.target.value })} /></Field>
      <ErrorLine>{err}</ErrorLine>
      <div className="flex gap-2"><Button onClick={save} loading={busy}>Save</Button><Button variant="secondary" onClick={onClose}>Cancel</Button></div>
    </div>
  );
}

function Day({ week, p, onSaved }) {
  const [edit, setEdit] = useState(false);
  const [busy, setBusy] = useState(false);
  const toggle = async () => {
    setBusy(true);
    try { onSaved((await api.patch(`/li-posts/${week.id}/posts/${p.n}`, { posted: !p.posted })).data); } catch { /* stays */ } finally { setBusy(false); }
  };
  const img = `${ORIGIN}${p.files.image}`;
  return (
    <article className="rounded-bzcard border border-bz-line bg-bz-card overflow-hidden" data-testid={`lip-day-${p.n}`}>
      <header className="flex flex-wrap items-center justify-between gap-2 px-4 sm:px-5 pt-4">
        <div>
          <p className="text-[18px] font-bold">{p.day} <span className="text-bz-muted font-semibold text-[14px]">· {short(p.date)} · post at {p.time}</span></p>
          <div className="flex flex-wrap gap-1.5 mt-1"><Chip tone="gold">{p.label}</Chip><Chip>{p.format === "document" ? "Carousel (PDF document)" : "Image post"}</Chip></div>
        </div>
        <label className="inline-flex items-center gap-2 text-[14px] font-semibold cursor-pointer min-h-[40px]">
          <input type="checkbox" checked={!!p.posted} onChange={toggle} disabled={busy} className="w-5 h-5 accent-[rgb(29_78_216)]" data-testid={`lip-posted-${p.n}`} />
          Posted
        </label>
      </header>
      <div className="grid md:grid-cols-[280px_1fr] gap-5 p-4 sm:p-5">
        <div>
          <a href={img} target="_blank" rel="noopener noreferrer" className="block rounded-bzcard overflow-hidden border border-bz-line">
            <img src={img} alt={p.alt || `Image for ${p.day}'s post`} className="w-full aspect-[4/5] object-cover bg-bz-panel" loading="lazy" data-testid={`lip-img-${p.n}`} />
          </a>
          <div className="mt-2 flex flex-col gap-1.5">
            {p.files.pdf ? (
              <a href={`${ORIGIN}${p.files.pdf}`} className="inline-flex items-center gap-1.5 text-[14px] font-bold text-bz-gold min-h-[40px]" data-testid={`lip-pdf-${p.n}`}>
                <FileText className="w-4 h-4" aria-hidden />Download the carousel (PDF)
              </a>
            ) : (
              <a href={`${img}&download=1`} className="inline-flex items-center gap-1.5 text-[14px] font-bold text-bz-gold min-h-[40px]" data-testid={`lip-dl-${p.n}`}>
                <Download className="w-4 h-4" aria-hidden />Download the image
              </a>
            )}
          </div>
        </div>
        <div className="min-w-0">
          {edit ? <Editor week={week} p={p} onSaved={onSaved} onClose={() => setEdit(false)} /> : (
            <>
              <p className="text-[12px] font-semibold text-bz-teal">The post, ready to paste</p>
              <div className="mt-1.5 rounded-bzcard border border-bz-line bg-bz-panel p-4 text-[14.5px] leading-relaxed whitespace-pre-line max-h-[420px] overflow-y-auto" data-testid={`lip-text-${p.n}`}>
                <span className="font-bold">{p.hook}</span>{`\n\n${p.caption}`}{p.question ? `\n\n${p.question}` : ""}
                {p.hashtags?.length > 0 && <span className="block mt-3 text-[rgb(29_78_216)] font-semibold">{p.hashtags.map((t) => `#${t}`).join(" ")}</span>}
              </div>
              <div className="mt-3 flex flex-wrap gap-2">
                <CopyPost week={week} p={p} />
                <Button variant="secondary" onClick={() => setEdit(true)} data-testid={`lip-edit-${p.n}`}><Pencil className="w-4 h-4" aria-hidden />Edit</Button>
              </div>
            </>
          )}
          {p.add?.length > 0 && (
            <div className="mt-4">
              <p className="text-[13px] font-semibold">Make it yours: add from your own experience</p>
              <ul className="mt-1 space-y-1 text-[14px] list-disc pl-5">{p.add.map((a) => <li key={a}>{a}</li>)}</ul>
            </div>
          )}
          <dl className="mt-4 grid sm:grid-cols-2 gap-3 text-[13.5px]">
            {p.first_comment && <div><dt className="font-semibold">Your first comment</dt><dd className="text-bz-muted mt-0.5">{p.first_comment}</dd></div>}
            {p.alt && <div><dt className="font-semibold">Image alt text</dt><dd className="text-bz-muted mt-0.5">{p.alt}</dd></div>}
          </dl>
          <p className="mt-3 text-[13px] text-bz-muted">
            {p.format === "document"
              ? "How to post: Start a post › Add a document › upload the PDF › give it a title. Paste the text above."
              : "How to post: Start a post › Media › upload the image › add the alt text. Paste the text above."}
          </p>
        </div>
      </div>
    </article>
  );
}

function Week({ w, onSaved }) {
  const done = w.posts.filter((p) => p.posted).length;
  return (
    <div className="space-y-4" data-testid="lip-week">
      <Card>
        <div className="flex flex-wrap items-baseline justify-between gap-2">
          <Label className="mb-0">Your week, from Monday {short(w.start_date)}</Label>
          <span className="text-[13px] text-bz-muted tabular">{done} of 7 posted</span>
        </div>
        {w.theme && <p className="mt-2 text-[16px] font-semibold">{w.theme}</p>}
        <div className="mt-3 grid grid-cols-7 gap-1.5" aria-label="The week at a glance">
          {w.posts.map((p) => (
            <a key={p.n} href={`#day-${p.n}`} className={`rounded-bzbtn border p-1.5 text-center ${p.posted ? "border-[#0f7a5c] bg-[#0f7a5c]/10" : "border-bz-line"}`}>
              <span className="block text-[12px] font-bold">{p.day.slice(0, 3)}</span>
              <span className="block text-[11px] text-bz-muted truncate">{p.label.split(" ").slice(0, 2).join(" ")}</span>
            </a>
          ))}
        </div>
        <a href={`${ORIGIN}${w.zip}`} className="mt-4 inline-flex items-center gap-1.5 text-[14px] font-bold text-bz-gold min-h-[40px]" data-testid="lip-zip">
          <ImageIcon className="w-4 h-4" aria-hidden />Download all 7 images, the carousel and the texts (.zip)
        </a>
      </Card>
      {w.posts.map((p) => <div id={`day-${p.n}`} key={p.n} className="scroll-mt-20"><Day week={w} p={p} onSaved={onSaved} /></div>)}
      <Note>Post at the time shown. Reply to every comment in the first hour, and spend 10 minutes a day commenting on posts by owners in your niche. No links inside the post: LinkedIn shows those less.</Note>
    </div>
  );
}

export default function LinkedInPosts() {
  const { plan, refreshMe } = useAuth();
  const qc = useQueryClient();
  const q = useQuery({ queryKey: ["li-posts"], queryFn: async () => (await api.get("/li-posts")).data });
  const [week, setWeek] = useState(null);
  const [form, setForm] = useState(false);
  const [f, setF] = useState({ target: "", focus: "" });
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState("");
  useEffect(() => { if (q.data) { setWeek(q.data.week); setF((x) => ({ ...x, target: x.target || q.data.target || "" })); } }, [q.data]);
  const usage = plan?.limits?.li_week;
  const canRun = !usage || usage.limit == null || usage.used < usage.limit;

  const make = async () => {
    setErr(""); setBusy(true);
    try {
      const { data } = await api.post("/li-posts", f);
      setWeek(data); setForm(false); refreshMe();
      qc.invalidateQueries({ queryKey: ["li-posts"] }); qc.invalidateQueries({ queryKey: ["plan-of-action"] });
      window.scrollTo({ top: 0, behavior: "smooth" });
    } catch (e) { if (![402, 403].includes(e?.response?.status)) setErr(apiError(e)); } finally { setBusy(false); }
  };

  return (
    <div className="space-y-5">
      <PageHeader kicker="LinkedIn Posts" ai title="A week of posts that" accent="teach, not sell."
        sub="Seven ready-to-post LinkedIn posts for your niche, Monday to Sunday: each with its image, the caption, hashtags, what to add from your own experience and when to post it." />
      <Loadable q={q} what="your LinkedIn posts">
        {(d) => {
          if (busy) return <AiFrame title="LinkedIn Posts"><Thinking label="Writing your seven posts and drawing their images. About a minute." /></AiFrame>;
          if (week && !form) {
            return (
              <>
                <Week w={week} onSaved={setWeek} />
                <div className="flex flex-col sm:flex-row sm:items-center gap-3">
                  {canRun && <Button variant="secondary" onClick={() => setForm(true)} data-testid="lip-again">Write a new week</Button>}
                  <UsageLine usage={usage} what="weeks" />
                </div>
              </>
            );
          }
          return (
            <Card>
              {d.niche
                ? <p className="text-[15px]"><span className="font-semibold">Your niche: </span><span data-testid="lip-niche">{d.niche}</span> <Link to="/app/start" className="text-bz-gold font-bold text-[13.5px] ml-1">Change</Link></p>
                : <Note>Find your niche in <Link to="/app/start" className="font-bold text-bz-gold">Niche Snapshot</Link> first for posts written around it, or tell us who you want as clients below.</Note>}
              <div className="mt-4 space-y-3">
                <Field label="Who you want as clients"><Input value={f.target} maxLength={200} onChange={(e) => setF({ ...f, target: e.target.value })} placeholder="e.g. owners of mid-sized manufacturers in Pune" data-testid="lip-target" /></Field>
                <Field label="A topic for this week (optional)"><Input value={f.focus} maxLength={200} onChange={(e) => setF({ ...f, focus: e.target.value })} placeholder="e.g. cash flow, hiring, wastage" data-testid="lip-focus" /></Field>
              </div>
              <ul className="mt-4 grid sm:grid-cols-2 gap-x-4 gap-y-1 text-[13.5px] text-bz-muted">
                {(d.days || []).map((x) => <li key={x.n}><span className="font-semibold text-bz-ink">{x.day}:</span> {x.label}</li>)}
              </ul>
              <ErrorLine>{err}</ErrorLine>
              <Button variant="ai" className="w-full mt-4" onClick={make} disabled={!canRun || !(d.niche || f.target.trim())} data-testid="lip-go">Write my week of posts</Button>
              <UsageLine usage={usage} what="weeks" className="mt-2 text-center" />
              {week && <button type="button" onClick={() => setForm(false)} className="mt-1 w-full text-[14px] font-bold text-bz-muted min-h-[44px]">Back to my week</button>}
            </Card>
          );
        }}
      </Loadable>
    </div>
  );
}
