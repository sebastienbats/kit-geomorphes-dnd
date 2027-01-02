'use client';

import { useState, useEffect } from 'react';
import { Swords, AlertCircle, Skull, Loader2, RefreshCw } from 'lucide-react';
import { useMondeDynamiqueRegions } from '@/hooks/useMondeDynamiqueRegions';

interface Bataille {
  id: string;
  annee: number;
  type_nom: string;
  region_att_nom: string;
  region_def_nom: string;
  vainqueur: string;
  pertes_att: number;
  pertes_def: number;
  victoire_decisive?: boolean;
}

interface Props {
  worldId: string;
  continentId: number;
}

export default function BattlePanel({ worldId, continentId }: Props) {
  // ✅ FIX v2.19.29 : régions du monde dynamique (IDs 0..N tactiques)
  //    PAS les régions du niveau de carte affiché.
  const { regions, loading: loadingRegions, reload: reloadRegions } =
    useMondeDynamiqueRegions(worldId, continentId);

  const [batailles, setBatailles] = useState<Bataille[]>([]);
  const [stats, setStats] = useState({ total: 0, pertes_totales: 0 });
  const [attId, setAttId] = useState<number>(0);
  const [defId, setDefId] = useState<number>(1);
  const [simulating, setSimulating] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [loadingBattles, setLoadingBattles] = useState(true);

  const qs = `cid=${continentId}`;

  // -----------------------------------------------------------------------
  // Chargement de l'historique des batailles
  // -----------------------------------------------------------------------
  const loadBattles = async () => {
    setLoadingBattles(true);
    try {
      const [batRes, statsRes] = await Promise.all([
        fetch(`/api/worlds/${worldId}/batailles?${qs}`),
        fetch(`/api/worlds/${worldId}/batailles/stats?${qs}`),
      ]);
      if (batRes.ok) {
        const data = await batRes.json();
        setBatailles(Array.isArray(data) ? data : []);
      }
      if (statsRes.ok) {
        setStats(await statsRes.json());
      }
    } finally {
      setLoadingBattles(false);
    }
  };

  useEffect(() => {
    loadBattles();
  }, [worldId, continentId]);

  // -----------------------------------------------------------------------
  // Synchronisation des sélecteurs quand les régions arrivent
  // -----------------------------------------------------------------------
  useEffect(() => {
    if (regions.length >= 2) {
      setAttId((prev) => (regions.some((r) => r.id === prev) ? prev : regions[0].id));
      setDefId((prev) => {
        if (regions.some((r) => r.id === prev) && prev !== (regions.some((r) => r.id === attId) ? attId : regions[0].id)) {
          return prev;
        }
        return regions[1].id;
      });
    }
  }, [regions, attId]);

  // -----------------------------------------------------------------------
  // Simulation d'une bataille
  // -----------------------------------------------------------------------
  const simuler = async () => {
    setError(null);

    // ✅ Garde-fou : IDs dans la plage du monde dynamique
    const validIds = new Set(regions.map((r) => r.id));
    if (!validIds.has(attId) || !validIds.has(defId)) {
      setError('Région invalide pour le combat (hors monde dynamique).');
      return;
    }
    if (attId === defId) {
      setError('Choisissez deux régions différentes.');
      return;
    }

    setSimulating(true);
    try {
      const res = await fetch(
        `/api/worlds/${worldId}/bataille?${qs}`,
        {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({
            region_att_id: attId,
            region_def_id: defId,
          }),
        },
      );
      const data = await res.json();

      if (!res.ok) {
        const msg =
          typeof data.detail === 'object'
            ? data.detail.message
            : data.erreur ?? `Erreur HTTP ${res.status}`;
        setError(msg);
        return;
      }

      // ✅ Succès : recharger tout (cache invalidé côté backend v2.19.28)
      await Promise.all([reloadRegions(), loadBattles()]);
    } catch (e) {
      setError(String(e));
    } finally {
      setSimulating(false);
    }
  };

  // -----------------------------------------------------------------------
  // Rendu
  // -----------------------------------------------------------------------
  if (loadingRegions) {
    return (
      <div className="flex items-center justify-center p-8 text-slate-400">
        <Loader2 className="w-5 h-5 animate-spin mr-2" />
        Chargement des régions...
      </div>
    );
  }

  if (regions.length < 2) {
    return (
      <div className="p-4 text-center text-slate-400 text-sm">
        <AlertCircle className="w-5 h-5 mx-auto mb-2 text-yellow-500" />
        Pas assez de régions dans le monde dynamique pour simuler une bataille.
        {error && <p className="text-red-400 text-xs mt-2">{error}</p>}
      </div>
    );
  }

  return (
    <div className="flex flex-col h-full text-sm">
      {/* En-tête stats */}
      <div className="flex items-center justify-between px-4 py-3 border-b border-slate-700">
        <span className="flex items-center gap-1 text-slate-300">
          <Swords className="w-4 h-4 text-red-400" />
          Total : <b>{stats.total}</b>
        </span>
        <span className="flex items-center gap-1 text-slate-300">
          <Skull className="w-4 h-4 text-red-400" />
          Pertes : <b>{stats.pertes_totales}</b>
        </span>
      </div>

      {/* Sélecteurs + bouton */}
      <div className="p-4 space-y-3">
        <div>
          <label className="text-xs text-slate-400 block mb-1">Attaquant</label>
          <select
            value={attId}
            onChange={(e) => setAttId(Number(e.target.value))}
            className="w-full bg-slate-800 border border-slate-600 rounded px-2 py-1.5 text-white text-sm focus:border-blue-500 focus:outline-none"
          >
            {regions.map((r) => (
              <option key={`a-${r.id}`} value={r.id}>
                {r.nom} (ID {r.id})
              </option>
            ))}
          </select>
        </div>

        <div>
          <label className="text-xs text-slate-400 block mb-1">Défenseur</label>
          <select
            value={defId}
            onChange={(e) => setDefId(Number(e.target.value))}
            className="w-full bg-slate-800 border border-slate-600 rounded px-2 py-1.5 text-white text-sm focus:border-blue-500 focus:outline-none"
          >
            {regions.map((r) => (
              <option key={`d-${r.id}`} value={r.id}>
                {r.nom} (ID {r.id})
              </option>
            ))}
          </select>
        </div>

        <button
          onClick={simuler}
          disabled={simulating}
          className="w-full bg-red-600 hover:bg-red-500 disabled:opacity-50
                     text-white font-bold py-2.5 rounded-lg flex items-center
                     justify-center gap-2 transition-colors"
        >
          {simulating ? (
            <Loader2 className="w-4 h-4 animate-spin" />
          ) : (
            <Swords className="w-4 h-4" />
          )}
          Simuler une bataille
        </button>

        {error && (
          <div className="flex items-start gap-2 bg-red-900/40 border border-red-700 rounded p-2 text-red-200 text-xs">
            <AlertCircle className="w-4 h-4 flex-shrink-0 mt-0.5" />
            <div className="flex-1">
              <p className="font-semibold">Erreur</p>
              <p>{error}</p>
            </div>
            <button
              onClick={() => setError(null)}
              className="text-red-400 hover:text-red-200"
            >
              ✕
            </button>
          </div>
        )}
      </div>

      {/* Historique */}
      <div className="flex-1 overflow-y-auto px-4 pb-4 space-y-2">
        {loadingBattles ? (
          <div className="flex items-center justify-center p-4 text-slate-400 text-xs">
            <Loader2 className="w-4 h-4 animate-spin mr-2" />
            Chargement...
          </div>
        ) : batailles.length === 0 ? (
          <div className="text-center py-8">
            <Swords className="w-10 h-10 mx-auto text-slate-600 mb-2" />
            <p className="text-slate-400 text-sm">Aucune bataille enregistrée</p>
            <p className="text-slate-500 text-xs mt-1">
              Cliquez sur "Simuler une bataille" pour en déclencher une
            </p>
          </div>
        ) : (
          [...batailles].reverse().map((b) => (
            <div
              key={b.id}
              className="bg-slate-800/60 border border-slate-700 rounded p-2.5"
            >
              <div className="flex justify-between text-xs text-slate-400 mb-1">
                <span>{b.type_nom}</span>
                <span>An {b.annee}</span>
              </div>
              <div className="text-xs">
                <span className="text-red-300 font-medium">
                  {b.region_att_nom}
                </span>
                <span className="text-slate-500 mx-1">⚔</span>
                <span className="text-blue-300 font-medium">
                  {b.region_def_nom}
                </span>
              </div>
              <div className="text-[10px] text-slate-400 mt-1 flex items-center gap-2">
                <span>
                  🏆{' '}
                  <b className={b.vainqueur === 'attaquant' ? 'text-red-300' : 'text-blue-300'}>
                    {b.vainqueur}
                  </b>
                  {b.victoire_decisive && ' (décisive)'}
                </span>
                <span>·</span>
                <span>💀 {b.pertes_att}/{b.pertes_def}</span>
              </div>
            </div>
          ))
        )}
      </div>
    </div>
  );
}
