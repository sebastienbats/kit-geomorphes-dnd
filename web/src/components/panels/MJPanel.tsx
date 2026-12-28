'use client';
import { useState } from 'react';
import { declencherEvenement, getEvenements } from '@/lib/api';
import type { EvenementMJ } from '@/lib/types';
import { Zap, Loader2 } from 'lucide-react';

const CATS = [
  { v: 'crise', l: '💀 Crise', c: 'bg-red-600 hover:bg-red-700' },
  { v: 'opportunite', l: '✨ Opportunité', c: 'bg-green-600 hover:bg-green-700' },
  { v: 'mystere', l: '🔮 Mystère', c: 'bg-purple-600 hover:bg-purple-700' },
  { v: 'social', l: '👑 Social', c: 'bg-blue-600 hover:bg-blue-700' },
  { v: 'naturel', l: '🌋 Naturel', c: 'bg-orange-600 hover:bg-orange-700' },
  { v: 'magique', l: '🌀 Magique', c: 'bg-pink-600 hover:bg-pink-700' },
];

export default function MJPanel({ worldId, continentId }: any) {
  const [loading, setLoading] = useState<string | null>(null);
  const [events, setEvents] = useState<EvenementMJ[]>([]);
  const [last, setLast] = useState<string>('');

  const load = () => getEvenements(worldId, continentId).then(setEvents).catch(() => {});
  useState(load);

  const trigger = async (cat: string) => {
    setLoading(cat); setLast('');
    try {
      const evt = await declencherEvenement(worldId, cat, undefined, continentId);
      setLast(`${evt.icon} ${evt.description}`);
      load();
    } catch (e: any) { setLast(`❌ ${e?.response?.data?.detail || 'Erreur'}`); }
    setLoading(null);
  };

  return (
    <div className="p-4 space-y-3">
      <h3 className="text-sm font-bold text-yellow-400 flex items-center gap-2">
        <Zap className="w-4 h-4" /> Tableau de bord MJ
      </h3>
      <div className="grid grid-cols-2 gap-2">
        {CATS.map(c => (
          <button key={c.v} onClick={() => trigger(c.v)} disabled={!!loading}
            className={`${c.c} disabled:opacity-50 text-white py-2 rounded-lg text-xs font-semibold transition-colors flex items-center justify-center gap-1`}>
            {loading === c.v ? <Loader2 className="w-3 h-3 animate-spin" /> : null}
            {c.l}
          </button>
        ))}
      </div>
      {last && <div className="bg-slate-900/50 rounded-lg p-3 text-xs text-slate-300 border border-slate-700">{last}</div>}
      <div className="space-y-2">
        <p className="text-xs font-bold text-slate-400">Derniers événements ({events.length})</p>
        {events.slice(-5).reverse().map(e => (
          <div key={e.id} className="bg-slate-900/50 rounded p-2 border border-slate-700 text-xs">
            <p className="text-white">{e.icon} {e.description}</p>
            <p className="text-slate-500">An {e.annee} • {e.region_nom}</p>
          </div>
        ))}
      </div>
    </div>
  );
}
