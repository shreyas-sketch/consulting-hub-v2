// Builds the Visual Builder icon library from lucide-react (ISC licence): every icon as plain SVG path strings, so the
// same data draws on screen, in SVG/PNG, and (sent as paths) in PowerPoint and PDF.
//   node scripts/build_visual_icons.mjs
// Writes frontend/src/app/visuals/icons.json ({name: [d, …]}) and backend/assets/visual_icons.json ([name, …]).
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const dir = path.join(root, "frontend/node_modules/lucide-react/dist/esm/icons");
const NAMES = `activity alarm-clock ambulance anchor app-window archive armchair atom award baby badge-check badge-indian-rupee badge-percent
banknote barcode battery-charging bell bike binoculars blocks bolt book book-open bookmark bot box boxes brain brain-circuit brain-cog brick-wall
briefcase briefcase-business brush bug building building-2 bus cable calculator calendar calendar-check calendar-clock calendar-days camera car
chart-area chart-bar chart-candlestick chart-column chart-column-increasing chart-gantt chart-line chart-network chart-pie chart-scatter
chart-no-axes-combined check check-check circle-alert circle-check circle-dollar-sign circle-gauge circle-help circle-play circle-user circle-x
clapperboard clipboard clipboard-check clipboard-list clock cloud cloud-cog cloud-upload code cog coffee coins combine compass component
construction contact container cpu credit-card crosshair crown database dice-5 dna door-open download drafting-compass droplet dumbbell ear earth
eye eye-off factory fan feather file file-chart-column file-check file-search file-text files filter fingerprint flag flame flask-conical flower
focus folder folder-open footprints forklift fuel funnel gauge gavel gem gift git-branch git-merge globe goal graduation-cap grid-3x3 hammer
hand hand-coins hand-heart hand-helping handshake hard-hat hash headphones headset heart heart-handshake heart-pulse hexagon history hospital
hourglass house id-card image inbox indian-rupee infinity info key key-round keyboard kanban lamp landmark languages laptop layers layout-dashboard
leaf library life-buoy lightbulb link link-2 list-checks list-ordered list-todo lock lock-open luggage magnet mail map map-pin maximize medal megaphone
message-circle message-square message-square-quote messages-square mic microscope milestone minimize monitor moon mountain mountain-snow mouse-pointer-click
navigation network newspaper notebook-pen nut octagon-alert orbit package package-check package-open paintbrush palette paperclip party-popper
pause pen-tool pencil pencil-ruler percent phone phone-call pickaxe pie-chart piggy-bank pill pin plane play plug plug-zap plus podcast power
presentation printer puzzle pyramid qr-code quote radar radio radio-tower receipt receipt-indian-rupee recycle refresh-cw repeat ribbon rocket
rotate-ccw route ruler sailboat satellite-dish save scale scan-search school scissors scroll-text search search-check send server settings settings-2 shapes share-2
shield shield-alert shield-check ship ship-wheel shirt shopping-bag shopping-basket shopping-cart shovel shrink shuffle signature signpost siren
skull sliders-horizontal smartphone smile snowflake sofa speech split sprout square-check-big stamp star stethoscope sticky-note store sun sunrise swords
syringe table tablet tag tags target telescope tent test-tube thermometer thumbs-down thumbs-up ticket timer tornado tractor traffic-cone train-front
trash-2 trees trending-down trending-up triangle-alert trophy truck tv umbrella university unplug upload user user-check user-cog user-minus
user-plus user-round-search user-search user-x users users-round utensils vault video vote wallet warehouse watch waves waypoints webhook weight wheat wifi
wind workflow wrench x zap zoom-in arrow-right arrow-up-right arrow-left-right arrow-up-down circle square triangle diamond octagon pentagon frown meh
badge-dollar-sign banknote-arrow-up banknote-arrow-down cake chef-hat cherry apple bean bed church clipboard-pen concierge-bell cone cuboid glasses grape
hotel map-pinned mic-vocal monitor-smartphone panels-top-left pointer rainbow ship refrigerator shower-head sigma sparkles spline stars tickets-plane
toy-brick tree-pine tree-palm tree-deciduous truck-electric wallet-cards washing-machine cctv circuit-board hand-metal land-plot
list-filter bell-ring book-user book-check file-signature file-warning folder-kanban file-spreadsheet message-circle-question message-circle-warning
package-search package-x plane-takeoff scan-line server-cog shield-x square-kanban user-round users-2 clock-alert calendar-x heart-crack link-2-off`
  .split(/\s+/).filter(Boolean);

