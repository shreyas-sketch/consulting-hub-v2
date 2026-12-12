// /app/brief and /app/brief/:id — Meeting Brief: company in, one-page brief out, written through the member's niche:
// 1 what kind of client this is, 2 questions to ask, 3 strengths and weaknesses seen through the niche, 4 where you fit
// (and how to close). Background under it: with a website, what the business does, who it sells to and its niche,
// read from its own pages; news with real links, likely problems, an opening line. Past briefs listed under the form.
import { Link } from "react-router-dom";
import { useEffect, useState } from "react";
import { useNavigate, useParams, useSearchParams } from "react-router-dom";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { ExternalLink } from "lucide-react";
import { api, apiError } from "@/lib/api";
import { useAuth } from "@/context/AuthContext";
import { hdate } from "@/lib/format";
import { BackLink, UsageLine } from "../components/common";
import { AiFrame, Button, Card, Chip, ErrorLine, Field, Input, Label, Loadable, PageHeader, RowLink, Step, Thinking } from "../components/ui";

// A brief made without news can look again, free, a few times (a failed search shouldn't stay in it for good).
function NewsAgain({ b, onNews }) {
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState("");
  if (b.test || b.news?.length || !(b.news_tries_left > 0)) return null;
  const go = async () => {
    setBusy(true); setErr("");
    try {
      const { data } = await api.post(`/briefs/${b.id}/news`, {}, { _noAiRetry: true });
      onNews(data);
      if (!data.news?.length) setErr(data.live_news ? "Still no news worth flagging for this company." : "Still no recent news found. Search the company yourself before the meeting.");
    } catch (e) { setErr(apiError(e)); } finally { setBusy(false); }
  };
  return (
    <div className="mt-2 no-print">
      <Button variant="small" onClick={go} loading={busy} data-testid="brief-news-again">Look for news again</Button>
      <span className="text-[12px] text-bz-muted ml-2">Free. {b.news_tries_left} {b.news_tries_left === 1 ? "try" : "tries"} left.</span>
      <ErrorLine>{err}</ErrorLine>
    </div>
  );
}

