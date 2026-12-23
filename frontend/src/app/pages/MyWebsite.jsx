// /app/website — the Website tab (handoff: Website_Tab_Handoff.md). Every account answers a few questions (or uses
// their finalized Niche Blueprint) and gets a live 4-page site at /i/<name>, written by AI in one of 100 layouts with
// colours that suit their industry. States: no site → form; queued → place in line; building → writing; failed →
// message + form; live → the live card, a preview, extra pages and Employz.ai code (L2 Mentorship), and enquiries.
// The page polls while the site or an extra page is being written.
import { useEffect, useRef, useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import {
  Check, CheckCircle2, Code2, Copy, ExternalLink, Eye, EyeOff, FilePlus2, ImagePlus, Inbox, Palette, Pencil, Sparkles,
  Trash2, TriangleAlert, Upload,
} from "lucide-react";
import { api, apiError, API_BASE } from "@/lib/api";
import { Gate } from "../components/common";
import { hdate } from "@/lib/format";
import {
  Button, Card, Chip, ErrorLine, Field, Input, Label, Note, OkLine, PageHeader, Select, Spinner, Textarea,
} from "../components/ui";

const host = () => window.location.host;
const siteUrl = (slug) => `${window.location.origin}/i/${slug}`;

const FIELDS = [
  { key: "what_you_do", label: "What do you do, and who do you help?", hint: "Who your clients are, the problem you solve and the result they get.", rows: 4, nicheOptional: true },
  { key: "services", label: "Your services and fees", hint: "Name each service with its duration and fee, if you want fees shown. Leave blank and we will describe your services from your niche.", rows: 4 },
  { key: "proof", label: "Results and proof", hint: "Real results, numbers or client quotes only. Put each quote in quote marks with the client's name and role, e.g. \"Stock-outs fell to two days a month.\" - Anil Shah, Owner, Shah Pharma. Quotes appear as testimonials on your home page. Nothing is invented; leave blank if you have none yet.", rows: 3 },
  { key: "about", label: "Your background", hint: "Years of experience, roles held, qualifications.", rows: 3 },
];
const CONTACT = [
  { key: "email", label: "Email shown on the site", type: "email", max: 120 },
  { key: "phone", label: "Phone or WhatsApp", type: "tel", max: 30 },
  { key: "linkedin", label: "LinkedIn profile link", type: "text", max: 200 },
  { key: "city", label: "City", type: "text", max: 80 },
  { key: "booking_url", label: "Booking link (optional)", type: "text", max: 300 },
];
const EZ_STEPS = [
  "In Employz.ai, open Sites › Websites and create a new website (blank).",
  "Add one page for each page below, with exactly the path shown (home, about, services, contact…).",
  "Open a page in the builder, add one full-width section with a single column, and drop a Custom HTML/JS element into it.",
  "Press Copy code for that page below, paste it into the element, save and publish. Repeat for the other pages.",
  "On the Contact page (and Free Resources, if you added it), add an Employz.ai Form element directly below the code block so enquiries land in your Employz.ai contacts.",
  "Connect your domain under Settings › Domains and choose Home as the default page.",
];

// One place for every call: the answer carries the whole site, written straight into the query cache.
function useSiteCall() {
  const qc = useQueryClient();
  const [busy, setBusy] = useState("");
  const [err, setErr] = useState("");
  const call = async (key, fn) => {
    setBusy(key); setErr("");
    try {
      const { data } = await fn();
      if (data?.site !== undefined) qc.setQueryData(["my-website"], (d) => (d ? { ...d, site: data.site } : d));
      return data || {};
    } catch (e) {
      const code = e?.response?.data?.detail?.code;
      if (code !== "locked" && code !== "limit") setErr(apiError(e));   // those open the upgrade sheet instead
      return null;
    } finally {
      setBusy("");
    }
  };
  return { busy, err, setErr, call };
}

function useCopy() {
  const [done, setDone] = useState("");
  const copy = (key, text) => navigator.clipboard?.writeText(text).then(() => { setDone(key); setTimeout(() => setDone((d) => (d === key ? "" : d)), 2000); });
  return { done, copy };
}

// ---------------------------------------------------------------------------------------------------- the form ----
function ImageUpload({ kind, label, site, call, busy }) {
  const ref = useRef(null);
  const has = site?.[kind];
  const upload = (file) => {
    if (!file) return;
    const fd = new FormData();
    fd.append("file", file);
    call(kind, () => api.post(`/my-website/asset/${kind}`, fd));
  };
  return (
    <div className="flex gap-3 items-start" data-testid={`website-${kind}-upload`}>
      <div className="w-16 h-16 shrink-0 rounded-bzbtn border border-bz-line bg-bz-raised grid place-items-center overflow-hidden">
        {has ? <img src={`${API_BASE}/public/site-assets/${site.id}/${kind}?v=${site.asset_v[kind]}`} alt={label} className="w-full h-full object-cover" data-testid={`website-${kind}-preview`} />
          : <ImagePlus className="w-6 h-6 text-bz-faint" aria-hidden />}
      </div>
      <div className="min-w-0">
        <p className="text-[14px] font-semibold">{label}</p>
        <Note>PNG, JPG or WebP, under 5 MB. Optional.</Note>
        <div className="flex gap-2 mt-2 flex-wrap">
          <Button variant="small" loading={busy === kind} onClick={() => ref.current?.click()} data-testid={`website-${kind}-upload-button`}>
            <Upload className="w-4 h-4" aria-hidden /> {has ? "Replace" : "Upload"}
          </Button>
          {has && <Button variant="small" onClick={() => call(`rm-${kind}`, () => api.delete(`/my-website/asset/${kind}`))} data-testid={`website-${kind}-remove-button`}><Trash2 className="w-4 h-4" aria-hidden /> Remove</Button>}
        </div>
        <input ref={ref} type="file" accept="image/png,image/jpeg,image/webp" hidden onChange={(e) => { upload(e.target.files?.[0]); e.target.value = ""; }} data-testid={`website-${kind}-file-input`} />
      </div>
    </div>
  );
}

function WebsiteForm({ meta, site, onCancel }) {
  const { busy, err, call } = useSiteCall();
  const [slug, setSlug] = useState(site?.slug || "");
  const [slugState, setSlugState] = useState(null);
  const [a, setA] = useState({ display_name: meta.default_name, email: meta.default_email, use_niche: true, ...(site?.answers || {}) });
  const set = (k, v) => setA((x) => ({ ...x, [k]: v }));
  const useNiche = meta.has_niche && a.use_niche !== false;

  useEffect(() => {
    if (slug.trim().length < 3) { setSlugState(null); return undefined; }
    const t = setTimeout(() => {
      api.get("/my-website/slug-available", { params: { slug } }).then(({ data }) => setSlugState(data)).catch(() => setSlugState(null));
    }, 350);
    return () => clearTimeout(t);
  }, [slug]);

  const submit = async (e) => {
    e.preventDefault();
    const r = await call("build", () => api.post("/my-website/build", { slug, answers: { ...a, use_niche: useNiche } }));
    if (r && onCancel) onCancel();
  };

  return (
    <form onSubmit={submit} className="space-y-5" data-testid="website-form">
      <Card className="space-y-4">
        <div><Label className="mb-1">Step 1</Label><h2 className="font-display text-[24px] font-[450]">Your website address</h2></div>
        <Field label="Web address">
          <div className="flex items-stretch rounded-bzbtn border border-bz-line-strong bg-bz-card focus-within:border-bz-gold overflow-hidden">
            <span className="hidden sm:flex items-center px-3 bg-bz-raised text-bz-muted text-[14px] border-r border-bz-line whitespace-nowrap">{host()}/i/</span>
            <input className="flex-1 min-w-0 min-h-[48px] px-3.5 bg-transparent outline-none text-[16px]" value={slug} onChange={(e) => setSlug(e.target.value.toLowerCase())}
              placeholder="your-name" maxLength={40} required aria-label="Web address name" data-testid="website-slug-input" />
          </div>
        </Field>
        {slugState && (
          <p className={`flex items-center gap-1.5 text-[13.5px] font-semibold ${slugState.available ? "text-bz-gold" : "text-bz-miss"}`} data-testid="website-slug-status">
            {slugState.available ? <CheckCircle2 className="w-4 h-4" aria-hidden /> : <TriangleAlert className="w-4 h-4" aria-hidden />}
            {slugState.available ? `${host()}/i/${slugState.slug} is available` : slugState.message}
          </p>
        )}
        <Field label="Name shown on the site">
          <Input value={a.display_name || ""} onChange={(e) => set("display_name", e.target.value)} maxLength={80} placeholder="Your name or firm name" data-testid="website-display-name-input" />
        </Field>
      </Card>

      <Card className="space-y-4">
        <div><Label className="mb-1">Step 2</Label><h2 className="font-display text-[24px] font-[450]">Your business</h2></div>
        {meta.has_niche ? (
          <label className="flex gap-3 items-start p-3 rounded-bzbtn border border-bz-line bg-bz-raised/60 cursor-pointer" data-testid="website-niche-toggle">
            <input type="checkbox" className="mt-1 w-5 h-5 accent-[rgb(29_78_216)]" checked={useNiche} onChange={(e) => set("use_niche", e.target.checked)} data-testid="website-use-niche-checkbox" />
            <span><b className="flex items-center gap-1.5 text-[15px]"><Sparkles className="w-4 h-4 text-bz-teal" aria-hidden /> Use my finalized niche</b>
              <span className="block text-[13.5px] text-bz-muted mt-0.5">We found your Niche Blueprint from Niche Snapshot. The site is written from it, so the answers below are optional.</span></span>
          </label>
        ) : (
          <Note className="!text-[14px]" data-testid="website-no-niche-note">No finalized niche found yet, so tell us about your business below. You can rebuild the site once your niche is ready.</Note>
        )}
        {FIELDS.map((f) => (
          <Field key={f.key} label={`${f.label}${f.nicheOptional && !useNiche ? " *" : ""}`} hint={f.hint}>
            <Textarea rows={f.rows} className="!min-h-0" value={a[f.key] || ""} onChange={(e) => set(f.key, e.target.value)} maxLength={f.key === "what_you_do" ? 2000 : 3000}
              required={f.nicheOptional && !useNiche} data-testid={`website-${f.key.replace(/_/g, "-")}-input`} />
          </Field>
        ))}
      </Card>

      <Card className="space-y-4">
        <div><Label className="mb-1">Step 3</Label><h2 className="font-display text-[24px] font-[450]">How visitors reach you</h2></div>
        <Note>Add an email or a phone number. Your site also gets an enquiry form; messages arrive in this tab and in your inbox.</Note>
        <div className="grid sm:grid-cols-2 gap-4">
          {CONTACT.map((f) => (
            <Field key={f.key} label={f.label}>
              <Input type={f.type} value={a[f.key] || ""} onChange={(e) => set(f.key, e.target.value)} maxLength={f.max} data-testid={`website-${f.key.replace(/_/g, "-")}-input`} />
            </Field>
          ))}
        </div>
      </Card>

      <Card className="space-y-4">
        <div><Label className="mb-1">Step 4</Label><h2 className="font-display text-[24px] font-[450]">Photo and logo</h2></div>
        <div className="grid sm:grid-cols-2 gap-5">
          <ImageUpload kind="photo" label="Your photo" site={site} call={call} busy={busy} />
          <ImageUpload kind="logo" label="Your logo" site={site} call={call} busy={busy} />
        </div>
      </Card>

      {err && <ErrorLine>{err}</ErrorLine>}
      <div className="flex flex-wrap gap-3 items-center">
        <Button type="submit" loading={busy === "build"} disabled={slugState && !slugState.available} data-testid="website-build-button">
          <Sparkles className="w-4 h-4" aria-hidden /> {site?.has_pages ? "Rebuild my website" : "Create my website"}
        </Button>
        {onCancel && <Button variant="secondary" onClick={onCancel} data-testid="website-form-cancel-button">Cancel</Button>}
        <Note>Takes about a minute. {site?.has_pages ? "Your design and colours stay the same; the text is rewritten." : "It goes live as soon as it is ready."}</Note>
      </div>
    </form>
  );
}

// ----------------------------------------------------------------------------------------------- the live site ----
function Swatches({ palette }) {
  if (!palette) return null;
  return (
    <span className="inline-flex gap-1 align-middle" data-testid="website-palette">
      {[palette.ink, palette.accent, palette.glow, palette.mist].map((c, i) => <i key={`${c}-${i}`} className="w-4 h-4 rounded-full ring-1 ring-bz-line inline-block" style={{ background: c }} title={c} />)}
    </span>
  );
}

function LiveSite({ site, onEdit }) {
  const { busy, err, call } = useSiteCall();
  const { done, copy } = useCopy();
  const url = siteUrl(site.slug);
  return (
    <Card className="space-y-4" data-testid="website-live-card">
      <div className="flex flex-wrap items-center gap-2">
        <Chip tone={site.online ? "solid" : "muted"} data-testid="website-status-chip">{site.online ? "Live" : "Offline"}</Chip>
        {site.admin_offline && <Chip tone="miss">Taken offline by the team</Chip>}
      </div>
      <a href={url} target="_blank" rel="noreferrer" className="block font-display text-[22px] sm:text-[26px] text-bz-gold break-all hover:underline" data-testid="website-live-url">{url.replace(/^https?:\/\//, "")}</a>
      <p className="text-[14px] text-bz-muted flex flex-wrap items-center gap-2">
        <span>Design {String(site.template).padStart(2, "0")}</span><span aria-hidden>·</span>
        <span data-testid="website-industry">{site.industry_label || site.industry}</span><Swatches palette={site.palette} />
      </p>
      <div className="flex flex-wrap gap-2">
        <a href={url} target="_blank" rel="noreferrer" className="inline-flex items-center gap-2 min-h-[44px] px-4 rounded-bzbtn bg-bz-gold text-bz-on-accent font-bold text-[14px] hover:bg-bz-gold-light" data-testid="website-open-button">
          <ExternalLink className="w-4 h-4" aria-hidden /> Open website
        </a>
        <Button variant="quiet" onClick={() => copy("link", url)} data-testid="website-copy-link-button">
          {done === "link" ? <Check className="w-4 h-4" aria-hidden /> : <Copy className="w-4 h-4" aria-hidden />} {done === "link" ? "Copied" : "Copy link"}
        </Button>
        {site.can_recolour && <Button variant="quiet" loading={busy === "colours"} onClick={() => call("colours", () => api.post("/my-website/colours"))} data-testid="website-colours-button"><Palette className="w-4 h-4" aria-hidden /> Different colours</Button>}
        <Button variant="quiet" onClick={onEdit} data-testid="website-edit-button"><Pencil className="w-4 h-4" aria-hidden /> Change answers and rebuild</Button>
        <Button variant="quiet" loading={busy === "vis"} disabled={!site.online && site.admin_offline} onClick={() => call("vis", () => api.post("/my-website/visibility", { online: !site.online }))} data-testid="website-visibility-button">
          {site.online ? <><EyeOff className="w-4 h-4" aria-hidden /> Take offline</> : <><Eye className="w-4 h-4" aria-hidden /> Put live</>}
        </Button>
      </div>
      {err && <ErrorLine>{err}</ErrorLine>}
      {site.online && (
        <div className="rounded-bzcard border border-bz-line overflow-hidden bg-white" data-testid="website-preview">
          <iframe title="Website preview" sandbox="allow-same-origin" className="w-full h-[560px] block border-0"
            src={`${API_BASE}/my-website/preview/home?t=${encodeURIComponent(site.updated_at || "")}`} />
        </div>
      )}
      {site.online && site.sample_testimonials && (
        <Note className="!text-[14px]" data-testid="website-sample-testimonials-note">
          The testimonials on your home page are samples, so you can see where they go. Only you see them; visitors don't.
          Add real client quotes in Results and proof and rebuild to show them on your live site.
        </Note>
      )}
    </Card>
  );
}

// --------------------------------------------------------------------------------------- extra pages (L2) ----
function PageForm({ type, initial, rewrite, onDone, onCancel }) {
  const { busy, err, call } = useSiteCall();
  const [answers, setAnswers] = useState(initial || {});
  const submit = async (e) => {
    e.preventDefault();
    if (await call("page", () => api.post("/my-website/pages", { key: type.key, answers }))) onDone();
  };
  return (
    <form className="space-y-4 mt-4 p-4 rounded-bzbtn border border-bz-line bg-bz-raised/50" onSubmit={submit} data-testid={`extra-page-form-${type.key}`}>
      <Note className="!text-[14px]"><b className="text-bz-ink">{type.label}</b>: {type.holds}. Every question is optional; what you leave blank is written from your niche, without made-up names, quotes or figures.</Note>
      {type.questions.map((q) => (
        <Field key={q.id} label={q.label} hint={`Example: ${q.example}`}>
          <Textarea rows={3} className="!min-h-0" maxLength={3000} value={answers[q.id] || ""} onChange={(e) => setAnswers({ ...answers, [q.id]: e.target.value })} data-testid={`extra-page-answer-${q.id}`} />
        </Field>
      ))}
      {err && <ErrorLine>{err}</ErrorLine>}
      <div className="flex flex-wrap gap-2">
        <Button type="submit" variant="ai" loading={busy === "page"} data-testid="extra-page-submit-button">{rewrite ? "Rewrite page" : type.key === "privacy" ? "Add page" : "Write page"}</Button>
        <Button variant="secondary" onClick={onCancel} data-testid="extra-page-cancel-button">Cancel</Button>
      </div>
    </form>
  );
}

function ExtraPages({ site, types }) {
  const { busy, err, call } = useSiteCall();
  const [picked, setPicked] = useState("");
  const [editing, setEditing] = useState("");
  const [confirm, setConfirm] = useState("");
  const added = Object.fromEntries(site.extra_pages.map((p) => [p.key, p]));
  const typeOf = (key) => types.find((t) => t.key === key);
  const done = () => { setPicked(""); setEditing(""); };
  return (
    <Card data-testid="extra-pages-section">
      <div className="flex items-center gap-2 flex-wrap">
        <FilePlus2 className="w-5 h-5 text-bz-gold" aria-hidden />
        <h2 className="font-display text-[22px] font-[450]">Extra pages</h2>
        <Chip data-testid="extra-pages-count">{site.extra_pages.length}</Chip>
        <Chip tone="gold">L2 Mentorship</Chip>
      </div>
      <Note className="mt-1 mb-3">Add more pages to your website. Each is written in your design and colours and joins your site menu.</Note>
      <Select value={picked} onChange={(e) => { setPicked(e.target.value); setEditing(""); }} aria-label="Add a page" data-testid="extra-page-select">
        <option value="">Add a page…</option>
        {types.map((t) => <option key={t.key} value={t.key} disabled={Boolean(added[t.key])}>{t.label}{added[t.key] ? " (added)" : ` - ${t.holds}`}</option>)}
      </Select>
      {picked && <PageForm key={picked} type={typeOf(picked)} onDone={done} onCancel={() => setPicked("")} />}
      {err && <div className="mt-3"><ErrorLine>{err}</ErrorLine></div>}
      <div className="mt-4 divide-y divide-bz-line">
        {site.extra_pages.map((p) => {
          const writing = p.status === "queued" || p.status === "building";
          return (
            <article key={p.key} className="py-3" data-testid={`extra-page-${p.key}`}>
              <div className="flex flex-wrap items-center gap-2">
                <b className="text-[15px]">{p.label}</b>
                <Chip tone={writing ? "teal" : p.status === "failed" ? "miss" : "solid"} data-testid={`extra-page-status-${p.key}`}>{writing ? "Writing your page" : p.status === "failed" ? "Not written" : "Live"}</Chip>
                {writing && <Spinner label="Writing" />}
                <span className="flex-1" />
                {p.live && <a className="inline-flex items-center gap-1.5 text-[13px] font-semibold text-bz-gold min-h-[40px] px-2" href={`/i/${site.slug}/${p.key}`} target="_blank" rel="noreferrer" data-testid={`extra-page-open-${p.key}`}><ExternalLink className="w-4 h-4" aria-hidden /> Open</a>}
                {!writing && <Button variant="small" onClick={() => { setEditing(editing === p.key ? "" : p.key); setPicked(""); }} data-testid={`extra-page-edit-${p.key}`}><Pencil className="w-4 h-4" aria-hidden /> Change answers</Button>}
                {confirm === p.key
                  ? <Button variant="danger" loading={busy === `rm-${p.key}`} onClick={() => call(`rm-${p.key}`, () => api.delete(`/my-website/pages/${p.key}`)).then(() => setConfirm(""))} data-testid={`extra-page-remove-confirm-${p.key}`}>Yes, remove</Button>
                  : <Button variant="small" onClick={() => setConfirm(p.key)} data-testid={`extra-page-remove-${p.key}`}><Trash2 className="w-4 h-4" aria-hidden /> Remove</Button>}
              </div>
              {p.error && <div className="mt-2"><ErrorLine>{p.error}</ErrorLine></div>}
              {editing === p.key && <PageForm type={typeOf(p.key)} initial={p.answers} rewrite onDone={done} onCancel={() => setEditing("")} />}
            </article>
          );
        })}
      </div>
    </Card>
  );
}

function EmployzCode({ updatedAt }) {
  const { done, copy } = useCopy();
  const q = useQuery({
    queryKey: ["my-website-employz", updatedAt],
    queryFn: async () => (await api.get("/my-website/employz", { params: { origin: window.location.origin } })).data,
  });
  const pages = q.data?.pages;
  return (
    <Card data-testid="employz-section">
      <div className="flex items-center gap-2 flex-wrap">
        <Code2 className="w-5 h-5 text-bz-gold" aria-hidden />
        <h2 className="font-display text-[22px] font-[450]">Take this website to your own domain on Employz.ai</h2>
      </div>
      <Note className="mt-1">The same pages, as code ready to paste into Employz.ai. Your design, colours and text stay exactly as they are here.</Note>
      <ol className="mt-4 space-y-2" data-testid="employz-steps">
        {EZ_STEPS.map((t, i) => (
          <li key={t} className="flex gap-3 text-[14.5px]"><b className="w-6 h-6 shrink-0 rounded-full bg-bz-gold-tint text-bz-gold grid place-items-center text-[12px]">{i + 1}</b><span>{t}</span></li>
        ))}
      </ol>
      {q.isLoading && <div className="mt-4"><Spinner /></div>}
      {q.isError && <div className="mt-4" data-testid="employz-unavailable"><ErrorLine>{apiError(q.error, "The code could not be prepared. Please reload the page.")}</ErrorLine></div>}
      <div className="mt-4 grid sm:grid-cols-2 gap-3">
        {(pages || []).map((p) => (
          <article key={p.page} className="p-4 rounded-bzbtn border border-bz-line bg-bz-raised/40 space-y-2" data-testid={`employz-page-${p.page}`}>
            <div className="flex flex-wrap items-center gap-2"><b>{p.label}</b><Chip>Path: {p.path}</Chip>{done === p.page && <OkLine>Copied</OkLine>}</div>
            <p className="text-[13px]"><span className="text-bz-muted">SEO title </span>{p.seo_title}</p>
            {p.meta_description && <p className="text-[13px]"><span className="text-bz-muted">Description </span>{p.meta_description}</p>}
            <div className="flex flex-wrap gap-2">
              <Button variant="small" onClick={() => copy(p.page, p.code)} data-testid={`employz-copy-${p.page}`}><Copy className="w-4 h-4" aria-hidden /> Copy code</Button>
              <Button variant="small" onClick={() => copy(`${p.page}-seo`, `${p.seo_title}\n${p.meta_description}`)} data-testid={`employz-copy-seo-${p.page}`}>{done === `${p.page}-seo` ? "Copied" : "Copy SEO text"}</Button>
            </div>
          </article>
        ))}
      </div>
      <Note className="mt-4">Your photo and logo load from the Desk, so keep your Desk account active. If you change your answers and rebuild here, copy the code again.</Note>
    </Card>
  );
}

function Enquiries({ count }) {
  const q = useQuery({ queryKey: ["my-website-enquiries", count], queryFn: async () => (await api.get("/my-website/enquiries")).data });
  const rows = q.data?.enquiries;
  return (
    <Card data-testid="website-enquiries">
      <div className="flex items-center gap-2">
        <Inbox className="w-5 h-5 text-bz-gold" aria-hidden />
        <h2 className="font-display text-[22px] font-[450]">Enquiries</h2>
        <Chip data-testid="website-enquiry-count">{rows ? rows.length : count}</Chip>
      </div>
      {rows && rows.length === 0 && <Note className="mt-2" data-testid="website-enquiries-empty">No messages yet. Share your website link on LinkedIn and WhatsApp to get your first enquiry.</Note>}
      <div className="mt-3 divide-y divide-bz-line">
        {(rows || []).map((r) => (
          <article key={r.id} className="py-3" data-testid={`website-enquiry-${r.id}`}>
            <div className="flex flex-wrap justify-between gap-2"><b>{r.name}</b><time className="text-[13px] text-bz-muted">{hdate(r.created_at)}</time></div>
            <p className="text-[13.5px] mt-0.5"><a className="text-bz-gold" href={`mailto:${r.email}`}>{r.email}</a>{r.phone ? <> · <a className="text-bz-gold" href={`tel:${r.phone}`}>{r.phone}</a></> : null}</p>
            <p className="text-[14.5px] mt-1.5 whitespace-pre-line">{r.message}</p>
          </article>
        ))}
      </div>
    </Card>
  );
}

export default function MyWebsite() {
  return <Gate feature="my_website"><MyWebsitePage /></Gate>;
}

function MyWebsitePage() {
  const [editing, setEditing] = useState(false);
  const q = useQuery({
    queryKey: ["my-website"],
    queryFn: async () => (await api.get("/my-website")).data,
    refetchInterval: (query) => {
      const s = query.state.data?.site;
      const writing = s && (s.status === "queued" || s.status === "building" || (s.extra_pages || []).some((p) => p.status === "queued" || p.status === "building"));
      return writing ? 5000 : false;
    },
  });
  const meta = q.data;
  const site = meta?.site;
  const busy = site?.status === "building" || site?.status === "queued";
  const showForm = meta && (editing || !site || site.status === "draft" || (site.status === "failed" && !site.has_pages));

  return (
    <div className="max-w-[980px] space-y-5" data-testid="website-page">
      <PageHeader kicker="Your online presence" title="Website"
        sub="Answer a few questions and get a live website for your consulting practice, designed for your niche and hosted here." />
      {q.isLoading && <Spinner />}
      {q.isError && <ErrorLine>{apiError(q.error, "Could not load your website.")}</ErrorLine>}
      {site?.status === "failed" && <ErrorLine data-testid="website-build-error">{site.error || "We could not write your website this time. Please try again."}</ErrorLine>}
      {busy && (
        <Card className="flex gap-4 items-start" data-testid={site.status === "queued" ? "website-queued" : "website-building"}>
          <Spinner label="Working" />
          {site.status === "queued" ? (
            <div>
              <h2 className="font-display text-[22px] font-[450]" data-testid="website-queue-position">You are number {site.position || 1} in the line</h2>
              <Note className="mt-1">Many members are creating their websites right now. Yours starts by itself when its turn comes; you can stay on this page or come back later.</Note>
            </div>
          ) : (
            <div>
              <h2 className="font-display text-[22px] font-[450]">Writing your website</h2>
              <Note className="mt-1">Choosing your design, writing each page from your niche and putting it live. This takes about a minute; you can stay on this page.</Note>
            </div>
          )}
        </Card>
      )}
      {showForm && !busy && <WebsiteForm meta={meta} site={site} onCancel={editing ? () => setEditing(false) : null} />}
      {meta && !showForm && !busy && site?.has_pages && (
        <>
          <LiveSite site={site} onEdit={() => setEditing(true)} />
          {(meta.page_types || []).length > 0 && site.status === "live" && <ExtraPages site={site} types={meta.page_types} />}
          {meta.employz && <EmployzCode updatedAt={site.updated_at} />}
          <Enquiries count={site.enquiries} />
        </>
      )}
    </div>
  );
}
