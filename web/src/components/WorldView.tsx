'use client';

import { useState, useEffect, useMemo } from 'react';
import {
  Globe,
  Loader2,
  AlertCircle,
  Layers,
  Compass,
  Crown,
  Users,
  MapPin,
  ArrowLeft,
  Sparkles,
} from 'lucide-react';
import { getHexGrid, getContinentData, getMondeDynamique, getContinents } from '@/lib/api';
import type { HexGrid, NavigationLevel } from '@/lib/types';

// ===========================================================================
// TYPES
// ===========================================================================
interface WorldViewProps {
  worldId: string;
  continentId: number;
  setContinent: (cid: number) => void;
  setLevel: (l: NavigationLevel) => void;
  onBack?: () => void; // NOUVEAU v2.19.29 : callback retour liste mondes
}

const MINI_COLORS: Record<string, string> = {
  PL: '#8FBC8F', FO: '#2E8B57', MO: '#708090', DE: '#DEB887', MA: '#556B2F',
  EA: '#4682B4', JU: '#006400', TU: '#B0E0E6', VI: '#D2B48C', CD: '#A0522D',
  DN: '#4B0082', UD: '#191970',
};

interface ContinentCard {
  cid: number;
  grid: HexGrid;
  name?: string;
  meta?: any;
  dyn?: any;
}

