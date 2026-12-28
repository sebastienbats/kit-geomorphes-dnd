'use client';

import { useState } from 'react';
import { declencherEvenement, simulerBataille, genererDonjon } from '@/lib/api';
import { Zap, Swords, Castle, RefreshCw } from 'lucide-react';

interface MJDashboardProps {
  worldId: string;
  continentId?: number;
  onActionComplete?: () => void;
}

const CATEGORIES = [
  { value: 'crise', label: '💀 Crise', color: 'red' },
  { value: 'opportunite', label: '✨ Opportunité', color: 'green' },
  { value: 'mystere', label: '🔮 Mystère', color: 'purple' },
  { value: 'social', label: '👑 Social', color: 'blue' },
  { value: 'naturel', label: '🌋 Naturel', color: 'orange' },
  { value: 'magique', label: '🌀 Magique', color: 'pink' },
];

export function MJDashboard({ worldId, continentId = 0, onActionComplete }: MJDashboardProps) {
  const [loading, setLoading] = useState(false);
  const [lastAction, setLastAction] = useState<string>('');

  const handleDeclencherEvenement = async (categorie: string) => {
    setLoading(true);
    try {
      const evt = await declencherEvenement(worldId, categorie, undefined, continentId);
      setLastAction(`✅ Événement déclenché: ${evt.description}`);
      onActionComplete?.();
    } catch (error) {
      setLastAction(`❌ Erreur: ${error}`);
    } finally {
      setLoading(false);
    }
  };

  const handleSimulerBataille = async () => {
    setLoading(true);
    try {
      // Simuler une bataille entre régions 0 et 1 (exemple)
      const bataille = await simulerBataille(worldId, 0, 1, continentId);
      setLastAction(`✅ Bataille simulée: ${bataille.type_nom} - Vainqueur: ${bataille.vainqueur}`);
      onActionComplete?.();
    } catch (error) {
      setLastAction(`❌ Erreur: ${error}`);
    } finally {
      setLoading(false);
    }
  };

  const handleGenererDonjon = async () => {
    setLoading(true);
    try {
      // Générer un donjon à une position aléatoire (exemple)
      const donjon = await genererDonjon(worldId, 5, 5, 'moyenne', continentId);
      setLastAction(`✅ Donjon généré: ${donjon.theme} (${donjon.nb_salles} salles)`);
      onActionComplete?.();
    } catch (error) {
      setLastAction(`❌ Erreur: ${error}`);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="h-full flex flex-col bg-slate-800 rounded-lg overflow-hidden">
      {/* Header */}
      <div className="bg-slate-900 px-4 py-3 border-b border-slate-700">
        <h2 className="text-lg font-bold text-white flex items-center gap-2">
          <Zap className="w-5 h-5 text-yellow-400" />
          Tableau de Bord MJ
        </h2>
      </div>

      {/* Actions */}
      <div className="flex-1 overflow-y-auto p-4 space-y-4">
        {/* Événements */}
        <div>
          <h3 className="text-sm font-semibold text-slate-400 mb-2">Déclencher un événement</h3>
          <div className="grid grid-cols-2 gap-2">
            {CATEGORIES.map(cat => (
              <button
                key={cat.value}
                onClick={() => handleDeclencherEvenement(cat.value)}
                disabled={loading}
                className={`bg-${cat.color}-600 hover:bg-${cat.color}-700 disabled:opacity-50 text-white px-3 py-2 rounded text-sm transition-colors`}
              >
                {cat.label}
              </button>
            ))}
          </div>
        </div>

        {/* Combats */}
        <div>
          <h3 className="text-sm font-semibold text-slate-400 mb-2">Actions militaires</h3>
          <button
            onClick={handleSimulerBataille}
            disabled={loading}
            className="w-full bg-red-600 hover:bg-red-700 disabled:opacity-50 text-white px-3 py-2 rounded text-sm transition-colors flex items-center justify-center gap-2"
          >
            <Swords className="w-4 h-4" />
            Simuler une bataille
          </button>
        </div>

        {/* Donjons */}
        <div>
          <h3 className="text-sm font-semibold text-slate-400 mb-2">Exploration</h3>
          <button
            onClick={handleGenererDonjon}
            disabled={loading}
            className="w-full bg-purple-600 hover:bg-purple-700 disabled:opacity-50 text-white px-3 py-2 rounded text-sm transition-colors flex items-center justify-center gap-2"
          >
            <Castle className="w-4 h-4" />
            Générer un donjon
          </button>
        </div>

        {/* Dernière action */}
        {lastAction && (
          <div className="bg-slate-700 rounded p-3">
            <p className="text-sm text-slate-300">{lastAction}</p>
          </div>
        )}
      </div>

      {/* Loading indicator */}
      {loading && (
        <div className="absolute inset-0 bg-black bg-opacity-50 flex items-center justify-center">
          <RefreshCw className="w-8 h-8 text-white animate-spin" />
        </div>
      )}
    </div>
  );
}
