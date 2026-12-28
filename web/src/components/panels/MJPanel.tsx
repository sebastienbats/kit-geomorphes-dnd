'use client';

import { useState, useEffect, useCallback } from 'react';
import { declencherEvenement, getEvenements } from '@/lib/api';
import type { EvenementMJ } from '@/lib/types';
import { Zap, Loader2, AlertCircle, Clock } from 'lucide-react';

// ===========================================================================
// CATÉGORIES D'ÉVÉNEMENTS MJ
// ===========================================================================

const CATS = [
  { v: 'crise', l: '💀 Crise', c: 'bg-red-600 hover:bg-red-700', desc: 'Conflits, révoltes, catastrophes' },
  { v: 'opportunite', l: '✨ Opportunité', c: 'bg-green-600 hover:bg-green-700', desc: 'Découvertes, alliances, trésors' },
  { v: 'mystere', l: '🔮 Mystère', c: 'bg-purple-600 hover:bg-purple-700', desc: 'Disparitions, prophéties, énigmes' },
  { v: 'social', l: '👑 Social', c: 'bg-blue-600 hover:bg-blue-700', desc: 'Mariages, tournois, procès' },
  { v: 'naturel', l: '🌋 Naturel', c: 'bg-orange-600 hover:bg-orange-700', desc: 'Tempêtes, éruptions, sécheresses' },
  { v: 'magique', l: '🌀 Magique', c: 'bg-pink-600 hover:bg-pink-700', desc: 'Bénédictions, malédictions, rituels' },
];

// ===========================================================================
// COMPOSANT PRINCIPAL
// ===========================================================================

interface MJPanelProps {
  worldId: string;
  continentId?: number;
}

