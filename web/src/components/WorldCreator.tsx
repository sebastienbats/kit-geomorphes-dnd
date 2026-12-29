'use client';

import { useState, useEffect, useRef } from 'react';
import { useRouter } from 'next/navigation';
import { createWorld, getJobStatus, getWorlds } from '@/lib/api';
import type { JobStatus } from '@/lib/types';
import {
  X, Plus, Minus, Loader2, AlertCircle,
  Globe, Hash, Calendar, Layers, Sparkles, Settings2,
  ChevronDown, ChevronUp, ShieldCheck, ShieldAlert,
} from 'lucide-react';

// ===========================================================================
// TYPES
// ===========================================================================

interface WorldCreatorProps {
  onClose: () => void;
  onSuccess?: (worldId: string) => void;
}

interface ContinentConfig {
  w: number;
  h: number;
  royaumes: number;
}

interface WorldForm {
  name: string;
  seed: number;
  w: number;
  h: number;
  royaumes: number;
  ans: number;
  // FIX v2.19.5 : n_continents SUPPRIMÉ du state → dérivé de continents_sizes.length
  // (source unique de vérité : plus jamais de désynchronisation compteur/blocs)
  continents_sizes: ContinentConfig[];
}

// ===========================================================================
// CONSTANTES
// ===========================================================================

const PRESETS = [
  { name: 'Petit monde', w: 10, h: 7, royaumes: 2, ans: 3 },
  { name: 'Monde standard', w: 20, h: 14, royaumes: 4, ans: 5 },
  { name: 'Grand monde', w: 30, h: 20, royaumes: 6, ans: 10 },
  { name: 'Continent épique', w: 40, h: 28, royaumes: 8, ans: 20 },
];

// FIX v2.19.5 : le seed est un placeholder (0) ici. La vraie valeur est générée
// en LAZY dans useState(() => ...) à CHAQUE montage du modal, puis rendue unique
// après chargement des seeds existants. (Avant : const de module → seed figé.)
const DEFAULT_FORM: Omit<WorldForm, 'seed'> = {
  name: '',
  w: 20,
  h: 14,
  royaumes: 4,
  ans: 5,
  continents_sizes: [{ w: 20, h: 14, royaumes: 4 }],
};

// ===========================================================================
// HELPER : seed garanti unique
// ===========================================================================

/**
 * Génère un seed aléatoire absent du jeu `exclude`.
 * Garde-fou : 1000 tentatives max (impossible en pratique sur 1e6).
 */
function generateUniqueSeed(exclude: Set<number>): number {
  let s = Math.floor(Math.random() * 1_000_000);
  let guard = 0;
  while (exclude.has(s) && guard < 1000) {
    s = Math.floor(Math.random() * 1_000_000);
    guard += 1;
  }
  return s;
}

// ===========================================================================
// COMPOSANT PRINCIPAL
// ===========================================================================

