'use client';

import { useState, useEffect, useCallback } from 'react';
import { useParams } from 'next/navigation';
import Link from 'next/link';
import { ArrowLeft, Loader2, AlertCircle, Layers, Compass } from 'lucide-react';
import { getWorldDetails, getHexGrid } from '@/lib/api';
import type { WorldDetails, HexGrid, NavigationLevel } from '@/lib/types';
import HexMap from '@/components/HexMap';
import Sidebar from '@/components/Sidebar';
import { useWorldStore } from '@/lib/store';

const LEVELS: { key: NavigationLevel; label: string; icon: string }[] = [
  { key: 'continent', label: 'Continent', icon: '🌍' },
  { key: 'royaume', label: 'Royaume', icon: '👑' },
  { key: 'duche', label: 'Duché', icon: '🏰' },
  { key: 'tactique', label: 'Tactique', icon: '⚔️' },
];

export default function WorldViewPage() {
  const params = useParams();
  const wid = params.id as string;

  const { level, setLevel, world, setWorld, grid, setGrid, loading, setLoading, error, setError,
          continentId, setContinent, activeTab, setTab } = useWorldStore();

  const [sidebarOpen, setSidebarOpen] = useState(true);

  const loadData = useCallback(async () => {
    setLoading(true); setError(null);
    try {
      const [w, g] = await Promise.all([getWorldDetails(wid, continentId), getHexGrid(wid, level, continentId)]);
      setWorld(w); setGrid(g);
    } catch (e: any) {
      setError(e?.message || 'Erreur de chargement');
    } finally { setLoading(false); }
  }, [wid, continentId, level, setWorld, setGrid, setLoading, setError]);

  useEffect(() => { loadData(); }, [loadData]);

  if (loading && !world) {
    return (
      <div className="min-h-screen bg-slate-900 flex items-center justify-center">
        <div className="text-center">
          <Loader2 className="w-12 h-12 text-blue-400 animate-spin mx-auto mb-4" />
          <p className="text-slate-400">Chargement du monde...</p>
        </div>
      </div>
    );
  }

  if (error) {
    return (
      <div className="min-h-screen bg-slate-900 flex items-center justify-center p-4">
        <div className="bg-red-900/30 border border-red-700 rounded-xl p-6 max-w-md text-center">
          <AlertCircle className="w-12 h-12 text-red-400 mx-auto mb-4" />
          <p className="text-red-300 mb-4">{error}</p>
          <Link href="/" className="text-blue-400 hover:underline">← Retour à l'accueil</Link>
        </div>
      </div>
    );
  }

  return (
    <div className="h-screen flex flex-col bg-slate-900 overflow-hidden">
      {/* Header */}
      <header className="bg-slate-900/80 backdrop-blur border-b border-slate-700 px-4 py-3 flex items-center justify-between flex-wrap gap-2 z-20">
        <div className="flex items-center gap-4 min-w-0">
          <Link href="/" className="text-slate-400 hover:text-white flex items-center gap-1 text-sm flex-shrink-0">
            <ArrowLeft className="w-4 h-4" /> Retour
          </Link>
          <div className="min-w-0">
            <h1 className="text-lg font-bold text-white truncate">{world?.meta.name}</h1>
            <p className="text-xs text-slate-400">Seed: {world?.seed} • {world?.heraldique.royaumes_count} royaumes</p>
          </div>
        </div>

        {/* Sélecteur de niveau */}
        <div className="flex items-center gap-1 bg-slate-800 rounded-lg p-1 border border-slate-700">
          <Layers className="w-4 h-4 text-slate-400 ml-2 mr-1" />
          {LEVELS.map(l => (
            <button key={l.key} onClick={() => setLevel(l.key)}
              className={`px-3 py-1 rounded text-xs font-medium transition-colors ${
                level === l.key ? 'bg-blue-600 text-white' : 'text-slate-400 hover:text-white hover:bg-slate-700'
              }`}>
              <span className="mr-1">{l.icon}</span>
              <span className="hidden md:inline">{l.label}</span>
            </button>
          ))}
        </div>

        <button onClick={() => setSidebarOpen(!sidebarOpen)}
          className="lg:hidden bg-slate-800 border border-slate-700 rounded p-2 text-slate-300">
          <Compass className="w-5 h-5" />
        </button>
      </header>

      {/* Body */}
      <div className="flex-1 flex overflow-hidden relative">
        {/* Carte */}
        <div className="flex-1 relative">
          {grid && <HexMap grid={grid} worldId={wid} continentId={continentId} level={level} />}
          {loading && (
            <div className="absolute inset-0 bg-slate-900/50 flex items-center justify-center pointer-events-none">
              <Loader2 className="w-8 h-8 text-blue-400 animate-spin" />
            </div>
          )}
        </div>

        {/* Sidebar */}
        <aside className={`${sidebarOpen ? 'flex' : 'hidden'} lg:flex flex-col w-full lg:w-96 bg-slate-800 border-l border-slate-700 overflow-hidden absolute lg:relative inset-0 lg:inset-auto z-10`}>
          <Sidebar worldId={wid} continentId={continentId} activeTab={activeTab} setTab={setTab} onClose={() => setSidebarOpen(false)} />
        </aside>
      </div>
    </div>
  );
}
