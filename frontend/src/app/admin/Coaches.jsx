// Admin › Coaches: add coaches (name + mobile; they log in with that number and land in the coach area), assign
// attendees to them many at a time, and set what the program gives (the X-Ray's "what they'll miss" comes only
// from that text).
import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { apiError } from "@/lib/api";
import { useAddCoach, useAssign, useAssignable, useCoaches, useEditCoach, useSetProgram, useSetReportSettings } from "@/services/coaching";
import { Button, Card, Chip, ErrorLine, Field, Input, Label, Note, OkLine, Select, Sheet, Textarea } from "../components/ui";
import { AdminLoadable, dt, Table } from "./shared";

const Q_STATUS = { not_started: ["Not started", "muted"], in_progress: ["In progress", "muted"], submitted: ["Submitted", "gold"] };

function AddCoach() {
  const add = useAddCoach();
  const [f, setF] = useState({ name: "", phone: "" });
  const [ok, setOk] = useState("");
  const submit = (e) => {
    e.preventDefault();
    setOk("");
    add.mutate(f, { onSuccess: (c) => { setOk(`${c.name} added. They log in with ${c.phone}.`); setF({ name: "", phone: "" }); } });
  };
  return (
    <form onSubmit={submit}>
      <div className="flex flex-col sm:flex-row gap-2 sm:items-end">
        <Field label="Coach's name" className="sm:w-56"><Input value={f.name} onChange={(e) => setF({ ...f, name: e.target.value })} maxLength={80} required data-testid="coach-name" /></Field>
        <Field label="Mobile number" className="sm:w-48"><Input type="tel" inputMode="numeric" value={f.phone} onChange={(e) => setF({ ...f, phone: e.target.value })} placeholder="98765 43210" maxLength={16} required data-testid="coach-phone" /></Field>
        <Button type="submit" loading={add.isPending} disabled={f.name.trim().length < 2 || f.phone.replace(/\D/g, "").length < 10} data-testid="coach-add">Add coach</Button>
      </div>
      {add.isError && <ErrorLine>{apiError(add.error)}</ErrorLine>}
      {ok && <OkLine>{ok}</OkLine>}
    </form>
  );
}

function EditCoach({ coach, onClose }) {
  const edit = useEditCoach();
  const [name, setName] = useState(coach?.name || "");
  useEffect(() => { setName(coach?.name || ""); edit.reset(); }, [coach?.id]); // eslint-disable-line react-hooks/exhaustive-deps
  if (!coach) return null;
  const save = (body) => edit.mutate({ id: coach.id, ...body }, { onSuccess: () => onClose() });
  return (
    <Sheet open={!!coach} onClose={onClose} title={coach.name}>
      <div className="space-y-5">
        <div className="flex gap-2 items-end">
          <Field label="Name" className="flex-1"><Input value={name} onChange={(e) => setName(e.target.value)} maxLength={80} /></Field>
          <Button onClick={() => save({ name })} disabled={name.trim().length < 2 || name === coach.name} loading={edit.isPending}>Save</Button>
        </div>
        <div>
          <Label>Login</Label>
          {coach.active ? (
            <>
              <Note className="mb-2">Switching a coach off stops them logging in. Move their attendees to another coach first.</Note>
              <Button variant="danger" onClick={() => save({ active: false })} loading={edit.isPending} data-testid="coach-off">Switch off</Button>
            </>
          ) : <Button variant="secondary" onClick={() => save({ active: true })} loading={edit.isPending}>Switch on again</Button>}
        </div>
        {edit.isError && <ErrorLine>{apiError(edit.error)}</ErrorLine>}
      </div>
    </Sheet>
  );
}

function CoachList({ coaches }) {
  const [edit, setEdit] = useState(null);
  return (
    <>
      <Table rows={coaches} empty="No coaches yet. Add the first one above." cols={[
        { key: "name", label: "Coach", render: (c) => <span className="font-semibold">{c.name}{!c.active && <Chip tone="miss" className="ml-2">Off</Chip>}</span> },
        { key: "phone", label: "Mobile" },
        { key: "attendees", label: "Attendees", right: true },
        { key: "last_login_at", label: "Last login", render: (c) => (c.last_login_at ? dt(c.last_login_at) : "Not yet") },
        { key: "actions", label: "", render: (c) => (
          <span className="flex gap-3">
            <Link to={`/coach?coach=${c.id}`} className="text-bz-gold font-semibold" data-testid={`coach-open-${c.id}`}>See their list</Link>
            <button type="button" className="text-bz-gold font-semibold" onClick={() => setEdit(c)}>Edit</button>
          </span>
        ) },
      ]} />
      <EditCoach coach={edit} onClose={() => setEdit(null)} />
    </>
  );
}

