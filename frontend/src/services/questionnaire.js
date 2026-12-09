// Event questionnaire: the HTTP calls and the React Query hooks. Mirrors backend/features/questionnaire/.
// The app sends a free account to /app/questionnaire straight after sign-up until it is submitted (`due`).
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api } from "@/lib/api";
import { qk } from "./queryKeys";

// ---- HTTP ------------------------------------------------------------------------------------------------------
export const questionnaireApi = {
  get: async () => (await api.get("/questionnaire")).data,
  // Saves the answers given so far (an empty answer clears it). Returns {status, due, answers, submitted_at}.
  save: async (answers) => (await api.put("/questionnaire", { answers })).data,
  submit: async (answers) => (await api.post("/questionnaire/submit", { answers })).data,
  admin: async (userId) => (await api.get(`/admin/questionnaire/${userId}`)).data,
};

// ---- hooks -----------------------------------------------------------------------------------------------------
export const useQuestionnaire = ({ enabled = true } = {}) =>
  useQuery({ queryKey: qk.questionnaire.mine, queryFn: questionnaireApi.get, enabled, staleTime: 5 * 60_000 });

const merge = (qc, data) => qc.setQueryData(qk.questionnaire.mine, (old) => (old ? { ...old, ...data } : old));

export function useSaveAnswers() {
  const qc = useQueryClient();
  return useMutation({ mutationFn: questionnaireApi.save, onSuccess: (data) => merge(qc, data) });
}

export function useSubmitQuestionnaire() {
  const qc = useQueryClient();
  return useMutation({ mutationFn: questionnaireApi.submit, onSuccess: (data) => merge(qc, data) });
}

export const useAdminQuestionnaire = (userId) =>
  useQuery({ queryKey: qk.questionnaire.admin(userId), queryFn: () => questionnaireApi.admin(userId), enabled: !!userId });
