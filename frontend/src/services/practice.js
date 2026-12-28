// Practice in Pictures. Mirrors backend/features/practice/.
import { useQuery } from "@tanstack/react-query";
import { api } from "@/lib/api";
import { qk } from "./queryKeys";

export const practiceApi = {
  get: async () => (await api.get("/practice")).data,
  method: async () => (await api.post("/practice/method", {}, { timeout: 60000 })).data,
};
// Always fresh on opening: the niche, score or goal may have changed on another screen.
export const usePractice = () => useQuery({ queryKey: qk.practice, queryFn: practiceApi.get, staleTime: 0, refetchOnWindowFocus: false });
