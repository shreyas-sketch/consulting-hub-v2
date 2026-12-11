// Admin › Member websites: every site made in the Website tab (/i/<name>), who owns it, its design and colours,
// extra pages and enquiries. The team can take a site offline; the member then can't put it back live themselves
// (a rebuild doesn't either) until the team puts it back here.
import { useState } from "react";
import { useQueryClient } from "@tanstack/react-query";
import { ExternalLink } from "lucide-react";
import { api, apiError } from "@/lib/api";
import { Button, Card, Chip, ErrorLine, Input, Note } from "../components/ui";
import { AdminLoadable, dt, Kpi, Table, useAdmin } from "./shared";

const STATUS_TONE = { live: "gold", queued: "teal", building: "teal", failed: "miss" };

function Swatches({ p }) {
  if (!p) return null;
  return <span className="inline-flex gap-1">{[p.ink, p.accent, p.glow, p.mist].map((c, i) => <i key={`${c}-${i}`} className="w-3.5 h-3.5 rounded-full ring-1 ring-bz-line inline-block" style={{ background: c }} />)}</span>;
}

export default function AdminHostedSites() {
  const qc = useQueryClient();
  const q = useAdmin("hosted-sites");
  const [find, setFind] = useState("");
  const [busy, setBusy] = useState("");
  const [err, setErr] = useState("");
  const toggle = async (r) => {
    setBusy(r.id); setErr("");
    try {
      await api.post(`/admin/hosted-sites/${r.id}/visibility`, { online: !r.online });
      qc.invalidateQueries({ queryKey: ["admin", "hosted-sites"] });
    } catch (e) {
      setErr(apiError(e));
    } finally {
      setBusy("");
    }
  };
  return (
    <div className="space-y-4">
      <div>
        <h1 className="font-display text-[30px] font-[450]">Member websites</h1>
        <Note>Sites made in the Website tab. Taking one offline here stops the member putting it back live.</Note>
      </div>
      <AdminLoadable q={q} what="member websites">
        {(d) => {
          const all = (d.sites || []).filter((r) => !r.loadtest);
          const f = find.trim().toLowerCase();
          const rows = f ? all.filter((r) => `${r.slug} ${r.name} ${r.email} ${r.phone}`.toLowerCase().includes(f)) : all;
          return (
            <>
              <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
                <Kpi label="Websites" value={all.length} />
                <Kpi label="Live and online" value={all.filter((r) => r.status === "live" && r.online).length} tone="gold" />
                <Kpi label="Being written" value={all.filter((r) => r.status === "queued" || r.status === "building").length} />
                <Kpi label="Enquiries" value={all.reduce((n, r) => n + (r.enquiries || 0), 0)} />
              </div>
              <Card>
                <Input value={find} onChange={(e) => setFind(e.target.value)} placeholder="Find by name, web address, email or phone" className="mb-3" data-testid="admin-sites-search" />
                {err && <ErrorLine>{err}</ErrorLine>}
                <Table rows={rows} empty="No member websites yet." cols={[
                  { key: "slug", label: "Website", render: (r) => <a href={`/i/${r.slug}`} target="_blank" rel="noreferrer" className="text-bz-gold font-semibold inline-flex items-center gap-1">/i/{r.slug}<ExternalLink className="w-3.5 h-3.5" aria-hidden /></a> },
                  { key: "name", label: "Member", wrap: true, render: (r) => <span className="block"><b>{r.name || "—"}</b><span className="block text-[12px] text-bz-muted">{r.email || r.phone}</span></span> },
                  { key: "status", label: "Status", render: (r) => <span className="flex flex-wrap gap-1"><Chip tone={STATUS_TONE[r.status]}>{r.status}</Chip>{r.status === "live" && !r.online && <Chip tone={r.admin_offline ? "miss" : "muted"}>{r.admin_offline ? "Offline (team)" : "Offline"}</Chip>}</span> },
                  { key: "industry_label", label: "Industry", wrap: true },
                  { key: "template", label: "Design", render: (r) => <span className="inline-flex items-center gap-2">{r.template ? String(r.template).padStart(2, "0") : "—"}<Swatches p={r.palette} /></span> },
                  { key: "extra_pages", label: "Extra pages", right: true },
                  { key: "enquiries", label: "Enquiries", right: true },
                  { key: "updated_at", label: "Updated", render: (r) => dt(r.updated_at) },
                  { key: "act", label: "", render: (r) => r.status === "live" && (
                    <Button variant={r.online ? "danger" : "small"} loading={busy === r.id} onClick={() => toggle(r)} data-testid={`admin-site-visibility-${r.slug}`}>
                      {r.online ? "Take offline" : "Put back live"}
                    </Button>
                  ) },
                ]} />
              </Card>
            </>
          );
        }}
      </AdminLoadable>
    </div>
  );
}
