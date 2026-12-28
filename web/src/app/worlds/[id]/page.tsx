'use client';

import { useState, useEffect } from 'react';
import { useParams, useSearchParams } from 'next/navigation';
import Link from 'next/link';
import { getWorldDetails, getHexGrid } from '@/lib/api';
import type { WorldDetails, HexGrid, NavigationLevel } from '@/lib/types';
import { HexMap } from '@/components/hex/HexMap';
import { Breadcrumb } from '@/components/navigation/Breadcrumb';
import { PNJPanel } from '@/components/panels/PNJPanel';
import { ChroniclePanel } from '@/components/panels/ChroniclePanel';
import { MJDashboard } from '@/components/panels/MJDashboard';
import { Map, Users, BookOpen, Zap } from 'lucide-react';

export default function WorldDetailPage() {
  const params = useParams();
  const searchParams = useSearchParams();
  const worldId = params.id as string;
  const continentId = parseInt(searchParams.get('cid') || '0');

  const [world, setWorld] = useState<WorldDetails | null>(null);
  const [grid, setGrid] = useState<HexGrid | null>(null);
  const [level, setLevel] = useState<NavigationLevel>('tactique');
  const [activePanel, setActivePanel] = useState<'pnj' | 'chronicle' | 'mj'>('pnj');
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    async function fetchData() {
      try {
        const [worldData, gridData] = await Promise.all([
          getWorldDetails(worldId, continentId),
          getHexGrid(worldId, level, continentId),
        ]);
        setWorld(worldData);
        setGrid(gridData);
      } catch (error) {
        console.error('Erreur chargement monde:', error);
      } finally {
        setLoading(false);
      }
    }
    fetchData();
  }, [worldId, continentId, level]);

  const handleLevelChange = async (newLevel: NavigationLevel) => {
    setLevel(newLevel);
    setLoading(true);
    try {
      const gridData = await getHexGrid(worldId, newLevel, continentId);
      setGrid(gridData);
    } catch (error) {
      console.error('Erreur changement niveau:', error);
    } finally {
      setLoading(false);
    }
  };

  if (loading || !world || !grid) {
    return (
      <div className="min-h-screen bg-slate-900 flex items-center justify-center">
        <div className="text-white">Chargement...</div>
      </div>
    );
  }

  return (
    <div className="min-h-screen bg-slate-900 flex flex-col">
      {/* Header */}
      <header className="border-b border-slate-700 bg-slate-900/50 backdrop-blur px-4 py-3">
        <div className="flex items-center justify-between">
          <div>
            <Link href="/worlds" className="text-slate-400 hover:text-white text-sm">
              ← Retour aux mondes
            </Link>
            <h1 className="text-2xl font-bold text-white mt-1">
              {world.meta.name}
            </h1>
          </div>

          {/* Sélecteur de niveau */}
          <div className="flex gap-2">
            {(['continent', 'royaume', 'duche', 'tactique'] as NavigationLevel[]).map(l => (
              <button
                key={l}
                onClick={() => handleLevelChange(l)}
                className={`px-3 py-1 rounded text-sm transition-colors ${
                  level === l
                    ? 'bg-blue-600 text-white'
                    : 'bg-slate-700 text-slate-300 hover:bg-slate-600'
                }`}
              >
                {l.charAt(0).toUpperCase() + l.slice(1)}
              </button>
            ))}
          </div>
        </div>
      </header>

      {/* Breadcrumb */}
      <div className="px-4 py-2 border-b border-slate-700">
        <Breadcrumb
          level={level}
          worldId={worldId}
          worldName={world.meta.name}
          continentId={continentId}
          regionId={null}
        />
      </div>

      {/* Main content */}
      <div className="flex-1 flex overflow-hidden">
        {/* Carte hexagonale */}
        <div className="flex-1 relative">
          <HexMap
            grid={grid}
            level={level}
            showOverlay={true}
            overlayData={{ regions: null }} // À implémenter avec les données réelles
          />
        </div>

        {/* Panneau latéral */}
        <div className="w-96 border-l border-slate-700 flex flex-col">
          {/* Onglets */}
          <div className="flex border-b border-slate-700">
            <button
              onClick={() => setActivePanel('pnj')}
              className={`flex-1 px-4 py-3 text-sm font-semibold transition-colors ${
                activePanel === 'pnj'
                  ? 'bg-slate-800 text-white border-b-2 border-blue-500'
                  : 'bg-slate-900 text-slate-400 hover:text-white'
              }`}
            >
              <Users className="w-4 h-4 inline mr-2" />
              PNJ
            </button>
            <button
              onClick={() => setActivePanel('chronicle')}
              className={`flex-1 px-4 py-3 text-sm font-semibold transition-colors ${
                activePanel === 'chronicle'
                  ? 'bg-slate-800 text-white border-b-2 border-blue-500'
                  : 'bg-slate-900 text-slate-400 hover:text-white'
              }`}
            >
              <BookOpen className="w-4 h-4 inline mr-2" />
              Chroniques
            </button>
            <button
              onClick={() => setActivePanel('mj')}
              className={`flex-1 px-4 py-3 text-sm font-semibold transition-colors ${
                activePanel === 'mj'
                  ? 'bg-slate-800 text-white border-b-2 border-blue-500'
                  : 'bg-slate-900 text-slate-400 hover:text-white'
              }`}
            >
              <Zap className="w-4 h-4 inline mr-2" />
              MJ
            </button>
          </div>

          {/* Contenu du panneau */}
          <div className="flex-1 overflow-hidden">
            {activePanel === 'pnj' && (
              <PNJPanel worldId={worldId} continentId={continentId} />
            )}
            {activePanel === 'chronicle' && (
              <ChroniclePanel worldId={worldId} continentId={continentId} />
            )}
            {activePanel === 'mj' && (
              <MJDashboard
                worldId={worldId}
                continentId={continentId}
                onActionComplete={() => {
                  // Recharger les données après une action MJ
                  handleLevelChange(level);
                }}
              />
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
