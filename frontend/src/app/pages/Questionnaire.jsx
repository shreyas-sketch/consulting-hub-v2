// /app/questionnaire — the event questionnaire, straight after sign-up: 11 questions, one per screen, under three
// minutes. Every answer is saved as it is given, so a refresh or a dropped connection loses nothing. Submitted once,
// then read-only. Free accounts are sent here until they submit (QuestionnaireGate in App.js).
import { useEffect, useRef, useState } from "react";
import { useQueryClient } from "@tanstack/react-query";
import { Check } from "lucide-react";
import { apiError, errCode } from "@/lib/api";
import { qk } from "@/services/queryKeys";
import { questionnaireApi, useQuestionnaire, useSubmitQuestionnaire } from "@/services/questionnaire";
import Logo from "../components/Logo";
import { Button, Card, ErrorCard, ErrorLine, Input, Label, LinkButton, Meter, Note, Spinner } from "../components/ui";

const TEXT_SAVE_MS = 700;

function answered(q, v) {
  if (q.kind === "many") return Array.isArray(v) && v.length > 0;
  if (q.kind === "line") return typeof v === "string" && v.trim().length >= 2;
  return !!v;
}

function Frame({ children }) {
  return (
    <div className="min-h-screen font-bz text-bz-ink antialiased" data-testid="questionnaire-page">
      <header className="px-5 sm:px-10 pt-5"><Logo /></header>
      <main className="px-4 sm:px-10 py-6 sm:py-10 flex justify-center">
        <div className="w-full max-w-[600px] space-y-5">{children}</div>
      </main>
    </div>
  );
}

// One tappable answer: a full-width row, easy to hit on a laptop or a phone.
function Option({ multi, on, label, onClick, testid }) {
  return (
    <button type="button" role={multi ? "checkbox" : "radio"} aria-checked={on} onClick={onClick} data-testid={testid}
      className={`w-full text-left min-h-[54px] px-4 py-3 rounded-bzbtn border flex items-center gap-3 text-[16px] font-semibold transition-colors ${on ? "border-bz-gold bg-bz-gold-tint" : "border-bz-line-strong bg-bz-card hover:border-bz-gold/60"}`}>
      <span aria-hidden className={`shrink-0 w-[22px] h-[22px] grid place-items-center border-2 ${multi ? "rounded-[4px]" : "rounded-full"} ${on ? "border-bz-gold bg-bz-gold text-bz-on-accent" : "border-bz-line-strong"}`}>
        {on && <Check className="w-3.5 h-3.5" strokeWidth={3} />}
      </span>
      <span className="leading-snug">{label}</span>
    </button>
  );
}

function Done({ data }) {
  const byKey = Object.fromEntries((data.questions || []).map((q) => [q.key, q]));
  const words = (q, v) => {
    if (q.kind === "line") return v;
    const label = (x) => (q.options || []).find((o) => o.value === x)?.label || x;
    return Array.isArray(v) ? v.map(label).join(" · ") : label(v);
  };
  return (
    <>
      <Card className="rise-in" data-testid="questionnaire-done">
        <span className="w-11 h-11 rounded-bzbtn bg-bz-gold text-bz-on-accent grid place-items-center"><Check className="w-6 h-6" strokeWidth={2.5} aria-hidden /></span>
        <h1 className="font-display text-[30px] sm:text-[34px] leading-[1.1] font-[450] mt-4">{data.done_message}</h1>
        <LinkButton to="/app" className="mt-6 w-full sm:w-auto" data-testid="questionnaire-continue">Continue</LinkButton>
      </Card>
      <Card>
        <Label>Your answers</Label>
        <dl className="divide-y divide-bz-line text-[15px]">
          {Object.keys(byKey).filter((k) => data.answers?.[k] != null).map((k) => (
            <div key={k} className="py-2.5">
              <dt className="text-[13px] text-bz-muted">{byKey[k].title}</dt>
              <dd className="font-semibold mt-0.5">{words(byKey[k], data.answers[k])}</dd>
            </div>
          ))}
        </dl>
      </Card>
    </>
  );
}

