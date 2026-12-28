// The program button that ends an event activity. The team sets its words and link in Admin › Settings; without a link
// it opens the plans page with L1 first.
import { ArrowRight } from "lucide-react";
import { track } from "@/lib/attribution";
import { LinkButton } from "./ui";

export default function ProgramButton({ program, surface, className = "" }) {
  const tapped = () => track("program_clicked", { surface });
  if (!program.link) return <LinkButton to={`/app/plans?plan=l1&from=${surface}`} onClick={tapped} className={`w-full sm:w-auto ${className}`} data-testid="program-button">{program.label}</LinkButton>;
  return (
    <a href={program.link} target="_blank" rel="noopener noreferrer" onClick={tapped} data-testid="program-button"
      className={`w-full sm:w-auto inline-flex items-center justify-center gap-2 min-h-[52px] px-6 rounded-bzbtn bg-bz-gold text-bz-on-accent font-bold text-[16px] ${className}`}>{program.label} <ArrowRight className="w-4 h-4" aria-hidden /></a>
  );
}
