// Admin › Website templates: review the 100 layouts in batches of 25 before members get them. Until any template is
// approved, every template is handed out; once some are approved, only approved ones are (least used first).
// Preview shows each template with sample content (rich and sparse), any page, on a computer or phone width.
import { useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { Check, Eye, Monitor, Smartphone, X } from "lucide-react";
import { api, apiError } from "@/lib/api";
import { Button, Card, Chip, ErrorLine, Note, Segmented, Select, Sheet, Spinner } from "../components/ui";
import { AdminLoadable, Kpi, useAdmin } from "./shared";

const TONE = { approved: "gold", rejected: "miss", awaiting: "muted" };

function Preview({ n, d, onClose, setStatus, status }) {
  const [sample, setSample] = useState(0);
  const [page, setPage] = useState("home");
  const [mobile, setMobile] = useState(false);
  const q = useQuery({
    queryKey: ["admin", "site-template-preview", n, sample, page],
    queryFn: async () => (await api.get(`/admin/site-templates/${n}/preview`, { params: { sample, page } })).data,
  });
  return (
    <Sheet open onClose={onClose} title={`Template ${String(n).padStart(2, "0")}`} wide>
      <div className="flex flex-wrap gap-2 items-center mb-3">
        <Select value={sample} onChange={(e) => setSample(Number(e.target.value))} className="!w-auto" aria-label="Sample content">
          {d.samples.map((s, i) => <option key={s} value={i}>{s}</option>)}
        </Select>
        <Select value={page} onChange={(e) => setPage(e.target.value)} className="!w-auto" aria-label="Page">
          {d.pages.map((p) => <option key={p} value={p}>{p}</option>)}
        </Select>
        <Segmented label="Width" value={mobile ? "m" : "d"} onChange={(v) => setMobile(v === "m")}
          options={[{ value: "d", label: <Monitor className="w-4 h-4" aria-label="Computer" /> }, { value: "m", label: <Smartphone className="w-4 h-4" aria-label="Phone" /> }]} />
        <span className="flex-1" />
        <Chip tone={TONE[status]}>{status}</Chip>
        <Button variant="small" onClick={() => setStatus(n, "approved")} data-testid="template-approve"><Check className="w-4 h-4" aria-hidden /> Approve</Button>
        <Button variant="small" onClick={() => setStatus(n, "rejected")} data-testid="template-reject"><X className="w-4 h-4" aria-hidden /> Reject</Button>
      </div>
      <div className="rounded-bzcard border border-bz-line bg-bz-raised overflow-hidden grid place-items-center">
        {q.isLoading ? <div className="p-10"><Spinner /></div>
          : q.isError ? <ErrorLine>{apiError(q.error)}</ErrorLine>
            : <iframe title={`Template ${n} preview`} sandbox="" srcDoc={q.data.html} className="block border-0 bg-white" style={{ width: mobile ? 390 : "100%", height: 640 }} />}
      </div>
    </Sheet>
  );
}

export default function AdminSiteTemplates() {
  const qc = useQueryClient();
  const q = useAdmin("site-templates");
  const [open, setOpen] = useState(null);
  const [err, setErr] = useState("");
  const [busy, setBusy] = useState("");
  const refresh = () => qc.invalidateQueries({ queryKey: ["admin", "site-templates"] });
  const act = async (key, fn) => {
    setBusy(key); setErr("");
    try { await fn(); refresh(); } catch (e) { setErr(apiError(e)); } finally { setBusy(""); }
  };
  const setStatus = (n, status) => act(`s${n}`, () => api.post(`/admin/site-templates/${n}/status`, { status }));
  return (
    <div className="space-y-4">
      <div>
        <h1 className="font-display text-[30px] font-[450]">Website templates</h1>
        <Note>Members get only approved templates once any are approved (the least used first). Before that, all 100 are in use.</Note>
      </div>
      {err && <ErrorLine>{err}</ErrorLine>}
      <AdminLoadable q={q} what="website templates">
        {(d) => {
          const batches = [...new Set(d.templates.map((t) => t.batch))];
          const byN = Object.fromEntries(d.templates.map((t) => [t.n, t]));
          return (
            <>
              <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
                <Kpi label="Templates built" value={d.built} />
                <Kpi label="Approved" value={d.approved} tone="gold" sub={d.approved ? "Only these are handed out" : "None yet: all are in use"} />
                <Kpi label="Rejected" value={d.templates.filter((t) => t.status === "rejected").length} />
                <Kpi label="Next member gets" value={d.next ? String(d.next).padStart(2, "0") : "—"} />
              </div>
              {batches.map((b) => {
                const ts = d.templates.filter((t) => t.batch === b);
                return (
                  <Card key={b} data-testid={`template-batch-${b}`}>
                    <div className="flex flex-wrap items-center gap-2 mb-3">
                      <h2 className="font-display text-[22px] font-[450]">Batch {b}</h2>
                      <Chip>{ts.filter((t) => t.status === "approved").length} of {ts.length} approved</Chip>
                      <span className="flex-1" />
                      <Button variant="small" loading={busy === `b${b}`} onClick={() => act(`b${b}`, () => api.post("/admin/site-templates/approve-batch", { batch: b }))} data-testid={`template-approve-batch-${b}`}>
                        Approve the batch (skips rejected)
                      </Button>
                    </div>
                    <div className="grid sm:grid-cols-2 lg:grid-cols-3 gap-2">
                      {ts.map((t) => (
                        <article key={t.n} className="p-3 rounded-bzbtn border border-bz-line bg-bz-raised/40" data-testid={`template-${t.n}`}>
                          <div className="flex items-center gap-2">
                            <b className="font-display text-[18px]">{String(t.n).padStart(2, "0")}</b>
                            <Chip tone={TONE[t.status]}>{t.status}</Chip>
                            {t.assigned.length > 0 && <Chip tone="teal" title={t.assigned.map((a) => a.name || a.email).join(", ")}>{t.assigned.length} member{t.assigned.length > 1 ? "s" : ""}</Chip>}
                          </div>
                          <p className="text-[12.5px] text-bz-muted mt-1">{t.hero} · {t.header} · {t.kit}</p>
                          <div className="flex gap-1.5 mt-2">
                            <Button variant="small" onClick={() => setOpen(t.n)} data-testid={`template-preview-${t.n}`}><Eye className="w-4 h-4" aria-hidden /> Preview</Button>
                            {t.status !== "approved" && <Button variant="small" loading={busy === `s${t.n}`} onClick={() => setStatus(t.n, "approved")} aria-label={`Approve ${t.n}`}><Check className="w-4 h-4" aria-hidden /></Button>}
                            {t.status !== "rejected" && <Button variant="small" loading={busy === `s${t.n}`} onClick={() => setStatus(t.n, "rejected")} aria-label={`Reject ${t.n}`}><X className="w-4 h-4" aria-hidden /></Button>}
                          </div>
                        </article>
                      ))}
                    </div>
                  </Card>
                );
              })}
              {open && <Preview n={open} d={d} status={byN[open]?.status || "awaiting"} setStatus={setStatus} onClose={() => setOpen(null)} />}
            </>
          );
        }}
      </AdminLoadable>
    </div>
  );
}
