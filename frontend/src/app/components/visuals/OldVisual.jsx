// A visual made before Visual Builder pages (one framework, chart or mind map). Members can still open, edit, copy and
// download these; new ones are made on a page (app/visuals/editor/DocEditor.jsx).
import { useRef, useState } from "react";
import { useNavigate, useSearchParams } from "react-router-dom";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { api, apiError } from "@/lib/api";
import { hdate } from "@/lib/format";
import { BackLink } from "../common";
import { Button, Card, Chip, ErrorLine, Field, Input, Loadable, Note, OkLine, Segmented, Sheet } from "../ui";
import { KIND_LABEL, VisualSvg, downloadPng, downloadSvg, fileName } from ".";

// ---- the words editor: every text (and, for charts, every number) in the spec, as plain fields --------------------
const NAMES = {
  title: "Title", note: "Note under the picture", x_axis: "Across", y_axis: "Up", label: "Name", low: "Low end", high: "High end",
  quadrants: "Box", items: "Item", steps: "Step", levels: "Level", stages: "Stage", detail: "Detail", value: "Number",
  centre: "Centre", branches: "Branch", leaves: "Leaf", columns: "Column", rows: "Row", cells: "Cell", labels: "Label",
  series: "Series", name: "Name", values: "Value", unit: "Unit", x: "Across (0–100)", y: "Up (0–100)",
};
const QUAD = ["Top left", "Top right", "Bottom left", "Bottom right"];

function fieldsOf(node, path = []) {
  if (typeof node === "string") return [{ path, kind: "text" }];
  if (typeof node === "number") return [{ path, kind: "number" }];
  if (Array.isArray(node)) return node.flatMap((x, i) => fieldsOf(x, [...path, i]));
  if (node && typeof node === "object") return Object.keys(node).filter((k) => k !== "chart").flatMap((k) => fieldsOf(node[k], [...path, k]));
  return [];
}

function nameOf(path) {
  const out = [];
  for (let i = 0; i < path.length; i += 1) {
    const p = path[i];
    if (typeof p === "number") continue;
    const idx = typeof path[i + 1] === "number" ? path[i + 1] : null;
    if (p === "quadrants" && idx != null) out.push(QUAD[idx] || `Box ${idx + 1}`);
    else out.push(`${NAMES[p] || p}${idx != null ? ` ${idx + 1}` : ""}`);
  }
  return out.join(" · ");
}

const getIn = (o, path) => path.reduce((a, k) => (a == null ? a : a[k]), o);
function setIn(o, path, v) {
  if (!path.length) return v;
  const [k, ...rest] = path;
  const copy = Array.isArray(o) ? [...o] : { ...o };
  copy[k] = setIn(o[k], rest, v);
  return copy;
}

function SpecEditor({ spec, onChange }) {
  const fields = fieldsOf(spec);
  return (
    <div className="space-y-3">
      {fields.map((f) => {
        const key = f.path.join(".");
        const v = getIn(spec, f.path);
        return (
          <Field key={key} label={nameOf(f.path)}>
            {f.kind === "number"
              ? <Input type="number" inputMode="decimal" step="any" value={v} onChange={(e) => onChange(setIn(spec, f.path, e.target.value === "" ? 0 : Number(e.target.value)))} data-testid={`edit-${key}`} />
              : <Input value={v} maxLength={key === "title" ? 80 : 140} onChange={(e) => onChange(setIn(spec, f.path, e.target.value))} data-testid={`edit-${key}`} />}
          </Field>
        );
      })}
    </div>
  );
}

