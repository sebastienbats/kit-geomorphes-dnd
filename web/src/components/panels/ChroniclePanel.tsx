'use client';
import { useState, useEffect } from 'react';
import { getChronique } from '@/lib/api';
import { BookOpen } from 'lucide-react';

const STYLES = [
  { v: 'annales_royales', l: '📜 Annales Royales' },
  { v: 'journal_paysan', l: '📖 Journal Paysan' },
  { v: 'chant_barde', l: '🎵 Chant de Barde' },
  { v: 'lettre_marchand', l: '✉️ Lettre de Marchand' },
];

export default function ChroniclePanel({ worldId, continentId }: any) {
  const [style, setStyle] = useState('annales_royales');
  const [text, setText] = useState('');

  useEffect(() => { getChronique(worldId, continentId, style).then(setText).catch(() => setText('Erreur')); }, [worldId, continentId, style]);

  return (
    <div className="p-4">
      <select value={style} onChange={e => setStyle(e.target.value)}
        className="w-full bg-slate-900 border border-slate-700 rounded px-3 py-2 text-white text-sm mb-3">
        {STYLES.map(s => <option key={s.v} value={s.v}>{s.l}</option>)}
      </select>
      <div className="bg-slate-900/50 rounded-lg p-4 max-h-[60vh] overflow-y-auto border border-slate-700">
        <pre className="whitespace-pre-wrap text-xs text-slate-300 font-serif leading-relaxed">{text}</pre>
      </div>
    </div>
  );
}