export default function MJPanel({ worldId, continentId = 0 }: MJPanelProps) {
  const [events, setEvents] = useState<EvenementMJ[]>([]);
  const [loading, setLoading] = useState(false);
  const [triggering, setTriggering] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [lastAction, setLastAction] = useState<string>('');

  // ===========================================================================
  // CHARGEMENT DES ÉVÉNEMENTS
  // ===========================================================================
  // FIX v2.19.2 : le bug original était `useState(load)` au lieu de `useEffect`.
  // Cela faisait que le chargement ne se déclenchait jamais correctement.
  // De plus, on ajoute un flag `cancelled` pour éviter les memory leaks.
  // ===========================================================================

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const data = await getEvenements(worldId, continentId);
      setEvents(Array.isArray(data) ? data : []);
    } catch (err: any) {
      setError(err?.message || 'Erreur de chargement des événements');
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
        const data = await getEvenements(worldId, continentId);
        if (!cancelled) {
          setEvents(Array.isArray(data) ? data : []);
        }
      } catch (err: any) {
        if (!cancelled) {
          setError(err?.message || 'Erreur de chargement des événements');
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
  // DÉCLENCHEMENT D'UN ÉVÉNEMENT
  // ===========================================================================

  const trigger = async (categorie: string) => {
    setTriggering(categorie);
    setLastAction('');
    setError(null);
    try {
      const evt = await declencherEvenement(worldId, categorie as any, undefined, undefined, continentId);
      setLastAction(`✅ ${evt.icon || '⚡'} ${evt.description || 'Événement déclenché'}`);
      await load(); // Recharge la liste
    } catch (err: any) {
      const errorMsg = err?.response?.data?.detail || err?.message || 'Erreur inconnue';
      setLastAction(`❌ Échec : ${errorMsg}`);
      setError(errorMsg);
    } finally {
      setTriggering(null);
    }
  };

  // ===========================================================================
  // RENDU
  // ===========================================================================

  return (
    <div className="p-4 space-y-3">
      {/* Header */}
      <div className="flex items-center gap-2 pb-2 border-b border-slate-700">
        <Zap className="w-5 h-5 text-yellow-400" />
        <h3 className="text-sm font-bold text-yellow-400">Tableau de bord MJ</h3>
      </div>

      {/* Grille de boutons de déclenchement */}
      <div>
        <p className="text-xs font-semibold text-slate-400 mb-2">Déclencher un événement</p>
        <div className="grid grid-cols-2 gap-2">
          {CATS.map((c) => (
            <button
              key={c.v}
              onClick={() => trigger(c.v)}
              disabled={!!triggering || loading}
              title={c.desc}
              className={`${c.c} disabled:opacity-50 disabled:cursor-not-allowed text-white py-2.5 rounded-lg text-xs font-semibold transition-all flex items-center justify-center gap-1.5 shadow-sm hover:shadow-md`}
            >
              {triggering === c.v ? (
                <Loader2 className="w-3 h-3 animate-spin" />
              ) : (
                <span className="text-sm">{c.l.split(' ')[0]}</span>
              )}
              <span className="truncate">{c.l.split(' ').slice(1).join(' ')}</span>
            </button>
          ))}
        </div>
      </div>

      {/* Dernière action */}
      {lastAction && (
        <div
          className={`rounded-lg p-3 text-xs border ${
            lastAction.startsWith('✅')
              ? 'bg-green-900/20 border-green-700/50 text-green-300'
              : 'bg-red-900/20 border-red-700/50 text-red-300'
          }`}
        >
          {lastAction}
        </div>
      )}

      {/* Message d'erreur */}
      {error && !lastAction.startsWith('❌') && (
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

      {/* Liste des événements */}
      <div className="space-y-2">
        <div className="flex items-center justify-between">
          <p className="text-xs font-bold text-slate-400 flex items-center gap-1">
            <Clock className="w-3 h-3" />
            Historique ({events.length})
          </p>
        </div>

        {loading ? (
          <div className="flex items-center justify-center p-8 text-slate-400">
            <Loader2 className="w-5 h-5 animate-spin mr-2" />
            <span className="text-sm">Chargement des événements...</span>
          </div>
        ) : events.length === 0 ? (
          <div className="bg-slate-900/50 rounded-lg p-8 border border-dashed border-slate-700 text-center">
            <Zap className="w-10 h-10 text-slate-600 mx-auto mb-3" />
            <p className="text-slate-400 text-sm mb-1">Aucun événement enregistré</p>
            <p className="text-slate-500 text-xs">
              Cliquez sur une catégorie ci-dessus pour déclencher un événement
            </p>
          </div>
        ) : (
          <div className="space-y-2 max-h-[40vh] overflow-y-auto">
            {events
              .slice(-10)
              .reverse()
              .map((e) => (
                <div
                  key={e.id}
                  className="bg-slate-900/50 rounded-lg p-3 border border-slate-700 hover:border-yellow-500/30 transition-colors"
                >
                  <p className="text-sm text-white mb-1 flex items-start gap-1.5">
                    <span className="text-base flex-shrink-0">{e.icon || '⚡'}</span>
                    <span className="flex-1">{e.description || 'Événement sans description'}</span>
                  </p>
                  <div className="flex items-center justify-between text-xs text-slate-500 mt-1.5 pt-1.5 border-t border-slate-700/50">
                    <span className="font-mono">An {e.annee ?? '?'}</span>
                    <span className="truncate ml-2">{e.region_nom || 'Monde'}</span>
                    {e.categorie && (
                      <span className="text-[10px] px-1.5 py-0.5 rounded bg-slate-700/50 text-slate-400 uppercase">
                        {e.categorie}
                      </span>
                    )}
                  </div>
                </div>
              ))}
          </div>
        )}
      </div>

      {/* Footer informatif */}
      {!loading && events.length > 0 && (
        <div className="flex items-center justify-between text-xs text-slate-500 pt-2 border-t border-slate-700/50">
          <span className="flex items-center gap-1">
            <Zap className="w-3 h-3" />
            {events.length} événement{events.length > 1 ? 's' : ''}
          </span>
          <span>Continent {continentId}</span>
        </div>
      )}
    </div>
  );
}