export default function WorldCreator({ onClose, onSuccess }: WorldCreatorProps) {
  const router = useRouter();

  // FIX v2.19.5 : initialisation LAZY du seed (Math.random() à chaque MONTAGE,
  // pas à l'évaluation du module) → plus jamais le même seed figé.
  const [form, setForm] = useState<WorldForm>(() => ({
    ...DEFAULT_FORM,
    seed: Math.floor(Math.random() * 1_000_000),
  }));

  const [creating, setCreating] = useState(false);
  const [job, setJob] = useState<JobStatus | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [showAdvanced, setShowAdvanced] = useState(false);
  const pollRef = useRef<ReturnType<typeof setInterval> | null>(null);

  // Seeds déjà utilisés par les mondes existants (pour l'unicité)
  const [existingSeeds, setExistingSeeds] = useState<Set<number>>(new Set());
  const [seedsLoaded, setSeedsLoaded] = useState(false);

  // FIX v2.19.5 : le nombre de continents est DÉRIVÉ → source unique de vérité
  const nContinents = form.continents_sizes.length;

  // ===========================================================================
  // CHARGEMENT DES SEEDS EXISTANTS + correction de collision initiale
  // ===========================================================================
  useEffect(() => {
    let cancelled = false;
    getWorlds()
      .then((worlds) => {
        if (cancelled) return;
        const seeds = new Set(worlds.map((w) => w.seed));
        setExistingSeeds(seeds);
        setSeedsLoaded(true);
        // Si le seed initial entre en collision avec un monde existant → régénère
        setForm((f) => (seeds.has(f.seed) ? { ...f, seed: generateUniqueSeed(seeds) } : f));
      })
      .catch(() => {
        if (!cancelled) setSeedsLoaded(true);
      });
    return () => {
      cancelled = true;
    };
  }, []);

  // ===========================================================================
  // HANDLERS
  // ===========================================================================

  const update = (key: keyof WorldForm, value: any) => {
    setForm((prev) => ({ ...prev, [key]: value }));
  };

  const updateContinent = (index: number, key: keyof ContinentConfig, value: number) => {
    setForm((prev) => {
      const newSizes = [...prev.continents_sizes];
      newSizes[index] = { ...newSizes[index], [key]: value };
      return { ...prev, continents_sizes: newSizes };
    });
  };

  // FIX v2.19.5 : add/remove agissent UNIQUEMENT sur continents_sizes.
  // Plus de double incrémentation de n_continents → plus de désynchronisation.
  const addContinent = () => {
    setForm((prev) => ({
      ...prev,
      continents_sizes: [
        ...prev.continents_sizes,
        { w: prev.w, h: prev.h, royaumes: prev.royaumes },
      ],
    }));
  };

  const removeContinent = (index: number) => {
    setForm((prev) => {
      if (prev.continents_sizes.length <= 1) return prev;
      return {
        ...prev,
        continents_sizes: prev.continents_sizes.filter((_, i) => i !== index),
      };
    });
  };

  const applyPreset = (preset: (typeof PRESETS)[number]) => {
    setForm((prev) => ({
      ...prev,
      w: preset.w,
      h: preset.h,
      royaumes: preset.royaumes,
      ans: preset.ans,
      continents_sizes: [{ w: preset.w, h: preset.h, royaumes: preset.royaumes }],
    }));
  };

  const randomSeed = () => {
    setForm((prev) => ({ ...prev, seed: generateUniqueSeed(existingSeeds) }));
  };

  const seedIsUnique = !existingSeeds.has(form.seed);

  // ===========================================================================
  // POLLING DU JOB
  // ===========================================================================
  useEffect(() => {
    return () => {
      if (pollRef.current) clearInterval(pollRef.current);
    };
  }, []);

  const startPolling = (jobId: string) => {
    pollRef.current = setInterval(async () => {
      try {
        const status = await getJobStatus(jobId);
        setJob(status);

        if (status.status === 'done') {
          if (pollRef.current) clearInterval(pollRef.current);
          setTimeout(() => {
            if (status.world) {
              onSuccess?.(status.world);
              router.push(`/worlds/${status.world}`);
            }
          }, 500);
        } else if (status.status === 'error') {
          if (pollRef.current) clearInterval(pollRef.current);
          setError(status.stage || 'Erreur inconnue lors de la génération');
          setCreating(false);
        }
      } catch (e) {
        console.error('Polling error:', e);
      }
    }, 1500);
  };

  // ===========================================================================
  // SOUMISSION (garantie d'unicité du seed + retry sur 409)
  // ===========================================================================
  const handleSubmit = async () => {
    setCreating(true);
    setError(null);
    setJob(null);

    const buildPayload = (seed: number) => ({
      name: form.name || `Monde ${seed}`,
      seed,
      w: form.w,
      h: form.h,
      royaumes: form.royaumes,
      ans: form.ans,
      // FIX v2.19.5 : n_continents = longueur réelle du tableau (cohérent)
      n_continents: form.continents_sizes.length,
      continents_sizes: form.continents_sizes,
    });

    let seed = form.seed;
    if (!seedIsUnique) seed = generateUniqueSeed(existingSeeds);

    try {
      const res = await createWorld(buildPayload(seed));
      startPolling(res.job_id);
    } catch (e: any) {
      // FIX v2.19.5 : le backend peut renvoyer 409 si collision → on régénère et retente 1x
      if (e?.response?.status === 409) {
        try {
          const worlds = await getWorlds();
          const seeds = new Set(worlds.map((w) => w.seed));
          setExistingSeeds(seeds);
          seed = generateUniqueSeed(seeds);
          setForm((f) => ({ ...f, seed }));
          const res = await createWorld(buildPayload(seed));
          startPolling(res.job_id);
          return;
        } catch (e2: any) {
          setError(e2?.response?.data?.detail || 'Erreur de création (collision de seed)');
          setCreating(false);
          return;
        }
      }
      setError(e?.response?.data?.detail || e?.message || 'Erreur de création');
      setCreating(false);
    }
  };

  // ===========================================================================
  // RENDU
  // ===========================================================================
  return (
    <div className="fixed inset-0 bg-black/70 backdrop-blur-sm flex items-center justify-center z-50 p-4 animate-fadeIn">
      <div
        className="bg-slate-800 rounded-2xl max-w-3xl w-full max-h-[90vh] overflow-hidden border border-slate-700 shadow-2xl flex flex-col"
        onClick={(e) => e.stopPropagation()}
      >
        {/* ============================ HEADER ============================ */}
        <div className="p-6 border-b border-slate-700 flex items-center justify-between bg-slate-900/50">
          <div className="flex items-center gap-3">
            <div className="bg-gradient-to-br from-blue-500 to-purple-600 p-2 rounded-lg">
              <Sparkles className="w-5 h-5 text-white" />
            </div>
            <div>
              <h3 className="text-xl font-bold text-white">Générer un nouveau monde</h3>
              <p className="text-xs text-slate-400">Configurez les paramètres de votre univers</p>
            </div>
          </div>
          <button
            onClick={onClose}
            disabled={creating}
            className="text-slate-400 hover:text-white disabled:opacity-50 transition-colors p-2 hover:bg-slate-700 rounded-lg"
          >
            <X className="w-5 h-5" />
          </button>
        </div>

        {/* ============================ CONTENU ============================ */}
        <div className="flex-1 overflow-y-auto p-6 space-y-6">
          {/* Presets rapides */}
          <div>
            <label className="block text-sm font-semibold text-slate-300 mb-2">⚡ Presets rapides</label>
            <div className="grid grid-cols-2 md:grid-cols-4 gap-2">
              {PRESETS.map((preset) => (
                <button
                  key={preset.name}
                  onClick={() => applyPreset(preset)}
                  disabled={creating}
                  className="bg-slate-900 hover:bg-slate-700 disabled:opacity-50 border border-slate-700 hover:border-blue-500 rounded-lg p-3 text-left transition-all"
                >
                  <p className="text-sm font-semibold text-white">{preset.name}</p>
                  <p className="text-xs text-slate-400 mt-1">
                    {preset.w}×{preset.h} • {preset.royaumes} roy.
                  </p>
                </button>
              ))}
            </div>
          </div>

          {/* Nom & Seed */}
          <div className="grid md:grid-cols-2 gap-4">
            <div>
              <label className="block text-sm font-semibold text-slate-300 mb-1">🌍 Nom du monde</label>
              <input
                type="text"
                value={form.name}
                onChange={(e) => update('name', e.target.value)}
                placeholder="Ex: Terre du Milieu"
                disabled={creating}
                className="w-full bg-slate-900 border border-slate-700 rounded-lg px-3 py-2 text-white focus:border-blue-500 focus:outline-none focus:ring-2 focus:ring-blue-500/20 disabled:opacity-50 transition-all"
              />
            </div>

            <div>
              <label className="block text-sm font-semibold text-slate-300 mb-1 flex items-center justify-between">
                <span className="flex items-center gap-1">
                  <Hash className="w-3 h-3" /> Seed
                </span>
                <button
                  onClick={randomSeed}
                  disabled={creating}
                  className="text-xs text-blue-400 hover:text-blue-300 disabled:opacity-50"
                >
                  🎲 Aléatoire
                </button>
              </label>
              <div className="relative">
                <input
                  type="number"
                  value={form.seed}
                  onChange={(e) => update('seed', parseInt(e.target.value) || 0)}
                  disabled={creating}
                  className={`w-full bg-slate-900 border rounded-lg px-3 py-2 pr-9 text-white focus:outline-none focus:ring-2 disabled:opacity-50 transition-all font-mono ${
                    seedIsUnique
                      ? 'border-slate-700 focus:border-emerald-500 focus:ring-emerald-500/20'
                      : 'border-red-600 focus:border-red-500 focus:ring-red-500/20'
                  }`}
                />
                {/* Indicateur d'unicité du seed */}
                <div className="absolute right-2 top-1/2 -translate-y-1/2">
                  {seedsLoaded &&
                    (seedIsUnique ? (
                      <ShieldCheck className="w-4 h-4 text-emerald-400" />
                    ) : (
                      <ShieldAlert className="w-4 h-4 text-red-400" />
                    ))}
                </div>
              </div>
              {seedsLoaded && !seedIsUnique && (
                <p className="text-[10px] text-red-400 mt-1">
                  ⚠️ Seed déjà utilisé — sera régénéré automatiquement à la création
                </p>
              )}
            </div>
          </div>

          {/* Paramètres globaux */}
          <div>
            <label className="block text-sm font-semibold text-slate-300 mb-2">
              📐 Paramètres par défaut (utilisés pour chaque nouveau continent)
            </label>
            <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
              <NumberInput label="Largeur" value={form.w} onChange={(v) => update('w', v)} min={5} max={100} disabled={creating} icon={<Layers className="w-3 h-3" />} />
              <NumberInput label="Hauteur" value={form.h} onChange={(v) => update('h', v)} min={5} max={100} disabled={creating} icon={<Layers className="w-3 h-3" />} />
              <NumberInput label="Royaumes" value={form.royaumes} onChange={(v) => update('royaumes', v)} min={1} max={20} disabled={creating} icon={<Globe className="w-3 h-3" />} />
              <NumberInput label="Années" value={form.ans} onChange={(v) => update('ans', v)} min={1} max={100} disabled={creating} icon={<Calendar className="w-3 h-3" />} />
            </div>
            <p className="text-xs text-slate-500 mt-2">
              💡 La grille tactique reste toujours 20×20. Ces valeurs s'appliquent au niveau continent.
            </p>
          </div>

          {/* Options avancées : multi-continents */}
          <div className="border border-slate-700 rounded-lg overflow-hidden">
            <button
              onClick={() => setShowAdvanced(!showAdvanced)}
              disabled={creating}
              className="w-full flex items-center justify-between p-3 bg-slate-900/50 hover:bg-slate-900 transition-colors disabled:opacity-50"
            >
              <span className="flex items-center gap-2 text-sm font-semibold text-slate-300">
                <Settings2 className="w-4 h-4" />
                Options avancées : Multi-continents
              </span>
              {showAdvanced ? <ChevronUp className="w-4 h-4" /> : <ChevronDown className="w-4 h-4" />}
            </button>

            {showAdvanced && (
              <div className="p-4 space-y-3 bg-slate-900/30">
                <div className="flex items-center justify-between">
                  <p className="text-sm text-slate-400">
                    Nombre de continents : <span className="text-white font-bold">{nContinents}</span>
                  </p>
                  <div className="flex gap-2">
                    <button
                      onClick={() => removeContinent(nContinents - 1)}
                      disabled={nContinents <= 1 || creating}
                      className="bg-slate-700 hover:bg-slate-600 disabled:opacity-50 text-white w-8 h-8 rounded flex items-center justify-center"
                    >
                      <Minus className="w-4 h-4" />
                    </button>
                    <button
                      onClick={addContinent}
                      disabled={creating}
                      className="bg-slate-700 hover:bg-slate-600 disabled:opacity-50 text-white w-8 h-8 rounded flex items-center justify-center"
                    >
                      <Plus className="w-4 h-4" />
                    </button>
                  </div>
                </div>

                {form.continents_sizes.map((c, i) => (
                  <div key={i} className="bg-slate-800 rounded-lg p-3 border border-slate-700">
                    <div className="flex items-center justify-between mb-2">
                      <p className="text-xs font-bold text-blue-400">Continent {i + 1}</p>
                      {form.continents_sizes.length > 1 && (
                        <button
                          onClick={() => removeContinent(i)}
                          disabled={creating}
                          className="text-red-400 hover:text-red-300 disabled:opacity-50"
                        >
                          <X className="w-4 h-4" />
                        </button>
                      )}
                    </div>
                    <div className="grid grid-cols-3 gap-2">
                      <NumberInput label="Largeur" value={c.w} onChange={(v) => updateContinent(i, 'w', v)} min={5} max={100} disabled={creating} compact />
                      <NumberInput label="Hauteur" value={c.h} onChange={(v) => updateContinent(i, 'h', v)} min={5} max={100} disabled={creating} compact />
                      <NumberInput label="Royaumes" value={c.royaumes} onChange={(v) => updateContinent(i, 'royaumes', v)} min={1} max={20} disabled={creating} compact />
                    </div>
                  </div>
                ))}
              </div>
            )}
          </div>

          {/* Progression */}
          {creating && job && (
            <div className="bg-gradient-to-br from-blue-900/30 to-purple-900/30 border border-blue-700 rounded-lg p-4 animate-fadeIn">
              <div className="flex items-center gap-3 mb-3">
                <Loader2 className="w-5 h-5 text-blue-400 animate-spin flex-shrink-0" />
                <div className="flex-1 min-w-0">
                  <p className="text-sm font-semibold text-blue-200 truncate">{job.stage}</p>
                  <p className="text-xs text-slate-400">Génération en cours...</p>
                </div>
                <span className="text-lg font-bold text-blue-400">{job.pct}%</span>
              </div>
              <div className="w-full bg-slate-700 rounded-full h-2 overflow-hidden">
                <div
                  className="bg-gradient-to-r from-blue-500 to-purple-500 h-2 rounded-full transition-all duration-500"
                  style={{ width: `${job.pct}%` }}
                />
              </div>
            </div>
          )}

          {/* Erreur */}
          {error && (
            <div className="bg-red-900/30 border border-red-700 rounded-lg p-4 flex items-start gap-3 animate-fadeIn">
              <AlertCircle className="w-5 h-5 text-red-400 flex-shrink-0 mt-0.5" />
              <div className="flex-1">
                <p className="text-sm font-semibold text-red-300">Erreur de génération</p>
                <p className="text-xs text-red-200/70 mt-1 break-words">{error}</p>
              </div>
              <button onClick={() => setError(null)} className="text-red-400 hover:text-red-300">
                <X className="w-4 h-4" />
              </button>
            </div>
          )}

          {/* RÉSUMÉ par continent (FIX v2.19.5) */}
          {!creating && (
            <div className="bg-slate-900/50 rounded-lg p-4 border border-slate-700">
              <p className="text-xs font-bold text-slate-400 mb-3">📋 RÉSUMÉ</p>

              {/* Ligne globale */}
              <div className="grid grid-cols-2 md:grid-cols-4 gap-2 mb-3">
                <InfoRow label="Nom" value={form.name || '(auto)'} />
                <InfoRow label="Seed" value={form.seed.toString()} mono />
                <InfoRow label="Années" value={form.ans.toString()} />
                <InfoRow label="Continents" value={nContinents.toString()} />
              </div>

              {/* Cartes par continent */}
              <p className="text-[10px] text-slate-500 uppercase tracking-wide mb-2">
                Détail par continent
              </p>
              <div className="flex flex-wrap gap-2">
                {form.continents_sizes.map((c, i) => (
                  <div
                    key={i}
                    className="bg-slate-800/60 border border-slate-700 rounded-lg px-3 py-2 min-w-[140px]"
                  >
                    <p className="text-[10px] text-blue-400 font-bold mb-0.5">Continent {i + 1}</p>
                    <p className="text-xs text-slate-200 font-mono">
                      {c.w}×{c.h} hex
                    </p>
                    <p className="text-[10px] text-slate-400">
                      {c.royaumes} royaume{c.royaumes > 1 ? 's' : ''}
                    </p>
                  </div>
                ))}
              </div>

              {/* Totaux */}
              <div className="mt-3 pt-3 border-t border-slate-700/50 flex items-center justify-between text-[10px] text-slate-500">
                <span>
                  Total royaumes :{' '}
                  <span className="text-slate-300 font-bold">
                    {form.continents_sizes.reduce((s, c) => s + c.royaumes, 0)}
                  </span>
                </span>
                <span>
                  Tuiles totales :{' '}
                  <span className="text-slate-300 font-bold">
                    {form.continents_sizes.reduce((s, c) => s + c.w * c.h, 0).toLocaleString('fr-FR')}
                  </span>
                </span>
              </div>
            </div>
          )}
        </div>

        {/* ============================ FOOTER ============================ */}
        <div className="p-6 border-t border-slate-700 bg-slate-900/50 flex gap-3">
          <button
            onClick={onClose}
            disabled={creating}
            className="flex-1 bg-slate-700 hover:bg-slate-600 disabled:opacity-50 text-white py-3 rounded-lg font-semibold transition-colors"
          >
            Annuler
          </button>
          <button
            onClick={handleSubmit}
            disabled={creating}
            className="flex-1 bg-gradient-to-r from-blue-600 to-purple-600 hover:from-blue-700 hover:to-purple-700 disabled:opacity-50 disabled:cursor-not-allowed text-white py-3 rounded-lg font-semibold transition-all flex items-center justify-center gap-2 shadow-lg shadow-blue-600/20"
          >
            {creating ? (
              <>
                <Loader2 className="w-4 h-4 animate-spin" />
                Génération...
              </>
            ) : (
              <>
                <Sparkles className="w-4 h-4" />
                Générer le monde
              </>
            )}
          </button>
        </div>
      </div>
    </div>
  );
}

