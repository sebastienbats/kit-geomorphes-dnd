'use client';

import { useState, useEffect } from 'react';
import { getMeteoBulletin } from '@/lib/api';
import { Cloud, Loader2, AlertCircle } from 'lucide-react';

// ===========================================================================
// COMPOSANT PRINCIPAL
// ===========================================================================

interface WeatherPanelProps {
  worldId: string;
  continentId?: number;
}

export default function WeatherPanel({ worldId, continentId = 0 }: WeatherPanelProps) {
  const [bulletin, setBulletin] = useState('');
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  // ===========================================================================
  // CHARGEMENT DU BULLETIN MÉTÉO
  // ===========================================================================
  // FIX : utilisation d'un flag `cancelled` pour éviter les memory leaks
  // si le composant est démonté pendant le fetch (changement de monde/niveau).
  // ===========================================================================

  useEffect(() => {
    let cancelled = false;

    const loadBulletin = async () => {
      setLoading(true);
      setError(null);
      try {
        const data = await getMeteoBulletin(worldId, continentId);
        if (!cancelled) {
          setBulletin(data || 'Aucun bulletin météo disponible pour ce continent.');
        }
      } catch (err: any) {
        if (!cancelled) {
          setError(err?.message || 'Erreur de chargement');
          setBulletin('');
        }
      } finally {
        if (!cancelled) {
          setLoading(false);
        }
      }
    };

    loadBulletin();

    // Cleanup : annule les mises à jour d'état si le composant est démonté
    return () => {
      cancelled = true;
    };
  }, [worldId, continentId]);

  // ===========================================================================
  // RENDU
  // ===========================================================================

  return (
    <div className="p-4">
      <div className="bg-slate-900/50 rounded-lg border border-slate-700 overflow-hidden">
        {/* Header */}
        <div className="bg-slate-800/50 px-4 py-3 border-b border-slate-700">
          <h3 className="text-sm font-bold text-cyan-300 flex items-center gap-2">
            <Cloud className="w-4 h-4" />
            Bulletin Météorologique
          </h3>
        </div>

        {/* Contenu */}
        {loading ? (
          <div className="flex items-center justify-center p-8 text-slate-400">
            <Loader2 className="w-5 h-5 animate-spin mr-2" />
            <span className="text-sm">Chargement du bulletin...</span>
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
            <pre className="whitespace-pre-wrap text-xs text-slate-300 font-mono leading-relaxed">
              {bulletin}
            </pre>
          </div>
        )}

        {/* Footer informatif */}
        {!loading && !error && bulletin && (
          <div className="bg-slate-800/30 px-4 py-2 border-t border-slate-700 text-xs text-slate-500 flex items-center justify-between">
            <span className="flex items-center gap-1">
              <Cloud className="w-3 h-3" />
              {bulletin.length} caractères
            </span>
            <span>Continent {continentId}</span>
          </div>
        )}
      </div>
    </div>
  );
}
