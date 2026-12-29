'use client';

import { useState, useEffect, useCallback, useRef } from 'react';
import { useParams } from 'next/navigation';
import Link from 'next/link';
import { ArrowLeft, Loader2, AlertCircle, Compass } from 'lucide-react';
import { getWorldDetails, getHexGrid, getContinents } from '@/lib/api';
import type { WorldDetails, HexGrid, NavigationLevel } from '@/lib/types';
import HexMap from '@/components/HexMap';
import WorldView from '@/components/WorldView';
import Sidebar from '@/components/Sidebar';
import Breadcrumb from '@/components/Breadcrumb';
import { useWorldStore } from '@/lib/store';

// ===========================================================================
// PAGE DE VISUALISATION D'UN MONDE
// ===========================================================================
// Gère les 5 échelles de navigation fractale :
//   monde → continent → royaume → duché → tactique
//
// L'échelle 'monde' est spéciale : elle n'a PAS de grille hexagonale
// associée (le backend ne connaît pas /hex/monde). Elle affiche à la
// place la galerie WorldView (une mini-hexmap par continent).
//
// FIX v2.19.8 : le continentId vit dans le store Zustand GLOBAL et persiste
// entre les navigations. Sans réinitialisation, passer d'un monde à 2
// continents (où l'on a visité cid=1) vers un monde à 1 continent provoque
// des requêtes ?cid=1 → 404 → écran d'erreur. On réinitialise donc cid=0
// à chaque changement de `wid`, et on ne charge qu'après validation via
// getContinents(wid) (garde `ready` contre la course d'effets React).
// ===========================================================================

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
    activeTab, setTab,
  } = useWorldStore();

  const [sidebarOpen, setSidebarOpen] = useState(true);

  // FIX v2.19.8 : garde « prêt à charger » + détection du changement de monde.
  const [ready, setReady] = useState(false);
  const prevWid = useRef<string | null>(null);

  // ===========================================================================
  // RÉINITIALISATION À CHAQUE CHANGEMENT DE MONDE (FIX v2.19.8)
  // ===========================================================================
  // Quand `wid` change, on repart du continent 0, on purge l'ancien monde/
  // grille/erreur, puis on valide que le continent 0 existe via
  // getContinents(wid) AVANT d'autoriser loadData. Sans ce garde, React
  // exécuterait loadData avec l'ancien continentId périmé (course d'effets).
  // ===========================================================================
  useEffect(() => {
    if (prevWid.current === wid) {
      // Même monde : rien à réinitialiser.
      if (!ready) setReady(true);
      return;
    }

    // Nouveau monde → reset complet de l'état de navigation.
    prevWid.current = wid;
    setReady(false);
    setContinent(0);
    setLevel('continent');
    setWorld(null);
    setGrid(null);
    setError(null);

    let cancelled = false;
    getContinents(wid)
      .then((cids) => {
        if (cancelled) return;
        // Défensive : si 0 n'était pas présent, retomber sur le premier
        // continent disponible.
        if (cids.length > 0 && !cids.includes(0)) {
          setContinent(cids[0]);
        }
        setReady(true);
      })
      .catch(() => {
        if (cancelled) return;
        // getContinents a échoué : on autorise quand même loadData pour
        // afficher l'erreur proprement (getWorldDetails renverra 404).
        setReady(true);
      });

    return () => {
      cancelled = true;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [wid]);

  // ===========================================================================
  // CHARGEMENT DES DONNÉES
  // ===========================================================================
  // FIX v2.19.4 : l'échelle 'monde' ne correspond à aucune grille hexagonale.
  // Le backend renvoie 400 sur GET /hex/monde. On court-circuite donc
  // l'appel à getHexGrid quand level === 'monde', et on laisse WorldView
  // charger lui-même les grilles continent de chaque cid.
  //
  // FIX v2.19.8 : garde `if (!ready) return;` pour ne JAMAIS charger avec un
  // continentId périmé (hérité d'un monde précédent).
  // ===========================================================================

  const loadData = useCallback(async () => {
    if (!ready) return; // ne jamais charger avec un cid non validé
    setLoading(true);
    setError(null);
    try {
      if (level === 'monde') {
        // Vue d'ensemble : on charge uniquement les détails du monde.
        // La galerie WorldView chargera elle-même les grilles continent.
        const w = await getWorldDetails(wid, continentId);
        setWorld(w);
        setGrid(null); // pas de grille à afficher à l'échelle monde
      } else {
        const [w, g] = await Promise.all([
          getWorldDetails(wid, continentId),
          getHexGrid(wid, level, continentId),
        ]);
        setWorld(w);
        setGrid(g);
      }
    } catch (e: any) {
      setError(e?.message || 'Erreur de chargement');
    } finally {
      setLoading(false);
    }
  }, [wid, continentId, level, ready, setWorld, setGrid, setLoading, setError]);

  useEffect(() => {
    loadData();
  }, [loadData]);

  // ===========================================================================
  // NAVIGATION ENTRE ÉCHELLES (Breadcrumb)
  // ===========================================================================
  // On se contente de changer le level : le useEffect [loadData] se déclenche
  // automatiquement et recharge les bonnes données (grille OU vue monde).
  // ===========================================================================

  const handleLevelChange = (newLevel: NavigationLevel) => {
    setLevel(newLevel);
  };

  // ===========================================================================
  // ÉTATS PLEIN ÉCRAN
  // ===========================================================================

  if ((loading && !world) || (!ready && !error)) {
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
              {world?.meta?.name}
            </h1>
            <p className="text-xs text-slate-400">
              Seed: {world?.seed} • {world?.heraldique?.royaumes_count} royaumes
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
      {/* FIL D'ARIANE - NAVIGATION FRACTALE (5 échelles) */}
      {/* ===================================================================== */}
      <div className="px-4 py-2 border-b border-slate-700 bg-slate-900/50 overflow-x-auto">
        <Breadcrumb
          level={level}
          worldId={wid}
          worldName={world?.meta?.name}
          continentId={continentId}
          onLevelChange={handleLevelChange}
        />
      </div>

      {/* ===================================================================== */}
      {/* BODY : CARTE (Monde OU HexMap) + SIDEBAR */}
      {/* ===================================================================== */}
      <div className="flex-1 flex overflow-hidden relative">
        {/* ------------------------------------------------------------------- */}
        {/* ZONE CARTE : vue galerie des continents OU hexmap selon l'échelle */}
        {/* ------------------------------------------------------------------- */}
        <div className="flex-1 relative overflow-hidden">
          {level === 'monde' ? (
            <WorldView
              worldId={wid}
              continentId={continentId}
              setContinent={setContinent}
              setLevel={setLevel}
            />
          ) : grid ? (
            <HexMap
              grid={grid}
              worldId={wid}
              continentId={continentId}
              level={level}
            />
          ) : (
            <div className="absolute inset-0 flex items-center justify-center bg-slate-950">
              <Loader2 className="w-8 h-8 text-blue-400 animate-spin" />
            </div>
          )}

          {/* Spinner global (sauf vue Monde qui gère son propre loading) */}
          {loading && level !== 'monde' && (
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
