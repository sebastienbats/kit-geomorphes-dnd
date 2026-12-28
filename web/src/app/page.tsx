'use client';

import { useState, useEffect, useCallback } from 'react';
import Link from 'next/link';
import {
  Globe, Plus, Loader2, Map, BookOpen, Users, Swords, Castle,
  Cloud, Zap, Sparkles, RefreshCw, Trash2, ExternalLink
} from 'lucide-react';
import { getWorlds, deleteWorld } from '@/lib/api';
import type { World } from '@/lib/types';
import WorldCreator from '@/components/WorldCreator';

// ===========================================================================
// PAGE D'ACCUEIL — KIT GÉOMORPHES WEB
// ===========================================================================

export default function HomePage() {
  const [worlds, setWorlds] = useState<World[]>([]);
  const [loading, setLoading] = useState(true);
  const [showCreator, setShowCreator] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [deletingId, setDeletingId] = useState<string | null>(null);

  // ===========================================================================
  // CHARGEMENT DES MONDES
  // ===========================================================================

  const loadWorlds = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const data = await getWorlds();
      setWorlds(data);
    } catch (e: any) {
      setError(e?.message || 'Impossible de charger les mondes');
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadWorlds();
  }, [loadWorlds]);

  // ===========================================================================
  // GESTIONNAIRES D'ÉVÉNEMENTS
  // ===========================================================================

  const handleCreatorSuccess = (worldId: string) => {
    setShowCreator(false);
    loadWorlds(); // Rafraîchir la liste
  };

  const handleCreatorClose = () => {
    setShowCreator(false);
  };

  const handleDeleteWorld = async (e: React.MouseEvent, worldId: string) => {
    e.preventDefault();
    e.stopPropagation();

    if (!confirm('Êtes-vous sûr de vouloir supprimer ce monde ? Cette action est irréversible.')) {
      return;
    }

    setDeletingId(worldId);
    try {
      await deleteWorld(worldId);
      setWorlds(prev => prev.filter(w => w.id !== worldId));
    } catch (err: any) {
      console.error('Erreur suppression:', err);
      alert('Erreur lors de la suppression : ' + (err?.message || 'inconnue'));
    } finally {
      setDeletingId(null);
    }
  };

  // ===========================================================================
  // RENDU
  // ===========================================================================

  return (
    <div className="min-h-screen bg-gradient-to-br from-slate-900 via-slate-800 to-indigo-950">
      {/* ===================================================================== */}
      {/* HEADER */}
      {/* ===================================================================== */}
      <header className="border-b border-slate-700/50 bg-slate-900/60 backdrop-blur sticky top-0 z-40">
        <div className="container mx-auto px-4 py-4 flex items-center justify-between flex-wrap gap-3">
          <div className="flex items-center gap-3">
            <div className="bg-gradient-to-br from-blue-500 to-purple-600 p-2 rounded-lg shadow-lg shadow-blue-500/20">
              <Globe className="w-6 h-6 text-white" />
            </div>
            <div>
              <h1 className="text-xl font-bold text-white">Kit Géomorphes Web</h1>
              <p className="text-xs text-slate-400">v2.19 — Moteur de mondes D&D</p>
            </div>
          </div>

          <div className="flex items-center gap-3">
            <button
              onClick={loadWorlds}
              disabled={loading}
              className="bg-slate-800 hover:bg-slate-700 disabled:opacity-50 text-white px-3 py-2 rounded-lg flex items-center gap-2 transition-colors border border-slate-700"
              title="Rafraîchir"
            >
              <RefreshCw className={`w-4 h-4 ${loading ? 'animate-spin' : ''}`} />
              <span className="hidden sm:inline">Actualiser</span>
            </button>

            <button
              onClick={() => setShowCreator(true)}
              className="bg-gradient-to-r from-blue-600 to-purple-600 hover:from-blue-700 hover:to-purple-700 text-white px-4 py-2 rounded-lg flex items-center gap-2 transition-all shadow-lg shadow-blue-600/20 font-semibold"
            >
              <Plus className="w-4 h-4" />
              <span className="hidden sm:inline">Nouveau Monde</span>
            </button>
          </div>
        </div>
      </header>

      {/* ===================================================================== */}
      {/* CONTENU PRINCIPAL */}
      {/* ===================================================================== */}
      <main className="container mx-auto px-4 py-8">
        {/* ------------------------------------------------------------------- */}
        {/* HERO */}
        {/* ------------------------------------------------------------------- */}
        <section className="text-center mb-12">
          <div className="inline-flex items-center gap-2 bg-blue-500/10 border border-blue-500/20 rounded-full px-4 py-1.5 mb-4">
            <Sparkles className="w-4 h-4 text-blue-400" />
            <span className="text-sm text-blue-300 font-medium">16 modules • 100% tests réussis</span>
          </div>

          <h2 className="text-4xl md:text-5xl font-bold text-white mb-4 bg-gradient-to-r from-blue-400 via-purple-400 to-pink-400 bg-clip-text text-transparent">
            Générez vos univers de jeu
          </h2>
          <p className="text-slate-400 max-w-2xl mx-auto mb-8 text-lg">
            Pipeline fractal hexagonal avec 4 niveaux de zoom, PNJ politiques, quêtes narratives,
            météo dynamique, batailles tactiques, donjons procéduraux et événements MJ.
          </p>

          {error && (
            <div className="max-w-md mx-auto bg-red-900/30 border border-red-700 rounded-lg p-3 text-red-300 text-sm">
              ⚠️ {error}
            </div>
          )}
        </section>

        {/* ------------------------------------------------------------------- */}
        {/* FEATURES GRID */}
        {/* ------------------------------------------------------------------- */}
        <section className="grid grid-cols-2 md:grid-cols-3 lg:grid-cols-6 gap-4 mb-12">
          {[
            { icon: Map, label: 'Carte interactive', color: 'text-blue-400', bg: 'bg-blue-500/10' },
            { icon: Users, label: 'PNJ & Cours', color: 'text-purple-400', bg: 'bg-purple-500/10' },
            { icon: BookOpen, label: 'Chroniques', color: 'text-amber-400', bg: 'bg-amber-500/10' },
            { icon: Cloud, label: 'Météo', color: 'text-cyan-400', bg: 'bg-cyan-500/10' },
            { icon: Swords, label: 'Combats', color: 'text-red-400', bg: 'bg-red-500/10' },
            { icon: Castle, label: 'Donjons', color: 'text-emerald-400', bg: 'bg-emerald-500/10' },
          ].map((f, i) => (
            <div
              key={i}
              className={`${f.bg} backdrop-blur rounded-lg p-4 text-center border border-slate-700/50 hover:border-slate-600 transition-all hover:scale-105`}
            >
              <f.icon className={`w-8 h-8 ${f.color} mx-auto mb-2`} />
              <p className="text-xs text-slate-300 font-medium">{f.label}</p>
            </div>
          ))}
        </section>

        {/* ------------------------------------------------------------------- */}
        {/* LISTE DES MONDES */}
        {/* ------------------------------------------------------------------- */}
        <section>
          <div className="flex items-center justify-between mb-4">
            <h3 className="text-2xl font-bold text-white flex items-center gap-2">
              📚 Mes Mondes
            </h3>
            <span className="text-sm text-slate-400 bg-slate-800 px-3 py-1 rounded-full border border-slate-700">
              {worlds.length} monde{worlds.length > 1 ? 's' : ''}
            </span>
          </div>

          {loading ? (
            <div className="flex flex-col items-center justify-center py-16">
              <Loader2 className="w-12 h-12 text-blue-400 animate-spin mb-4" />
              <p className="text-slate-400">Chargement des mondes...</p>
            </div>
          ) : worlds.length === 0 ? (
            <div className="bg-slate-800/30 border-2 border-dashed border-slate-700 rounded-2xl p-12 text-center">
              <Globe className="w-16 h-16 text-slate-600 mx-auto mb-4" />
              <p className="text-slate-400 mb-2 text-lg">Aucun monde généré pour l'instant</p>
              <p className="text-slate-500 mb-6 text-sm">Créez votre premier univers en quelques clics</p>
              <button
                onClick={() => setShowCreator(true)}
                className="bg-gradient-to-r from-blue-600 to-purple-600 hover:from-blue-700 hover:to-purple-700 text-white px-6 py-3 rounded-lg transition-all font-semibold shadow-lg shadow-blue-600/20 inline-flex items-center gap-2"
              >
                <Sparkles className="w-4 h-4" />
                Créer mon premier monde
              </button>
            </div>
          ) : (
            <div className="grid md:grid-cols-2 lg:grid-cols-3 gap-4">
              {worlds.map(w => (
                <div key={w.id} className="relative group">
                  <Link
                    href={`/worlds/${w.id}`}
                    className="block bg-slate-800/50 backdrop-blur hover:bg-slate-700/50 rounded-xl p-5 border border-slate-700/50 hover:border-blue-500/50 transition-all hover:shadow-lg hover:shadow-blue-500/10"
                  >
                    <div className="flex items-start justify-between mb-3">
                      <div className="bg-gradient-to-br from-blue-500/20 to-purple-500/20 p-2 rounded-lg">
                        <Globe className="w-8 h-8 text-blue-400 group-hover:scale-110 transition-transform" />
                      </div>
                      <span className="text-xs font-mono text-slate-500 bg-slate-900/50 px-2 py-1 rounded">
                        #{w.id.slice(0, 6)}
                      </span>
                    </div>

                    <h4 className="text-lg font-bold text-white mb-1 group-hover:text-blue-400 transition-colors truncate">
                      {w.name}
                    </h4>

                    <div className="space-y-1 mt-3">
                      <p className="text-xs text-slate-400 flex items-center gap-1">
                        <Zap className="w-3 h-3" /> Seed: {w.seed}
                      </p>
                      <p className="text-xs text-slate-500 flex items-center gap-1">
                        <BookOpen className="w-3 h-3" />
                        {new Date(w.created * 1000).toLocaleDateString('fr-FR', {
                          day: 'numeric',
                          month: 'long',
                          year: 'numeric',
                        })}
                      </p>
                    </div>

                    <div className="mt-4 pt-3 border-t border-slate-700/50 flex items-center justify-between">
                      <span className="text-xs text-blue-400 font-medium group-hover:underline flex items-center gap-1">
                        Explorer <ExternalLink className="w-3 h-3" />
                      </span>
                      <span className="text-xs text-slate-500">
                        {w.params?.[0]?.royaumes || '?'} royaumes
                      </span>
                    </div>
                  </Link>

                  {/* Bouton supprimer */}
                  <button
                    onClick={(e) => handleDeleteWorld(e, w.id)}
                    disabled={deletingId === w.id}
                    className="absolute top-3 right-3 bg-red-600/0 hover:bg-red-600/80 text-red-400 hover:text-white p-1.5 rounded-lg opacity-0 group-hover:opacity-100 transition-all disabled:opacity-50"
                    title="Supprimer ce monde"
                  >
                    {deletingId === w.id ? (
                      <Loader2 className="w-4 h-4 animate-spin" />
                    ) : (
                      <Trash2 className="w-4 h-4" />
                    )}
                  </button>
                </div>
              ))}
            </div>
          )}
        </section>

        {/* ------------------------------------------------------------------- */}
        {/* FOOTER STATS */}
        {/* ------------------------------------------------------------------- */}
        <section className="mt-16 bg-slate-800/30 backdrop-blur rounded-2xl p-6 border border-slate-700/50">
          <h3 className="text-lg font-bold text-white mb-4 flex items-center gap-2">
            <Sparkles className="w-5 h-5 text-yellow-400" />
            Statistiques du projet
          </h3>
          <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
            {[
              { value: '16', label: 'Modules hexagonaux', color: 'text-blue-400' },
              { value: '650+', label: 'Tuiles catalogue', color: 'text-green-400' },
              { value: '4', label: 'Niveaux fractals', color: 'text-amber-400' },
              { value: '100%', label: 'Tests réussis', color: 'text-purple-400' },
            ].map((stat, i) => (
              <div key={i} className="bg-slate-900/50 rounded-lg p-4 border border-slate-700/50">
                <p className={`text-3xl font-bold ${stat.color}`}>{stat.value}</p>
                <p className="text-xs text-slate-400 mt-1">{stat.label}</p>
              </div>
            ))}
          </div>
        </section>
      </main>

      {/* ===================================================================== */}
      {/* MODAL DE CRÉATION */}
      {/* ===================================================================== */}
      {showCreator && (
        <WorldCreator
          onClose={handleCreatorClose}
          onSuccess={handleCreatorSuccess}
        />
      )}
    </div>
  );
}
