// Coaches domain: the HTTP calls and React Query hooks for Admin › Coaches and the coach area (/coach).
// Mirrors backend/features/coaching/. PDFs download through plain links (the session cookie goes with them).
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { API_BASE, api } from "@/lib/api";
import { qk } from "./queryKeys";

// ---- HTTP ------------------------------------------------------------------------------------------------------
export const coachingApi = {
  coaches: async () => (await api.get("/admin/coaches")).data,
  addCoach: async (body) => (await api.post("/admin/coaches", body)).data,
  editCoach: async ({ id, ...body }) => (await api.patch(`/admin/coaches/${id}`, body)).data,
  setProgram: async (program_offer) => (await api.put("/admin/coaches/program", { program_offer })).data,
  attendees: async (params) => (await api.get("/admin/coaches/attendees", { params })).data,
  assign: async (body) => (await api.post("/admin/coaches/assign", body)).data,

  mine: async (coachId) => (await api.get("/coach/attendees", { params: coachId ? { coach_id: coachId } : undefined })).data,
  attendee: async (id) => (await api.get(`/coach/attendees/${id}`)).data,
  call: async ({ id, kind, done }) => (await api.post(`/coach/attendees/${id}/calls`, { kind, done })).data,
  // The X-Ray is written by AI and can take up to a minute and a half.
  makeXray: async (id) => (await api.post(`/coach/attendees/${id}/xray`, null, { timeout: 120_000 })).data,
  setReportSettings: async (direction_report) => (await api.put("/admin/coaches/report-settings", { direction_report })).data,
  // The Consulting Direction Report: written by AI when the questionnaire is sent; opening it makes it if needed.
  report: async (id) => (await api.get(`/coach/attendees/${id}/report`, { timeout: 120_000 })).data,
  editReport: async ({ id, edits }) => (await api.put(`/coach/attendees/${id}/report`, { edits })).data,
  rewriteReport: async ({ id, keep_edits }) => (await api.post(`/coach/attendees/${id}/report/regenerate`, { keep_edits }, { timeout: 120_000 })).data,
  shareReport: async ({ id, shared }) => (await api.post(`/coach/attendees/${id}/report/shared`, { shared })).data,
};

export const pdfUrl = {
  questionnaire: (id) => `${API_BASE}/coach/attendees/${id}/questionnaire.pdf`,
  xray: (id) => `${API_BASE}/coach/attendees/${id}/xray.pdf`,
  report: (id) => `${API_BASE}/coach/attendees/${id}/report.pdf`,
};

// ---- admin hooks -----------------------------------------------------------------------------------------------
export const useCoaches = () => useQuery({ queryKey: qk.coaching.coaches, queryFn: coachingApi.coaches });

export const useAssignable = (params) =>
  useQuery({ queryKey: qk.coaching.assignable(params), queryFn: () => coachingApi.attendees(params), placeholderData: (p) => p });

// Any change to coaches or assignments refreshes the coach list (counts), the assign list and the coach area.
function useCoachingWrite(fn) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: fn,
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: qk.coaching.coaches });
      qc.invalidateQueries({ queryKey: qk.coaching.assignableAll });
      qc.invalidateQueries({ queryKey: qk.coaching.mineAll });
    },
  });
}

export const useAddCoach = () => useCoachingWrite(coachingApi.addCoach);
export const useEditCoach = () => useCoachingWrite(coachingApi.editCoach);
export const useAssign = () => useCoachingWrite(coachingApi.assign);
export const useSetProgram = () => useCoachingWrite(coachingApi.setProgram);
export const useSetReportSettings = () => useCoachingWrite(coachingApi.setReportSettings);

// ---- coach hooks -----------------------------------------------------------------------------------------------
export const useMyAttendees = (coachId) =>
  useQuery({ queryKey: qk.coaching.mine(coachId), queryFn: () => coachingApi.mine(coachId) });

export const useAttendee = (id) =>
  useQuery({ queryKey: qk.coaching.attendee(id), queryFn: () => coachingApi.attendee(id), enabled: !!id });

export function useCallTick(id) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: ({ kind, done }) => coachingApi.call({ id, kind, done }),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: qk.coaching.attendee(id) });
      qc.invalidateQueries({ queryKey: qk.coaching.mineAll });
    },
  });
}

export function useMakeXray(id) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: () => coachingApi.makeXray(id),
    onSuccess: (xray) => {
      qc.setQueryData(qk.coaching.attendee(id), (old) => (old ? { ...old, xray } : old));
      qc.invalidateQueries({ queryKey: qk.coaching.mineAll });
    },
  });
}

// ---- the Consulting Direction Report ----------------------------------------------------------------------------
export const useReport = (id, enabled = true) =>
  useQuery({ queryKey: qk.coaching.report(id), queryFn: () => coachingApi.report(id), enabled: !!id && enabled, retry: false });

function useReportWrite(id, fn) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (body) => fn({ id, ...body }),
    onSuccess: (report) => {
      qc.setQueryData(qk.coaching.report(id), report);
      qc.invalidateQueries({ queryKey: qk.coaching.mineAll });
    },
  });
}

export const useEditReport = (id) => useReportWrite(id, coachingApi.editReport);
export const useRewriteReport = (id) => useReportWrite(id, coachingApi.rewriteReport);
export const useShareReport = (id) => useReportWrite(id, coachingApi.shareReport);
