// Coach area (/coach): a coach logs in with the mobile number Admin added and sees only their own attendees.
//   /coach        their attendees: questionnaire, tools used, the two calls, X-Ray; filters to chase people
//   /coach/:id    one attendee: questionnaire (and PDF), call ticks, X-Ray (AI, and PDF), results, activity
// Admin can open it too (from Admin › Coaches › "See their list", ?coach=<id>), and sees any attendee.
import { useMemo, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { Link, Navigate, Route, Routes, useLocation, useNavigate, useParams, useSearchParams } from "react-router-dom";
import { ArrowLeft, Download, LogOut, Phone } from "lucide-react";
import { useAuth } from "@/context/AuthContext";
import { api, apiError, API_BASE, errCode } from "@/lib/api";
import { PlanBody } from "../pages/PlanOfAction";
import { ago, hdate, inr } from "@/lib/format";
import { pdfUrl, useAttendee, useCallTick, useEditReport, useMakeXray, useMyAttendees, useReport, useRewriteReport, useShareReport } from "@/services/coaching";
import Logo from "../components/Logo";
import { AiFrame, Button, Card, Chip, ErrorCard, ErrorLine, Input, Label, Note, Segmented, Skeleton, Spinner, Stat, Textarea, Thinking } from "../components/ui";
import { dt, Table } from "../admin/shared";

const Q_STATUS = { not_started: ["Not started", "muted"], in_progress: ["In progress", "muted"], submitted: ["Sent", "gold"] };
const CALLS = [
  { kind: "debrief", label: "Debrief call", sub: "Before the event: walk them through their Consulting Direction Report." },
  { kind: "followup", label: "Follow-up call", sub: "After the event." },
];

function QChip({ status }) {
  const [label, tone] = Q_STATUS[status] || [status, "muted"];
  return <Chip tone={tone}>{label}</Chip>;
}

// primary: the gold button, for the PDF a coach shares with the attendee (the Consulting Direction Report)
function DownloadLink({ href, children, testid, primary = false, small = false }) {
  const look = primary ? "bg-bz-gold text-bz-on-accent border border-bz-gold hover:bg-bz-gold-light" : "border border-bz-line-strong bg-bz-card text-bz-ink hover:border-bz-gold";
  return (
    <a href={href} className={`inline-flex items-center justify-center gap-2 ${small ? "min-h-[36px] px-3 text-[13px]" : "min-h-[44px] px-4 text-[14px]"} rounded-bzbtn font-semibold ${look}`} data-testid={testid}>
      <Download className="w-4 h-4" aria-hidden /> {children}
    </a>
  );
}

// ------------------------------------------------------------------------------------------------- the list ----
const FILTERS = [
  { value: "all", label: "All" },
  { value: "plan", label: "Made a Plan of Action" },
  { value: "no_q", label: "Questionnaire not sent" },
  { value: "debrief", label: "Debrief to do" },
  { value: "followup", label: "Follow-up to do" },
];

function List() {
  const nav = useNavigate();
  const [params] = useSearchParams();
  const coachId = params.get("coach") || undefined;
  const q = useMyAttendees(coachId);
  const [filter, setFilter] = useState("all");
  const [search, setSearch] = useState("");
  const items = useMemo(() => q.data?.items || [], [q.data]);
  const shown = useMemo(() => {
    const s = search.trim().toLowerCase();
    return items.filter((x) => {
      if (filter === "plan" && !x.plan_at) return false;
      if (filter === "no_q" && x.questionnaire === "submitted") return false;
      if (filter === "debrief" && x.calls.debrief) return false;
      if (filter === "followup" && x.calls.followup) return false;
      return !s || (x.name || "").toLowerCase().includes(s) || (x.phone || "").includes(s.replace(/\s/g, ""));
    });
  }, [items, filter, search]);

  if (q.isLoading) return <Card><Skeleton lines={6} /></Card>;
  if (q.isError) return <ErrorCard error={q.error} onRetry={q.refetch} what="your attendees" />;
  const count = (fn) => items.filter(fn).length;
  const suffix = coachId ? `?coach=${coachId}` : "";
  return (
    <div className="space-y-5" data-testid="coach-list">
      <div>
        <h1 className="font-display text-[30px] sm:text-[34px] leading-[1.1] font-[450]">{q.data.coach?.name ? `${q.data.coach.name}'s attendees` : "Attendees"}</h1>
        <Note className="mt-1 text-[14px]">Tap an attendee to share their Consulting Direction Report, see their answers and activity, tick your calls, and make their X-Ray.</Note>
      </div>
      <div className="grid grid-cols-2 sm:grid-cols-4 gap-4">
        <Stat label="Attendees" value={items.length} />
        <Stat label="Questionnaire sent" value={count((x) => x.questionnaire === "submitted")} />
        <Stat label="Debrief calls done" value={count((x) => x.calls.debrief)} />
        <Stat label="Follow-up calls done" value={count((x) => x.calls.followup)} />
      </div>
      <Card className="space-y-3">
        <div className="flex flex-col lg:flex-row gap-3 lg:items-center">
          <Segmented options={FILTERS} value={filter} onChange={setFilter} label="Show" testid="coach-filter" />
          <Input value={search} onChange={(e) => setSearch(e.target.value)} placeholder="Search name or mobile" className="lg:max-w-xs lg:ml-auto" data-testid="coach-search" />
        </div>
        <Table rows={shown} onRow={(x) => nav(`/coach/${x.id}${suffix}`)}
          empty={items.length ? "Nobody here. Try another filter." : "No attendees yet. The team assigns them to you."} cols={[
            { key: "name", label: "Attendee", render: (x) => (
              <span className="block" data-testid={`coach-row-${x.id}`}>
                <span className="font-semibold">{x.name || "No name"}</span>
                <span className="block text-[12.5px] text-bz-muted">{x.phone}</span>
              </span>
            ) },
            { key: "questionnaire", label: "Questionnaire", render: (x) => <QChip status={x.questionnaire} /> },
            { key: "tools", label: "Tools used", render: (x) => `${x.tools_used.length} of ${x.tools_total}` },
            { key: "plan", label: "Plan of Action", render: (x) => (x.plan_at ? <Chip tone="gold">{hdate(x.plan_at)}</Chip> : "—") },
            { key: "debrief", label: "Debrief", render: (x) => (x.calls.debrief ? <Chip tone="gold">Done</Chip> : "—") },
            { key: "followup", label: "Follow-up", render: (x) => (x.calls.followup ? <Chip tone="gold">Done</Chip> : "—") },
            { key: "report", label: "Report", render: (x) => (x.report === "shared" ? <Chip tone="gold">Shared</Chip> : x.report === "ready" ? "Ready" : "—") },
            { key: "xray", label: "X-Ray", render: (x) => (x.xray_at ? hdate(x.xray_at) : "—") },
            { key: "last", label: "Last active", render: (x) => (x.last_active ? ago(x.last_active) : "—") },
          ]} />
      </Card>
    </div>
  );
}

// ------------------------------------------------------------------------------------------- one attendee ----
function Calls({ id, calls }) {
  const tick = useCallTick(id);
  return (
    <Card className="space-y-3">
      <Label>Your calls</Label>
      {CALLS.map((c) => {
        const done = calls?.[c.kind];
        return (
          <div key={c.kind} className="flex items-center justify-between gap-3 py-1">
            <div className="min-w-0">
              <p className="font-semibold text-[15px]">{c.label}</p>
              <p className="text-[13px] text-bz-muted">{done ? `Done ${dt(done)}` : c.sub}</p>
            </div>
            {done
              ? <Button variant="small" onClick={() => tick.mutate({ kind: c.kind, done: false })} disabled={tick.isPending} data-testid={`call-undo-${c.kind}`}>Undo</Button>
              : <Button variant="secondary" onClick={() => tick.mutate({ kind: c.kind, done: true })} disabled={tick.isPending} data-testid={`call-done-${c.kind}`}>Mark done</Button>}
          </div>
        );
      })}
      {tick.isError && <ErrorLine>{apiError(tick.error)}</ErrorLine>}
    </Card>
  );
}

function Bullets({ items }) {
  if (!items?.length) return null;
  return <ul className="list-disc pl-5 space-y-1 text-[15px]">{items.map((x, i) => <li key={i}>{x}</li>)}</ul>;
}

function XRay({ id, xray, name }) {
  const make = useMakeXray(id);
  const r = xray?.report;
  const busy = make.isPending;
  const action = (
    <Button variant={r ? "secondary" : "ai"} onClick={() => make.mutate()} loading={busy} data-testid="xray-make">
      {r ? "Make a new X-Ray" : "Make X-Ray"}
    </Button>
  );
  return (
    <AiFrame title="X-Ray" right={r ? <DownloadLink href={pdfUrl.xray(id)} testid="xray-pdf">X-Ray PDF</DownloadLink> : null}>
      {!r && !busy && (
        <div className="space-y-3">
          <p className="text-[15px]">A detailed report on {name || "this attendee"} for your follow-up call: where they are, what they built, what is still missing and what they miss without the program. Written by AI from their own answers and activity.</p>
          {action}
        </div>
      )}
      {busy && <Thinking label="Writing the X-Ray. This can take up to a minute." />}
      {make.isError && <ErrorLine>{errCode(make.error) === "xray_wait" ? apiError(make.error) : apiError(make.error, "The X-Ray couldn't be made. Try again.")}</ErrorLine>}
      {r && !busy && (
        <div className="space-y-4" data-testid="xray-report">
          <p className="text-[13px] text-bz-muted">Made {dt(xray.at)}. Check it before the call.</p>
          <p className="font-display text-[22px] leading-snug font-[500]">{r.headline}</p>
          <div><Label>Where they are</Label><p className="text-[15px] leading-relaxed">{r.where_they_are}</p></div>
          <div className="grid gap-4 md:grid-cols-2">
            <div><Label>What they built</Label><Bullets items={r.what_they_built} /></div>
            <div><Label>Still missing</Label><Bullets items={r.still_missing} /></div>
          </div>
          <div>
            <Label>What they miss without the program</Label>
            <ul className="space-y-2 text-[15px]">
              {(r.what_they_will_miss || []).map((m, i) => <li key={i}><b>{m.item}</b>{m.why_it_matters ? `: ${m.why_it_matters}` : ""}</li>)}
            </ul>
          </div>
          {r.their_blocker?.blocker && (
            <div className="rounded-bzcard bg-bz-gold-tint p-3">
              <p className="text-[13px] text-bz-muted">What has stopped them</p>
              <p className="font-semibold">{r.their_blocker.blocker}</p>
              {r.their_blocker.answer && <p className="text-[15px] mt-1">{r.their_blocker.answer}</p>}
            </div>
          )}
          <div><Label>Open the call with</Label><p className="text-[15px] leading-relaxed">{r.call_opening}</p></div>
          <div><Label>Talking points</Label><Bullets items={r.talking_points} /></div>
          {r.next_step && <div><Label>Ask for</Label><p className="text-[15px] font-semibold">{r.next_step}</p></div>}
          {action}
        </div>
      )}
    </AiFrame>
  );
}

// --------------------------------------------------------------------------- Consulting Direction Report ----
// The 4-page PDF the coach shares before the event: the area their experience points to, who they could work with,
// what that work is worth. AI writes the short personal lines; fees and counts come from Admin's settings.
const asText = (f) => (f.list ? (f.value || []).join("\n") : f.value || "");

function ReportEditor({ id, r }) {
  const edit = useEditReport(id);
  const [draft, setDraft] = useState({});
  const changed = Object.keys(draft).length > 0;
  const save = () => edit.mutate({ edits: draft }, { onSuccess: () => setDraft({}) });
  return (
    <div className="space-y-4" data-testid="report-editor">
      <Note>Correct anything the AI got wrong. The fees, the event details and the order are fixed. One line per item in the lists.</Note>
      {r.fields.map((f) => {
        const v = draft[f.field] ?? asText(f);
        return (
          <div key={f.field} className="space-y-1">
            <div className="flex items-baseline justify-between gap-3 flex-wrap">
              <label htmlFor={`rf-${f.field}`} className="text-[14px] font-semibold">{f.label}</label>
              <span className="text-[12.5px] text-bz-muted">
                {f.standard && "Standard text used"}{f.edited && "Edited by you"}
              </span>
            </div>
            <Textarea id={`rf-${f.field}`} rows={f.list ? 4 : f.field === "coach_note" ? 5 : 2} value={v} maxLength={f.field === "coach_note" ? 600 : 400}
              onChange={(e) => setDraft({ ...draft, [f.field]: e.target.value })} data-testid={`report-field-${f.field}`} />
            {f.edited && (
              <button type="button" className="text-[13px] font-semibold text-bz-gold" onClick={() => edit.mutate({ edits: { [f.field]: null } })}>
                Go back to the written text
              </button>
            )}
          </div>
        );
      })}
      <div className="flex items-center gap-3 flex-wrap">
        <Button onClick={save} loading={edit.isPending} disabled={!changed} data-testid="report-save">Save changes</Button>
        {changed && <Button variant="small" onClick={() => setDraft({})}>Discard</Button>}
      </div>
      {edit.isError && <ErrorLine>{apiError(edit.error)}</ErrorLine>}
    </div>
  );
}

function Report({ id, sent }) {
  const q = useReport(id, sent);
  const rewrite = useRewriteReport(id);
  const share = useShareReport(id);
  const [open, setOpen] = useState(false);
  const [keep, setKeep] = useState(true);
  const r = q.data;
  const edited = r?.fields.some((f) => f.edited);
  return (
    <AiFrame title="Consulting Direction Report" right={r ? <DownloadLink primary href={pdfUrl.report(id)} testid="report-pdf">Download the report (PDF)</DownloadLink> : null}>
      {!sent && <Note>Made from their questionnaire as soon as they send it. Not sent yet.</Note>}
      {sent && q.isLoading && <Thinking label="Writing their report. This can take up to a minute." />}
      {sent && q.isError && <ErrorLine>{apiError(q.error, "The report couldn't be opened. Try again.")}</ErrorLine>}
      {r && (
        <div className="space-y-4" data-testid="report">
          <p className="text-[13px] text-bz-muted">
            {r.source === "ai" ? "Written by AI" : "Standard text (AI isn't connected)"} {dt(r.at)} · version {r.version}
            {r.source === "ai" && r.standard_count > 0 && ` · standard text in ${r.standard_count} place${r.standard_count > 1 ? "s" : ""}`}
            {r.shared_at && <> · <Chip tone="gold">Shared {dt(r.shared_at)}</Chip></>}
          </p>
          {r.flags.map((x) => <p key={x} className="rounded-bzcard bg-bz-gold-tint p-3 text-[14px]">{x}</p>)}
          {r.overflow && <ErrorLine>Some text runs past its page ({r.pages} pages instead of 4). Shorten the longest parts.</ErrorLine>}
          <div>
            <Label>The area</Label>
            <p className="font-display text-[20px] leading-snug font-[500]">{r.preview.area}</p>
          </div>
          <div className="grid gap-4 md:grid-cols-2">
            <div><Label>Who they could work with</Label><p className="text-[15px]">{r.preview.clients}</p></div>
            <div><Label>What they could charge</Label><p className="text-[15px] font-semibold">{r.preview.fees} a month, per client</p>
              <p className="text-[13px] text-bz-muted">{r.preview.clients_line}</p></div>
          </div>
          <div className="flex items-center gap-3 flex-wrap">
            {r.shared_at
              ? <Button variant="small" onClick={() => share.mutate({ shared: false })} loading={share.isPending} data-testid="report-unshare">Undo shared</Button>
              : <Button variant="secondary" onClick={() => share.mutate({ shared: true })} loading={share.isPending} data-testid="report-shared">Mark as shared</Button>}
            <Button variant="small" onClick={() => setOpen(!open)} data-testid="report-edit-toggle">{open ? "Close the editor" : "Check and edit the written parts"}</Button>
          </div>
          <Note>Download the PDF, send it to them on WhatsApp or email, then mark it as shared. Walk them through it on your debrief call.</Note>
          {open && <ReportEditor key={r.version} id={id} r={r} />}
          <div className="flex items-center gap-3 flex-wrap border-t border-bz-line pt-3">
            <Button variant="small" onClick={() => rewrite.mutate({ keep_edits: keep })} loading={rewrite.isPending} data-testid="report-rewrite">Write it again</Button>
            {edited && (
              <label className="inline-flex items-center gap-2 text-[13px] text-bz-muted">
                <input type="checkbox" checked={keep} onChange={(e) => setKeep(e.target.checked)} /> Keep my edits
              </label>
            )}
          </div>
          {rewrite.isError && <ErrorLine>{apiError(rewrite.error)}</ErrorLine>}
          {share.isError && <ErrorLine>{apiError(share.error)}</ErrorLine>}
        </div>
      )}
    </AiFrame>
  );
}

// The main download here is the Consulting Direction Report made from these answers (the PDF to share); the plain
// list of answers is a second, smaller link for the coach only.
function Questionnaire({ q, id }) {
  const sent = q.status === "submitted";
  return (
    <Card className="space-y-3">
      <div className="flex items-center justify-between gap-3 flex-wrap">
        <Label className="mb-0">Questionnaire <QChip status={q.status} /></Label>
        {sent && <DownloadLink primary href={pdfUrl.report(id)} testid="questionnaire-report-pdf">Download the Consulting Direction Report (PDF)</DownloadLink>}
      </div>
      {sent && (
        <div className="flex items-center gap-3 flex-wrap">
          <DownloadLink small href={pdfUrl.questionnaire(id)} testid="questionnaire-pdf">Just the answers (PDF, for you)</DownloadLink>
          <Note>The answers list is for you only. Share the Consulting Direction Report with them.</Note>
        </div>
      )}
      {q.status === "not_started" ? <Note>Not answered yet.</Note> : (
        <>
          {q.blocker && (
            <div className="rounded-bzcard bg-bz-gold-tint p-3">
              <p className="text-[13px] text-bz-muted">What has stopped them so far (your opening point)</p>
              <p className="font-semibold text-[16px]">{q.blocker}</p>
            </div>
          )}
          <dl className="divide-y divide-bz-line text-[15px]">
            {q.questions.map((x) => (
              <div key={x.key} className="py-2 grid gap-0.5 sm:grid-cols-[minmax(0,1fr)_minmax(0,1.2fr)] sm:gap-4">
                <dt className="text-bz-muted text-[14px]">{x.n}. {x.title}</dt>
                <dd className="font-semibold break-words">{Array.isArray(x.answer) ? x.answer.join(" · ") : x.answer || "—"}</dd>
              </div>
            ))}
          </dl>
        </>
      )}
    </Card>
  );
}

function Results({ r }) {
  const rows = [];
  if (r.readiness) rows.push(["Readiness Score", `${r.readiness.total}/60 · ${r.readiness.band}`]);
  const niche = r.niche;
  if (niche) rows.push(["Niche", niche.title || niche.niche]);
  if (niche?.value_prop) rows.push(["Niche line", niche.value_prop]);
  if (r.goal) rows.push(["Goal Map", `${inr(r.goal.monthly_goal_inr)} a month at ${inr(r.goal.fee_inr)} per client = ${r.goal.clients_per_month} clients a month`]);
  (r.cases || []).forEach((c) => rows.push([`Case: ${c.title}`, `${c.overall}/10`]));
  if (r.linkedin?.score != null) rows.push([r.linkedin.label || "LinkedIn", `${r.linkedin.score}/100`]);
  (r.briefs || []).forEach((b) => rows.push(["Meeting Brief", b.input?.company || "—"]));
  return (
    <Card className="space-y-2">
      <Label>What they made</Label>
      {rows.length ? (
        <dl className="divide-y divide-bz-line text-[15px]">
          {rows.map(([k, v], i) => (
            <div key={i} className="py-2 grid gap-0.5 sm:grid-cols-[minmax(0,1fr)_minmax(0,1.6fr)] sm:gap-4">
              <dt className="text-bz-muted text-[14px]">{k}</dt><dd className="font-semibold break-words">{v}</dd>
            </div>
          ))}
        </dl>
      ) : <Note>Nothing made on the Desk yet.</Note>}
    </Card>
  );
}

function Activity({ items }) {
  return (
    <Card className="space-y-2">
      <Label>Activity</Label>
      {items.length ? (
        <ol className="divide-y divide-bz-line text-[14.5px] max-h-[520px] overflow-y-auto" data-testid="coach-activity">
          {items.map((a, i) => (
            <li key={i} className="py-2 flex justify-between gap-3">
              <span>{a.text}</span><span className="text-bz-muted text-[13px] whitespace-nowrap">{dt(a.at)}</span>
            </li>
          ))}
        </ol>
      ) : <Note>No activity yet.</Note>}
    </Card>
  );
}

// The attendee's Plan of Action (made by them on the Desk), to read before the call.
function CoachPlan({ id }) {
  const q = useQuery({ queryKey: ["coach-poa", id], queryFn: async () => (await api.get(`/coach/attendees/${id}/plan-of-action`)).data });
  if (q.isLoading || q.isError) return null;
  const p = q.data?.plan;
  if (!p) return <Card data-testid="coach-poa-none"><Label>Plan of Action</Label><p className="text-[14.5px] text-bz-muted">Not made yet.</p></Card>;
  return <div data-testid="coach-poa"><PlanBody p={p} pdfHref={`${API_BASE.replace(/\/api$/, "")}${p.pdf}`} /></div>;
}

function Attendee() {
  const { id } = useParams();
  const { search } = useLocation();
  const q = useAttendee(id);
  if (q.isLoading) return <Card><Skeleton lines={8} /></Card>;
  if (q.isError) return <ErrorCard error={q.error} onRetry={q.refetch} what="this attendee" />;
  const { attendee: a, questionnaire, results, activity, xray } = q.data;
  return (
    <div className="space-y-5" data-testid="coach-attendee">
      <Link to={`/coach${search}`} className="inline-flex items-center gap-1.5 text-[14px] font-semibold text-bz-gold min-h-[40px]"><ArrowLeft className="w-4 h-4" aria-hidden /> All attendees</Link>
      <div>
        <h1 className="font-display text-[30px] sm:text-[34px] leading-[1.1] font-[450]">{a.name || "No name"}</h1>
        <div className="mt-2 flex flex-wrap items-center gap-x-4 gap-y-1 text-[14px] text-bz-muted">
          <a href={`tel:${a.phone}`} className="inline-flex items-center gap-1.5 font-semibold text-bz-gold"><Phone className="w-4 h-4" aria-hidden /> {a.phone}</a>
          {a.email && <span>{a.email}</span>}
          <span>Signed up {hdate(a.joined)}</span>
          <Chip>{a.plan}</Chip>
          {a.coach?.name && <span>Coach: {a.coach.name}</span>}
        </div>
      </div>
      <div className="grid gap-5 lg:grid-cols-[minmax(0,1.5fr)_minmax(0,1fr)] items-start">
        <div className="space-y-5 min-w-0">
          <CoachPlan id={id} />
          <Report id={id} sent={questionnaire.status === "submitted"} />
          <XRay id={id} xray={xray} name={a.name} />
          <Questionnaire q={questionnaire} id={id} />
          <Results r={results} />
        </div>
        <div className="space-y-5 min-w-0">
          <Calls id={id} calls={a.calls} />
          <Activity items={activity} />
        </div>
      </div>
    </div>
  );
}

// -------------------------------------------------------------------------------------------------- shell ----
export default function CoachApp() {
  const { user, checking, logout } = useAuth();
  const nav = useNavigate();
  const { pathname, search } = useLocation();
  if (checking || user === null) return <div className="min-h-screen grid place-items-center"><Spinner /></div>;
  if (!user) return <Navigate to={`/login?next=${encodeURIComponent(pathname + search)}`} replace />;
  if (!["coach", "admin"].includes(user.role)) {
    return (
      <div className="min-h-screen font-bz text-bz-ink grid place-items-center p-5">
        <Card className="max-w-[440px] w-full text-center" data-testid="coach-denied">
          <p className="text-[24px] font-display font-[500]">For coaches only</p>
          <p className="text-[15px] text-bz-muted mt-2">This number isn't set up as a coach. Ask the team to add it.</p>
          <Link to="/app" className="inline-block text-sm font-semibold text-bz-gold py-3">Back to the app</Link>
        </Card>
      </div>
    );
  }
  return (
    <div className="min-h-screen font-bz text-bz-ink antialiased">
      <header className="chrome no-print bg-bz-spine border-b border-bz-line">
        <div className="max-w-[1240px] mx-auto h-16 px-4 lg:px-9 flex items-center justify-between gap-3">
          <Link to="/coach" className="flex items-center gap-3"><Logo /><span className="hidden sm:inline text-[13px] font-semibold text-bz-gold">Coach</span></Link>
          <div className="flex items-center gap-2">
            {user.role === "admin" && <Link to="/admin/coaches" className="text-[13px] font-semibold text-bz-gold px-2">Admin</Link>}
            <span className="hidden sm:block text-[14px] font-semibold truncate max-w-[200px]">{user.name || user.phone}</span>
            <button type="button" onClick={async () => { await logout(); nav("/login", { replace: true }); }} aria-label="Log out" title="Log out" data-testid="coach-logout"
              className="w-11 h-11 grid place-items-center rounded-bzbtn text-bz-muted hover:text-bz-ink hover:bg-bz-raised">
              <LogOut className="w-4 h-4" strokeWidth={1.75} />
            </button>
          </div>
        </div>
      </header>
      <main className="max-w-[1240px] mx-auto px-4 lg:px-9 py-6 lg:py-8">
        <Routes>
          <Route index element={<List />} />
          <Route path=":id" element={<Attendee />} />
          <Route path="*" element={<Navigate to="/coach" replace />} />
        </Routes>
      </main>
    </div>
  );
}
