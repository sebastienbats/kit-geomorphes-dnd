'use client';

import { useState, useEffect } from 'react';
import { getChronique } from '@/lib/api';
import { BookOpen } from 'lucide-react';

interface ChroniclePanelProps {
  worldId: string;
  continentId?: number;
}

const STYLES = [
  { value: 'annales_royales', label: '📜 Annales Royales' },
  { value: 'journal_paysan', label: '📖 Journal Paysan' },
  { value: 'chant_barde', label: '🎵 Chant de Barde' },
  { value: 'lettre_marchand', label: '✉️ Lettre de Marchand' },
];

export function ChroniclePanel({ worldId, continentId = 0 }: ChroniclePanelProps) {
  const [chronique, setChronique] = useState<string>('');
  const [style, setStyle] = useState('annales_royales');
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    async function fetchData() {
      setLoading(true);
      try {
        const data = await getChronique(worldId, continentId, style);
        setChronique(data);
      } catch (error) {
        console.error('Erreur chargement chronique:', error);
        setChronique('Erreur de chargement');
      } finally {
        setLoading(false);
      }
    }
    fetchData();
  }, [worldId, continentId, style]);

  return (
    <div className="h-full flex flex-col bg-slate-800 rounded-lg overflow-hidden">
      {/* Header */}
      <div className="bg-slate-900 px-4 py-3 border-b border-slate-700">
        <h2 className="text-lg font-bold text-white flex items-center gap-2">
          <BookOpen className="w-5 h-5 text-amber-400" />
          Chroniques
        </h2>
      </div>

      {/* Sélecteur de style */}
      <div className="p-4 border-b border-slate-700">
        <label className="block text-sm text-slate-400 mb-2">Style narratif</label>
        <select
          value={style}
          onChange={(e) => setStyle(e.target.value)}
          className="w-full bg-slate-700 text-white rounded px-3 py-2 text-sm"
        >
          {STYLES.map(s => (
            <option key={s.value} value={s.value}>{s.label}</option>
          ))}
        </select>
      </div>

      {/* Contenu */}
      <div className="flex-1 overflow-y-auto p-4">
        {loading ? (
          <div className="text-center text-slate-400">Chargement...</div>
        ) : (
          <pre className="whitespace-pre-wrap text-sm text-slate-300 font-serif leading-relaxed">
            {chronique}
          </pre>
        )}
      </div>
    </div>
  );
}