// "From their website": written from the company's own pages, which the hub reads whenever a website is given.
function SiteSummary({ site }) {
  if (!site?.summary) return null;
  const host = (site.url || "").replace(/^https?:\/\//, "");
  return (
    <section className="mt-5 rounded-bzcard border border-bz-line bg-bz-panel p-4" data-testid="brief-site">
      <div className="flex flex-wrap items-baseline justify-between gap-2">
        <p className="text-[12px] font-semibold text-bz-teal">From their website</p>
        <a href={site.url} target="_blank" rel="noopener noreferrer" className="text-[12.5px] font-semibold text-bz-teal inline-flex items-center gap-1 hover:underline">
          {host}<ExternalLink className="w-3 h-3" aria-hidden />
        </a>
      </div>
      {site.niche && <p className="mt-2 text-[15px]"><span className="font-semibold">Their niche: </span>{site.niche}</p>}
      <p className="mt-2 text-[15px] leading-relaxed" data-testid="brief-site-summary">{site.summary}</p>
      <div className="mt-4 grid gap-4 sm:grid-cols-2">
        {site.offerings?.length > 0 && (
          <div>
            <p className="text-[13px] font-semibold mb-1.5">What they sell</p>
            <ul className="space-y-1 text-[14.5px] list-disc pl-5">{site.offerings.map((o) => <li key={o}>{o}</li>)}</ul>
          </div>
        )}
        {site.audiences?.length > 0 && (
          <div>
            <p className="text-[13px] font-semibold mb-1.5">Who they sell to</p>
            <ul className="space-y-2 text-[14.5px]">
              {site.audiences.map((a) => <li key={a.who}><span className="font-semibold">{a.who}</span>{a.why && <span className="block text-[13px] text-bz-muted">{a.why}</span>}</li>)}
            </ul>
          </div>
        )}
      </div>
      <p className="text-[12px] text-bz-muted mt-3">
        {site.test ? "Test mode: a sample, not read from the real site." : `Read from ${site.pages?.length || 1} page${(site.pages?.length || 1) === 1 ? "" : "s"} of their website when this brief was made.`}
      </p>
    </section>
  );
}

function Part({ n, title, children, testid }) {
  return (
    <section className="mt-6" data-testid={testid}>
      <h2 className="text-[17px] font-bold"><span className="text-bz-gold mr-2">{n}</span>{title}</h2>
      <div className="mt-2">{children}</div>
    </section>
  );
}

function Points({ title, items, tone }) {
  return (
    <div className="rounded-bzcard border border-bz-line bg-bz-panel p-3.5">
      <p className={`text-[13px] font-semibold ${tone}`}>{title}</p>
      <ul className="mt-2 space-y-2.5">
        {items.map((x) => <li key={x.point}><p className="text-[15px] font-semibold">{x.point}</p>{x.why && <p className="text-[13.5px] text-bz-muted">{x.why}</p>}</li>)}
      </ul>
    </div>
  );
}

// The event's four parts, through the member's niche (briefs made before them don't have these).
function FourParts({ b }) {
  if (!b.client) return null;
  return (
    <>
      {b.niche && <p className="mt-4 text-[13px] text-bz-muted">Seen through your niche: <span className="font-semibold text-bz-ink">{b.niche}</span></p>}
      <Part n="1" title="What kind of client this is" testid="brief-client">
        <p className="text-[16px] font-semibold">{b.client.kind}</p>
        {b.client.detail && <p className="text-[15px] mt-1 leading-relaxed">{b.client.detail}</p>}
      </Part>
      <Part n="2" title="Questions to ask in the meeting" testid="brief-questions">
        <ol className="space-y-1.5 text-[15px] list-decimal pl-5">{b.questions.map((q) => <li key={q}>{q}</li>)}</ol>
      </Part>
      <Part n="3" title="Strengths and weaknesses, through your niche" testid="brief-swot">
        <div className="grid sm:grid-cols-2 gap-3">
          <Points title="Strengths" items={b.swot?.strengths || []} tone="text-[#0f7a5c]" />
          <Points title="Weaknesses" items={b.swot?.weaknesses || []} tone="text-[#b4541a]" />
        </div>
      </Part>
      <Part n="4" title="Where you fit, and how to close" testid="brief-fit">
        <div className="rounded-bzcard border border-bz-gold/60 bg-bz-panel p-4 space-y-2.5 text-[15px]">
          <p>{b.fit.where}</p>
          {b.fit.problem && <p><span className="font-semibold">Lead with: </span>{b.fit.problem}</p>}
          {b.fit.angle && <p><span className="font-semibold">Offer first: </span>{b.fit.angle}</p>}
          {b.fit.close && <p><span className="font-semibold">To close: </span>{b.fit.close}</p>}
        </div>
      </Part>
      <p className="mt-7 text-[12px] font-semibold text-bz-muted uppercase tracking-wide">Background</p>
    </>
  );
}

export function BriefBody({ b: initial }) {
  const [b, setB] = useState(initial);
  useEffect(() => { setB(initial); }, [initial]);
  return (
    <AiFrame title="Meeting Brief" right={<span className="text-[12px] text-bz-muted">{hdate(b.at)}</span>} className="print-plain">
      <p className="text-[24px] font-display font-[500] tracking-[-0.01em] leading-tight">{b.input.company}</p>
      {(b.input.meeting_with || b.input.purpose) && <p className="text-[14px] text-bz-muted mt-1">{[b.input.meeting_with && `Meeting: ${b.input.meeting_with}`, b.input.purpose].filter(Boolean).join(" · ")}</p>}
      <p className="text-[15px] mt-3 leading-relaxed">{b.about}</p>
      <FourParts b={b} />
      <SiteSummary site={b.site} />

      <div className="mt-5">
        <p className="text-[12px] font-semibold text-bz-teal mb-2">Recent news</p>
        {b.news?.length ? (
          <ul className="space-y-3">
            {b.news.map((n) => (
              <li key={n.url} className="rounded-bzcard border border-bz-line bg-bz-panel p-3">
                <a href={n.url} target="_blank" rel="noopener noreferrer" className="font-bold text-[15px] hover:text-bz-teal inline-flex gap-1.5 items-start">
                  {n.title}<ExternalLink className="w-3.5 h-3.5 mt-1 shrink-0 text-bz-teal" aria-hidden />
                </a>
                <p className="text-[12px] text-bz-muted mt-0.5">{n.source}{n.published ? ` · ${n.published}` : ""}</p>
                {n.why && <p className="text-[14px] mt-1.5">{n.why}</p>}
              </li>
            ))}
          </ul>
        ) : <p className="text-[14px] text-bz-muted">{b.live_news ? "No news worth flagging." : "Made without live news. Search the company before the meeting."}</p>}
        <NewsAgain b={b} onNews={setB} />
        {b.test && <p className="text-[12px] text-bz-muted mt-2">Test mode: these are sample links, not real news.</p>}
      </div>

      <div className="mt-5">
        <p className="text-[12px] font-semibold text-bz-teal mb-2">Likely problems</p>
        <div className="space-y-3">{b.problems.map((p, i) => <Step key={p.problem} n={i + 1} ai title={p.problem}>{p.why}</Step>)}</div>
      </div>

      {!b.client && (
        <div className="mt-5">
          <p className="text-[12px] font-semibold text-bz-teal mb-2">Questions to ask</p>
          <ol className="space-y-1.5 text-[15px] list-decimal pl-5">{b.questions.map((q) => <li key={q}>{q}</li>)}</ol>
        </div>
      )}

      {b.opening && (
        <div className="mt-5 rounded-bzcard border border-bz-line bg-bz-panel p-3.5">
          <p className="text-[12px] font-semibold text-bz-teal mb-1">Opening line</p>
          <p className="text-[15px] italic">“{b.opening}”</p>
        </div>
      )}
    </AiFrame>
  );
}

export function BriefView() {
  const { id } = useParams();
  const q = useQuery({ queryKey: ["brief", id], queryFn: async () => (await api.get(`/briefs/${id}`)).data });
  return (
    <div className="space-y-4">
      <BackLink to="/app/brief">All briefs</BackLink>
      <Loadable q={q} what="this brief" lines={8}>{(b) => <BriefBody b={b} />}</Loadable>
      <Button variant="secondary" className="no-print" onClick={() => window.print()}>Print or save as PDF</Button>
    </div>
  );
}

export default function Brief() {
  const { plan, refreshMe } = useAuth();
  const qc = useQueryClient();
  const nav = useNavigate();
  const list = useQuery({ queryKey: ["briefs"], queryFn: async () => (await api.get("/briefs")).data });
  const [params] = useSearchParams();
  const [f, setF] = useState({ company: (params.get("company") || "").slice(0, 120), website: "", meeting_with: "", purpose: "" });
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState("");
  const usage = plan?.limits?.brief;
  const canRun = !usage || usage.limit == null || usage.used < usage.limit;

  const run = async (e) => {
    e.preventDefault();
    if (f.company.trim().length < 2) { setErr("Type the company's name."); return; }
    setErr(""); setBusy(true);
    try {
      const { data } = await api.post("/briefs", f);
      qc.setQueryData(["brief", data.id], data);
      qc.invalidateQueries({ queryKey: ["briefs"] }); qc.invalidateQueries({ queryKey: ["file"] }); refreshMe();
      nav(`/app/brief/${data.id}`);
    } catch (e2) { if (![402, 403].includes(e2?.response?.status)) setErr(apiError(e2)); } finally { setBusy(false); }
  };
  return (
    <div className="space-y-5">
      <PageHeader kicker="Meeting Brief" ai title="Walk into any meeting" accent="already prepared."
        sub="Type a company you could work with. In about a minute, seen through your niche: what kind of client it is, the questions to ask, its strengths and weaknesses, and where you fit so you can close." />
      {busy ? <AiFrame title="Meeting Brief"><Thinking label={f.website.trim() ? `Reading ${f.company}'s website and the news on them` : `Reading the news on ${f.company}`} /></AiFrame> : (
        <Card>
          <form onSubmit={run} noValidate className="space-y-3">
            {list.data && (list.data.niche
              ? <p className="text-[14px]"><span className="text-bz-muted">Your niche: </span><span className="font-semibold" data-testid="brief-niche">{list.data.niche}</span></p>
              : <p className="text-[13.5px] text-bz-muted">Find your niche in <Link to="/app/start" className="font-bold text-bz-gold">Niche Snapshot</Link> first: the brief is written through it.</p>)}
            <Field label="Company"><Input value={f.company} onChange={(e) => setF({ ...f, company: e.target.value })} placeholder="e.g. Haldiram's" maxLength={120} data-testid="brief-company" /></Field>
            <div className="grid gap-3 sm:grid-cols-2">
              <Field label="Website (optional)" hint="We read it and sum up what they do, who they sell to and their niche."><Input value={f.website} onChange={(e) => setF({ ...f, website: e.target.value })} placeholder="haldirams.com" maxLength={200} inputMode="url" autoCapitalize="none" data-testid="brief-website" /></Field>
              <Field label="Who you're meeting (optional)"><Input value={f.meeting_with} onChange={(e) => setF({ ...f, meeting_with: e.target.value })} placeholder="e.g. Head of Operations" maxLength={120} /></Field>
            </div>
            <Field label="What the meeting is about (optional)"><Input value={f.purpose} onChange={(e) => setF({ ...f, purpose: e.target.value })} placeholder="e.g. First conversation about their supply chain" maxLength={300} /></Field>
            <ErrorLine>{err}</ErrorLine>
            <Button type="submit" variant="ai" className="w-full" disabled={!canRun} data-testid="brief-run">Make my brief</Button>
            <UsageLine usage={usage} what="briefs" className="text-center" />
          </form>
        </Card>
      )}
      <Loadable q={list} what="your briefs">
        {(d) => (d.items || []).length ? (
          <Card>
            <Label>Your briefs</Label>
            {d.items.map((b) => <RowLink key={b.id} to={`/app/brief/${b.id}`} title={b.company} sub={hdate(b.at)} testid={`brief-${b.id}`} right={<Chip tone="teal">Open</Chip>} />)}
          </Card>
        ) : null}
      </Loadable>
    </div>
  );
}