function AssignAttendees({ coaches }) {
  const [q, setQ] = useState("");
  const [term, setTerm] = useState("");
  const [filter, setFilter] = useState("none");
  const [page, setPage] = useState(1);
  const [picked, setPicked] = useState({});           // id → name, kept across pages and searches
  const [to, setTo] = useState("");
  const [ok, setOk] = useState("");
  const assign = useAssign();
  useEffect(() => { const t = setTimeout(() => { setTerm(q.trim()); setPage(1); }, 300); return () => clearTimeout(t); }, [q]);
  const list = useAssignable({ q: term || undefined, coach: filter, page });
  const items = list.data?.items || [];
  const ids = Object.keys(picked);
  const active = coaches.filter((c) => c.active);
  const allOnPage = items.length > 0 && items.every((x) => picked[x.id]);

  const toggle = (x) => setPicked((p) => { const n = { ...p }; if (n[x.id]) delete n[x.id]; else n[x.id] = x.name || x.phone; return n; });
  const togglePage = () => setPicked((p) => {
    const n = { ...p };
    items.forEach((x) => { if (allOnPage) delete n[x.id]; else n[x.id] = x.name || x.phone; });
    return n;
  });
  const run = (coachId) => {
    setOk("");
    assign.mutate({ user_ids: ids, coach_id: coachId }, {
      onSuccess: (r) => {
        const name = coaches.find((c) => c.id === coachId)?.name;
        setOk(coachId ? `${r.assigned} assigned to ${name}.` : `${r.assigned} taken off their coach.`);
        setPicked({});
      },
    });
  };

  return (
    <div className="space-y-3">
      <div className="flex flex-col sm:flex-row gap-2">
        <Input value={q} onChange={(e) => setQ(e.target.value)} placeholder="Search name or mobile" className="sm:max-w-xs" data-testid="assign-search" />
        <Select value={filter} onChange={(e) => { setFilter(e.target.value); setPage(1); }} className="sm:w-56" data-testid="assign-filter">
          <option value="none">No coach yet</option>
          <option value="all">Everyone</option>
          {coaches.map((c) => <option key={c.id} value={c.id}>{c.name}'s attendees</option>)}
        </Select>
      </div>

      <div className="sticky top-14 lg:top-0 z-10 rounded-bzcard border border-bz-line bg-bz-card p-3 flex flex-col sm:flex-row sm:items-center gap-2" data-testid="assign-bar">
        <span className="text-[14px] font-semibold sm:mr-auto">{ids.length ? `${ids.length} ticked` : "Tick attendees to assign them"}</span>
        <Select value={to} onChange={(e) => setTo(e.target.value)} className="sm:w-56" disabled={!ids.length} data-testid="assign-to">
          <option value="">Choose a coach</option>
          {active.map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}
        </Select>
        <Button onClick={() => run(to)} disabled={!ids.length || !to} loading={assign.isPending} data-testid="assign-go">Assign</Button>
        <Button variant="secondary" onClick={() => run(null)} disabled={!ids.length || assign.isPending}>Remove coach</Button>
        {ids.length > 0 && <button type="button" className="text-[13px] text-bz-muted underline" onClick={() => setPicked({})}>Clear</button>}
      </div>
      {assign.isError && <ErrorLine>{apiError(assign.error)}</ErrorLine>}
      {ok && <OkLine>{ok}</OkLine>}

      <AdminLoadable q={list} what="attendees">
        {(d) => (
          <>
            <Table rows={d.items} empty={filter === "none" ? "Everyone who signed up has a coach." : "No attendees match."} cols={[
              { key: "pick", label: <input type="checkbox" aria-label="Tick everyone on this page" checked={allOnPage} onChange={togglePage} className="w-5 h-5 align-middle" data-testid="assign-all" />,
                render: (x) => <input type="checkbox" aria-label={`Tick ${x.name || x.phone}`} checked={!!picked[x.id]} onChange={() => toggle(x)} className="w-5 h-5 align-middle" data-testid={`assign-pick-${x.id}`} /> },
              { key: "name", label: "Name", render: (x) => x.name || "—" },
              { key: "phone", label: "Mobile" },
              { key: "joined", label: "Signed up", render: (x) => dt(x.joined) },
              { key: "questionnaire", label: "Questionnaire", render: (x) => { const [l, t] = Q_STATUS[x.questionnaire] || [x.questionnaire, "muted"]; return <Chip tone={t}>{l}</Chip>; } },
              { key: "coach", label: "Coach", render: (x) => x.coach?.name || <span className="text-bz-muted">None</span> },
            ]} />
            {d.pages > 1 && (
              <div className="flex items-center justify-between text-[14px]">
                <Button variant="small" disabled={page <= 1} onClick={() => setPage(page - 1)}>Previous</Button>
                <span className="text-bz-muted">Page {d.page} of {d.pages} · {d.total} attendees</span>
                <Button variant="small" disabled={page >= d.pages} onClick={() => setPage(page + 1)}>Next</Button>
              </div>
            )}
          </>
        )}
      </AdminLoadable>
    </div>
  );
}

function ProgramOffer({ value }) {
  const save = useSetProgram();
  const [v, setV] = useState(value || "");
  useEffect(() => { setV(value || ""); }, [value]);
  return (
    <div className="space-y-2">
      <Note>The X-Ray tells the coach what an attendee misses by not joining. It takes that only from this text, so keep it exact: what the program includes and what it costs.</Note>
      <Textarea value={v} onChange={(e) => setV(e.target.value)} maxLength={2000} data-testid="program-offer" />
      <div className="flex items-center gap-3">
        <Button variant="secondary" onClick={() => save.mutate(v)} loading={save.isPending} disabled={v.trim() === (value || "").trim()}>Save</Button>
        {save.isSuccess && <OkLine>Saved.</OkLine>}
      </div>
      {save.isError && <ErrorLine>{apiError(save.error)}</ErrorLine>}
    </div>
  );
}

// What every Consulting Direction Report fills in from the batch: the event and the indicative fees. The AI never
// writes a fee: these ranges (rupees) are the only source, by the attendee's years of experience.
const BANDS = [["under_10", "Under 10 years"], ["10_15", "10 to 15 years"], ["15_25", "15 to 25 years"], ["25_plus", "25+ years"]];
const KINDS = [["retainer", "Retainer, a month"], ["project", "Three-month project"], ["day", "A day"]];
const EVENT_FIELDS = [["event_date", "Event day", "Sunday, 10 January 2027"], ["event_start", "Starts", "11:00 am"], ["event_end", "Ends", "6:00 pm"],
  ["lunch", "Lunch", "1:00 to 2:00"], ["where", "Where", "on Zoom"], ["client_size", "Client size (after the kind of client)", "₹5 crore to ₹200 crore in revenue"]];

function ReportSettings({ value }) {
  const save = useSetReportSettings();
  const [v, setV] = useState(value);
  useEffect(() => { setV(value); }, [value]);
  if (!v) return null;
  const fee = (band, kind, i, n) => {
    const fees = JSON.parse(JSON.stringify(v.fees));
    fees[band][kind][i] = n === "" ? "" : Number(String(n).replace(/[^\d]/g, ""));
    setV({ ...v, fees });
  };
  const changed = JSON.stringify(v) !== JSON.stringify(value);
  return (
    <div className="space-y-4" data-testid="report-settings">
      <Note>Every attendee's Consulting Direction Report fills these in. Change the event day before each batch. Fees are indicative ranges in rupees (100000 is ₹1 lakh), by the attendee's years of experience. The AI never writes a fee: these are the only source.</Note>
      <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
        {EVENT_FIELDS.map(([k, label, ph]) => (
          <Field key={k} label={label}>
            <Input value={v[k] || ""} placeholder={ph} maxLength={80} onChange={(e) => setV({ ...v, [k]: e.target.value })} data-testid={`report-setting-${k}`} />
          </Field>
        ))}
      </div>
      <div className="overflow-x-auto">
        <table className="w-full text-[14px] min-w-[560px]">
          <thead><tr className="text-left text-bz-muted text-[13px]"><th className="py-2 pr-3 font-semibold">Experience</th>
            {KINDS.map(([k, l]) => <th key={k} className="py-2 pr-3 font-semibold">{l}</th>)}</tr></thead>
          <tbody>
            {BANDS.map(([band, label]) => (
              <tr key={band} className="border-t border-bz-line">
                <td className="py-2 pr-3 font-semibold whitespace-nowrap">{label}</td>
                {KINDS.map(([kind]) => (
                  <td key={kind} className="py-2 pr-3">
                    <div className="flex items-center gap-1">
                      <Input inputMode="numeric" aria-label={`${label} ${kind} from`} value={v.fees[band][kind][0]} onChange={(e) => fee(band, kind, 0, e.target.value)} className="min-w-[90px]" />
                      <span className="text-bz-muted">to</span>
                      <Input inputMode="numeric" aria-label={`${label} ${kind} to`} value={v.fees[band][kind][1]} onChange={(e) => fee(band, kind, 1, e.target.value)} className="min-w-[90px]" />
                    </div>
                  </td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <div className="flex items-center gap-3">
        <Button variant="secondary" onClick={() => save.mutate(v)} loading={save.isPending} disabled={!changed} data-testid="report-settings-save">Save</Button>
        {changed && <Button variant="small" onClick={() => setV(value)}>Discard</Button>}
        {save.isSuccess && !changed && <OkLine>Saved.</OkLine>}
      </div>
      {save.isError && <ErrorLine>{apiError(save.error)}</ErrorLine>}
    </div>
  );
}

export default function Coaches() {
  const coaches = useCoaches();
  return (
    <AdminLoadable q={coaches} what="coaches">
      {(d) => (
        <div className="space-y-5" data-testid="admin-coaches">
          <Card className="space-y-4">
            <div>
              <Label>Coaches</Label>
              <Note>A coach logs in on the normal login page with the mobile number you add here, and sees only the attendees you assign to them.</Note>
            </div>
            <AddCoach />
            <CoachList coaches={d.items || []} />
          </Card>
          <Card className="space-y-3">
            <Label>Assign attendees</Label>
            <AssignAttendees coaches={d.items || []} />
          </Card>
          <Card className="space-y-2">
            <Label>Consulting Direction Report: the event and the fees</Label>
            <ReportSettings value={d.direction_report} />
          </Card>
          <Card className="space-y-2">
            <Label>What the program gives (for the X-Ray)</Label>
            <ProgramOffer value={d.program_offer} />
          </Card>
        </div>
      )}
    </AdminLoadable>
  );
}
