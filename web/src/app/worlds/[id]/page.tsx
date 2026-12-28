'use client';

import { useState, useEffect, useCallback } from 'react';
import { useParams } from 'next/navigation';
import Link from 'next/link';
import { ArrowLeft, Loader2, AlertCircle, Compass } from 'lucide-react';
import { getWorldDetails, getHexGrid } from '@/lib/api';
import type { WorldDetails, HexGrid, NavigationLevel } from '@/lib/types';
import HexMap from '@/components/HexMap';
import Sidebar from '@/components/Sidebar';
import Breadcrumb from '@/components/Breadcrumb';
import { useWorldStore } from '@/lib/store';

export default function WorldViewPage() {
  const params = useParams();
  const wid = params.id as string;

  const {
    level, setLevel,
    world, setWorld,
    grid, setGrid,
    loading, setLoading,
    error, setError,
    continentId, setContinent,
    activeTab, setTab
  } = useWorldStore();

  const [sidebarOpen, setSidebarOpen] = useState(true);

  // ===========================================================================
  // CHARGEMENT DES DONNÉES
  // ===========================================================================

  const loadData = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [w, g] = await Promise.all([
        getWorldDetails(wid, continentId),
        getHexGrid(wid, level, continentId),
      ]);
      setWorld(w);
      setGrid(g);
    } catch (e: any) {
      setError(e?.message || 'Erreur de chargement');
    } finally {
      setLoading(false);
    }
  }, [wid, continentId, level, setWorld, setGrid, setLoading, setError]);

  useEffect(() => {
    loadData();
  }, [loadData]);

  // ===========================================================================
  // GESTIONNAIRE DE CHANGEMENT DE NIVEAU (pour le Breadcrumb)
  // ===========================================================================

  const handleLevelChange = (newLevel: NavigationLevel) => {
    setLevel(newLevel);
    setLoading(true);
    setError(null);
    getHexGrid(wid, newLevel, continentId)
      .then((newGrid) => setGrid(newGrid))
      .catch((e) => setError(e?.message || 'Erreur de chargement de la carte'))
      .finally(() => setLoading(false));
  };

  // ===========================================================================
  // ÉTATS DE CHARGEMENT ET D'ERREUR
  // ===========================================================================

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
          <Link href="/" className="text-blue-400 hover:underline">
            ← Retour à l'accueil
          </Link>
        </div>
      </div>
    );
  }

  // ===========================================================================
  // RENDU PRINCIPAL
  // ===========================================================================

  return (
    <div className="h-screen flex flex-col bg-slate-900 overflow-hidden">
      {/* ===================================================================== */}
      {/* HEADER */}
      {/* ===================================================================== */}
      <header className="bg-slate-900/80 backdrop-blur border-b border-slate-700 px-4 py-3 flex items-center justify-between flex-wrap gap-3 z-20">
        <div className="flex items-center gap-4 min-w-0">
          <Link
            href="/"
            className="text-slate-400 hover:text-white flex items-center gap-1 text-sm flex-shrink-0 transition-colors"
          >
            <ArrowLeft className="w-4 h-4" />
            <span className="hidden sm:inline">Retour</span>
          </Link>
          <div className="min-w-0">
            <h1 className="text-lg font-bold text-white truncate">
              {world?.meta.name}
            </h1>
            <p className="text-xs text-slate-400">
              Seed: {world?.seed} • {world?.heraldique.royaumes_count} royaumes
            </p>
          </div>
        </div>

        {/* Bouton toggle sidebar (mobile) */}
        <button
          onClick={() => setSidebarOpen(!sidebarOpen)}
          className="lg:hidden bg-slate-800 border border-slate-700 rounded p-2 text-slate-300 hover:text-white transition-colors"
          title={sidebarOpen ? 'Fermer le panneau' : 'Ouvrir le panneau'}
        >
          <Compass className="w-5 h-5" />
        </button>
      </header>

      {/* ===================================================================== */}
      {/* FIL D'ARIANE - NAVIGATION FRACTALE */}
      {/* ===================================================================== */}
      <div className="px-4 py-2 border-b border-slate-700 bg-slate-900/50 overflow-x-auto">
        <Breadcrumb
          level={level}
          worldId={wid}
          worldName={world?.meta.name}
          continentId={continentId}
          onLevelChange={handleLevelChange}
        />
      </div>

      {/* ===================================================================== */}
      {/* BODY : CARTE + SIDEBAR */}
      {/* ===================================================================== */}
      <div className="flex-1 flex overflow-hidden relative">
        {/* ------------------------------------------------------------------- */}
        {/* CARTE HEXAGONALE */}
        {/* ------------------------------------------------------------------- */}
        <div className="flex-1 relative">
          {grid && (
            <HexMap
              grid={grid}
              worldId={wid}
              continentId={continentId}
              level={level}
            />
          )}
          {loading && (
            <div className="absolute inset-0 bg-slate-900/50 flex items-center justify-center pointer-events-none z-10">
              <Loader2 className="w-8 h-8 text-blue-400 animate-spin" />
            </div>
          )}
        </div>

        {/* ------------------------------------------------------------------- */}
        {/* SIDEBAR (Panneaux latéraux) */}
        {/* ------------------------------------------------------------------- */}
        <aside
          className={`${
            sidebarOpen ? 'flex' : 'hidden'
          } lg:flex flex-col w-full lg:w-96 bg-slate-800 border-l border-slate-700 overflow-hidden absolute lg:relative inset-0 lg:inset-auto z-10`}
        >
          <Sidebar
            worldId={wid}
            continentId={continentId}
            activeTab={activeTab}
            setTab={setTab}
            onClose={() => setSidebarOpen(false)}
          />
        </aside>
      </div>
    </div>
  );
}
