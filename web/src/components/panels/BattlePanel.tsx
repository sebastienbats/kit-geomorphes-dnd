'use client';

import { useState, useEffect, useCallback } from 'react';
import { getBatailles, getBattleStats, simulerBataille } from '@/lib/api';
import type { Bataille } from '@/lib/types';
import { Swords, Loader2, AlertCircle, Trophy, Skull } from 'lucide-react';

// ===========================================================================
// COMPOSANT PRINCIPAL
// ===========================================================================

interface BattlePanelProps {
  worldId: string;
  continentId?: number;
}

// Couleurs pour les vainqueurs
const VAINQUEUR_COLORS: Record<string, string> = {
  attaquant: 'text-red-400',
  defenseur: 'text-blue-400',
  nul: 'text-slate-400',
};

export default function BattlePanel({ worldId, continentId = 0 }: BattlePanelProps) {
  const [battles, setBattles] = useState<Bataille[]>([]);
  const [stats, setStats] = useState<any>(null);
  const [loading, setLoading] = useState(false);
  const [simulating, setSimulating] = useState(false);
  const [error, setError] = useState<string | null>(null);

  // ===========================================================================
  // CHARGEMENT DES BATAILLES ET STATISTIQUES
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
      const [b, s] = await Promise.all([
        getBatailles(worldId, continentId),
        getBattleStats(worldId, continentId),
      ]);
      setBattles(Array.isArray(b) ? b : []);
      setStats(s ?? null);
    } catch (err: any) {
      setError(err?.message || 'Erreur de chargement des batailles');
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
        const [b, s] = await Promise.all([
          getBatailles(worldId, continentId),
          getBattleStats(worldId, continentId),
        ]);
        if (!cancelled) {
          setBattles(Array.isArray(b) ? b : []);
          setStats(s ?? null);
        }
      } catch (err: any) {
        if (!cancelled) {
          setError(err?.message || 'Erreur de chargement des batailles');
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
  // SIMULATION D'UNE BATAILLE
  // ===========================================================================

  const simulate = async () => {
    setSimulating(true);
    setError(null);
    try {
      // Sélection aléatoire de 2 régions distinctes parmi les 32 (grille 20×20 tactique)
      const r1 = Math.floor(Math.random() * 32);
      let r2 = Math.floor(Math.random() * 32);
      while (r2 === r1) r2 = Math.floor(Math.random() * 32);

      await simulerBataille(worldId, r1, r2, continentId);
      await load(); // Recharge la liste
    } catch (err: any) {
      setError(err?.response?.data?.detail || err?.message || 'Erreur lors de la simulation');
    } finally {
      setSimulating(false);
    }
  };

  // ===========================================================================
  // RENDU
  // ===========================================================================

  return (
    <div className="p-4 space-y-3">
      {/* Statistiques globales */}
      {stats && (
        <div className="bg-slate-900/50 rounded-lg p-3 border border-slate-700">
          <div className="flex items-center justify-between text-xs">
            <div className="flex items-center gap-2">
              <Swords className="w-4 h-4 text-red-400" />
              <span className="text-slate-400">Total :</span>
              <span className="text-white font-bold">{stats.total ?? 0}</span>
            </div>
            <div className="flex items-center gap-2">
              <Skull className="w-4 h-4 text-red-400" />
              <span className="text-slate-400">Pertes :</span>
              <span className="text-red-400 font-bold">{stats.pertes_totales ?? 0}</span>
            </div>
          </div>
        </div>
      )}

      {/* Bouton de simulation */}
      <button
        onClick={simulate}
        disabled={simulating || loading}
        className="w-full bg-gradient-to-r from-red-600 to-rose-600 hover:from-red-700 hover:to-rose-700 disabled:opacity-50 disabled:cursor-not-allowed text-white py-2.5 rounded-lg text-sm font-semibold flex items-center justify-center gap-2 transition-all shadow-lg shadow-red-600/20"
      >
        {simulating ? (
          <>
            <Loader2 className="w-4 h-4 animate-spin" />
            Simulation en cours...
          </>
        ) : (
          <>
            <Swords className="w-4 h-4" />
            Simuler une bataille
          </>
        )}
      </button>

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

      {/* Liste des batailles */}
      <div className="space-y-2">
        {loading ? (
          <div className="flex items-center justify-center p-8 text-slate-400">
            <Loader2 className="w-5 h-5 animate-spin mr-2" />
            <span className="text-sm">Chargement des batailles...</span>
          </div>
        ) : battles.length === 0 ? (
          <div className="bg-slate-900/50 rounded-lg p-8 border border-dashed border-slate-700 text-center">
            <Swords className="w-10 h-10 text-slate-600 mx-auto mb-3" />
            <p className="text-slate-400 text-sm mb-1">Aucune bataille enregistrée</p>
            <p className="text-slate-500 text-xs">
              Cliquez sur "Simuler une bataille" pour en déclencher une
            </p>
          </div>
        ) : (
          battles
            .slice(-10)
            .reverse()
            .map((b) => (
              <div
                key={b.id}
                className="bg-slate-900/50 rounded-lg p-3 border border-slate-700 hover:border-red-500/30 transition-colors"
              >
                {/* En-tête : type et année */}
                <div className="flex items-center justify-between gap-2 mb-2">
                  <h4 className="font-bold text-white text-sm flex items-center gap-1.5 flex-1 min-w-0">
                    <Swords className="w-3.5 h-3.5 text-red-400 flex-shrink-0" />
                    <span className="truncate">{b.type_nom || 'Bataille'}</span>
                  </h4>
                  {b.annee && (
                    <span className="text-[10px] px-2 py-0.5 rounded-full bg-slate-700/50 text-slate-300 font-mono whitespace-nowrap">
                      An {b.annee}
                    </span>
                  )}
                </div>

                {/* Opposants */}
                <p className="text-xs text-slate-300 mb-2">
                  <span className="text-red-300 font-semibold">{b.region_att_nom || 'Attaquant'}</span>
                  <span className="mx-1.5 text-slate-500">⚔️</span>
                  <span className="text-blue-300 font-semibold">{b.region_def_nom || 'Défenseur'}</span>
                </p>

                {/* Résultat */}
                <div className="flex items-center justify-between text-xs pt-2 border-t border-slate-700/50">
                  <div className="flex items-center gap-1">
                    <Trophy className="w-3 h-3 text-yellow-400" />
                    <span className="text-slate-400">Vainqueur :</span>
                    <span className={`font-semibold ${VAINQUEUR_COLORS[b.vainqueur] || 'text-slate-300'}`}>
                      {b.vainqueur || 'inconnu'}
                    </span>
                  </div>
                  <div className="flex items-center gap-1">
                    <Skull className="w-3 h-3 text-red-400" />
                    <span className="text-slate-500">
                      {b.pertes_att ?? 0} / {b.pertes_def ?? 0}
                    </span>
                  </div>
                </div>
              </div>
            ))
        )}
      </div>

      {/* Footer informatif */}
      {!loading && battles.length > 0 && (
        <div className="flex items-center justify-between text-xs text-slate-500 pt-2 border-t border-slate-700/50">
          <span className="flex items-center gap-1">
            <Swords className="w-3 h-3" />
            {battles.length} bataille{battles.length > 1 ? 's' : ''}
          </span>
          <span>Continent {continentId}</span>
        </div>
      )}
    </div>
  );
}
