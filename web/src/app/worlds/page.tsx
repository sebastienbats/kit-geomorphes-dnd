'use client';

import { useState, useEffect } from 'react';
import Link from 'next/link';
import { getWorlds } from '@/lib/api';
import type { World } from '@/lib/types';
import { Globe, Calendar, Hash } from 'lucide-react';

export default function WorldsPage() {
  const [worlds, setWorlds] = useState<World[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    async function fetchData() {
      try {
        const data = await getWorlds();
        setWorlds(data);
      } catch (error) {
        console.error('Erreur chargement mondes:', error);
      } finally {
        setLoading(false);
      }
    }
    fetchData();
  }, []);

  if (loading) {
    return (
      <div className="min-h-screen bg-slate-900 flex items-center justify-center">
        <div className="text-white">Chargement...</div>
      </div>
    );
  }

  return (
    <div className="min-h-screen bg-gradient-to-br from-slate-900 via-slate-800 to-slate-900">
      {/* Header */}
      <header className="border-b border-slate-700 bg-slate-900/50 backdrop-blur">
        <div className="container mx-auto px-4 py-6">
          <Link href="/" className="text-slate-400 hover:text-white mb-2 inline-block">
            ← Retour
          </Link>
          <h1 className="text-3xl font-bold text-white">
            🌍 Mes Mondes
          </h1>
          <p className="text-slate-400 mt-2">
            {worlds.length} monde(s) généré(s)
          </p>
        </div>
      </header>

      {/* Liste des mondes */}
      <main className="container mx-auto px-4 py-8">
        {worlds.length === 0 ? (
          <div className="text-center py-12">
            <Globe className="w-16 h-16 text-slate-600 mx-auto mb-4" />
            <p className="text-slate-400">Aucun monde généré</p>
            <p className="text-sm text-slate-500 mt-2">
              Utilisez l'API pour créer un nouveau monde
            </p>
          </div>
        ) : (
          <div className="grid md:grid-cols-2 lg:grid-cols-3 gap-6">
            {worlds.map(world => (
              <Link
                key={world.id}
                href={`/worlds/${world.id}`}
                className="group bg-slate-800 hover:bg-slate-700 rounded-lg p-6 transition-colors border border-slate-700"
              >
                <div className="flex items-start justify-between mb-4">
                  <Globe className="w-10 h-10 text-blue-400 group-hover:scale-110 transition-transform" />
                  <span className="text-xs text-slate-500">
                    #{world.id.slice(0, 8)}
                  </span>
                </div>

                <h2 className="text-xl font-bold text-white mb-2">
                  {world.name}
                </h2>

                <div className="space-y-2 text-sm">
                  <div className="flex items-center gap-2 text-slate-400">
                    <Hash className="w-4 h-4" />
                    <span>Seed: {world.seed}</span>
                  </div>
                  <div className="flex items-center gap-2 text-slate-400">
                    <Calendar className="w-4 h-4" />
                    <span>
                      Créé le {new Date(world.created * 1000).toLocaleDateString('fr-FR')}
                    </span>
                  </div>
                </div>

                <div className="mt-4 pt-4 border-t border-slate-700">
                  <span className="text-blue-400 text-sm group-hover:underline">
                    Explorer ce monde →
                  </span>
                </div>
              </Link>
            ))}
          </div>
        )}
      </main>
    </div>
  );
}
