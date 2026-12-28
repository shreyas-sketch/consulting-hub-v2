// Visual Builder pages: HTTP calls and React Query hooks. Mirrors backend/features/visual_docs/.
import { useQuery } from "@tanstack/react-query";
import { fromWire, toWire } from "@/app/visuals/edit";
import { api } from "@/lib/api";
import { qk } from "./queryKeys";

const blocksOut = (blocks) => blocks.map((b) => (b.type === "visual" ? { ...b, visual: toWire(b.visual) } : b));
const docIn = (d) => ({ ...d, blocks: d.blocks.map((b) => (b.type === "visual" ? { ...b, visual: fromWire(b.visual) } : b)) });

export const visualDocsApi = {
  list: async () => {
    const { data } = await api.get("/visual-docs");
    return { ...data, items: data.items.map((x) => ({ ...x, cover: x.cover && fromWire(x.cover) })) };
  },
  get: async (id) => docIn((await api.get(`/visual-docs/${id}`)).data),
  starters: async () => (await api.get("/visual-docs/starters")).data,
  create: async (title, blocks) => (await api.post("/visual-docs", { title, blocks })).data,
  importFile: async (file) => { const f = new FormData(); f.append("file", file); return (await api.post("/visual-docs/import", f)).data; },
  save: async (id, title, blocks) => (await api.put(`/visual-docs/${id}`, { title, blocks: blocksOut(blocks) })).data,
  remove: async (id) => (await api.delete(`/visual-docs/${id}`)).data,
  ideas: async (id, body) => (await api.post(`/visual-docs/${id}/ideas`, body, { timeout: 200000 })).data,
  saveBrand: async (body) => (await api.put("/visual-docs/brand", body)).data,
};

// Fresh on opening: the niche may have changed on another screen.
export const useVisualStart = () => useQuery({ queryKey: qk.visualDocs.start, queryFn: visualDocsApi.starters, refetchOnMount: "always", refetchOnWindowFocus: false });
export const useVisualDocs = () => useQuery({ queryKey: qk.visualDocs.all, queryFn: visualDocsApi.list });
// The page being edited lives in the editor, so it is read once and never refreshed underneath the member.
export const useVisualDoc = (id) => useQuery({ queryKey: qk.visualDocs.detail(id), queryFn: () => visualDocsApi.get(id), staleTime: Infinity, gcTime: 0, refetchOnWindowFocus: false, refetchOnReconnect: false,
  retry: (n, e) => n < 2 && !(e?.response?.status < 500) });