// ---- one visual -----------------------------------------------------------------------------------------------------
export default function OldVisual({ id }) {
  const qc = useQueryClient();
  const nav = useNavigate();
  const [params, setParams] = useSearchParams();
  const box = useRef(null);
  const [theme, setTheme] = useState("dark");
  const [draft, setDraft] = useState(null);
  const [busy, setBusy] = useState("");
  const [err, setErr] = useState("");
  const [ok, setOk] = useState("");
  const q = useQuery({ queryKey: ["visual", id], queryFn: async () => (await api.get(`/visuals/${id}`)).data });
  const editing = draft || (params.get("edit") === "1" && q.data ? q.data.spec : null);
  const svg = () => box.current?.querySelector("svg");

  const closeEdit = () => { setDraft(null); if (params.get("edit")) setParams({}, { replace: true }); };
  const save = async () => {
    setErr(""); setBusy("save");
    try {
      const { data } = await api.put(`/visuals/${id}`, { spec: editing });
      qc.setQueryData(["visual", id], data); qc.invalidateQueries({ queryKey: ["visuals"] });
      closeEdit(); setOk("Saved.");
    } catch (e) { setErr(apiError(e)); } finally { setBusy(""); }
  };
  const duplicate = async () => {
    setErr(""); setBusy("dup");
    try {
      const { data } = await api.post(`/visuals/${id}/duplicate`);
      qc.setQueryData(["visual", data.id], data); qc.invalidateQueries({ queryKey: ["visuals"] });
      nav(`/app/visuals/${data.id}?edit=1`);
    } catch (e) { setErr(apiError(e)); } finally { setBusy(""); }
  };
  const remove = async () => {
    if (!window.confirm("Delete this visual? This cannot be undone.")) return;
    try { await api.delete(`/visuals/${id}`); qc.invalidateQueries({ queryKey: ["visuals"] }); nav("/app/visuals"); } catch (e) { setErr(apiError(e)); }
  };
  const png = async (title) => {
    setErr("");
    try { await downloadPng(svg(), fileName(title, "png"), 2); } catch { setErr("The PNG couldn't be made on this device. Try Download SVG."); }
  };

  return (
    <div className="space-y-4">
      <BackLink to="/app/visuals">All visuals</BackLink>
      <Loadable q={q} what="this visual" lines={8}>
        {(v) => (
          <>
            <div className="flex flex-wrap items-center gap-2">
              <Chip tone="teal">{KIND_LABEL[v.kind]}</Chip>
              <span className="text-[13px] text-bz-muted">{hdate(v.updated_at || v.at)}</span>
              {v.copied_from && <Chip>Copy</Chip>}
            </div>
            <div className="rounded-bzcard border border-bz-line overflow-x-auto" data-testid="visual-preview">
              <div ref={box} className="min-w-[720px] sm:min-w-0"><VisualSvg kind={v.kind} spec={v.spec} theme={theme} /></div>
            </div>
            <Card>
              <div className="flex flex-wrap items-center justify-between gap-3">
                <Segmented label="Background" value={theme} onChange={setTheme} testid="visual-theme"
                  options={[{ value: "dark", label: "Dark" }, { value: "light", label: "Light" }]} />
                <Note>Light is for slides with a white background.</Note>
              </div>
              <div className="mt-4 grid gap-2 sm:grid-cols-2">
                <Button onClick={() => png(v.spec.title)} data-testid="visual-png">Download PNG</Button>
                <Button variant="secondary" onClick={() => downloadSvg(svg(), fileName(v.spec.title, "svg"))} data-testid="visual-svg">Download SVG</Button>
                <Button variant="secondary" onClick={() => { setOk(""); setDraft(v.spec); }} data-testid="visual-edit">Edit the words</Button>
                <Button variant="quiet" loading={busy === "dup"} onClick={duplicate} data-testid="visual-duplicate">Make a copy to edit</Button>
              </div>
              <ErrorLine>{err}</ErrorLine>
              <OkLine>{ok}</OkLine>
              <Note className="mt-3">Editing, copying and downloading are free. They don't use up a visual.</Note>
              <div className="mt-4 pt-4 border-t border-bz-line">
                <Button variant="danger" onClick={remove} data-testid="visual-delete">Delete</Button>
              </div>
            </Card>
            <Sheet open={!!editing} onClose={closeEdit} title="Edit the words" wide>
              {editing && (
                <div className="space-y-4">
                  <div className="rounded-bzcard border border-bz-line overflow-hidden"><VisualSvg kind={v.kind} spec={editing} theme={theme} /></div>
                  <SpecEditor spec={editing} onChange={setDraft} />
                  <ErrorLine>{err}</ErrorLine>
                  <div className="flex gap-2">
                    <Button className="flex-1" loading={busy === "save"} onClick={save} data-testid="visual-save">Save changes</Button>
                    <Button variant="secondary" onClick={closeEdit}>Cancel</Button>
                  </div>
                </div>
              )}
            </Sheet>
          </>
        )}
      </Loadable>
    </div>
  );
}
