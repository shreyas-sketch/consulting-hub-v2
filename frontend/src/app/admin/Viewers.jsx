// Admin › Team viewers: teammates who can follow the Activity page and nothing else of the admin panel. Added by mobile
// number; they log in with that number (OTP) and land on Activity. Removing gives a switched-over member account back.
import { useState } from "react";
import { useQueryClient } from "@tanstack/react-query";
import { api, apiError } from "@/lib/api";
import { Button, Card, Chip, ErrorLine, Field, Input, Note, OkLine } from "../components/ui";
import { AdminLoadable, dt, Table, useAdmin } from "./shared";

export default function Viewers() {
  const qc = useQueryClient();
  const q = useAdmin("viewers");
  const [f, setF] = useState({ name: "", phone: "" });
  const [busy, setBusy] = useState(null);
  const [ok, setOk] = useState("");
  const [err, setErr] = useState("");
  const done = () => qc.invalidateQueries({ queryKey: ["admin", "viewers"] });
  const add = async (e) => {
    e.preventDefault();
    setOk(""); setErr(""); setBusy("add");
    try {
      const { data } = await api.post("/admin/viewers", f);
      setOk(`${data.name} added. They log in with ${data.phone} and see the Activity page.`);
      setF({ name: "", phone: "" });
      done();
    } catch (x) { setErr(apiError(x)); } finally { setBusy(null); }
  };
  const remove = async (v) => {
    if (!window.confirm(`Remove ${v.name || v.phone} as a team viewer?`)) return;
    setOk(""); setErr(""); setBusy(v.id);
    try {
      await api.delete(`/admin/viewers/${v.id}`);
      setOk(`${v.name || v.phone} removed.`);
      done();
    } catch (x) { setErr(apiError(x)); } finally { setBusy(null); }
  };
  return (
    <div className="space-y-4">
      <Card className="space-y-3">
        <Note>Team viewers see the Activity page only: how many participants did each activity, and who. They can't change anything. They log in on the normal login page with their mobile number.</Note>
        <form onSubmit={add} className="flex flex-col sm:flex-row gap-2 sm:items-end">
          <Field label="Name" className="sm:w-56"><Input value={f.name} onChange={(e) => setF({ ...f, name: e.target.value })} maxLength={80} required data-testid="viewer-name" /></Field>
          <Field label="Mobile number" className="sm:w-48"><Input type="tel" inputMode="numeric" value={f.phone} onChange={(e) => setF({ ...f, phone: e.target.value })} placeholder="98765 43210" maxLength={16} required data-testid="viewer-phone" /></Field>
          <Button type="submit" loading={busy === "add"} disabled={f.name.trim().length < 2 || f.phone.replace(/\D/g, "").length < 10} data-testid="viewer-add">Add team viewer</Button>
        </form>
        {err && <ErrorLine>{err}</ErrorLine>}
        {ok && <OkLine>{ok}</OkLine>}
      </Card>
      <AdminLoadable q={q} what="the team viewers">
        {(d) => (
          <Card>
            <Table rows={(d.items || []).filter((v) => v.active)} empty="No team viewers yet."
              cols={[
                { key: "name", label: "Name", render: (v) => <>{v.name || "—"}{v.switched ? <Chip className="ml-2">was a member account</Chip> : null}</> },
                { key: "phone", label: "Mobile" },
                { key: "added_at", label: "Added", render: (v) => dt(v.added_at) },
                { key: "last_login_at", label: "Last login", render: (v) => dt(v.last_login_at) },
                { key: "x", label: "", right: true, render: (v) => <Button variant="secondary" onClick={() => remove(v)} loading={busy === v.id} data-testid={`viewer-remove-${v.id}`}>Remove</Button> },
              ]} />
          </Card>
        )}
      </AdminLoadable>
    </div>
  );
}
