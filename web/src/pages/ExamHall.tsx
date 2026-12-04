import { useCallback, useEffect, useRef, useState } from 'react';
import {
  api,
  ApiClientError,
  type AskResult,
  type ModelInfo,
  type ProofResponse,
  type PublicItem,
  type RenderMeta,
} from '../api';
import { Controls } from '../components/Controls';
import { ModelComparisonCard, type ModelDuelEntry } from '../components/ModelComparisonCard';
import { ModelSelect } from '../components/ModelSelect';
import { PlanViewer } from '../components/PlanViewer';
import { ProofTabs } from '../components/ProofTabs';
import { QuestionPanel } from '../components/QuestionPanel';
import { ResultCard } from '../components/ResultCard';
import type { ToastMessage } from '../components/Toasts';
import { VariantsTab } from '../components/VariantsTab';

interface ExamHallProps {
  onFallbackReplay: () => void;
  addToast: (kind: ToastMessage['kind'], text: string) => void;
}

export function ExamHall({ onFallbackReplay, addToast }: ExamHallProps) {
  const [seed, setSeed] = useState(7);
  const [skillId, setSkillId] = useState('sk02_nearest_exit');
  const [persona, setPersona] = useState<'default' | 'wheelchair'>('default');
  const [band, setBand] = useState<'easy' | 'medium' | 'hard'>('medium');
  const [style, setStyle] = useState<'cad' | 'blueprint' | 'sketch'>('cad');

  const [loading, setLoading] = useState(true);
  const [catalog, setCatalog] = useState<PublicItem[]>([]);
  const [sampleIdx, setSampleIdx] = useState(0);
  const [items, setItems] = useState<PublicItem[]>([]);
  const [activeItem, setActiveItem] = useState<PublicItem | null>(null);
  const [renderMeta, setRenderMeta] = useState<RenderMeta | null>(null);
  const [showOverlay, setShowOverlay] = useState(false);

  const [models, setModels] = useState<ModelInfo[]>([]);
  const [selectedModel, setSelectedModel] = useState('sample-replay-model');
  const [promptVariant, setPromptVariant] = useState<'p1' | 'p2' | 'p3'>('p1');
  const [asking, setAsking] = useState(false);
  const [comparing, setComparing] = useState(false);
  const [askResult, setAskResult] = useState<AskResult | null>(null);
  const [duelEntries, setDuelEntries] = useState<ModelDuelEntry[]>([]);
  const [goldBanner, setGoldBanner] = useState<string | null>(null);

  const [proof, setProof] = useState<ProofResponse | null>(null);
  const [tab, setTab] = useState<'ask' | 'proof' | 'variants'>('ask');
  const askAbortRef = useRef<AbortController | null>(null);

  const loadItemExtras = useCallback(async (it: PublicItem) => {
    try {
      const [rm, pf] = await Promise.all([
        api.getRenderMeta(it.scene_id, it.variant).catch(() => null),
        api.getProof(it.item_id).catch(() => null),
      ]);
      setRenderMeta(rm);
      setProof(pf);
    } catch {
      // non-fatal
    }
  }, []);

  const loadScene = useCallback(
    async (opts?: { useSeed?: boolean; targetPersona?: 'default' | 'wheelchair' }) => {
      setLoading(true);
      setAskResult(null);
      setGoldBanner(null);
      const ac = new AbortController();
      const timer = window.setTimeout(() => ac.abort(), 10000);
      try {
        const res = await api.createScene(
          {
            seed: opts?.useSeed ? seed : undefined,
            skill_id: skillId,
            persona: opts?.targetPersona ?? persona,
            band,
            style,
          },
          ac.signal
        );
        if (res.fallback && res.reason === 'timeout') {
          addToast('warning', 'Generation timed out — using a pre-built example');
        }
        setItems(res.items);
        const orig = res.items.find((x) => x.variant === 'orig') ?? res.items[0] ?? null;
        setActiveItem(orig);
        if (orig) {
          await loadItemExtras(orig);
        }
      } catch {
        addToast('warning', 'Using a pre-built example');
      } finally {
        window.clearTimeout(timer);
        setLoading(false);
      }
    },
    [addToast, band, loadItemExtras, persona, seed, skillId, style]
  );

  useEffect(() => {
    void loadScene({ useSeed: false });
    api
      .listItems()
      .then((list) => {
        setCatalog(list);
      })
      .catch(() => {});
    api
      .getModels()
      .then((ms) => {
        setModels(ms);
        const ready = ms.find((m) => m.replay_items > 0 || m.live);
        if (ready) setSelectedModel(ready.model_id);
      })
      .catch(() => {});
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      const tag = (e.target as HTMLElement | null)?.tagName;
      if (tag === 'INPUT' || tag === 'SELECT' || tag === 'TEXTAREA') return;
      if (e.key === 'o' || e.key === 'O') {
        setShowOverlay((v) => !v);
      }
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, []);

  const selectCatalogIndex = (idx: number) => {
    if (catalog.length === 0) return;
    const wrapped = (idx + catalog.length) % catalog.length;
    const chosen = catalog[wrapped];
    setSampleIdx(wrapped);
    setActiveItem(chosen);
    setSkillId(chosen.skill_id);
    setPersona(chosen.persona);
    setBand(chosen.difficulty.band);
    setAskResult(null);
    setGoldBanner(null);
    const groupItems = catalog.filter((c) => c.group_id === chosen.group_id);
    if (groupItems.length > 0) {
      setItems(groupItems);
    }
    void loadItemExtras(chosen);
  };

  const handlePersonaChange = (p: 'default' | 'wheelchair') => {
    setPersona(p);
    void loadScene({ useSeed: false, targetPersona: p });
  };

  const handleFlipDoor = async (doorId: string) => {
    if (!activeItem) return;
    try {
      const res = await api.applyEdit({
        scene_id: activeItem.scene_id,
        skill_id: activeItem.skill_id,
        persona,
        edit: { type: 'toggle_blocked', target_id: doorId },
      });
      const updated = res.items[0];
      if (updated) {
        setActiveItem(updated);
        setAskResult(null);
        await loadItemExtras(updated);
        const full = await api.getItem(updated.item_id, true).catch(() => null);
        setGoldBanner(full?.answer !== undefined ? String(full.answer) : res.gold_changed ? 'Changed' : 'Unchanged');
        addToast(
          'info',
          `Door ${doorId} flipped (${res.gold_changed ? 'gold changed' : 'gold unchanged'})`
        );
      }
    } catch (err) {
      const msg = err instanceof Error ? err.message : 'Door flip unavailable in replay for this door';
      addToast('warning', msg);
    }
  };

  const handleAsk = async () => {
    if (!activeItem) return;
    setAsking(true);
    const ac = new AbortController();
    askAbortRef.current = ac;
    try {
      const res = await api.ask(
        activeItem.item_id,
        { model_id: selectedModel, prompt_variant: promptVariant, mode: 'auto' },
        ac.signal
      );
      setAskResult(res);
      setGoldBanner(String(res.gold));
    } catch (err) {
      if (err instanceof DOMException && err.name === 'AbortError') {
        addToast('info', 'Model request cancelled');
      } else if (err instanceof ApiClientError && err.code === 'model_unavailable') {
        onFallbackReplay();
        addToast('warning', 'Model unavailable live — switched to Replayed mode');
      } else {
        addToast('error', err instanceof Error ? err.message : 'Ask failed');
      }
    } finally {
      setAsking(false);
    }
  };

  const handleCompareAll = async () => {
    if (!activeItem) return;
    const readyModels = models.filter((m) => m.live || m.replay_items > 0);
    const modelIds = readyModels.length > 0 ? readyModels.map((m) => m.model_id) : [selectedModel];
    const flipItem = items.find((x) => x.variant === 'flip');
    setComparing(true);
    try {
      const results = await Promise.all(
        modelIds.map(async (mid): Promise<ModelDuelEntry> => {
          try {
            const activeResult = await api.ask(activeItem.item_id, {
              model_id: mid,
              prompt_variant: promptVariant,
              mode: 'auto',
            });
            let flipResult: AskResult | undefined;
            if (flipItem) {
              flipResult = await api
                .ask(flipItem.item_id, {
                  model_id: mid,
                  prompt_variant: promptVariant,
                  mode: 'auto',
                })
                .catch(() => undefined);
            }
            return { modelId: mid, activeResult, flipResult };
          } catch (err) {
            return {
              modelId: mid,
              error: err instanceof Error ? err.message : 'Unavailable',
            };
          }
        })
      );
      setDuelEntries(results);
    } finally {
      setComparing(false);
    }
  };

  const handleScoreManual = async (answer: string) => {
    if (!activeItem) return;
    try {
      const sc = await api.scoreManual(activeItem.item_id, answer);
      setGoldBanner(String(sc.gold));
      addToast(sc.correct ? 'info' : 'warning', sc.correct ? 'Correct!' : `Incorrect (gold: ${String(sc.gold)})`);
    } catch {
      addToast('error', 'Failed to score answer');
    }
  };

  return (
    <div className="flex flex-col gap-4">
      <Controls
        seed={seed}
        skillId={skillId}
        persona={persona}
        band={band}
        style={style}
        loading={loading}
        sampleIndex={sampleIdx}
        totalSamples={catalog.length}
        onPrevSample={() => selectCatalogIndex(sampleIdx - 1)}
        onNextSample={() => selectCatalogIndex(sampleIdx + 1)}
        onSeedChange={setSeed}
        onSkillChange={setSkillId}
        onPersonaChange={handlePersonaChange}
        onBandChange={setBand}
        onStyleChange={setStyle}
        onGenerate={() => void loadScene({ useSeed: true })}
      />

      <div className="grid grid-cols-1 gap-4 lg:grid-cols-12">
        <div className="lg:col-span-6">
          <PlanViewer
            item={activeItem}
            imageUrl={activeItem ? api.imageUrl(activeItem.image_sha256) : ''}
            overlayUrl={activeItem ? api.overlayUrl(activeItem.item_id) : ''}
            renderMeta={renderMeta}
            showOverlay={showOverlay}
            onToggleOverlay={() => setShowOverlay((v) => !v)}
            onFlipDoor={(id) => void handleFlipDoor(id)}
          />
        </div>

        <div className="flex flex-col gap-3 lg:col-span-6">
          <div
            role="tablist"
            className="flex gap-1 rounded-xl border border-slate-800/90 bg-slate-900/75 p-1 backdrop-blur"
          >
            {(
              [
                ['ask', 'Question & Ask'],
                ['proof', 'Dual-Oracle Proof'],
                ['variants', `Variants (${items.length}/5)`],
              ] as const
            ).map(([k, label]) => (
              <button
                key={k}
                type="button"
                role="tab"
                data-testid={`tab-${k}`}
                aria-selected={tab === k}
                onClick={() => setTab(k)}
                className={`flex-1 rounded-lg px-3 py-1.5 text-xs font-semibold transition focus:outline-none focus:ring-2 focus:ring-sky-400 ${
                  tab === k
                    ? 'bg-gradient-to-r from-sky-600 to-cyan-600 text-white shadow-sm'
                    : 'text-slate-300 hover:bg-slate-800 hover:text-white'
                }`}
              >
                {label}
              </button>
            ))}
          </div>

          {tab === 'ask' && (
            <>
              <QuestionPanel
                item={activeItem}
                persona={persona}
                goldBanner={goldBanner}
                onScoreManual={(ans) => void handleScoreManual(ans)}
              />
              <ModelSelect
                models={models}
                selectedModel={selectedModel}
                promptVariant={promptVariant}
                asking={asking}
                comparing={comparing}
                disabled={loading || !activeItem || !models.some(
                  (model) => model.model_id === selectedModel && (model.live || model.replay_items > 0)
                )}
                onModelChange={setSelectedModel}
                onPromptChange={setPromptVariant}
                onAsk={() => void handleAsk()}
                onCompare={() => void handleCompareAll()}
                onCancel={() => askAbortRef.current?.abort()}
              />
              <ResultCard result={askResult} />
              <ModelComparisonCard entries={duelEntries} onClose={() => setDuelEntries([])} />
            </>
          )}

          {tab === 'proof' && <ProofTabs proof={proof} />}

          {tab === 'variants' && (
            <VariantsTab
              items={items}
              activeItemId={activeItem?.item_id ?? ''}
              imageUrl={api.imageUrl}
              onSelect={(it) => {
                setActiveItem(it);
                setAskResult(null);
                void loadItemExtras(it);
              }}
            />
          )}
        </div>
      </div>
    </div>
  );
}