export default function Questionnaire() {
  const qc = useQueryClient();
  const q = useQuestionnaire();
  const submit = useSubmitQuestionnaire();
  const [answers, setAnswers] = useState(null);
  const [i, setI] = useState(0);
  const [err, setErr] = useState("");
  const [saving, setSaving] = useState(false);
  const chain = useRef(Promise.resolve());       // saves go one after another, so an older one never lands last
  const textTimer = useRef(null);
  const nextTimer = useRef(null);

  const questions = q.data?.questions || [];

  // Start from what's saved, at the first question not answered yet.
  useEffect(() => {
    if (!q.data || answers !== null) return;
    const saved = q.data.answers || {};
    setAnswers(saved);
    const first = q.data.questions.findIndex((x) => !answered(x, saved[x.key]));
    setI(first === -1 ? q.data.questions.length - 1 : first);
  }, [q.data, answers]);

  useEffect(() => () => { clearTimeout(textTimer.current); clearTimeout(nextTimer.current); }, []);

  const save = (patch) => {
    setSaving(true);
    const run = chain.current.then(() => questionnaireApi.save(patch)).then(
      () => setErr(""),
      (e) => {
        if (errCode(e) === "already_submitted") qc.invalidateQueries({ queryKey: qk.questionnaire.mine });
        else setErr(apiError(e, "Your answer wasn't saved. Check your internet and try again."));
      },
    );
    chain.current = run.finally(() => setSaving(false));
    return chain.current;
  };

  const flushText = () => {
    if (!textTimer.current) return chain.current;
    clearTimeout(textTimer.current);
    textTimer.current = null;
    const cur = questions[i];
    return save({ [cur.key]: (answers?.[cur.key] || "").trim() });
  };

  if (q.isLoading || (q.data && answers === null && q.data.status !== "submitted")) return <Frame><Spinner /></Frame>;
  if (q.isError) return <Frame><ErrorCard error={q.error} onRetry={q.refetch} what="the questions" /></Frame>;
  if (q.data.status === "submitted") return <Frame><Done data={q.data} /></Frame>;

  const cur = questions[i];
  const last = i === questions.length - 1;
  const value = answers[cur.key];
  const ok = answered(cur, value);
  const allDone = questions.every((x) => answered(x, answers[x.key]));

  const set = (v) => setAnswers((a) => ({ ...a, [cur.key]: v }));
  const go = (n) => { clearTimeout(nextTimer.current); setErr(""); setI(Math.max(0, Math.min(questions.length - 1, n))); };

  const choose = (v) => {
    set(v);
    save({ [cur.key]: v });
    if (!last) nextTimer.current = setTimeout(() => go(i + 1), 280);      // tap = answer and move on
  };

  const tick = (v) => {
    const now = Array.isArray(value) ? value : [];
    let out;
    if (v === cur.none) out = now.includes(v) ? [] : [v];                // "None of these yet" clears the others
    else out = now.includes(v) ? now.filter((x) => x !== v) : [...now.filter((x) => x !== cur.none), v];
    set(out);
    save({ [cur.key]: out });
  };

  const type = (v) => {
    set(v);
    clearTimeout(textTimer.current);
    textTimer.current = setTimeout(() => { textTimer.current = null; save({ [cur.key]: v.trim() }); }, TEXT_SAVE_MS);
  };

  const next = async () => {
    if (!ok) { setErr(cur.kind === "many" ? "Tick at least one." : cur.kind === "line" ? "Type a short answer." : "Choose one answer."); return; }
    flushText();
    go(i + 1);
  };

  const send = async () => {
    if (!allDone) { go(questions.findIndex((x) => !answered(x, answers[x.key]))); return; }
    setErr("");
    await flushText();
    await chain.current;
    submit.mutate(answers, {
      onError: (e) => {
        if (errCode(e) === "already_submitted") { qc.invalidateQueries({ queryKey: qk.questionnaire.mine }); return; }
        const key = e?.response?.data?.detail?.code;
        const at = questions.findIndex((x) => x.key === key);
        if (at >= 0) setI(at);
        setErr(apiError(e));
      },
    });
  };

  return (
    <Frame>
      <div>
        <p className="text-[13px] font-semibold text-bz-gold">Before the event</p>
        <p className="text-[15px] text-bz-muted mt-1">11 short questions, about three minutes. Your coach uses your answers to prepare your blueprint.</p>
      </div>
      <Card className="space-y-5" data-testid={`question-${cur.key}`}>
        <div>
          <div className="flex items-baseline justify-between gap-3 text-[13px] text-bz-muted">
            <span data-testid="questionnaire-step">Question {cur.n} of {questions.length}</span>
            <span aria-live="polite">{saving ? "Saving" : answered(cur, value) ? "Saved" : ""}</span>
          </div>
          <Meter value={(questions.filter((x) => answered(x, answers[x.key])).length / questions.length) * 100} className="mt-2" label="Questions answered" />
        </div>
        <div>
          <h1 className="font-display text-[26px] sm:text-[30px] leading-[1.15] font-[450]">{cur.title}</h1>
          {cur.hint && <Note className="mt-1 text-[14px]">{cur.hint}</Note>}
        </div>

        {cur.kind === "line" ? (
          <form onSubmit={(e) => { e.preventDefault(); if (last) send(); else next(); }}>
            <Input value={value || ""} onChange={(e) => type(e.target.value)} onBlur={flushText} maxLength={cur.max_length || 120}
              placeholder={cur.placeholder ? `e.g. ${cur.placeholder}` : ""} autoFocus aria-label={cur.title} data-testid={`answer-${cur.key}`} />
            <Note className="mt-1.5">One short line.</Note>
          </form>
        ) : (
          <div className="space-y-2.5" role={cur.kind === "many" ? "group" : "radiogroup"} aria-label={cur.title}>
            {cur.options.map((o) => {
              const on = cur.kind === "many" ? Array.isArray(value) && value.includes(o.value) : value === o.value;
              return <Option key={o.value} multi={cur.kind === "many"} on={on} label={o.label} testid={`answer-${cur.key}-${o.value}`}
                onClick={() => (cur.kind === "many" ? tick(o.value) : choose(o.value))} />;
            })}
          </div>
        )}

        <ErrorLine>{err}</ErrorLine>

        <div className="flex items-center justify-between gap-3 pt-1">
          {i > 0 ? <Button variant="secondary" onClick={() => { flushText(); go(i - 1); }} data-testid="questionnaire-back">Back</Button> : <span />}
          {last
            ? <Button onClick={send} loading={submit.isPending} disabled={!ok || submit.isPending} data-testid="questionnaire-send">Send my answers</Button>
            : <Button onClick={next} disabled={!ok} data-testid="questionnaire-next">Next</Button>}
        </div>
      </Card>
      {last && !allDone && <Note className="text-center">Some questions still need an answer. Sending takes you to the first one.</Note>}
    </Frame>
  );
}
