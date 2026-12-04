import type {
  ApiErrorPayload,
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

export class ApiClientError extends Error {
  code: string;
  status: number;
  details: Record<string, unknown>;

  constructor(payload: ApiErrorPayload, status: number) {
    super(payload.error.message);
    this.code = payload.error.code;
    this.status = status;
    this.details = payload.error.details;
  }
}

async function requestJson<T>(url: string, init?: RequestInit): Promise<T> {
  const res = await fetch(url, {
    headers: { 'Content-Type': 'application/json', ...(init?.headers ?? {}) },
    ...init,
  });
  if (!res.ok) {
    let payload: ApiErrorPayload;
    try {
      payload = (await res.json()) as ApiErrorPayload;
    } catch {
      payload = {
        error: { code: 'http_error', message: res.statusText, details: {} },
      };
    }
    throw new ApiClientError(payload, res.status);
  }
  return (await res.json()) as T;
}

export const httpClient: EvacApiClient = {
  getHealth: () => requestJson<HealthResponse>('/api/v1/health'),
  listItems: (filters?: { skill_id?: string; persona?: string }) => {
    const qs = new URLSearchParams();
    if (filters?.skill_id) qs.set('skill_id', filters.skill_id);
    if (filters?.persona) qs.set('persona', filters.persona);
    const query = qs.toString();
    return requestJson<PublicItem[]>(query ? `/api/v1/items?${query}` : '/api/v1/items');
  },
  getGaugeSample: (seed = 7) =>
    requestJson<GaugeSample>(`/api/v1/gauge/sample?seed=${encodeURIComponent(String(seed))}`),
  createScene: (req: CreateSceneRequest, signal?: AbortSignal) =>
    requestJson<CreateSceneResponse>('/api/v1/scenes', {
      method: 'POST',
      body: JSON.stringify(req),
      signal,
    }),
  getItem: (itemId: string, reveal = false) =>
    requestJson<PublicItem & { answer?: unknown }>(
      `/api/v1/items/${encodeURIComponent(itemId)}?reveal=${reveal ? 'true' : 'false'}`
    ),
  getRenderMeta: (sceneId: string, variant = 'orig') =>
    requestJson<RenderMeta>(
      `/api/v1/scenes/${encodeURIComponent(sceneId)}/render-meta?variant=${encodeURIComponent(variant)}`
    ),
  getProof: (itemId: string) =>
    requestJson<ProofResponse>(`/api/v1/items/${encodeURIComponent(itemId)}/proof`),
  ask: (itemId: string, req: AskRequest, signal?: AbortSignal) =>
    requestJson<AskResult>(`/api/v1/items/${encodeURIComponent(itemId)}/ask`, {
      method: 'POST',
      body: JSON.stringify(req),
      signal,
    }),
  scoreManual: (itemId: string, answer: unknown) =>
    requestJson<ScoreResult>(`/api/v1/items/${encodeURIComponent(itemId)}/score`, {
      method: 'POST',
      body: JSON.stringify({ answer }),
    }),
  applyEdit: (req: EditRequest) =>
    requestJson<EditResponse>('/api/v1/edits', {
      method: 'POST',
      body: JSON.stringify(req),
    }),
  getModels: () => requestJson<ModelInfo[]>('/api/v1/models'),
  getResults: (runId?: string) =>
    requestJson<ResultsSummary>(
      runId ? `/api/v1/results/summary?run_id=${encodeURIComponent(runId)}` : '/api/v1/results/summary'
    ),
  getCard: () => requestJson<Record<string, unknown>>('/api/v1/validity-card'),
  imageUrl: (sha: string) => `/api/v1/images/${encodeURIComponent(sha)}.png`,
  overlayUrl: (itemId: string) => `/api/v1/items/${encodeURIComponent(itemId)}/overlay`,
};
