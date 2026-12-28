'use client';

import { useState, useEffect, useCallback } from 'react';
import { getDonjons, genererDonjon, getHexGrid } from '@/lib/api';
import type { Donjon } from '@/lib/types';
import { Castle, Loader2, AlertCircle, MapPin, Search } from 'lucide-react';

// ===========================================================================
// COMPOSANT PRINCIPAL
// ===========================================================================

interface DungeonPanelProps {
  worldId: string;
  continentId?: number;
}

// Badges de difficulté avec couleurs
const DIFFICULTY_STYLES: Record<string, string> = {
  facile: 'bg-green-600/20 text-green-300 border-green-600/30',
  moyenne: 'bg-yellow-600/20 text-yellow-300 border-yellow-600/30',
  élevée: 'bg-orange-600/20 text-orange-300 border-orange-600/30',
  légendaire: 'bg-red-600/20 text-red-300 border-red-600/30',
};

export default function DungeonPanel({ worldId, continentId = 0 }: DungeonPanelProps) {
  const [donjons, setDonjons] = useState<Donjon[]>([]);
  const [loading, setLoading] = useState(false);
  const [generating, setGenerating] = useState(false);
  const [error, setError] = useState<string | null>(null);

  // ===========================================================================
  // CHARGEMENT DES DONJONS
  // ===========================================================================
  // FIX v2.19.2 : le bug "destroy is not a function" venait du fait que
  // `useEffect(load, [...])` recevait une fonction retournant une Promise.
  // React attend une fonction de cleanup (ou undefined), pas une Promise.
  // Solution : envelopper dans `() => { load(); }` + flag cancelled.
  // ===========================================================================

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const data = await getDonjons(worldId, continentId);
      setDonjons(Array.isArray(data) ? data : []);
    } catch (err: any) {
      setError(err?.message || 'Erreur de chargement des donjons');
    } finally {
      setLoading(false);
    }
  }, [worldId, continentId]);

  useEffect(() => {
    let cancelled = false;

    const doLoad = async () => {
      setLoading(true);
      setError(null);
      try {
        const data = await getDonjons(worldId, continentId);
        if (!cancelled) {
          setDonjons(Array.isArray(data) ? data : []);
        }
      } catch (err: any) {
        if (!cancelled) {
          setError(err?.message || 'Erreur de chargement des donjons');
        }
      } finally {
        if (!cancelled) {
          setLoading(false);
        }
      }
    };

    doLoad();

    // Cleanup : annule les mises à jour d'état si le composant est démonté
    return () => {
      cancelled = true;
    };
  }, [worldId, continentId]);

  // ===========================================================================
  // GÉNÉRATION D'UN NOUVEAU DONJON (FIX v2.19.3 : scan DN/UD)
  // ===========================================================================
  // FIX v2.19.3 : le backend refuse de générer un donjon si la tuile n'est
  // pas DN (Donjon) ou UD (Underdark). On scanne donc la grille tactique
  // pour trouver une tuile valide avant de demander la génération.
  // ===========================================================================

  const create = async () => {
    setGenerating(true);
    setError(null);
    try {
      // 1. Récupérer la grille tactique pour trouver une tuile DN ou UD
      const grid = await getHexGrid(worldId, 'tactique', continentId);
      
      // 2. Scanner la grille pour trouver toutes les tuiles DN ou UD
      const candidates: Array<{ x: number; y: number; fam: string }> = [];
      
      for (let y = 0; y < grid.height; y++) {
        for (let x = 0; x < grid.width; x++) {
          const tile = grid.tiles[y]?.[x];
          if (tile && (tile.fam === 'DN' || tile.fam === 'UD')) {
            candidates.push({ x, y, fam: tile.fam });
          }
        }
      }
      
      // 3. Vérifier qu'au moins une tuile valide existe
      if (candidates.length === 0) {
        setError("Aucune tuile Donjon (DN) ou Underdark (UD) trouvée sur cette carte. Générez un nouveau monde avec plus de features.");
        setGenerating(false);
        return;
      }
      
      // 4. Choisir une tuile aléatoire parmi les candidates
      const chosen = candidates[Math.floor(Math.random() * candidates.length)];
      const targetX = chosen.x;
      const targetY = chosen.y;
      
      // 5. Choisir une difficulté aléatoire
      const difficultes: Array<'facile' | 'moyenne' | 'élevée' | 'légendaire'> = [
        'facile', 'moyenne', 'élevée', 'légendaire',
      ];
      const difficulte = difficultes[Math.floor(Math.random() * difficultes.length)];
      
      // 6. Générer le donjon à cette position valide
      await genererDonjon(worldId, targetX, targetY, difficulte, continentId);
      await load(); // Recharge la liste
    } catch (err: any) {
      setError(err?.response?.data?.detail || err?.message || 'Erreur lors de la génération');
    } finally {
      setGenerating(false);
    }
  };

  // ===========================================================================
  // RENDU
  // ===========================================================================

  return (
    <div className="p-4 space-y-3">
      {/* Header avec bouton de génération */}
      <div className="flex items-center gap-2">
        <button
          onClick={create}
          disabled={generating || loading}
          className="flex-1 bg-gradient-to-r from-purple-600 to-indigo-600 hover:from-purple-700 hover:to-indigo-700 disabled:opacity-50 disabled:cursor-not-allowed text-white py-2.5 rounded-lg text-sm font-semibold flex items-center justify-center gap-2 transition-all shadow-lg shadow-purple-600/20"
        >
          {generating ? (
            <>
              <Loader2 className="w-4 h-4 animate-spin" />
              Génération...
            </>
          ) : (
            <>
              <Castle className="w-4 h-4" />
              Générer un donjon
            </>
          )}
        </button>
      </div>

      {/* Message d'erreur */}
      {error && (
        <div className="flex items-start gap-2 p-3 text-red-300 bg-red-900/20 border border-red-700/50 rounded-lg">
          <AlertCircle className="w-4 h-4 flex-shrink-0 mt-0.5" />
          <div className="flex-1">
            <p className="text-xs font-semibold">Erreur</p>
            <p className="text-xs text-red-200/70 mt-0.5">{error}</p>
          </div>
          <button
            onClick={() => setError(null)}
            className="text-red-400 hover:text-red-300 text-xs"
          >
            ✕
          </button>
        </div>
      )}

      {/* Liste des donjons */}
      <div className="space-y-2">
        {loading ? (
          <div className="flex items-center justify-center p-8 text-slate-400">
            <Loader2 className="w-5 h-5 animate-spin mr-2" />
            <span className="text-sm">Chargement des donjons...</span>
          </div>
        ) : donjons.length === 0 ? (
          <div className="bg-slate-900/50 rounded-lg p-8 border border-dashed border-slate-700 text-center">
            <Castle className="w-10 h-10 text-slate-600 mx-auto mb-3" />
            <p className="text-slate-400 text-sm mb-1">Aucun donjon généré</p>
            <p className="text-slate-500 text-xs">
              Cliquez sur "Générer un donjon" pour en créer un
            </p>
          </div>
        ) : (
          donjons.map((d) => {
            const diffStyle = DIFFICULTY_STYLES[d.difficulte?.toLowerCase()] || 'bg-slate-600/20 text-slate-300 border-slate-600/30';
            return (
              <div
                key={d.id}
                className="bg-slate-900/50 rounded-lg p-3 border border-slate-700 hover:border-purple-500/30 transition-colors"
              >
                {/* En-tête du donjon */}
                <div className="flex items-start justify-between gap-2 mb-2">
                  <h4 className="font-bold text-white text-sm flex items-center gap-1.5 flex-1 min-w-0">
                    <span className="text-lg">{d.icon || '🏰'}</span>
                    <span className="truncate">{d.theme || d.type_nom || 'Donjon inconnu'}</span>
                  </h4>
                  <span
                    className={`text-[10px] px-2 py-0.5 rounded-full border font-semibold uppercase tracking-wide whitespace-nowrap ${diffStyle}`}
                  >
                    {d.difficulte || 'moyenne'}
                  </span>
                </div>

                {/* Métadonnées */}
                <div className="space-y-1 text-xs">
                  <p className="text-slate-400">
                    <span className="text-slate-500">Type :</span>{' '}
                    {d.type_nom || 'Inconnu'}
                  </p>
                  <p className="text-slate-400">
                    <span className="text-slate-500">Salles :</span>{' '}
                    <span className="text-white font-semibold">{d.nb_salles || 0}</span>
                  </p>
                  {d.position && (
                    <p className="text-slate-400 flex items-center gap-1">
                      <MapPin className="w-3 h-3 text-slate-500" />
                      <span className="text-slate-500">Position :</span>
                      <span className="font-mono text-slate-300">
                        ({d.position[0]}, {d.position[1]})
                      </span>
                    </p>
                  )}
                </div>
              </div>
            );
          })
        )}
      </div>

      {/* Footer informatif */}
      {!loading && donjons.length > 0 && (
        <div className="flex items-center justify-between text-xs text-slate-500 pt-2 border-t border-slate-700/50">
          <span className="flex items-center gap-1">
            <Castle className="w-3 h-3" />
            {donjons.length} donjon{donjons.length > 1 ? 's' : ''}
          </span>
          <span>Continent {continentId}</span>
        </div>
      )}
    </div>
  );
}
