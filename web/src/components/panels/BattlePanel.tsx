'use client';
import { useState, useEffect } from 'react';
import { getBatailles, getBattleStats, simulerBataille } from '@/lib/api';
import type { Bataille } from '@/lib/types';
import { Swords, Loader2 } from 'lucide-react';

export default function BattlePanel({ worldId, continentId }: any) {
  const [battles, setBattles] = useState<Bataille[]>([]);
  const [stats, setStats] = useState<any>(null);
  const [loading, setLoading] = useState(false);

  const load = () => {
    getBatailles(worldId, continentId).then(setBattles).catch(() => {});
    getBattleStats(worldId, continentId).then(setStats).catch(() => {});
  };
  useEffect(load, [worldId, continentId]);

  const simulate = async () => {
    setLoading(true);
    try { await simulerBataille(worldId, 0, 1, continentId); load(); } catch (e) {}
    setLoading(false);
  };

  return (
    <div className="p-4 space-y-3">
      {stats && (
        <div className="bg-slate-900/50 rounded-lg p-3 border border-slate-700">
          <p className="text-xs text-slate-400">Total: <span className="text-white font-bold">{stats.total}</span> batailles • Pertes: <span className="text-red-400 font-bold">{stats.pertes_totales}</span></p>
        </div>
      )}
      <button onClick={simulate} disabled={loading}
        className="w-full bg-red-600 hover:bg-red-700 disabled:opacity-50 text-white py-2 rounded-lg text-sm font-semibold flex items-center justify-center gap-2 transition-colors">
        {loading ? <Loader2 className="w-4 h-4 animate-spin" /> : <Swords className="w-4 h-4" />}
        Simuler une bataille
      </button>
      <div className="space-y-2">
        {battles.slice(-10).reverse().map(b => (
          <div key={b.id} className="bg-slate-900/50 rounded-lg p-3 border border-slate-700 text-xs">
            <p className="font-bold text-white mb-1">{b.type_nom}</p>
            <p className="text-slate-400">{b.region_att_nom} ⚔️ {b.region_def_nom}</p>
            <p className="text-slate-300 mt-1">Vainqueur: <span className={b.vainqueur === 'attaquant' ? 'text-red-400' : 'text-blue-400'}>{b.vainqueur}</span></p>
            <p className="text-slate-500">Pertes: {b.pertes_att} / {b.pertes_def}</p>
          </div>
        ))}
        {battles.length === 0 && <p className="text-slate-500 text-sm text-center py-4">Aucune bataille enregistrée</p>}
      </div>
    </div>
  );
}
