// A scene that draws itself: the title first, then every shape, icon and word in the order it was drawn. Lines run along
// their length, the rest rises into place. People who ask their device for less motion see the finished picture.
import { useEffect, useLayoutEffect, useRef, useState } from "react";
import SceneSvg from "./SceneSvg";

const PHONE = "(max-width: 639px)";
export function usePhone() {
  const [on, setOn] = useState(() => window.matchMedia(PHONE).matches);
  useEffect(() => { const m = window.matchMedia(PHONE); const f = () => setOn(m.matches); m.addEventListener("change", f); return () => m.removeEventListener("change", f); }, []);
  return on;
}

const EASE = "cubic-bezier(.2,.7,.2,1)";

export default function Reveal({ scene, title, play = true, className = "" }) {
  const box = useRef(null);
  useLayoutEffect(() => {
    const svg = box.current.querySelector("svg");
    if (!play || !svg.animate || window.matchMedia?.("(prefers-reduced-motion: reduce)").matches) return undefined;
    const all = [...svg.children].filter((n) => n.dataset.el !== "bg" && n.tagName !== "linearGradient");
    const first = all.filter((n) => ["title", "note"].includes(n.dataset.el));
    const rest = all.filter((n) => !first.includes(n));
    const step = Math.min(110, 2300 / Math.max(1, rest.length));
    const runs = [...first, ...rest].map((n, i) => {
      const delay = i < first.length ? i * 180 : 420 + (i - first.length) * step;
      const o = { delay, duration: 520, easing: EASE, fill: "backwards" };
      const line = n.tagName === "path" && n.getAttribute("fill") === "none" && !n.getAttribute("stroke-dasharray");
      if (line) {
        const len = n.getTotalLength();
        return n.animate([{ strokeDasharray: `${len} ${len}`, strokeDashoffset: len, opacity: 0 }, { opacity: 1, offset: 0.05 }, { strokeDasharray: `${len} ${len}`, strokeDashoffset: 0, opacity: 1 }], { ...o, duration: 650 });
      }
      return n.animate([{ opacity: 0, translate: "0 14px" }, { opacity: getComputedStyle(n).opacity, translate: "0 0" }], o);
    });
    return () => runs.forEach((r) => r.cancel());
  }, [scene, play]);
  return <div ref={box}><SceneSvg scene={scene} title={title} className={className} /></div>;
}
