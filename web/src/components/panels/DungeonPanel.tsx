'use client';
import { useState, useEffect } from 'react';
import { getDonjons, genererDonjon } from '@/lib/api';
import type { Donjon } from '@/lib/types';
import { Castle, Loader2 } from 'lucide-react';

export default function DungeonPanel({ worldId, continentId }: any) {
  const [donjons, setDonjons] = useState<Donjon[]>([]);
  const [loading, setLoading] = useState(false);

  const load = () => getDonjons(worldId, continentId).then(setDonjons).catch(() => {});
  useEffect(load, [worldId, continentId]);

  const create = async () => {
    setLoading(true);
    try { await genererDonjon(worldId, 5, 5, 'moyenne', continentId); load(); } catch (e) {}
    setLoading(false);
  };

  return (
    <div className="p-4 space-y-3">
      <button onClick={create} disabled={loading}
        className="w-full bg-purple-600 hover:bg-purple-700 disabled:opacity-50 text-white py-2 rounded-lg text-sm font-semibold flex items-center justify-center gap-2 transition-colors">
        {loading ? <Loader2 className="w-4 h-4 animate-spin" /> : <Castle className="w-4 h-4" />}
        Générer un donjon
      </button>
      <div className="space-y-2">
        {donjons.map(d => (
          <div key={d.id} className="bg-slate-900/50 rounded-lg p-3 border border-slate-700 text-xs">
            <p className="font-bold text-white">{d.icon} {d.theme}</p>
            <p className="text-slate-400">{d.type_nom} • {d.nb_salles} salles • Difficulté: {d.difficulte}</p>
            <p className="text-slate-500 mt-1">Position: ({d.position[0]}, {d.position[1]})</p>
          </div>
        ))}
        {donjons.length === 0 && <p className="text-slate-500 text-sm text-center py-4">Aucun donjon généré</p>}
      </div>
    </div>
  );
}
