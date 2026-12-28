// /app/visuals — Visual Builder: paste text (or upload a file) to start a page; the list of pages.
// /app/visuals/:id — the page: turn any passage into a visual, change it, download it. A visual made before pages
// existed opens in its own viewer.
import { useEffect, useRef, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import { FileUp } from "lucide-react";
import { useAuth } from "@/context/AuthContext";
import { api, apiError } from "@/lib/api";
import { hdate } from "@/lib/format";
import { useVisualDoc, useVisualDocs, visualDocsApi } from "@/services/visualDocs";
import { Gate, UsageLine } from "../components/common";
import { Button, Card, ErrorCard, ErrorLine, Field, Label, Loadable, PageHeader, RowLink, SkeletonCard, Spinner, Textarea } from "../components/ui";
import { KIND_LABEL } from "../components/visuals";
import OldVisual from "../components/visuals/OldVisual";
import { uid } from "../visuals/edit";
import DocEditor from "../visuals/editor/DocEditor";
import { Thumb } from "../visuals/editor/bits";
import { loadFonts } from "../visuals/text";

const HEADER = <PageHeader kicker="Visual Builder" ai title="Turn your words" accent="into pictures."
  sub="Paste your text and pick a paragraph. You get a choice of pictures to use in your slides, reports and posts." />;
const EXAMPLE = "Owner-led businesses often stall at ₹50 crore for four reasons. Every decision waits for the owner. Data sits in notebooks, so problems show up late. Cash is stuck in stock and 90-day credit. And there is no second line of managers to take over.";

// Layouts measure words with the real fonts, so nothing is drawn before they are in.
function useFonts() {
  const [ready, setReady] = useState(false);
  useEffect(() => { let on = true; loadFonts().finally(() => on && setReady(true)); return () => { on = false; }; }, []);
  return ready;
}

function Page({ id }) {
  const q = useVisualDoc(id);
  if (q.isLoading) return <SkeletonCard lines={8} />;
  if (q.error?.response?.status === 404) return <OldVisual id={id} />;
  if (q.isError) return <ErrorCard error={q.error} onRetry={() => q.refetch()} what="this page" />;
  return <DocEditor key={id} doc={q.data} />;
}

function Home() {
  const { plan } = useAuth();
  const nav = useNavigate();
  const file = useRef(null);
  const list = useVisualDocs();
  const old = useQuery({ queryKey: ["visuals"], queryFn: async () => (await api.get("/visuals")).data });
  const [text, setText] = useState("");
  const [busy, setBusy] = useState("");
  const [err, setErr] = useState("");
  const go = async (what, fn) => {
    setErr(""); setBusy(what);
    try { nav(`/app/visuals/${(await fn()).id}`); } catch (e) { if (![402, 403].includes(e?.response?.status)) setErr(apiError(e)); setBusy(""); }
  };
  const start = (t) => go("start", () => {
    const parts = t.replace(/\r/g, "").split(/\n\s*\n+/).map((s) => s.trim()).filter(Boolean).slice(0, 300);
    const first = parts[0] || "";
    const titled = parts.length > 1 && first.length <= 80 && !/[.!?:]$/.test(first);
    return visualDocsApi.create(titled ? first.replace(/^#+ /, "") : "", (titled ? parts.slice(1) : parts).map((p) => ({ id: uid(), type: "text", text: p.slice(0, 12000) })));
  });
  return (
    <div className="space-y-5">
      {HEADER}
      <Card>
        <Field label="Your text">
          <Textarea value={text} onChange={(e) => setText(e.target.value)} maxLength={60000} className="!min-h-[170px]" placeholder="Paste notes, a report, a proposal or a post." data-testid="visual-text" />
        </Field>
        <div className="mt-3 flex flex-wrap gap-2">
          <Button loading={busy === "start"} disabled={!!busy} onClick={() => start(text)} data-testid="visual-start">{text.trim() ? "Start with this text" : "Start an empty page"}</Button>
          <Button variant="secondary" loading={busy === "file"} disabled={!!busy} onClick={() => file.current.click()} data-testid="visual-import"><FileUp className="w-4 h-4" aria-hidden /> Upload a file</Button>
          {!text && <Button variant="link" className="px-2" onClick={() => setText(EXAMPLE)} data-testid="visual-example">Try an example</Button>}
          <input ref={file} type="file" hidden accept=".pdf,.docx,.txt,.md" data-testid="visual-file" onChange={(e) => { const f = e.target.files[0]; e.target.value = ""; if (f) go("file", () => visualDocsApi.importFile(f)); }} />
        </div>
        <ErrorLine>{err}</ErrorLine>
        <UsageLine usage={plan?.limits?.visuals} what="visuals" className="mt-3" />
      </Card>
      <Loadable q={list} what="your pages">
        {(d) => (d.items || []).length > 0 && (
          <section>
            <Label>Your pages</Label>
            <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
              {d.items.map((x) => (x.cover
                ? <Thumb key={x.id} visual={x.cover} brand={d.brand} label={`${x.title || x.cover.data.title || "Untitled page"} · ${hdate(x.updated_at)}`} onClick={() => nav(`/app/visuals/${x.id}`)} testid={`page-${x.id}`} />
                : <Link key={x.id} to={`/app/visuals/${x.id}`} data-testid={`page-${x.id}`} className="block rounded-bzcard border border-bz-line bg-bz-card p-4 min-h-[110px] hover:border-bz-gold"><span className="block font-display text-[19px] leading-snug">{x.title || "Untitled page"}</span><span className="block mt-1 text-[13px] text-bz-muted">No visuals yet · {hdate(x.updated_at)}</span></Link>))}
            </div>
          </section>
        )}
      </Loadable>
      {(old.data?.items || []).length > 0 && (
        <Card>
          <Label>Made earlier</Label>
          {old.data.items.map((v) => <RowLink key={v.id} to={`/app/visuals/${v.id}`} title={v.title} sub={`${KIND_LABEL[v.kind]} · ${hdate(v.updated_at || v.at)}`} testid={`visual-${v.id}`} />)}
        </Card>
      )}
    </div>
  );
}

export default function Visuals() {
  const { id } = useParams();
  const ready = useFonts();
  return <Gate feature="visuals" header={HEADER}>{!ready ? <Spinner /> : id ? <Page id={id} /> : <Home />}</Gate>;
}
