// Pure changes to a visual. Every function returns a new visual.
export const uid = () => Math.random().toString(36).slice(2, 10);

export const getIn = (o, ref) => ref.split(".").reduce((a, k) => (a == null ? a : a[k]), o);
export function setIn(o, ref, value) {
  const [k, ...rest] = Array.isArray(ref) ? ref : ref.split(".");
  const copy = Array.isArray(o) ? [...o] : { ...o };
  copy[k] = rest.length ? setIn(o?.[k] ?? {}, rest, value) : value;
  return copy;
}
export const setData = (v, ref, value) => ({ ...v, data: setIn(v.data, ref, value) });
export const setEl = (v, id, patch) => ({ ...v, el: { ...v.el, [id]: { ...v.el?.[id], ...patch } } });
export const setExtra = (v, id, patch) => ({ ...v, extras: (v.extras || []).map((x) => (x.id === id ? { ...x, ...patch } : x)) });

export const LIST = { items: "items", matrix: "items", sides: "sides", map: "branches", flow: "nodes", chart: "labels" };
export const LIMITS = { items: [2, 8], matrix: [4, 4], sides: [2, 4], map: [2, 8], flow: [3, 14], chart: [2, 12] };

const blank = (v, n) => ({
  items: { label: "New point", detail: "", icon: "star", value: "" },
  sides: { label: "New side", icon: "star", points: [{ label: "New point", detail: "" }] },
  map: { label: "New branch", icon: "star", leaves: [] },
  flow: { id: `n${uid().slice(0, 5)}`, label: "New step", type: "step" },
  chart: `Item ${n + 1}`,
}[v.shape]);

// Reorder, add to or cut the visual's main list. order = old positions in their new order, -1 for a new one. The
// member's colours and touches follow their item.
export function reorder(v, order) {
  const key = LIST[v.shape];
  const old = v.data[key];
  const data = { ...v.data, [key]: order.map((i) => (i < 0 ? blank(v, old.length) : old[i])) };
  if (v.shape === "chart") data.series = v.data.series.map((s) => ({ ...s, values: order.map((i) => (i < 0 ? 0 : s.values[i])) }));
  if (v.shape === "flow") {
    const ids = new Set(data.nodes.map((x) => x.id));
    data.edges = v.data.edges.filter((e) => ids.has(e.from) && ids.has(e.to));
    const last = old[old.length - 1];
    if (order.includes(-1) && last) data.edges.push({ from: last.id, to: data.nodes[order.indexOf(-1)].id, label: "" });
  }
  const at = (i) => order.indexOf(Number(i));
  const colors = {};
  if (v.shape === "chart" && v.data.series.length > 1) Object.assign(colors, v.colors);      // colours belong to the series
  else Object.entries(v.colors || {}).forEach(([i, c]) => { if (at(i) >= 0) colors[at(i)] = c; });
  const el = {};
  Object.entries(v.el || {}).forEach(([id, o]) => {
    const m = id.match(/^([a-z]+)\.(\d+)(.*)$/);
    if (!m || m[1] !== key) el[id] = o;
    else if (at(m[2]) >= 0) el[`${key}.${at(m[2])}${m[3]}`] = o;
  });
  return { ...v, data, colors, el };
}

// A new layout puts things in new places, so moves and sizes go; colours and hidden parts stay.
export function setLayout(v, layout) {
  const el = {};
  Object.entries(v.el || {}).forEach(([id, { fill, hide }]) => { if (fill || hide) el[id] = { ...(fill && { fill }), ...(hide && { hide }) }; });
  return { ...v, layout, el };
}
// A new style brings its own colours.
export function setStyle(v, style) {
  const { look, font, bg, mode, colors, ...rest } = v;
  const el = {};
  Object.entries(v.el || {}).forEach(([id, { fill, ...o }]) => { if (Object.keys(o).length) el[id] = o; });
  return { ...rest, style, el };
}

// Saved form: `el` is a list (element names have dots, which don't suit the database as field names).
export const toWire = (v) => ({ ...v, el: Object.entries(v.el || {}).map(([id, o]) => ({ id, ...o })) });
export const fromWire = (v) => ({ ...v, el: Object.fromEntries((v.el || []).map(({ id, ...o }) => [id, o])) });
