// Admin › Activity: how many participants have done each activity of the event day. Tap a row to see who has done it
// and who hasn't yet. Refreshes every 30 seconds so the team can follow the room. Optional sign-up date window.
import { useState } from "react";
import { Download, RefreshCw } from "lucide-react";
import { API_BASE } from "@/lib/api";
import { Button, Card, Field, Input, Segmented, Sheet, Skeleton } from "../components/ui";
import { AdminLoadable, dt, Kpi, Table, useAdmin } from "./shared";

// Calendar date in India (the backend reads these dates as IST days).
const iso = (d) => new Intl.DateTimeFormat("en-CA", { timeZone: "Asia/Kolkata" }).format(d);
const pct = (a, n) => (n ? `${Math.round((a / n) * 100)}%` : "0%");

function People({ row, range, onClose }) {
  const [done, setDone] = useState(true);
  const [q, setQ] = useState("");
  const params = { key: row?.key, done, q: q.trim() || undefined, ...range };
  const list = useAdmin("activity/people", params, { enabled: !!row });
  return (
    <Sheet open={!!row} onClose={onClose} title={row?.label || ""} wide>
      <div className="space-y-4" data-testid="activity-people">
        <Segmented label="Done or not yet" value={done ? "done" : "not"} onChange={(v) => setDone(v === "done")} testid="activity-people-tab"
          options={[{ value: "done", label: `Done (${row?.users ?? 0})` }, { value: "not", label: "Not yet" }]} />
        <Field label="Find a person"><Input value={q} onChange={(e) => setQ(e.target.value)} placeholder="Name or phone" data-testid="activity-people-q" /></Field>
        {list.isLoading ? <Skeleton lines={5} /> : (
          <>
            <p className="text-[13px] text-bz-muted">{list.data?.total ?? 0} {done ? "have done it" : "haven't done it yet"}{(list.data?.total ?? 0) > (list.data?.items?.length ?? 0) ? `, first ${list.data.items.length} shown` : ""}.</p>
            <Table rows={list.data?.items || []} empty={done ? "Nobody yet." : "Everyone has done it."}
              cols={[
                { key: "name", label: "Name", render: (r) => r.name || "—" },
                { key: "phone", label: "Phone" },
                { key: "joined", label: "Signed up", render: (r) => dt(r.joined) },
                ...(done ? [{ key: "at", label: "Done at", render: (r) => dt(r.at) }] : []),
              ]} />
          </>
        )}
      </div>
    </Sheet>
  );
}

export default function Activity() {
  const [mode, setMode] = useState("all");
  const today = iso(new Date());
  const [range, setRange] = useState({ start: today, end: today });
  const win = mode === "all" ? {} : range;
  const ok = mode === "all" || (range.start && range.end && range.start <= range.end);
  const q = useAdmin("activity", win, { enabled: !!ok, refetchInterval: 30000 });
  const [open, setOpen] = useState(null);
  const qs = new URLSearchParams(win).toString();
  const csv = `${API_BASE}/admin/activity.csv${qs ? `?${qs}` : ""}`;
  return (
    <div className="space-y-4">
      <Card className="space-y-3">
        <Segmented label="Which participants" value={mode} onChange={setMode} testid="activity-mode"
          options={[{ value: "all", label: "Everyone" }, { value: "window", label: "Signed up between" }]} />
        {mode === "window" && (
          <div className="grid grid-cols-2 gap-3 max-w-[460px]">
            <Field label="From"><Input type="date" value={range.start} onChange={(e) => setRange({ ...range, start: e.target.value })} data-testid="activity-start" /></Field>
            <Field label="To"><Input type="date" value={range.end} onChange={(e) => setRange({ ...range, end: e.target.value })} data-testid="activity-end" /></Field>
          </div>
        )}
        {!ok && <p className="text-sm text-bz-miss">The start date must be on or before the end date.</p>}
        <p className="text-[13px] text-bz-muted">Participants are member accounts (not the team or coaches). Each person counts once per activity. Tap an activity to see who has done it and who hasn't.</p>
      </Card>
      {ok && (
        <AdminLoadable q={q} what="the activity counts">
          {(d) => (
            <div className="space-y-4" data-testid="activity">
              <div className="grid grid-cols-2 md:grid-cols-3 gap-3">
                <Kpi label="Participants" value={d.participants} />
                <Kpi label="Did at least one activity" value={d.did_any} sub={pct(d.did_any, d.participants)} />
                <Kpi label={`Did all ${d.event_day_count} event-day activities`} value={d.did_everything} sub={pct(d.did_everything, d.participants)} tone="gold" />
              </div>
              {["Before the Desk", "Event day", "Opened by the team"].map((g) => (
                <Card key={g} className="p-0 overflow-hidden">
                  <p className="px-4 pt-3 pb-1 text-[12.5px] font-semibold text-bz-muted uppercase tracking-wide">{g}</p>
                  <ul>
                    {(d.rows || []).filter((r) => r.group === g).map((r) => (
                      <li key={r.key}>
                        <button type="button" onClick={() => setOpen(r)} data-testid={`activity-row-${r.key}`}
                          className="w-full text-left px-4 py-3 border-t border-bz-line hover:bg-bz-raised flex items-center gap-4 min-h-[56px]">
                          <span className="flex-1 min-w-0">
                            <span className="block text-[15px] font-semibold">{r.label}</span>
                            <span className="block h-1.5 mt-2 rounded-full bg-bz-raised overflow-hidden" aria-hidden>
                              <span className="block h-full bg-bz-gold rounded-full" style={{ width: `${Math.min(100, r.pct)}%` }} />
                            </span>
                          </span>
                          <span className="text-right shrink-0 tabular">
                            <span className="block text-[17px] font-display font-[500]"><b>{r.users}</b> <span className="text-bz-muted text-[14px]">of {d.participants}</span></span>
                            <span className="block text-[12.5px] text-bz-muted">{r.pct}%</span>
                          </span>
                        </button>
                      </li>
                    ))}
                  </ul>
                </Card>
              ))}
              <div className="flex flex-wrap items-center gap-3">
                <a href={csv} className="inline-flex items-center gap-2 min-h-[52px] px-6 rounded-bzbtn bg-bz-gold text-bz-on-accent font-extrabold text-[15px]" data-testid="activity-csv">
                  <Download className="w-4 h-4" aria-hidden /> Download per person (CSV)
                </a>
                <Button variant="secondary" onClick={() => q.refetch()} loading={q.isFetching} data-testid="activity-refresh">
                  <RefreshCw className="w-4 h-4" aria-hidden /> Refresh
                </Button>
                <span className="text-[13px] text-bz-muted">Updates every 30 seconds · last {dt(d.updated_at)}</span>
              </div>
            </div>
          )}
        </AdminLoadable>
      )}
      <People row={open} range={win} onClose={() => setOpen(null)} />
    </div>
  );
}
