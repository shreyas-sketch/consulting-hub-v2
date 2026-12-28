// The icon library (built by scripts/build_visual_icons.mjs) and its search.
import ICONS from "./icons.json";

export const ICON_NAMES = Object.keys(ICONS);
export const iconPaths = (name) => ICONS[name] || ICONS.circle;

// Everyday words → icon names, so "money" or "client" finds something.
const ALSO = {
  money: "indian-rupee wallet coins banknote piggy-bank hand-coins", cash: "banknote coins wallet indian-rupee", price: "tag tags badge-percent badge-indian-rupee",
  revenue: "trending-up indian-rupee chart-column-increasing", cost: "receipt calculator trending-down coins", profit: "trending-up coins piggy-bank", bank: "landmark vault credit-card",
  client: "handshake users user-check", customer: "users user-check store shopping-cart", people: "users users-round contact", team: "users users-round blocks", staff: "users id-card hard-hat",
  owner: "crown user briefcase", family: "users house heart", leader: "crown flag user-cog", hiring: "user-plus user-search", training: "graduation-cap presentation book-open",
  growth: "trending-up sprout chart-line rocket", sales: "shopping-cart handshake trending-up megaphone", marketing: "megaphone target speech", idea: "lightbulb brain sparkles",
  strategy: "compass map target telescope", plan: "map clipboard-list calendar route", goal: "target goal flag trophy", focus: "focus target crosshair", risk: "triangle-alert shield-alert octagon-alert",
  problem: "circle-alert bug triangle-alert", solution: "puzzle lightbulb circle-check key", process: "workflow settings route repeat", system: "settings server cog network", time: "clock hourglass timer calendar",
  fast: "zap rocket gauge", slow: "snowflake hourglass", quality: "badge-check award gem star", trust: "shield-check handshake heart-handshake", data: "database chart-column server", report: "file-chart-column clipboard-list presentation",
  law: "gavel scale landmark scroll-text", contract: "file-signature signature handshake", factory: "factory hard-hat cog forklift", warehouse: "warehouse package boxes forklift", stock: "boxes package warehouse",
  delivery: "truck package map-pin", supply: "truck container link", shop: "store shopping-bag shopping-basket", health: "heart-pulse stethoscope hospital", doctor: "stethoscope syringe pill", food: "utensils chef-hat apple",
  farm: "tractor wheat sprout", building: "building building-2 brick-wall construction", home: "house key-round", travel: "plane luggage map", phone: "phone smartphone headset", email: "mail send inbox",
  website: "globe app-window monitor", computer: "laptop monitor cpu", ai: "brain-circuit bot cpu sparkles", security: "lock shield key fingerprint", start: "play flag rocket", finish: "flag trophy circle-check",
  win: "trophy medal award crown", talk: "message-circle messages-square speech mic", meeting: "users calendar-check presentation handshake", learn: "book-open graduation-cap library", write: "pencil notebook-pen file-text",
  decision: "split signpost scale", choice: "split signpost list-checks", measure: "gauge ruler chart-line", review: "search clipboard-check eye", change: "refresh-cw shuffle repeat", network: "network share-2 waypoints globe",
  tax: "receipt-indian-rupee percent landmark", experience: "award history medal briefcase", referral: "share-2 users megaphone", shape: "circle square triangle diamond hexagon star",
};

export function searchIcons(q, limit = 60) {
  const words = q.toLowerCase().split(/[^a-z]+/).filter((w) => w.length > 1);
  if (!words.length) return ICON_NAMES.slice(0, limit);
  const score = new Map();
  const add = (n, s) => ICONS[n] && score.set(n, (score.get(n) || 0) + s);
  words.forEach((w) => {
    const stem = w.length > 4 ? w.replace(/(ies|es|s|ing)$/, "") : w;
    ICON_NAMES.forEach((n) => { const parts = n.split("-"); if (parts.includes(w)) add(n, 5); else if (n.includes(stem)) add(n, 3); });
    Object.entries(ALSO).forEach(([k, v]) => { if (k === w || (stem.length > 2 && k.startsWith(stem))) v.split(" ").forEach((n, i) => add(n, 4 - i * 0.3)); });
  });
  return [...score.entries()].sort((a, b) => b[1] - a[1]).slice(0, limit).map(([n]) => n);
}
