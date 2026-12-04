import type {
  AskRequest,
  AskResult,
  CreateSceneRequest,
  CreateSceneResponse,
  EditRequest,
  EditResponse,
  EvacApiClient,
  GaugeSample,
  HealthResponse,
  ModelInfo,
  ProofResponse,
  PublicItem,
  RenderMeta,
  ResultsSummary,
  ScoreResult,
} from './types';

interface ReplayIndex {
  n_items: number;
  n_groups: number;
  items: PublicItem[];
  groups: Record<string, PublicItem[]>;
  flips: Record<string, Record<string, string>>;
}

let cachedIndex: ReplayIndex | null = null;

async function getIndex(): Promise<ReplayIndex> {
  if (cachedIndex) return cachedIndex;
  const res = await fetch('/replay/index.json');
  if (!res.ok) throw new Error('Failed to load /replay/index.json');
  cachedIndex = (await res.json()) as ReplayIndex;
  return cachedIndex;
}

export const staticClient: EvacApiClient = {
  getHealth: async (): Promise<HealthResponse> => ({
    status: 'ok',
    mode: 'static',
    version: '1.0.0',
    commit: 'static',
  }),

  listItems: async (filters?: { skill_id?: string; persona?: string }): Promise<PublicItem[]> => {
    const idx = await getIndex();
    return idx.items.filter(
      (it) =>
        (!filters?.skill_id || it.skill_id === filters.skill_id) &&
        (!filters?.persona || it.persona === filters.persona)
    );
  },

  getGaugeSample: async (): Promise<GaugeSample> => {
    throw new Error('Live gauge generation requires the FastAPI backend');
  },

  createScene: async (req: CreateSceneRequest): Promise<CreateSceneResponse> => {
    const idx = await getIndex();
    const groups = Object.values(idx.groups);
    const match =
      groups.find((g) => {
        const orig = g.find((x) => x.variant === 'orig') ?? g[0];
        return (
          (!req.skill_id || orig.skill_id === req.skill_id) &&
          (!req.persona || orig.persona === req.persona)
        );
      }) ?? groups[0];
    if (!match || match.length === 0) {
      throw new Error('No replay items available');
    }
    const orig = match.find((x) => x.variant === 'orig') ?? match[0];
    return {
      scene_id: orig.scene_id,
      group_id: orig.group_id,
      items: match,
      render_meta_url: `/replay/render_meta/${orig.scene_id}.json`,
      fallback: true,
      reason: 'static_replay',
    };
  },

  getItem: async (itemId: string, reveal = false) => {
    const res = await fetch(`/replay/items/${encodeURIComponent(itemId)}.json`);
    if (!res.ok) throw new Error(`Item ${itemId} not found in replay bundle`);
    const data = (await res.json()) as { public: PublicItem; full: PublicItem & { answer?: unknown } };
    return reveal ? data.full : data.public;
  },

  getRenderMeta: async (sceneId: string): Promise<RenderMeta> => {
    const res = await fetch(`/replay/render_meta/${encodeURIComponent(sceneId)}.json`);
    if (!res.ok) throw new Error(`RenderMeta ${sceneId} not found`);
    return (await res.json()) as RenderMeta;
  },

  getProof: async (itemId: string): Promise<ProofResponse> => {
    const res = await fetch(`/replay/items/${encodeURIComponent(itemId)}.json`);
    if (!res.ok) throw new Error(`Proof ${itemId} not found`);
    const data = (await res.json()) as { proof: ProofResponse };
    return data.proof;
  },

  ask: async (itemId: string, req: AskRequest): Promise<AskResult> => {
    const safeMid = req.model_id.replaceAll('/', '_').replaceAll(':', '_');
    const res = await fetch(`/replay/responses/${encodeURIComponent(safeMid)}.json`);
    if (!res.ok) throw new Error(`No replay responses for ${req.model_id}`);
    const all = (await res.json()) as Record<string, AskResult>;
    const hit = all[`${itemId}:${req.prompt_variant}`];
    if (!hit) throw new Error(`No replay entry for ${itemId}`);
    return hit;
  },

  scoreManual: async (itemId: string, answer: unknown): Promise<ScoreResult> => {
    const res = await fetch(`/replay/items/${encodeURIComponent(itemId)}.json`);
    const data = (await res.json()) as { full: { answer: unknown } };
    const gold = data.full.answer;
    const correct = String(answer).trim().toLowerCase() === String(gold).trim().toLowerCase();
    return {
      correct,
      score_value: correct ? 1.0 : 0.0,
      severity: correct ? null : 'minor',
      gold,
      failure_modes: [],
    };
  },

  applyEdit: async (req: EditRequest): Promise<EditResponse> => {
    const idx = await getIndex();
    const flipId = idx.flips[req.scene_id]?.[req.edit.target_id];
    if (!flipId) {
      throw new Error('Precomputed door flip not found for this scene/door in static bundle');
    }
    const itemRes = await fetch(`/replay/items/${encodeURIComponent(flipId)}.json`);
    const itemData = (await itemRes.json()) as { public: PublicItem };
    return {
      scene_id: itemData.public.scene_id,
      items: [itemData.public],
      gold_changed: true,
      oracle_agree: true,
    };
  },

  getModels: async (): Promise<ModelInfo[]> => {
    const res = await fetch('/replay/models.json');
    if (!res.ok) return [];
    return (await res.json()) as ModelInfo[];
  },

  getResults: async (): Promise<ResultsSummary> => {
    const res = await fetch('/replay/results.json');
    if (!res.ok) return { models: [], by_skill_band: [], gvs: {}, safety: {} };
    return (await res.json()) as ResultsSummary;
  },

  getCard: async (): Promise<Record<string, unknown>> => {
    const res = await fetch('/replay/validity_card.json');
    if (!res.ok) return { status: 'not_found' };
    return (await res.json()) as Record<string, unknown>;
  },

  imageUrl: (sha: string) => `/replay/images/${sha.slice(0, 2)}/${sha}.png`,
  overlayUrl: (itemId: string) => `/replay/overlays/${encodeURIComponent(itemId)}.png`,
};
