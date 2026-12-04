export interface ApiErrorPayload {
  error: {
    code: string;
    message: string;
    details: Record<string, unknown>;
  };
}

export interface PublicItem {
  item_id: string;
  group_id: string;
  scene_id: string;
  parent_scene_id?: string | null;
  build_id: string;
  base_seed: number;
  index: number;
  family: string;
  skill_id: string;
  variant: 'orig' | 'flip' | 'dist' | 'abl' | 'abl_ctrl';
  persona: 'default' | 'wheelchair';
  question_text: string;
  answer_type: string;
  options?: string[] | null;
  image_path: string;
  image_sha256: string;
  idbuf_path: string;
  overlay_path: string;
  difficulty: {
    score: number;
    band: 'easy' | 'medium' | 'hard';
    knobs: Record<string, unknown>;
  };
  evidence: {
    min_visibility: number;
  };
  severity_rule: string;
}

export interface CreateSceneRequest {
  seed?: number;
  skill_id?: string;
  persona?: 'default' | 'wheelchair';
  band?: 'easy' | 'medium' | 'hard';
  style?: 'cad' | 'blueprint' | 'sketch';
  knobs?: Record<string, unknown>;
  variants?: string[];
}

export interface CreateSceneResponse {
  scene_id: string;
  group_id: string;
  items: PublicItem[];
  render_meta_url: string;
  fallback: boolean;
  reason?: string | null;
}

export interface RenderElement {
  id: string;
  kind: string;
  bbox_px: [number, number, number, number];
}

export interface RenderMeta {
  scene_id: string;
  size_px: [number, number];
  elements: RenderElement[];
}

export interface AskRequest {
  model_id: string;
  prompt_variant: 'p1' | 'p2' | 'p3';
  mode: 'auto' | 'live' | 'replay';
}

export interface AskResult {
  item_id: string;
  model_id: string;
  prompt_variant: string;
  source: string;
  parsed?: Record<string, unknown> | null;
  parse_ok: boolean;
  format_failure: boolean;
  correct: boolean;
  score_value: number;
  severity?: 'minor' | 'critical' | null;
  failure_modes: string[];
  gold: unknown;
  latency_ms: number;
}

export interface ScoreResult {
  correct: boolean;
  score_value: number;
  severity?: 'minor' | 'critical' | null;
  gold: unknown;
  failure_modes: string[];
}

export interface EditRequest {
  scene_id: string;
  skill_id?: string;
  persona?: 'default' | 'wheelchair';
  edit: {
    type: string;
    target_id: string;
    from_val?: unknown;
    to_val?: unknown;
  };
}

export interface EditResponse {
  scene_id: string;
  items: PublicItem[];
  gold_changed: boolean;
  oracle_agree: boolean;
}

export interface ProofResponse {
  gates: Record<string, { gate: string; passed: boolean; reason_code?: string | null }>;
  oracle: {
    o1_answer: unknown;
    o2_answer?: unknown;
    agree: boolean;
    o2_status: string;
  };
  shortcut?: Record<string, unknown> | null;
  baselines: Record<string, Record<string, unknown>>;
  audit: { in_sample: boolean };
}

export interface HealthResponse {
  status: string;
  mode: 'live' | 'replay' | 'static';
  version: string;
  commit: string;
}

export interface ModelInfo {
  model_id: string;
  provider: string;
  live: boolean;
  replay_items: number;
}

export interface SkillBandRow {
  model_id: string;
  skill_id: string;
  band: string;
  n: number;
  acc: number;
  ci: [number, number];
}

export interface ResultsSummary {
  models: string[];
  by_skill_band: SkillBandRow[];
  gvs: Record<string, Record<string, unknown>>;
  safety: Record<string, Record<string, unknown>>;
}

export interface GaugeSample {
  family: string;
  scene_id: string;
  skill_id: string;
  question_text: string;
  options?: string[] | null;
  o1_answer: unknown;
  o2_answer: unknown;
  agree: boolean | null;
  image_data_url: string;
}

export interface EvacApiClient {
  getHealth(): Promise<HealthResponse>;
  listItems(filters?: { skill_id?: string; persona?: string }): Promise<PublicItem[]>;
  getGaugeSample(seed?: number): Promise<GaugeSample>;
  createScene(req: CreateSceneRequest, signal?: AbortSignal): Promise<CreateSceneResponse>;
  getItem(itemId: string, reveal?: boolean): Promise<PublicItem & { answer?: unknown }>;
  getRenderMeta(sceneId: string, variant?: string): Promise<RenderMeta>;
  getProof(itemId: string): Promise<ProofResponse>;
  ask(itemId: string, req: AskRequest, signal?: AbortSignal): Promise<AskResult>;
  scoreManual(itemId: string, answer: unknown): Promise<ScoreResult>;
  applyEdit(req: EditRequest): Promise<EditResponse>;
  getModels(): Promise<ModelInfo[]>;
  getResults(runId?: string): Promise<ResultsSummary>;
  getCard(): Promise<Record<string, unknown>>;
  imageUrl(sha: string): string;
  overlayUrl(itemId: string): string;
}