// ===========================================================================
// SOUS-COMPOSANTS
// ===========================================================================

function NumberInput({
  label,
  value,
  onChange,
  min,
  max,
  disabled,
  icon,
  compact = false,
}: {
  label: string;
  value: number;
  onChange: (v: number) => void;
  min: number;
  max: number;
  disabled?: boolean;
  icon?: React.ReactNode;
  compact?: boolean;
}) {
  return (
    <div>
      <label className={`block text-slate-400 mb-1 ${compact ? 'text-xs' : 'text-sm font-semibold'}`}>
        {icon ? (
          <span className="inline-flex items-center gap-1">
            {icon} {label}
          </span>
        ) : (
          label
        )}
      </label>
      <div className="flex items-center bg-slate-900 border border-slate-700 rounded-lg overflow-hidden focus-within:border-blue-500 focus-within:ring-2 focus-within:ring-blue-500/20 transition-all">
        <button
          type="button"
          onClick={() => onChange(Math.max(min, value - 1))}
          disabled={disabled || value <= min}
          className="px-2 py-2 text-slate-400 hover:text-white hover:bg-slate-800 disabled:opacity-30 transition-colors"
        >
          <Minus className="w-3 h-3" />
        </button>
        <input
          type="number"
          value={value}
          onChange={(e) => {
            const v = parseInt(e.target.value);
            if (!isNaN(v)) onChange(Math.max(min, Math.min(max, v)));
          }}
          disabled={disabled}
          className={`bg-transparent text-white text-center w-full focus:outline-none ${
            compact ? 'text-sm py-1' : 'py-2'
          }`}
          min={min}
          max={max}
        />
        <button
          type="button"
          onClick={() => onChange(Math.min(max, value + 1))}
          disabled={disabled || value >= max}
          className="px-2 py-2 text-slate-400 hover:text-white hover:bg-slate-800 disabled:opacity-30 transition-colors"
        >
          <Plus className="w-3 h-3" />
        </button>
      </div>
    </div>
  );
}

function InfoRow({ label, value, mono = false }: { label: string; value: string; mono?: boolean }) {
  return (
    <div className="bg-slate-800/50 rounded px-2 py-1.5">
      <p className="text-slate-500 text-[10px] uppercase tracking-wide">{label}</p>
      <p className={`text-slate-200 font-semibold truncate ${mono ? 'font-mono' : ''}`}>{value}</p>
    </div>
  );
}
