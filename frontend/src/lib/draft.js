// Work in progress, kept in this browser until it is saved: a reload, a closed tab or an expired session loses nothing.
// Drafts are per member (the key carries the user id) and are removed when the member logs out, so nothing stays on a
// shared computer. `base` is what the server had when the draft was typed: if that has changed since (saved from another
// device, a new suggested case), the draft is out of date and is ignored.
const PREFIX = "ch-draft:";

const keyOf = (userId, name) => `${PREFIX}${userId}:${name}`;

export function readDraft(userId, name, base = "") {
  if (!userId) return null;
  try {
    const d = JSON.parse(localStorage.getItem(keyOf(userId, name)) || "null");
    return d && d.base === base && d.value && typeof d.value === "object" ? d.value : null;
  } catch { return null; }
}

// value null = nothing unsaved: the draft goes.
export function writeDraft(userId, name, value, base = "") {
  if (!userId) return;
  try {
    if (value == null) localStorage.removeItem(keyOf(userId, name));
    else localStorage.setItem(keyOf(userId, name), JSON.stringify({ base, value }));
  } catch { /* private window or storage full: the draft lasts for this visit only */ }
}

// An admin reset this account: what was typed before it goes too. Runs once per reset, before any screen reads a draft.
export function dropDraftsFromBeforeReset(user) {
  if (!user?.reset_at) return;
  const mark = `${user.id}:${user.reset_at}`;
  try {
    if (localStorage.getItem("ch-reset") === mark) return;
    clearDrafts();
    localStorage.setItem("ch-reset", mark);
  } catch { /* no storage: no drafts either */ }
}

export function clearDrafts() {
  try { Object.keys(localStorage).filter((k) => k.startsWith(PREFIX)).forEach((k) => localStorage.removeItem(k)); } catch { /* noop */ }
}