// ===========================================================================
// COMPOSANT PRINCIPAL
// ===========================================================================
export default function WorldView({
  worldId,
  continentId,
  setContinent,
  setLevel,
  onBack,
}: WorldViewProps) {
  const [continents, setContinents] = useState<ContinentCard[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [hoveredCid, setHoveredCid] = useState<number | null>(null);

  // ===========================================================================
  // CHARGEMENT DES CONTINENTS (FIX v2.19.6)
  // ===========================================================================
  // FIX v2.19.6 : on demande au backend la liste RÉELLE des continents
  // via GET /api/worlds/{wid}/continents, au lieu de tester cid 0..7
  // arbitrairement. Résultat : plus aucun 404 en cascade.
  // ===========================================================================
  useEffect(() => {
    let cancelled = false;
    setLoading(true);
    setError(null);

    getContinents(worldId)
      .then((cids) => {
        if (cancelled) return;
        const ids = cids.length > 0 ? cids : [0];

        return Promise.allSettled(
          ids.map((cid) =>
            Promise.all([
              getHexGrid(worldId, 'continent', cid),
              getContinentData(worldId, cid, 'meta').catch(() => null),
              getMondeDynamique(worldId, cid).catch(() => null),
            ]).then(([grid, meta, dyn]) => ({ cid, grid, meta, dyn }))
          )
        );
      })
      .then((results) => {
        if (cancelled || !results) return;
        const list: ContinentCard[] = [];
        for (const r of results) {
          if (r.status === 'fulfilled') {
            const { cid, grid, meta, dyn } = r.value as any;
            if (grid && Array.isArray(grid.tiles) && grid.tiles.length > 0) {
              list.push({
                cid,
                grid,
                name: meta?.name || meta?.nom || `Continent ${cid + 1}`,
                meta,
                dyn,
              });
            }
          }
        }
        if (list.length === 0) {
          setError('Aucun continent détecté pour ce monde.');
        }
        setContinents(list);
        setLoading(false);
      })
      .catch(() => {
        if (!cancelled) {
          setError('Erreur de chargement des continents.');
          setLoading(false);
        }
      });

    return () => {
      cancelled = true;
    };
  }, [worldId]);

  const selectContinent = (cid: number) => {
    setContinent(cid);
    setLevel('continent');
  };

  // ===========================================================================
  // FIX v2.19.15 : Lecture robuste du nombre de royaumes
  // ===========================================================================
  // Chaîne de fallback (du plus fiable au moins fiable) :
  //   1. meta.nb_royaumes           ← FIX v2.19.15 : champ explicite backend
  //   2. meta.heraldique.royaumes_count ← v2.19.14 : imbriqué mais correct
  //   3. meta.royaumes              ← v2.10 : nombre DEMANDÉ (peut différer)
  //   4. 0                          ← fallback par défaut
  //
  // ⚠️  NE PAS UTILISER : dyn.nb_regions (c'est le nombre de régions TACTIQUES,
  //     soit ~8× le nombre de royaumes)
  // ===========================================================================
  const getNbRoyaumes = (meta: any): number => {
    return (
      meta?.nb_royaumes ??
      meta?.heraldique?.royaumes_count ??
      meta?.royaumes ??
      0
    );
  };

  // ===========================================================================
  // NOUVEAU v2.19.29 : Lecture du seed (pour affichage dans le header)
  // ===========================================================================
  const seed = continents[0]?.meta?.seed ?? null;

  // ===========================================================================
  // RENDU
  // ===========================================================================
  if (loading) {
    return (
      <div className="absolute inset-0 flex items-center justify-center bg-slate-950">
        <div className="text-center">
          <Loader2 className="w-10 h-10 text-blue-400 animate-spin mx-auto mb-3" />
          <p className="text-slate-400 text-sm">Chargement des continents…</p>
        </div>
      </div>
    );
  }

  return (
    <div className="absolute inset-0 overflow-auto bg-gradient-to-br from-slate-950 via-blue-950/20 to-slate-950 p-6">
      {/* Motif océanique subtil en fond */}
      <div className="absolute inset-0 opacity-5 pointer-events-none">
        <div className="absolute inset-0 bg-[radial-gradient(circle_at_50%_50%,rgba(59,130,246,0.3),transparent_70%)]" />
        <div className="absolute inset-0 bg-[repeating-linear-gradient(45deg,transparent,transparent_35px,rgba(59,130,246,0.1)_35px,rgba(59,130,246,0.1)_70px)]" />
      </div>

      {/* =================================================================== */}
      {/* EN-TÊTE avec bouton Retour (NOUVEAU v2.19.29) */}
      {/* =================================================================== */}
      <div className="relative flex items-center gap-3 mb-6">
        {onBack && (
          <button
            onClick={onBack}
            className="flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-slate-800/80 border border-slate-700 text-slate-300 hover:text-white hover:border-blue-500/50 transition-colors text-xs"
            title="Retour à la liste des mondes"
          >
            <ArrowLeft className="w-3.5 h-3.5" />
            Retour
          </button>
        )}

        <div className="bg-gradient-to-br from-blue-500 to-purple-600 p-2.5 rounded-lg shadow-lg shadow-blue-500/20">
          <Globe className="w-6 h-6 text-white" />
        </div>
        <div className="flex-1">
          <h2 className="text-xl font-bold text-white">Vue Monde</h2>
          <p className="text-xs text-slate-400">
            {continents.length} continent{continents.length > 1 ? 's' : ''} — cliquez pour explorer
          </p>
        </div>

        {/* NOUVEAU v2.19.29 : Affichage du seed */}
        {seed !== null && (
          <div className="flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-slate-800/50 border border-slate-700/50 text-xs text-slate-400 font-mono">
            <Sparkles className="w-3 h-3 text-yellow-500" />
            Seed: {seed}
          </div>
        )}
      </div>

      {/* =================================================================== */}
      {/* ERREUR */}
      {/* =================================================================== */}
      {error && (
        <div className="relative flex items-center gap-2 p-4 text-red-300 bg-red-900/20 border border-red-700/50 rounded-lg mb-4">
          <AlertCircle className="w-4 h-4" />
          <span className="text-sm">{error}</span>
        </div>
      )}

      {/* =================================================================== */}
      {/* GRILLE DE CONTINENTS */}
      {/* =================================================================== */}
      <div className="relative grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-5">
        {continents.map((c, idx) => {
          const isCurrent = c.cid === continentId;
          const isHovered = hoveredCid === c.cid;

          // ✅ FIX v2.19.15 : lecture robuste du nombre de royaumes
          const royaumes = getNbRoyaumes(c.meta);

          // Nombre de régions tactiques (pour affichage "Régions")
          const nbRegions = c.dyn?.nb_regions ?? 0;

          // Population
          const population = c.dyn?.population_totale ?? 0;

          // Année dynamique
          const annee = c.dyn?.annee ?? 0;

          // Moral moyen
          const moral = c.dyn?.moral_moyen;
          const moralPct = moral !== undefined ? Math.round(moral * 100) : null;

          return (
            <button
              key={c.cid}
              onClick={() => selectContinent(c.cid)}
              onMouseEnter={() => setHoveredCid(c.cid)}
              onMouseLeave={() => setHoveredCid(null)}
              className={`group text-left bg-slate-800/50 backdrop-blur rounded-xl border overflow-hidden transition-all duration-300 ${
                isCurrent
                  ? 'border-blue-500 ring-2 ring-blue-500/30 shadow-lg shadow-blue-500/10'
                  : 'border-slate-700 hover:border-blue-500/50 hover:shadow-lg hover:shadow-blue-500/5'
              } ${isHovered ? 'scale-[1.02]' : 'scale-100'}`}
              style={{ animationDelay: `${idx * 100}ms` }}
            >
              {/* Mini-hexmap avec fond océan */}
              <div className="relative bg-gradient-to-br from-blue-900/40 to-slate-900 p-3">
                {/* Boussole */}
                <div className="absolute top-2 right-2 flex flex-col items-center gap-0.5 text-[8px] text-slate-500 font-mono">
                  <span>N</span>
                  <Compass className="w-3 h-3" />
                </div>

                {/* Carte */}
                <div className="bg-slate-950/50 rounded-lg p-2 border border-blue-500/10">
                  <MiniHexMap grid={c.grid} />
                </div>

                {/* Badge "Actuel" */}
                {isCurrent && (
                  <div className="absolute top-2 left-2 text-[10px] px-2 py-1 rounded-full bg-blue-600/80 text-white font-semibold backdrop-blur">
                    Actuel
                  </div>
                )}

                {/* NOUVEAU v2.19.29 : Badge Année */}
                {annee > 0 && (
                  <div className="absolute bottom-2 right-2 text-[10px] px-2 py-1 rounded-full bg-slate-900/80 text-slate-300 font-mono backdrop-blur">
                    An {annee}
                  </div>
                )}
              </div>

              {/* Infos continent */}
              <div className="px-3 py-3 border-t border-slate-700 bg-slate-900/30">
                <div className="flex items-start justify-between gap-2 mb-2">
                  <div className="min-w-0 flex-1">
                    <p className="text-sm font-bold text-white truncate group-hover:text-blue-400 transition-colors">
                      {c.name}
                    </p>
                    <p className="text-[10px] text-slate-500 font-mono">
                      {c.grid.width}×{c.grid.height} hex
                    </p>
                  </div>
                  <Layers className={`w-4 h-4 flex-shrink-0 transition-colors ${
                    isCurrent ? 'text-blue-400' : 'text-slate-600 group-hover:text-blue-400'
                  }`} />
                </div>

                {/* Stats */}
                <div className="grid grid-cols-3 gap-1.5 text-[10px]">
                  <Stat icon={Crown} label="Royaumes" value={String(royaumes)} />
                  <Stat
                    icon={Users}
                    label="Pop."
                    value={population > 0 ? `${(population / 1000).toFixed(0)}k` : '?'}
                  />
                  <Stat icon={MapPin} label="Régions" value={String(nbRegions)} />
                </div>

                {/* NOUVEAU v2.19.29 : Barre de moral (si disponible) */}
                {moralPct !== null && (
                  <div className="mt-2 pt-2 border-t border-slate-700/50">
                    <div className="flex items-center justify-between text-[9px] text-slate-400 mb-1">
                      <span>Moral</span>
                      <span className="font-mono">{moralPct}%</span>
                    </div>
                    <div className="h-1 bg-slate-700/50 rounded-full overflow-hidden">
                      <div
                        className={`h-full rounded-full transition-all ${
                          moralPct >= 70
                            ? 'bg-green-500'
                            : moralPct >= 50
                            ? 'bg-yellow-500'
                            : 'bg-red-500'
                        }`}
                        style={{ width: `${moralPct}%` }}
                      />
                    </div>
                  </div>
                )}
              </div>
            </button>
          );
        })}
      </div>

      {/* =================================================================== */}
      {/* FOOTER */}
      {/* =================================================================== */}
      <div className="relative mt-6 text-center text-xs text-slate-500">
        <p>💡 Cliquez sur un continent pour l'explorer en détail</p>
        <p className="mt-1 text-[10px] text-slate-600 font-mono">
          v2.19.29 — Architecture Crop BBox + Densité Dynamique + Héritage Pur
        </p>
      </div>
    </div>
  );
}

// ===========================================================================
// MINI-HEXMAP (rendu SVG compact, non interactif)
// ===========================================================================
function MiniHexMap({ grid }: { grid: HexGrid }) {
  const size = 10;
  const w = Math.sqrt(3) * size;
  const h = 2 * size;
  const totalW = grid.width * w + w / 2;
  const totalH = h * 0.75 * (grid.height - 1) + h;

  const polys = useMemo(() => {
    const out: JSX.Element[] = [];
    for (let y = 0; y < grid.height; y++) {
      const row = grid.tiles[y];
      if (!row) continue;
      for (let x = 0; x < grid.width; x++) {
        const t = row[x];
        if (!t) continue;
        const px = w * (x + 0.5 * (y % 2));
        const py = h * 0.75 * y;
        const points = Array.from({ length: 6 }, (_, i) => {
          const a = (Math.PI / 3) * i - Math.PI / 6;
          return `${px + size * Math.cos(a)},${py + size * Math.sin(a)}`;
        }).join(' ');
        out.push(
          <polygon
            key={`${x}-${y}`}
            points={points}
            fill={MINI_COLORS[t.fam] || '#888'}
            stroke="#0f172a"
            strokeWidth={0.4}
          />
        );
      }
    }
    return out;
  }, [grid]);

  return (
    <svg
      viewBox={`0 0 ${totalW} ${totalH}`}
      className="w-full h-auto pointer-events-none select-none"
    >
      <g>{polys}</g>
    </svg>
  );
}

// ===========================================================================
// SOUS-COMPOSANT : STAT
// ===========================================================================
function Stat({
  icon: Icon,
  label,
  value,
}: {
  icon: any;
  label: string;
  value: string;
}) {
  return (
    <div className="bg-slate-800/50 rounded px-1.5 py-1 border border-slate-700/50 flex items-center gap-1">
      <Icon className="w-2.5 h-2.5 text-slate-500 flex-shrink-0" />
      <div className="min-w-0 flex-1">
        <p className="text-[8px] text-slate-500 truncate">{label}</p>
        <p className="text-[10px] text-slate-300 font-bold truncate">{value}</p>
      </div>
    </div>
  );
}
