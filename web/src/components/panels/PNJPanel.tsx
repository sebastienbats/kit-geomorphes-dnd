'use client';
import { useState, useEffect } from 'react';
import { getCoursRoyales } from '@/lib/api';
import { Crown, User } from 'lucide-react';
import type { PNJ } from '@/lib/types';

export default function PNJPanel({ worldId, continentId }: any) {
  const [cours, setCours] = useState<any>(null);
  const [sel, setSel] = useState<PNJ | null>(null);

  useEffect(() => { getCoursRoyales(worldId, continentId).then(setCours).catch(() => {}); }, [worldId, continentId]);

  if (!cours) return <div className="p-4 text-slate-400 text-sm">Chargement...</div>;

  return (
    <div className="p-4 space-y-3">
      {Object.entries(cours.royaumes || {}).map(([nom, c]: any) => (
        <div key={nom} className="bg-slate-900/50 rounded-lg p-3 border border-slate-700">
          <h3 className="font-bold text-white mb-2 flex items-center gap-2">
            <Crown className="w-4 h-4 text-yellow-400" />{nom}
          </h3>
          {c.souverain && (
            <button onClick={() => setSel(c.souverain)} className="w-full text-left bg-slate-800 hover:bg-slate-700 rounded p-2 mb-2 transition-colors">
              <div className="flex items-center gap-2">
                <User className="w-3 h-3 text-blue-400" />
                <span className="text-sm text-white">{c.souverain.nom}</span>
                <span className="text-xs text-slate-400">({c.souverain.race})</span>
              </div>
            </button>
          )}
          {c.conseillers && Object.entries(c.conseillers).slice(0, 3).map(([role, p]: any) => (
            <button key={role} onClick={() => setSel(p)} className="w-full text-left bg-slate-800/50 hover:bg-slate-700 rounded p-2 mb-1 text-xs transition-colors">
              <span className="text-slate-300">{p.nom}</span> — <span className="text-slate-500">{role}</span>
            </button>
          ))}
        </div>
      ))}

      {sel && (
        <div className="fixed inset-0 bg-black/70 backdrop-blur-sm flex items-center justify-center z-50 p-4" onClick={() => setSel(null)}>
          <div className="bg-slate-800 rounded-xl p-6 max-w-md w-full border border-slate-700" onClick={e => e.stopPropagation()}>
            <h3 className="text-xl font-bold text-white mb-1">{sel.nom}</h3>
            <p className="text-sm text-slate-400 mb-3">{sel.race} • {sel.role}</p>
            {sel.dialogue_intro && (
              <blockquote className="border-l-2 border-blue-500 pl-3 italic text-slate-300 text-sm">
                "{sel.dialogue_intro}"
              </blockquote>
            )}
            <button onClick={() => setSel(null)} className="mt-4 w-full bg-slate-700 hover:bg-slate-600 text-white py-2 rounded text-sm">Fermer</button>
          </div>
        </div>
      )}
    </div>
  );
}
