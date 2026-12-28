// The options for a passage: every idea drawn in several layouts, each in a different style. Picking one is free.
import { useMemo, useState } from "react";
import { Button, Note, Select, Thinking } from "../../components/ui";
import { layoutsFor } from "../scene";
import { STYLES } from "../styles";
import { Thumb } from "./bits";

export const WANTS = [["", "Best fit"], ["list", "List"], ["steps", "Steps or timeline"], ["cycle", "Cycle"], ["levels", "Pyramid or layers"], ["funnel", "Funnel"], ["causes", "Causes"], ["outcomes", "Results"],
  ["bridge", "Problem to goal"], ["compare", "Comparison"], ["iceberg", "Iceberg"], ["overlap", "Overlapping circles"], ["map", "Mind map"], ["matrix", "2x2 matrix"], ["flow", "Flowchart"], ["growth", "Growth"], ["numbers", "Key numbers"], ["chart", "Chart"]];
const NAME = Object.fromEntries(WANTS);
const TOUR = ["festival", "desk", "daybreak", "nightmarket", "whiteboard", "lagoon", "terracotta", "midnight", "orchard", "boardroom", "blueprint", "inkblue"];

export function optionsOf(set, style) {
  const lists = set.ideas.map((idea, n) => layoutsFor(idea).filter((l) => l.families.includes(idea.family)).slice(0, set.ideas.length > 3 ? 4 : 7).map((l) => ({ idea, layout: l, n })));
  const out = [];
  for (let r = 0; lists.some((l) => l[r]); r += 1) lists.forEach((l) => { if (l[r]) out.push(l[r]); });     // every idea once, then each again
  return out.map((o, i) => ({ key: `${o.n}-${o.layout.key}`, name: o.layout.name, kind: NAME[o.idea.family], visual: { ...o.idea, layout: o.layout.key, style: style || TOUR[i % TOUR.length] } }));
}

export default function IdeasPanel({ set, busy, brand, onPick, onAgain, canRun, usage }) {
  const [style, setStyle] = useState("");
  const [want, setWant] = useState(set?.want || "");
  const options = useMemo(() => (set ? optionsOf(set, style) : []), [set, style]);
  if (busy) return <div className="p-4"><Thinking label="Reading your text and drawing options" /><Note>This can take up to a minute.</Note><div className="mt-4 space-y-3">{[0, 1, 2].map((i) => <div key={i} className="skeleton h-36 rounded-bzcard" />)}</div></div>;
  if (!set) return null;
  return (
    <div className="p-4 space-y-3">
      <Note>Pick one to put it under your text. You can change everything later.</Note>
      <Select value={style} onChange={(e) => setStyle(e.target.value)} aria-label="Style of the options" data-testid="ideas-style">
        <option value="">Mixed styles</option>
        {brand && <option value="brand">{brand.name}</option>}
        {STYLES.map((s) => <option key={s.key} value={s.key}>{s.name}</option>)}
      </Select>
      <div className="space-y-3" data-testid="ideas-list">
        {options.map((o) => <Thumb key={`${o.key}-${o.visual.style}`} visual={o.visual} brand={brand} label={o.kind === o.name ? o.name : `${o.name} · ${o.kind}`} onClick={() => onPick(o.visual)} testid={`idea-${o.key}`} />)}
      </div>
      <div className="pt-3 border-t border-bz-line space-y-2">
        <p className="text-[14px] font-semibold">Want something else?</p>
        <Select value={want} onChange={(e) => setWant(e.target.value)} aria-label="Kind of visual" data-testid="ideas-want">{WANTS.map(([k, n]) => <option key={k} value={k}>{n}</option>)}</Select>
        <Button variant="ai" className="w-full" disabled={!canRun} onClick={() => onAgain(want)} data-testid="ideas-again">Make new options</Button>
        <Note className="text-center">Uses 1 visual.{usage?.limit != null ? ` ${Math.max(0, usage.limit - usage.used)} left${usage.once ? "" : " this month"}.` : ""}</Note>
      </div>
    </div>
  );
}
