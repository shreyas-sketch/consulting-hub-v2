// /app/plan-of-action — Plan of Action: what the member has now (from everything they did on the Desk; anything
// skipped is "Still to do"), what comes next for a launch-ready practice, and in what order. On screen and as a PDF.
import { useState } from "react";
import { Link } from "react-router-dom";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { Check, Circle, Download } from "lucide-react";
import { api, apiError, API_BASE } from "@/lib/api";
import { useAuth } from "@/context/AuthContext";
import { hdate } from "@/lib/format";
import { UsageLine } from "../components/common";
import { AiFrame, Button, Card, ErrorLine, Label, Loadable, PageHeader, Thinking } from "../components/ui";

const ORIGIN = API_BASE.replace(/\/api$/, "");

function Have({ items }) {
  return (
    <ul className="divide-y divide-bz-line" data-testid="poa-have">
      {items.map((i) => (
        <li key={i.key} className="py-2.5 flex items-start gap-3" data-testid={`poa-have-${i.key}`}>
          {i.done ? <Check className="w-5 h-5 mt-0.5 shrink-0 text-[#0f7a5c]" aria-hidden /> : <Circle className="w-5 h-5 mt-0.5 shrink-0 text-bz-faint" aria-hidden />}
          <div className="min-w-0 flex-1">
            <p className="text-[13px] text-bz-muted">{i.label}</p>
            {i.done ? (
              <p className="text-[15px] font-semibold">{i.value}{i.detail && <span className="block text-[13px] font-normal text-bz-muted">{i.detail}</span>}</p>
            ) : (
              <p className="text-[15px] text-bz-muted">Still to do · <Link to={i.link} className="text-bz-gold font-bold">Do it now</Link></p>
            )}
          </div>
        </li>
      ))}
    </ul>
  );
}

export function PlanBody({ p, pdfHref }) {
  return (
    <AiFrame title="Plan of Action" right={<span className="text-[12px] text-bz-muted">{hdate(p.at)}</span>}>
      <p className="text-[24px] font-display font-[500] leading-tight">{p.name ? `${p.name}'s plan` : "Your plan"}</p>
      {p.summary && <p className="mt-2 text-[15.5px] leading-relaxed" data-testid="poa-summary">{p.summary}</p>}
      <a href={pdfHref || `${ORIGIN}${p.pdf}`} className="mt-3 inline-flex items-center gap-1.5 text-[14.5px] font-bold text-bz-gold min-h-[40px]" data-testid="poa-pdf">
        <Download className="w-4 h-4" aria-hidden />Download the PDF
      </a>

      <h2 className="mt-6 text-[18px] font-bold"><span className="text-bz-gold mr-2">1</span>What you have now</h2>
      <Have items={p.have} />

      <h2 className="mt-6 text-[18px] font-bold"><span className="text-bz-gold mr-2">2</span>What comes next</h2>
      <div className="mt-2 grid sm:grid-cols-2 gap-3" data-testid="poa-next">
        {p.next.map((x) => (
          <div key={x.key} className="rounded-bzcard border border-bz-line bg-bz-panel p-3.5">
            <p className="font-bold text-[15px]">{x.title}</p>
            <p className="text-[14px] mt-1">{x.why}</p>
            <p className="text-[13.5px] mt-2 text-bz-muted"><span className="font-semibold text-bz-ink">First step: </span>{x.first}</p>
          </div>
        ))}
      </div>

      <h2 className="mt-6 text-[18px] font-bold"><span className="text-bz-gold mr-2">3</span>In what order</h2>
      <ol className="mt-2 space-y-3" data-testid="poa-steps">
        {p.steps.map((s) => (
          <li key={s.key} className="flex gap-3">
            <span className="w-8 h-8 shrink-0 rounded-full grid place-items-center bg-bz-gold text-bz-on-accent font-bold text-[14px]">{s.n}</span>
            <div className="min-w-0">
              <p className="font-bold text-[15px]">{s.title} <span className="text-[13px] font-semibold text-bz-muted">· {s.when}</span></p>
              <p className="text-[14px]">{s.do}</p>
              {s.done && <p className="text-[13px] text-bz-muted">Done when: {s.done}</p>}
            </div>
          </li>
        ))}
      </ol>
    </AiFrame>
  );
}

export default function PlanOfAction() {
  const { plan, refreshMe } = useAuth();
  const qc = useQueryClient();
  const q = useQuery({ queryKey: ["plan-of-action"], queryFn: async () => (await api.get("/plan-of-action")).data });
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState("");
  const usage = plan?.limits?.poa;
  const canRun = !usage || usage.limit == null || usage.used < usage.limit;
  const make = async () => {
    setErr(""); setBusy(true);
    try {
      const { data } = await api.post("/plan-of-action", {});
      qc.setQueryData(["plan-of-action"], (old) => ({ ...(old || {}), plan: data, have: data.have }));
      refreshMe(); window.scrollTo({ top: 0, behavior: "smooth" });
    } catch (e) { if (![402, 403].includes(e?.response?.status)) setErr(apiError(e)); } finally { setBusy(false); }
  };
  return (
    <div className="space-y-5">
      <PageHeader kicker="Plan of Action" ai title="Everything you did today," accent="and what comes next."
        sub="One plan in your name: what you have now, the pieces still to build for a launch-ready practice, and the order to build them in. Download it as a PDF." />
      <Loadable q={q} what="your Plan of Action">
        {(d) => {
          if (busy) return <AiFrame title="Plan of Action"><Thinking label="Putting together everything you did today" /></AiFrame>;
          return (
            <>
              {d.plan && <PlanBody p={d.plan} />}
              <Card>
                <Label>{d.plan ? "Made more progress since?" : `What goes into your plan (${d.done} of ${d.have.length} done)`}</Label>
                {!d.plan && <Have items={d.have} />}
                {!d.plan && d.done < d.have.length && <p className="text-[13.5px] text-bz-muted mt-2">You can make your plan now: anything still to do goes into it as a first step.</p>}
                <ErrorLine>{err}</ErrorLine>
                <Button variant={d.plan ? "secondary" : "ai"} className="w-full mt-4" onClick={make} disabled={!canRun} data-testid="poa-go">
                  {d.plan ? "Make my plan again" : "Make my Plan of Action"}
                </Button>
                <UsageLine usage={usage} what="plans" className="mt-2 text-center" />
              </Card>
            </>
          );
        }}
      </Loadable>
    </div>
  );
}
