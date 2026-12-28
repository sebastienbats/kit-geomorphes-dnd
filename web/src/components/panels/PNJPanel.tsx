'use client';

import { useState, useEffect } from 'react';
import { getCoursRoyales, getSouverain } from '@/lib/api';
import type { PNJ } from '@/lib/types';
import { User, Crown, MessageCircle } from 'lucide-react';

interface PNJPanelProps {
  worldId: string;
  continentId?: number;
}

export function PNJPanel({ worldId, continentId = 0 }: PNJPanelProps) {
  const [cours, setCours] = useState<any>(null);
  const [selectedPNJ, setSelectedPNJ] = useState<PNJ | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    async function fetchData() {
      try {
        const data = await getCoursRoyales(worldId, continentId);
        setCours(data);
      } catch (error) {
        console.error('Erreur chargement PNJ:', error);
      } finally {
        setLoading(false);
      }
    }
    fetchData();
  }, [worldId, continentId]);

  if (loading) {
    return <div className="p-4 text-center text-slate-400">Chargement...</div>;
  }

  if (!cours) {
    return <div className="p-4 text-center text-red-400">Aucune donnée</div>;
  }

  return (
    <div className="h-full flex flex-col bg-slate-800 rounded-lg overflow-hidden">
      {/* Header */}
      <div className="bg-slate-900 px-4 py-3 border-b border-slate-700">
        <h2 className="text-lg font-bold text-white flex items-center gap-2">
          <Crown className="w-5 h-5 text-yellow-400" />
          Cours Royales
        </h2>
      </div>

      {/* Liste des royaumes */}
      <div className="flex-1 overflow-y-auto p-4 space-y-4">
        {Object.entries(cours.royaumes || {}).map(([nom, cour]: [string, any]) => (
          <div key={nom} className="bg-slate-700 rounded-lg p-3">
            <h3 className="font-bold text-white mb-2">{nom}</h3>
            
            {/* Souverain */}
            {cour.souverain && (
              <button
                onClick={() => setSelectedPNJ(cour.souverain)}
                className="w-full text-left bg-slate-600 hover:bg-slate-500 rounded p-2 mb-2 transition-colors"
              >
                <div className="flex items-center gap-2">
                  <Crown className="w-4 h-4 text-yellow-400" />
                  <span className="text-sm font-semibold text-white">
                    {cour.souverain.nom}
                  </span>
                </div>
                <p className="text-xs text-slate-300 mt-1">
                  {cour.souverain.race} - {cour.souverain.role}
                </p>
              </button>
            )}

            {/* Conseillers */}
            {cour.conseillers && Object.keys(cour.conseillers).length > 0 && (
              <div className="space-y-1">
                <p className="text-xs text-slate-400 font-semibold">Conseillers:</p>
                {Object.entries(cour.conseillers).map(([role, pnj]: [string, any]) => (
                  <button
                    key={role}
                    onClick={() => setSelectedPNJ(pnj)}
                    className="w-full text-left bg-slate-600 hover:bg-slate-500 rounded p-2 transition-colors"
                  >
                    <div className="flex items-center gap-2">
                      <User className="w-3 h-3 text-blue-400" />
                      <span className="text-xs text-white">{pnj.nom}</span>
                    </div>
                    <p className="text-xs text-slate-400 ml-5">{role}</p>
                  </button>
                ))}
              </div>
            )}
          </div>
        ))}
      </div>

      {/* Modal détail PNJ */}
      {selectedPNJ && (
        <div className="fixed inset-0 bg-black bg-opacity-50 flex items-center justify-center z-50">
          <div className="bg-slate-800 rounded-lg p-6 max-w-md w-full mx-4">
            <div className="flex items-center justify-between mb-4">
              <h3 className="text-xl font-bold text-white">{selectedPNJ.nom}</h3>
              <button
                onClick={() => setSelectedPNJ(null)}
                className="text-slate-400 hover:text-white"
              >
                ✕
              </button>
            </div>

            <div className="space-y-3">
              <div>
                <p className="text-sm text-slate-400">Race</p>
                <p className="text-white">{selectedPNJ.race}</p>
              </div>

              <div>
                <p className="text-sm text-slate-400">Rôle</p>
                <p className="text-white">{selectedPNJ.role}</p>
              </div>

              <div>
                <p className="text-sm text-slate-400">Humeur</p>
                <p className="text-white">{selectedPNJ.humeur}</p>
              </div>

              {selectedPNJ.dialogue_intro && (
                <div>
                  <p className="text-sm text-slate-400 flex items-center gap-1">
                    <MessageCircle className="w-4 h-4" />
                    Dialogue
                  </p>
                  <blockquote className="border-l-2 border-blue-500 pl-3 mt-1 text-slate-300 italic">
                    "{selectedPNJ.dialogue_intro}"
                  </blockquote>
                </div>
              )}
            </div>

            <button
              onClick={() => setSelectedPNJ(null)}
              className="w-full mt-4 bg-blue-600 hover:bg-blue-700 text-white py-2 rounded transition-colors"
            >
              Fermer
            </button>
          </div>
        </div>
      )}
    </div>
  );
}
