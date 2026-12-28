'use client';
import { useState, useEffect } from 'react';
import { getQuests } from '@/lib/api';
import type { Quete } from '@/lib/types';
import { Scroll, Star } from 'lucide-react';

const DIFF_COLORS: Record<string, string> = {
  'facile': 'bg-green-600', 'moyenne': 'bg-yellow-600',
  'élevée': 'bg-orange-600', 'légendaire': 'bg-red-600',
};

export default function QuestPanel({ worldId, continentId }: any) {
  const [quests, setQuests] = useState<Quete[]>([]);
  const [filter, setFilter] = useState('');

  useEffect(() => { getQuests(worldId, continentId).then(setQuests).catch(() => {}); }, [worldId, continentId]);

  const filtered = quests.filter(q => !filter || q.titre.toLowerCase().includes(filter.toLowerCase()) || q.difficulte === filter);

  return (
    <div className="p-4">
      <input value={filter} onChange={e => setFilter(e.target.value)} placeholder="Filtrer les quêtes..."
        className="w-full bg-slate-900 border border-slate-700 rounded px-3 py-2 text-white text-sm mb-3" />
      <div className="space-y-2">
        {filtered.map(q => (
          <div key={q.id} className="bg-slate-900/50 rounded-lg p-3 border border-slate-700 hover:border-blue-500/50 transition-colors">
            <div className="flex items-start justify-between mb-1">
              <h4 className="font-semibold text-white text-sm flex items-center gap-2">
                <Scroll className="w-4 h-4 text-blue-400" />{q.titre}
              </h4>
              <span className={`text-xs px-2 py-0.5 rounded ${DIFF_COLORS[q.difficulte] || 'bg-slate-600'}`}>{q.difficulte}</span>
            </div>
            <p className="text-xs text-slate-400 mb-2">{q.description}</p>
            {q.pnj_donneur && (
              <p className="text-xs text-purple-300 flex items-center gap-1">
                <Star className="w-3 h-3" />Donneur: {q.pnj_donneur.nom} ({q.pnj_donneur.race})
              </p>
            )}
          </div>
        ))}
        {filtered.length === 0 && <p className="text-slate-500 text-sm text-center py-8">Aucune quête</p>}
      </div>
    </div>
  );
}
