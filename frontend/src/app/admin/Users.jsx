// Admin › Users: search by phone/name, plan filter, paging; detail sheet with plan, L2, subscriptions, usage and events;
// grant a plan, start L2 (pauses L1), revoke, reset or delete the account. "Download members report" = every member with their per-tool use (CSV).
import { useEffect, useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { Download } from "lucide-react";
import { API_BASE, api, apiError } from "@/lib/api";
import { PLAN_LABEL, usageName } from "@/lib/features";
import { hdate } from "@/lib/format";
import { useAdminQuestionnaire } from "@/services/questionnaire";
import { Button, Card, Chip, Field, Input, Label, Select, Sheet, Skeleton } from "../components/ui";
import { AdminLoadable, dt, Table, useAdmin } from "./shared";

const PLAN_TONE = { free: "muted", member: "gold", l1: "solid", l2: "solid" };


function Usage({ usage }) {
  if (!usage || typeof usage !== "object") return <p className="text-sm text-bz-muted">No usage yet.</p>;
  const rows = Object.entries(usage).map(([k, v]) => ({ key: k, v }));
  if (!rows.length) return <p className="text-sm text-bz-muted">No usage yet.</p>;
  return (
    <ul className="divide-y divide-bz-line text-[14px]">
      {rows.map(({ key, v }) => (
        <li key={key} className="py-1.5 flex justify-between gap-2">
          <span>{usageName(key)}</span>
          <span className="tabular text-bz-muted">{v && typeof v === "object" ? `${v.used ?? 0}${v.limit === null ? " / ∞" : v.limit != null ? ` / ${v.limit}` : ""}` : String(v)}</span>
        </li>
      ))}
    </ul>
  );
}

const Q_STATUS = { not_started: "Not started", in_progress: "In progress", submitted: "Submitted" };

// Event questionnaire answers, read-only (nobody can change them once sent). Question 10 is set apart: it is the
// coach's opening point on the call.
function QuestionnaireAnswers({ id }) {
  const q = useAdminQuestionnaire(id);
  if (q.isLoading) return <Skeleton lines={2} />;
  if (q.isError) return <p className="text-sm text-bz-miss">{apiError(q.error)}</p>;
  const d = q.data || {};
  return (
    <div data-testid="admin-questionnaire">
      <Label>Event questionnaire</Label>
      <p className="text-[14px] flex items-center gap-2 flex-wrap">
        <Chip tone={d.status === "submitted" ? "gold" : "muted"}>{Q_STATUS[d.status] || d.status}</Chip>
        {d.submitted_at && <span className="text-bz-muted">sent {dt(d.submitted_at)}</span>}
      </p>
      {d.blocker && <p className="text-[14px] mt-2"><span className="text-bz-muted">What has stopped them:</span> <b>{d.blocker}</b></p>}
      {d.status !== "not_started" && (
        <ul className="divide-y divide-bz-line text-[14px] mt-2">
          {(d.questions || []).map((x) => (
            <li key={x.key} className="py-1.5 grid gap-0.5 sm:grid-cols-[minmax(0,1fr)_minmax(0,1.2fr)] sm:gap-3">
              <span className="text-bz-muted">{x.n}. {x.title}</span>
              <span className="font-semibold break-words">{Array.isArray(x.answer) ? x.answer.join(" · ") : x.answer || "—"}</span>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}

// Let a person start over from the questionnaire, with the same number, plan and coach. Their work is removed for good,
// so it asks for RESET to be typed.
function ResetUser({ id, who, onReset }) {
  const [open, setOpen] = useState(false);
  const [text, setText] = useState("");
  const [busy, setBusy] = useState(false);
  const [done, setDone] = useState(false);
  const [err, setErr] = useState("");
  const close = () => { setOpen(false); setText(""); setErr(""); };
  const go = async () => {
    setErr(""); setBusy(true);
    try {
      await api.post(`/admin/users/${id}/reset`, { confirm: text.trim() });
      close(); setDone(true); onReset();
    } catch (e) { setErr(apiError(e)); } finally { setBusy(false); }
  };
  return (
    <Card inset data-testid="admin-reset-user">
      <Label>Reset this account</Label>
      <p className="text-[13px] text-bz-muted mb-2">
        {who} starts over like a new sign-up: signed out now, and the questionnaire opens at their next login. Removes everything they made (answers, scores,
        niches, cases, posts, briefs, plans, decks, files, coach reports and websites; a live website goes offline) and gives every try back.
        It can't be undone. Their name and number, plan, payments, coach and support messages stay.
      </p>
      {!open ? (
        <Button variant="danger" onClick={() => { setDone(false); setOpen(true); }} data-testid="admin-reset-open">Reset account…</Button>
      ) : (
        <div className="flex flex-wrap gap-2 items-end">
          <Field label="Type RESET to confirm" className="w-56">
            <Input value={text} onChange={(e) => setText(e.target.value)} autoFocus data-testid="admin-reset-confirm" />
          </Field>
          <Button variant="danger" disabled={text.trim() !== "RESET"} loading={busy} onClick={go} data-testid="admin-reset-go">Reset for good</Button>
          <Button variant="secondary" onClick={close}>Cancel</Button>
        </div>
      )}
      {done && <p className="text-sm text-bz-gold font-bold mt-2" data-testid="admin-reset-done">Done. They start fresh at their next login.</p>}
      {err && <p className="text-sm text-bz-miss mt-2">{err}</p>}
    </Card>
  );
}

// Delete a person and everything they made. Cannot be undone, so it asks for DELETE to be typed, not just a click.
function DeleteUser({ id, who, paying, onDeleted }) {
  const [open, setOpen] = useState(false);
  const [text, setText] = useState("");
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState("");
  const go = async () => {
    setErr(""); setBusy(true);
    try {
      await api.post(`/admin/users/${id}/delete`, { confirm: text.trim() });
      onDeleted();
    } catch (e) { setErr(apiError(e)); setBusy(false); }
  };
  return (
    <Card inset className="border-bz-miss/40" data-testid="admin-delete-user">
      <Label>Delete this account</Label>
      <p className="text-[13px] text-bz-muted mb-2">
        Removes {who} and everything they made: questionnaire, scores, niches, cases, posts, briefs, decks, websites, files and their activity.
        It can't be undone. If they sign up again with the same number, they start from zero. Payment records are kept for the accounts.
        {paying ? " Their subscription is stopped from renewing first." : ""}
      </p>
      {!open ? (
        <Button variant="danger" onClick={() => setOpen(true)} data-testid="admin-delete-open">Delete account…</Button>
      ) : (
        <div className="flex flex-wrap gap-2 items-end">
          <Field label="Type DELETE to confirm" className="w-56">
            <Input value={text} onChange={(e) => setText(e.target.value)} autoFocus data-testid="admin-delete-confirm" />
          </Field>
          <Button variant="danger" disabled={text.trim() !== "DELETE"} loading={busy} onClick={go} data-testid="admin-delete-go">Delete for good</Button>
          <Button variant="secondary" onClick={() => { setOpen(false); setText(""); setErr(""); }}>Cancel</Button>
        </div>
      )}
      {err && <p className="text-sm text-bz-miss mt-2">{err}</p>}
    </Card>
  );
}

function Detail({ id, onClose }) {
  const qc = useQueryClient();
  const q = useQuery({ queryKey: ["admin", "user", id], queryFn: async () => (await api.get(`/admin/users/${id}`)).data, enabled: !!id });
  const [grant, setGrant] = useState({ plan: "member", months: 1 });
  const [busy, setBusy] = useState(null);
  const [msg, setMsg] = useState("");
  const [err, setErr] = useState("");
  const run = async (kind, path, body) => {
    setMsg(""); setErr(""); setBusy(kind);
    try {
      const { data } = await api.post(`/admin/users/${id}/${path}`, body);
      const b = data?.billing;
      if (b) {
        // Revoke also stops every subscription renewing. Say what happened, and what still needs a hand.
        const plural = (n) => (n === 1 ? "subscription" : "subscriptions");
        const parts = ["Access revoked."];
        if (b.stopped) parts.push(`${b.stopped} ${plural(b.stopped)} stopped from renewing.`);
        if (!b.stopped && !b.failed) parts.push("No subscription was renewing.");
        setMsg(parts.join(" "));
        if (b.failed) setErr(`${b.failed} ${plural(b.failed)} couldn't be stopped. The app tries again every hour; check the payment dashboard if it stays marked "cancel failed".`);
      } else setMsg("Saved.");
      q.refetch(); qc.invalidateQueries({ queryKey: ["admin", "users"] });
    } catch (e) { setErr(apiError(e)); } finally { setBusy(null); }
  };
  const d = q.data || {};
  const u = d.user || {};
  const p = d.plan || {};
  const revoked = u.status === "revoked";
  return (
    <Sheet open={!!id} onClose={onClose} title={u.name || u.phone || "User"} wide>
      {q.isLoading ? <Skeleton lines={6} /> : q.isError ? <p className="text-sm text-bz-miss">{apiError(q.error)}</p> : (
        <div className="space-y-5" data-testid="admin-user-detail">
          <div className="grid gap-1 text-[14px]">
            <div><span className="text-bz-muted">Phone</span> <b>{u.phone || "—"}</b>{u.email ? <span className="text-bz-muted"> · {u.email}</span> : null}</div>
            <div><span className="text-bz-muted">Joined</span> {dt(u.created_at)} · <span className="text-bz-muted">role</span> {u.role || "user"}{u.status ? <> · <Chip tone={revoked ? "miss" : "gold"}>{u.status}</Chip></> : null}</div>
            <div className="flex items-center gap-2 flex-wrap"><span className="text-bz-muted">Plan</span> <Chip tone={PLAN_TONE[p.plan] || "muted"}>{p.label || PLAN_LABEL[p.plan] || p.plan || "free"}</Chip>
              <span className="text-bz-muted">{p.source}{p.period ? ` · ${p.period}` : ""}{p.paid_until ? ` · paid to ${hdate(p.paid_until)}` : ""}{p.paused_for_l2 ? " · L1 paused for L2" : ""}</span></div>
            {d.l2 && <div><span className="text-bz-muted">L2</span> {hdate(d.l2.started_at)} → <b>{hdate(d.l2.ends_at)}</b>{d.l2.restart_l1 ? " · L1 to restart in the app after L2" : ""}</div>}
            {u.downsell_offered_at && <div><span className="text-bz-muted">₹1,999 offer shown</span> {dt(u.downsell_offered_at)}</div>}
          </div>
          {(u.role || "user") === "user" && <QuestionnaireAnswers id={id} />}
          {(d.tools || []).length > 0 && (
            <Card inset data-testid="admin-tools">
              <Label>Open tools for this person</Label>
              <p className="text-[13px] text-bz-muted mb-2">These tools are closed to members unless you open them here (or turn on their switch in Switches to open them for everyone on a plan that includes them).</p>
              <div className="space-y-2">
                {d.tools.map((t) => (
                  <label key={t.key} className="flex items-center gap-3 min-h-[40px] cursor-pointer">
                    <input type="checkbox" className="w-5 h-5 accent-[rgb(29_78_216)]" checked={t.open} disabled={busy === `tool-${t.key}`}
                      onChange={(e) => run(`tool-${t.key}`, "tools", { feature: t.key, open: e.target.checked })} data-testid={`admin-tool-${t.key}`} />
                    <span className="text-[14.5px] font-semibold">{t.name}</span>
                    {t.for_all && <Chip>Open for everyone (switch on)</Chip>}
                  </label>
                ))}
              </div>
            </Card>
          )}
          <Card inset className="space-y-4">
            <div>
              <Label>Grant a plan</Label>
              <div className="flex flex-wrap gap-2 items-end">
                <Field label="Plan" className="w-40"><Select value={grant.plan} onChange={(e) => setGrant({ ...grant, plan: e.target.value })}>{["member", "l1", "free"].map((x) => <option key={x} value={x}>{PLAN_LABEL[x]}</option>)}</Select></Field>
                <Field label="Months" className="w-28"><Input type="number" min="1" value={grant.months} onChange={(e) => setGrant({ ...grant, months: Number(e.target.value) })} /></Field>
                <Button onClick={() => run("grant", "grant", grant)} loading={busy === "grant"} data-testid="admin-grant">Grant</Button>
              </div>
            </div>
            <div>
              <Label>L2 Mentorship</Label>
              <p className="text-[13px] text-bz-muted mb-2">Use after the member has paid for L2. Opens L2 for 6 months and pauses their L1 billing; L1 restarts by itself after.</p>
              <Button variant="secondary" disabled={d.l2?.active} onClick={() => { if (window.confirm("Start L2 for this member? Their L1 billing pauses for 6 months.")) run("l2", "start-l2"); }} loading={busy === "l2"} data-testid="admin-start-l2">
                {d.l2?.active ? "L2 is running" : "Start L2"}
              </Button>
            </div>
            <div>
              <Label>Access</Label>
              {revoked ? <Button variant="secondary" onClick={() => run("status", "status", { status: "active" })} loading={busy === "status"}>Restore access</Button>
                : <Button variant="danger" onClick={() => { if (window.confirm("Revoke this account's access? Their subscriptions stop renewing (each runs to the end of the period already paid).")) run("status", "status", { status: "revoked" }); }} loading={busy === "status"} data-testid="admin-revoke">Revoke access</Button>}
            </div>
            {msg && <p className="text-sm text-bz-gold font-bold">{msg}</p>}
            {err && <p className="text-sm text-bz-miss">{err}</p>}
          </Card>
          {(d.subscriptions || []).length > 0 && (
            <div>
              <Label>Subscriptions</Label>
              <Table rows={d.subscriptions} cols={[
                { key: "plan", label: "Plan", render: (r) => PLAN_LABEL[r.plan] || r.plan },
                { key: "period", label: "Period" },
                { key: "status", label: "Status", wrap: true, render: (r) => (
                  <span>
                    {`${r.status}${r.paused_for_l2 ? " (L2)" : ""}${r.cancel_at_cycle_end ? " · cancelling" : ""}`}
                    {r.cancel_failed && <Chip tone="miss" className="ml-1">cancel failed</Chip>}
                    {r.resume_failed && <Chip tone="miss" className="ml-1">restart failed</Chip>}
                    {(r.cancel_failed || r.resume_failed) && r.error && <span className="block text-[11px] text-bz-muted break-words">{r.error}</span>}
                  </span>
                ) },
                { key: "current_end", label: "Paid to", render: (r) => (r.current_end ? hdate(r.current_end) : r.starts_at ? `starts ${hdate(r.starts_at)}` : "—") },
                { key: "resume_at", label: "Resumes", render: (r) => (r.resume_at ? hdate(r.resume_at) : "—") },
              ]} />
            </div>
          )}
          {!["admin", "coach"].includes(u.role || "user") && (
            <ResetUser id={id} who={u.name || u.phone || "This person"} onReset={() => { q.refetch(); qc.invalidateQueries({ queryKey: ["admin"] }); }} />
          )}
          {!["admin", "coach"].includes(u.role || "user") && (
            <DeleteUser id={id} who={u.name || u.phone || "this person"} paying={(d.subscriptions || []).some((s) => ["active", "authenticated", "pending", "paused"].includes(s.status) && !s.cancel_at_cycle_end)}
              onDeleted={() => { qc.invalidateQueries({ queryKey: ["admin", "users"] }); onClose(); }} />
          )}
          <div className="grid gap-4 md:grid-cols-2">
            <div><Label>Usage</Label><Usage usage={d.usage} /></div>
            <div>
              <Label>Recent events</Label>
              {(d.events || []).length ? (
                <ul className="divide-y divide-bz-line text-[13px] max-h-80 overflow-y-auto">
                  {d.events.map((e, i) => (
                    <li key={i} className="py-1.5">
                      <div className="flex justify-between gap-2"><b>{e.name}</b><span className="text-bz-muted">{dt(e.ts)}</span></div>
                      {e.props && Object.keys(e.props).length > 0 && <div className="text-bz-muted font-bzmono text-[11px] break-all">{JSON.stringify(e.props)}</div>}
                    </li>
                  ))}
                </ul>
              ) : <p className="text-sm text-bz-muted">No events.</p>}
            </div>
          </div>
        </div>
      )}
    </Sheet>
  );
}

// Lock (revoke) every FREE member who signed up on one day (India time). Paid members are never touched.
// Preview first, then a second press to confirm. Unlock reverses only this action's locks.
const istYesterday = () => {
  const d = new Date(Date.now() + 5.5 * 3600e3 - 864e5);
  return d.toISOString().slice(0, 10);
};

function SignupLock({ onClose }) {
  const qc = useQueryClient();
  const [day, setDay] = useState(istYesterday());
  const [sure, setSure] = useState("");
  const [busy, setBusy] = useState("");
  const [msg, setMsg] = useState("");
  const [err, setErr] = useState("");
  const q = useQuery({ queryKey: ["admin", "signup-lock", day], queryFn: async () => (await api.get("/admin/users/signup-lock", { params: { date: day } })).data, enabled: Boolean(day) });
  const d = q.data;
  const act = async (kind) => {
    setBusy(kind); setErr(""); setMsg("");
    try {
      const body = { date: day, ids: kind === "lock" ? (d?.free || []).map((r) => r.id) : [] };
      const { data } = await api.post(`/admin/users/signup-${kind}`, body);
      qc.setQueryData(["admin", "signup-lock", day], data);
      qc.invalidateQueries({ queryKey: ["admin", "users"] });
      setMsg(kind === "lock" ? `${data.locked} accounts locked.` : `${data.unlocked} accounts unlocked.`);
    } catch (e) {
      setErr(apiError(e));
    } finally {
      setBusy(""); setSure("");
    }
  };
  return (
    <Sheet open onClose={onClose} title="Lock sign-ups from one day" wide>
      <div className="space-y-4">
        <p className="text-[14px] text-bz-muted">Locks every <b className="text-bz-ink">free</b> account that signed up on this day (India time): they can't log in, and anyone logged in is signed out. Paid members, coaches and admins are never locked. You can unlock the whole day later.</p>
        <Field label="Sign-up day">
          <Input type="date" value={day} onChange={(e) => { setDay(e.target.value); setSure(""); setMsg(""); }} className="sm:max-w-[220px]" data-testid="signup-lock-date" />
        </Field>
        {q.isLoading && <Skeleton lines={3} />}
        {q.isError && <p className="text-sm text-bz-miss">{apiError(q.error)}</p>}
        {d && (
          <>
            <div className="flex flex-wrap gap-2 text-[13px]">
              <Chip tone="gold" data-testid="signup-lock-count">{d.free.length} free to lock</Chip>
              <Chip>{d.paid_skipped} paid, not touched</Chip>
              <Chip>{d.already_locked} already locked</Chip>
              {d.locked_by_this > 0 && <Chip tone="miss">{d.locked_by_this} locked by this action</Chip>}
            </div>
            {d.free.length > 0 && (
              <div className="max-h-[300px] overflow-y-auto border border-bz-line rounded-bzbtn">
                <Table rows={d.free} cols={[
                  { key: "name", label: "Name" },
                  { key: "phone", label: "Phone" },
                  { key: "email", label: "Email" },
                  { key: "created_at", label: "Joined", render: (r) => dt(r.created_at) },
                ]} />
              </div>
            )}
            <div className="flex flex-wrap gap-2 items-center">
              {d.free.length > 0 && (sure === "lock"
                ? <Button variant="danger" loading={busy === "lock"} onClick={() => act("lock")} data-testid="signup-lock-confirm">Yes, lock {d.free.length} accounts</Button>
                : <Button variant="danger" onClick={() => setSure("lock")} data-testid="signup-lock-button">Lock these {d.free.length} free accounts</Button>)}
              {d.locked_by_this > 0 && (sure === "unlock"
                ? <Button variant="secondary" loading={busy === "unlock"} onClick={() => act("unlock")} data-testid="signup-unlock-confirm">Yes, unlock {d.locked_by_this} accounts</Button>
                : <Button variant="secondary" onClick={() => setSure("unlock")} data-testid="signup-unlock-button">Unlock this day</Button>)}
              {sure && <Button variant="small" onClick={() => setSure("")}>Cancel</Button>}
            </div>
          </>
        )}
        {msg && <p className="text-sm font-semibold text-bz-gold" role="status">{msg}</p>}
        {err && <p className="text-sm text-bz-miss" role="alert">{err}</p>}
      </div>
    </Sheet>
  );
}

// Give access back to every member who signed up on or after a day and is revoked now (a day lock or by hand), and open
// the Presentation Builder and Website tab for each. Preview first; the ones revoked by hand can be left out.
function RestoreSince({ onClose }) {
  const qc = useQueryClient();
  const [day, setDay] = useState(istYesterday());
  const [hand, setHand] = useState(true);
  const [tools, setTools] = useState(true);
  const [sure, setSure] = useState(false);
  const [busy, setBusy] = useState(false);
  const [msg, setMsg] = useState("");
  const [err, setErr] = useState("");
  const key = ["admin", "restore-since", day];
  const q = useQuery({ queryKey: key, queryFn: async () => (await api.get("/admin/users/restore-since", { params: { date: day } })).data, enabled: Boolean(day) });
  const d = q.data;
  const rows = (d?.revoked || []).filter((r) => hand || !r.by_hand);
  const byHand = (d?.revoked || []).filter((r) => r.by_hand).length;
  const act = async () => {
    setBusy(true); setErr(""); setMsg("");
    try {
      const { data } = await api.post("/admin/users/restore-since", { date: day, ids: rows.map((r) => r.id), open_tools: tools });
      qc.setQueryData(key, data);
      qc.invalidateQueries({ queryKey: ["admin", "users"] });
      setMsg(`${data.restored} accounts can log in again${tools ? `, with ${(data.tools || []).join(" and ")} open` : ""}.`);
    } catch (e) {
      setErr(apiError(e));
    } finally {
      setBusy(false); setSure(false);
    }
  };
  return (
    <Sheet open onClose={onClose} title="Restore revoked sign-ups" wide>
      <div className="space-y-4">
        <p className="text-[14px] text-bz-muted">Gives access back to every member who signed up <b className="text-bz-ink">on or after</b> this day (India time) and is revoked now, and opens the Presentation Builder and Website for them, so they keep both after the event. Coaches and admins are never touched.</p>
        <Field label="Signed up from">
          <Input type="date" value={day} onChange={(e) => { setDay(e.target.value); setSure(false); setMsg(""); }} className="sm:max-w-[220px]" data-testid="restore-since-date" />
        </Field>
        {q.isLoading && <Skeleton lines={3} />}
        {q.isError && <p className="text-sm text-bz-miss">{apiError(q.error)}</p>}
        {d && (
          <>
            <div className="flex flex-wrap gap-2 text-[13px]">
              <Chip tone="gold" data-testid="restore-since-count">{rows.length} to restore</Chip>
              <Chip>{d.revoked.length - byHand} locked by sign-up day</Chip>
              <Chip>{byHand} revoked by hand</Chip>
            </div>
            <label className="flex items-center gap-2 text-[14px]">
              <input type="checkbox" className="w-5 h-5 accent-[rgb(29_78_216)]" checked={hand} onChange={(e) => { setHand(e.target.checked); setSure(false); }} data-testid="restore-since-hand" />
              Include the {byHand} revoked by hand
            </label>
            <label className="flex items-center gap-2 text-[14px]">
              <input type="checkbox" className="w-5 h-5 accent-[rgb(29_78_216)]" checked={tools} onChange={(e) => { setTools(e.target.checked); setSure(false); }} data-testid="restore-since-tools" />
              Also open the Presentation Builder and Website for them
            </label>
            {rows.length > 0 && (
              <div className="max-h-[300px] overflow-y-auto border border-bz-line rounded-bzbtn">
                <Table rows={rows} cols={[
                  { key: "name", label: "Name" },
                  { key: "phone", label: "Phone" },
                  { key: "created_at", label: "Joined", render: (r) => dt(r.created_at) },
                  { key: "how", label: "Locked", render: (r) => (r.by_hand ? "By hand" : `Sign-up day ${r.lock_day}`) },
                ]} />
              </div>
            )}
            {rows.length > 0 && (
              <div className="flex flex-wrap gap-2 items-center">
                {sure
                  ? <Button loading={busy} onClick={act} data-testid="restore-since-confirm">Yes, restore {rows.length} accounts</Button>
                  : <Button onClick={() => setSure(true)} data-testid="restore-since-button">Restore these {rows.length} accounts</Button>}
                {sure && <Button variant="small" onClick={() => setSure(false)}>Cancel</Button>}
              </div>
            )}
          </>
        )}
        {msg && <p className="text-sm font-semibold text-bz-gold" role="status" data-testid="restore-since-done">{msg}</p>}
        {err && <p className="text-sm text-bz-miss" role="alert">{err}</p>}
      </div>
    </Sheet>
  );
}

export default function Users({ initialQ = "" }) {
  const [q, setQ] = useState(initialQ);
  const [term, setTerm] = useState(initialQ);
  const [plan, setPlan] = useState("");
  const [page, setPage] = useState(1);
  const [sel, setSel] = useState(null);
  const [lockOpen, setLockOpen] = useState(false);
  const [restoreOpen, setRestoreOpen] = useState(false);
  const [pageSize, setPageSize] = useState(0);
  useEffect(() => { const t = setTimeout(() => { setTerm(q.trim()); setPage(1); }, 300); return () => clearTimeout(t); }, [q]);
  const list = useAdmin("users", { q: term || undefined, plan: plan || undefined, page });
  const items = list.data?.items || [];
  const total = list.data?.total ?? 0;
  useEffect(() => { if (items.length > pageSize) setPageSize(items.length); }, [items.length, pageSize]);
  const pages = pageSize ? Math.max(1, Math.ceil(total / pageSize)) : 1;
  return (
    <div className="space-y-4">
      <Card className="flex flex-col sm:flex-row sm:items-center gap-3 justify-between">
        <div>
          <p className="font-bold text-[15px]">Members report</p>
          <p className="text-[13px] text-bz-muted">Every member in one spreadsheet: details, plan, sign-up and last login, and how many times they used each tool, with when they last used it.</p>
        </div>
        <a href={`${API_BASE}/admin/users/report.csv`} className="shrink-0 inline-flex items-center justify-center gap-2 min-h-[48px] px-5 rounded-bzbtn bg-bz-gold text-bz-on-accent font-bold text-[14.5px]" data-testid="admin-members-report">
          <Download className="w-4 h-4" aria-hidden /> Download members report (CSV)
        </a>
      </Card>
      <Card className="flex flex-col sm:flex-row sm:items-center gap-3 justify-between">
        <div>
          <p className="font-bold text-[15px]">Lock sign-ups from one day</p>
          <p className="text-[13px] text-bz-muted">Lock every free account that signed up on a chosen day. Preview the list first; you can unlock the day later.</p>
        </div>
        <Button variant="secondary" className="shrink-0" onClick={() => setLockOpen(true)} data-testid="admin-signup-lock-open">Lock sign-ups…</Button>
      </Card>
      <Card className="flex flex-col sm:flex-row sm:items-center gap-3 justify-between">
        <div>
          <p className="font-bold text-[15px]">Restore revoked sign-ups</p>
          <p className="text-[13px] text-bz-muted">Give access back to everyone revoked who signed up from a chosen day, and open the Presentation Builder and Website for them.</p>
        </div>
        <Button variant="secondary" className="shrink-0" onClick={() => setRestoreOpen(true)} data-testid="admin-restore-since-open">Restore sign-ups…</Button>
      </Card>
      <div className="flex flex-col sm:flex-row gap-2">
        <Input value={q} onChange={(e) => setQ(e.target.value)} placeholder="Search phone or name" className="sm:max-w-sm" data-testid="admin-user-search" />
        <Select value={plan} onChange={(e) => { setPlan(e.target.value); setPage(1); }} className="sm:w-48" data-testid="admin-user-plan">
          <option value="">All plans</option>
          {["free", "member", "l1", "l2"].map((p) => <option key={p} value={p}>{PLAN_LABEL[p]}</option>)}
        </Select>
      </div>
      <AdminLoadable q={list} what="users">
        {() => (
          <Card className="px-0 sm:px-5 py-2">
            <p className="text-sm text-bz-muted px-4 sm:px-0 py-2">{Number(total).toLocaleString("en-IN")} accounts</p>
            <Table rows={items} onRow={(r) => setSel(r.id)} cols={[
              { key: "phone", label: "Phone", render: (r) => <span className="font-bold text-bz-gold">{r.phone}</span> },
              { key: "name", label: "Name" },
              { key: "plan", label: "Plan", render: (r) => <Chip tone={PLAN_TONE[r.plan] || "muted"}>{PLAN_LABEL[r.plan] || r.plan}</Chip> },
              { key: "source", label: "Source" },
              { key: "created_at", label: "Joined", render: (r) => dt(r.created_at) },
              { key: "last_login_at", label: "Last login", render: (r) => dt(r.last_login_at) },
              { key: "paid_until", label: "Paid to", render: (r) => (r.paid_until ? hdate(r.paid_until) : "—") },
              { key: "status", label: "Status", render: (r) => (r.status === "revoked" ? <Chip tone="miss">revoked</Chip> : r.status || "active") },
            ]} empty="No users match." />
            <div className="flex items-center justify-between gap-2 px-4 sm:px-0 py-3">
              <Button variant="small" disabled={page <= 1} onClick={() => setPage((p) => p - 1)}>Previous</Button>
              <span className="text-sm text-bz-muted">Page {page} of {pages}</span>
              <Button variant="small" disabled={page >= pages || !items.length} onClick={() => setPage((p) => p + 1)}>Next</Button>
            </div>
          </Card>
        )}
      </AdminLoadable>
      {sel && <Detail id={sel} onClose={() => setSel(null)} />}
      {lockOpen && <SignupLock onClose={() => setLockOpen(false)} />}
      {restoreOpen && <RestoreSince onClose={() => setRestoreOpen(false)} />}
    </div>
  );
}
