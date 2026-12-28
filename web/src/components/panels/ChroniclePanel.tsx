'use client';

import { useState, useEffect } from 'react';
import { getChronique } from '@/lib/api';
import { BookOpen, Loader2, AlertCircle } from 'lucide-react';

// ===========================================================================
// STYLES NARRATIFS DISPONIBLES
// ===========================================================================

const STYLES = [
  { v: 'annales_royales', l: '📜 Annales Royales' },
  { v: 'journal_paysan', l: '📖 Journal Paysan' },
  { v: 'chant_barde', l: '🎵 Chant de Barde' },
  { v: 'lettre_marchand', l: '✉️ Lettre de Marchand' },
];

// ===========================================================================
// COMPOSANT PRINCIPAL
// ===========================================================================

interface ChroniclePanelProps {
  worldId: string;
  continentId?: number;
}

export default function ChroniclePanel({ worldId, continentId = 0 }: ChroniclePanelProps) {
  const [style, setStyle] = useState('annales_royales');
  const [text, setText] = useState('');
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  // ===========================================================================
  // CHARGEMENT DE LA CHRONIQUE
  // ===========================================================================
  // FIX : utilisation d'un flag `cancelled` pour éviter les memory leaks
  // si le composant est démonté pendant le fetch (changement de monde/niveau).
  // ===========================================================================

  useEffect(() => {
    let cancelled = false;

    const loadChronique = async () => {
      setLoading(true);
      setError(null);
      try {
        const chronique = await getChronique(worldId, continentId, style);
        if (!cancelled) {
          setText(chronique || 'Aucune chronique disponible pour ce style.');
        }
      } catch (err: any) {
        if (!cancelled) {
          setError(err?.message || 'Erreur de chargement');
          setText('');
        }
      } finally {
        if (!cancelled) {
          setLoading(false);
        }
      }
    };

    loadChronique();

    // Cleanup : annule les mises à jour d'état si le composant est démonté
    return () => {
      cancelled = true;
    };
  }, [worldId, continentId, style]);

  // ===========================================================================
  // RENDU
  // ===========================================================================

  return (
    <div className="p-4 space-y-3">
      {/* Sélecteur de style narratif */}
      <div>
        <label className="block text-xs font-semibold text-slate-400 mb-1.5">
          Style narratif
        </label>
        <select
          value={style}
          onChange={(e) => setStyle(e.target.value)}
          disabled={loading}
          className="w-full bg-slate-900 border border-slate-700 rounded-lg px-3 py-2 text-white text-sm focus:border-blue-500 focus:outline-none focus:ring-2 focus:ring-blue-500/20 disabled:opacity-50 transition-all"
        >
          {STYLES.map((s) => (
            <option key={s.v} value={s.v}>
              {s.l}
            </option>
          ))}
        </select>
      </div>

      {/* Contenu de la chronique */}
      <div className="bg-slate-900/50 rounded-lg border border-slate-700 overflow-hidden">
        {loading ? (
          <div className="flex items-center justify-center p-8 text-slate-400">
            <Loader2 className="w-5 h-5 animate-spin mr-2" />
            <span className="text-sm">Chargement de la chronique...</span>
          </div>
        ) : error ? (
          <div className="flex items-start gap-2 p-4 text-red-300 bg-red-900/20">
            <AlertCircle className="w-4 h-4 flex-shrink-0 mt-0.5" />
            <div>
              <p className="text-sm font-semibold">Erreur de chargement</p>
              <p className="text-xs text-red-200/70 mt-1">{error}</p>
            </div>
          </div>
        ) : (
          <div className="max-h-[60vh] overflow-y-auto p-4">
            <pre className="whitespace-pre-wrap text-xs text-slate-300 font-serif leading-relaxed">
              {text}
            </pre>
          </div>
        )}
      </div>

      {/* Footer informatif */}
      {!loading && !error && text && (
        <div className="flex items-center justify-between text-xs text-slate-500">
          <span className="flex items-center gap-1">
            <BookOpen className="w-3 h-3" />
            {text.length} caractères
          </span>
          <span>Style : {STYLES.find((s) => s.v === style)?.l}</span>
        </div>
      )}
    </div>
  );
}
