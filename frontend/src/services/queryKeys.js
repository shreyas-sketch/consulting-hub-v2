// One factory for every React Query key, so a write knows exactly which reads to refresh and keys never drift
// apart between screens ("cases" vs "case-list"). Keys are arrays: broader keys are prefixes of narrower ones, so
// `invalidateQueries({ queryKey: qk.cases.all })` also refreshes every single case.
//
// Add a domain here when you give it a service module in src/services/.
export const qk = {
  me: ["me"],
  home: ["me-home"],
  file: ["file"],
  cases: {
    all: ["cases"],
    detail: (id) => ["case", id],
  },
  frameworks: {
    all: ["frameworks"],
    detail: (key) => ["framework", key],
  },
  practice: ["practice"],
  visualDocs: {
    start: ["visual-start"],
    all: ["visual-docs"],
    detail: (id) => ["visual-doc", id],
  },
  questionnaire: {
    mine: ["questionnaire"],
    admin: (userId) => ["admin", "questionnaire", userId],
  },
  coaching: {
    coaches: ["coaching", "coaches"],
    assignableAll: ["coaching", "assignable"],
    assignable: (params) => ["coaching", "assignable", params || null],
    mineAll: ["coaching", "mine"],
    mine: (coachId) => ["coaching", "mine", coachId || null],
    attendee: (id) => ["coaching", "attendee", id],
    report: (id) => ["coaching", "report", id],
  },
};
