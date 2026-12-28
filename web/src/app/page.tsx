import Link from 'next/link';
import { Globe, Map, BookOpen, Users } from 'lucide-react';

export default function HomePage() {
  return (
    <div className="min-h-screen bg-gradient-to-br from-slate-900 via-slate-800 to-slate-900">
      {/* Header */}
      <header className="border-b border-slate-700 bg-slate-900/50 backdrop-blur">
        <div className="container mx-auto px-4 py-6">
          <h1 className="text-4xl font-bold text-white mb-2">
            🗺️ Kit Géomorphes Web
          </h1>
          <p className="text-slate-400">
            Générateur de mondes hexagonaux fractals avec narration, PNJ, météo, combats, donjons et événements MJ
          </p>
        </div>
      </header>

      {/* Main content */}
      <main className="container mx-auto px-4 py-12">
        <div className="grid md:grid-cols-2 lg:grid-cols-3 gap-6">
          {/* Carte des mondes */}
          <Link
            href="/worlds"
            className="group bg-slate-800 hover:bg-slate-700 rounded-lg p-6 transition-colors border border-slate-700"
          >
            <Globe className="w-12 h-12 text-blue-400 mb-4 group-hover:scale-110 transition-transform" />
            <h2 className="text-xl font-bold text-white mb-2">Mes Mondes</h2>
            <p className="text-slate-400">
              Consultez et gérez vos mondes générés
            </p>
          </Link>

          {/* Carte interactive */}
          <div className="bg-slate-800 rounded-lg p-6 border border-slate-700 opacity-50">
            <Map className="w-12 h-12 text-green-400 mb-4" />
            <h2 className="text-xl font-bold text-white mb-2">Carte Interactive</h2>
            <p className="text-slate-400">
              Explorez vos mondes en vue hexagonale
            </p>
            <span className="text-xs text-slate-500 mt-2 block">Bientôt disponible</span>
          </div>

          {/* Chroniques */}
          <div className="bg-slate-800 rounded-lg p-6 border border-slate-700 opacity-50">
            <BookOpen className="w-12 h-12 text-amber-400 mb-4" />
            <h2 className="text-xl font-bold text-white mb-2">Chroniques</h2>
            <p className="text-slate-400">
              Lisez l'histoire de vos mondes
            </p>
            <span className="text-xs text-slate-500 mt-2 block">Bientôt disponible</span>
          </div>

          {/* PNJ */}
          <div className="bg-slate-800 rounded-lg p-6 border border-slate-700 opacity-50">
            <Users className="w-12 h-12 text-purple-400 mb-4" />
            <h2 className="text-xl font-bold text-white mb-2">Personnages</h2>
            <p className="text-slate-400">
              Rencontrez les PNJ de vos mondes
            </p>
            <span className="text-xs text-slate-500 mt-2 block">Bientôt disponible</span>
          </div>
        </div>

        {/* Stats */}
        <div className="mt-12 bg-slate-800 rounded-lg p-6 border border-slate-700">
          <h2 className="text-2xl font-bold text-white mb-4">📊 Statistiques du Projet</h2>
          <div className="grid md:grid-cols-4 gap-4">
            <div className="bg-slate-700 rounded p-4">
              <p className="text-3xl font-bold text-blue-400">16</p>
              <p className="text-sm text-slate-400">Modules hexagonaux</p>
            </div>
            <div className="bg-slate-700 rounded p-4">
              <p className="text-3xl font-bold text-green-400">650+</p>
              <p className="text-sm text-slate-400">Tuiles dans le catalogue</p>
            </div>
            <div className="bg-slate-700 rounded p-4">
              <p className="text-3xl font-bold text-amber-400">4</p>
              <p className="text-sm text-slate-400">Niveaux fractals</p>
            </div>
            <div className="bg-slate-700 rounded p-4">
              <p className="text-3xl font-bold text-purple-400">100%</p>
              <p className="text-sm text-slate-400">Tests réussis</p>
            </div>
          </div>
        </div>
      </main>

      {/* Footer */}
      <footer className="border-t border-slate-700 bg-slate-900/50 backdrop-blur mt-12">
        <div className="container mx-auto px-4 py-6 text-center text-slate-400 text-sm">
          <p>Kit Géomorphes Web v2.19 — Backend complet, Frontend en développement</p>
        </div>
      </footer>
    </div>
  );
}