const n = (v) => Number(v);
const f = (v) => String(Math.round(v * 1000) / 1000);
const ellipse = (cx, cy, rx, ry) => `M${f(cx - rx)} ${f(cy)}A${f(rx)} ${f(ry)} 0 1 1 ${f(cx + rx)} ${f(cy)}A${f(rx)} ${f(ry)} 0 1 1 ${f(cx - rx)} ${f(cy)}Z`;

// "m1 2 3 4" → "M1 2l3 4": the paths of an icon can then be joined into one.
function absoluteStart(d) {
  if (d[0] !== "m") return d;
  const num = "[-+]?(?:\\d*\\.\\d+|\\d+)";
  const m = new RegExp(`^m\\s*(${num})[\\s,]*(${num})[\\s,]*`).exec(d);
  const rest = d.slice(m[0].length);
  return `M${m[1]} ${m[2]}${/^[-+.\d]/.test(rest) ? "l" : ""}${rest}`;
}

function toPath(tag, a) {
  if (tag === "path") return absoluteStart(a.d);
  if (tag === "circle") return ellipse(n(a.cx), n(a.cy), n(a.r), n(a.r));
  if (tag === "ellipse") return ellipse(n(a.cx), n(a.cy), n(a.rx), n(a.ry));
  if (tag === "line") return `M${a.x1} ${a.y1}L${a.x2} ${a.y2}`;
  if (tag === "polyline" || tag === "polygon") {
    const p = a.points.trim().split(/[\s,]+/);
    let d = "";
    for (let i = 0; i < p.length; i += 2) d += `${i ? "L" : "M"}${p[i]} ${p[i + 1]}`;
    return d + (tag === "polygon" ? "Z" : "");
  }
  if (tag === "rect") {
    const [x, y, w, h] = [n(a.x || 0), n(a.y || 0), n(a.width), n(a.height)];
    const r = Math.min(n(a.rx ?? a.ry ?? 0), w / 2, h / 2);
    if (!r) return `M${x} ${y}H${f(x + w)}V${f(y + h)}H${x}Z`;
    const c = (ex, ey) => `A${r} ${r} 0 0 1 ${f(ex)} ${f(ey)}`;
    return `M${f(x + r)} ${y}H${f(x + w - r)}${c(x + w, y + r)}V${f(y + h - r)}${c(x + w - r, y + h)}H${f(x + r)}${c(x, y + h - r)}V${f(y + r)}${c(x + r, y)}Z`;
  }
  throw new Error(`unknown tag ${tag}`);
}

const out = {};
const missing = [];
for (const name of [...new Set(NAMES)].sort()) {
  let file = path.join(dir, `${name}.js`);
  if (!fs.existsSync(file)) { missing.push(name); continue; }
  let src = fs.readFileSync(file, "utf8");
  const alias = src.match(/export \{ default \} from ['"]\.\/(.+?)\.js['"]/);
  if (alias) { file = path.join(dir, `${alias[1]}.js`); src = fs.readFileSync(file, "utf8"); }
  const m = src.match(/const __iconNode = (\[[\s\S]*?\]);\nconst /);
  if (!m) { missing.push(name); continue; }
  out[name] = Function(`return ${m[1]}`)().map(([tag, a]) => toPath(tag, a));
}
fs.mkdirSync(path.join(root, "frontend/src/app/visuals"), { recursive: true });
fs.writeFileSync(path.join(root, "frontend/src/app/visuals/icons.json"), JSON.stringify(out));
fs.writeFileSync(path.join(root, "backend/assets/visual_icons.json"), JSON.stringify(Object.keys(out)));
console.log(`${Object.keys(out).length} icons; not in this lucide version: ${missing.join(", ") || "none"}`);
