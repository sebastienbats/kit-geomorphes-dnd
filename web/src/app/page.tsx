'use client';

import { useState, useEffect } from 'react';
import { useRouter } from 'next/navigation';
import Link from 'next/link';
import { Globe, Plus, Loader2, CheckCircle2, AlertCircle, Map, BookOpen, Users, Swords, Castle, Zap, Cloud } from 'lucide-react';
import { getWorlds, createWorld, getJobStatus } from '@/lib/api';
import type { World } from '@/lib/types';

export default function HomePage() {
  const router = useRouter();
  const [worlds, setWorlds] = useState<World[]>([]);
  const [loading, setLoading] = useState(true);
  const [showCreator, setShowCreator] = useState(false);
  const [creating, setCreating] = useState(false);
  const [jobInfo, setJobInfo] = useState<{ stage: string; pct: number } | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    getWorlds().then(setWorlds).catch(() => setError('Impossible de charger les mondes')).finally(() => setLoading(false));
  }, []);

  const handleCreate = async (params: any) => {
    setCreating(true); setError(null);
    try {
      const { world_id, job_id } = await createWorld(params);
      // Poll du job
      const poll = setInterval(async () => {
        const job = await getJobStatus(job_id);
        setJobInfo({ stage: job.stage, pct: job.pct });
        if (job.status === 'done') {
          clearInterval(poll);
          router.push(`/worlds/${world_id}`);
        } else if (job.status === 'error') {
          clearInterval(poll);
          setError('Erreur de génération');
          setCreating(false);
        }
      }, 1500);
    } catch (e: any) {
      setError(e?.response?.data?.detail || 'Erreur de création');
      setCreating(false);
    }
  };

  return (
    <div className="min-h-screen bg-gradient-to-br from-slate-900 via-slate-800 to-indigo-950">
      {/* Header */}
      <header className="border-b border-slate-700/50 bg-slate-900/60 backdrop-blur sticky top-0 z-40">
        <div className="container mx-auto px-4 py-4 flex items-center justify-between">
          <div className="flex items-center gap-3">
            <Globe className="w-8 h-8 text-blue-400" />
            <div>
              <h1 className="text-xl font-bold text-white">Kit Géomorphes Web</h1>
              <p className="text-xs text-slate-400">v2.19 — Moteur de mondes D&D</p>
            </div>
          </div>
          <button
            onClick={() => setShowCreator(true)}
            className="bg-blue-600 hover:bg-blue-700 text-white px-4 py-2 rounded-lg flex items-center gap-2 transition-colors shadow-lg shadow-blue-600/20"
          >
            <Plus className="w-4 h-4" />
            <span className="hidden sm:inline">Nouveau Monde</span>
          </button>
        </div>
      </header>

      <main className="container mx-auto px-4 py-8">
        {/* Hero */}
        <section className="text-center mb-12">
          <h2 className="text-4xl md:text-5xl font-bold text-white mb-4 bg-gradient-to-r from-blue-400 via-purple-400 to-pink-400 bg-clip-text text-transparent">
            Générez vos univers de jeu
          </h2>
          <p className="text-slate-400 max-w-2xl mx-auto mb-8">
            Pipeline fractal hexagonal avec 4 niveaux de zoom, PNJ politiques, quêtes narratives,
            météo dynamique, batailles tactiques, donjons procéduraux et événements MJ.
          </p>
        </section>

        {/* Features grid */}
        <section className="grid grid-cols-2 md:grid-cols-3 lg:grid-cols-6 gap-4 mb-12">
          {[
            { icon: Map, label: 'Carte interactive', color: 'text-blue-400' },
            { icon: Users, label: 'PNJ & Cours', color: 'text-purple-400' },
            { icon: BookOpen, label: 'Chroniques', color: 'text-amber-400' },
            { icon: Cloud, label: 'Météo', color: 'text-cyan-400' },
            { icon: Swords, label: 'Combats', color: 'text-red-400' },
            { icon: Castle, label: 'Donjons', color: 'text-emerald-400' },
          ].map((f, i) => (
            <div key={i} className="bg-slate-800/50 backdrop-blur rounded-lg p-4 text-center border border-slate-700/50 hover:border-slate-600 transition-colors">
              <f.icon className={`w-8 h-8 ${f.color} mx-auto mb-2`} />
              <p className="text-xs text-slate-300 font-medium">{f.label}</p>
            </div>
          ))}
        </section>

        {/* Liste des mondes */}
        <section>
          <div className="flex items-center justify-between mb-4">
            <h3 className="text-2xl font-bold text-white">📚 Mes Mondes</h3>
            <span className="text-sm text-slate-400">{worlds.length} monde(s)</span>
          </div>

          {loading ? (
            <div className="flex justify-center py-12"><Loader2 className="w-8 h-8 text-blue-400 animate-spin" /></div>
          ) : worlds.length === 0 ? (
            <div className="bg-slate-800/30 border border-dashed border-slate-700 rounded-xl p-12 text-center">
              <Globe className="w-16 h-16 text-slate-600 mx-auto mb-4" />
              <p className="text-slate-400 mb-4">Aucun monde généré pour l'instant</p>
              <button
                onClick={() => setShowCreator(true)}
                className="bg-blue-600 hover:bg-blue-700 text-white px-6 py-3 rounded-lg transition-colors"
              >
                Créer mon premier monde
              </button>
            </div>
          ) : (
            <div className="grid md:grid-cols-2 lg:grid-cols-3 gap-4">
              {worlds.map(w => (
                <Link
                  key={w.id}
                  href={`/worlds/${w.id}`}
                  className="group bg-slate-800/50 backdrop-blur hover:bg-slate-700/50 rounded-xl p-5 border border-slate-700/50 hover:border-blue-500/50 transition-all"
                >
                  <div className="flex items-start justify-between mb-3">
                    <Globe className="w-10 h-10 text-blue-400 group-hover:scale-110 transition-transform" />
                    <span className="text-xs font-mono text-slate-500">#{w.id.slice(0, 6)}</span>
                  </div>
                  <h4 className="text-lg font-bold text-white mb-1 group-hover:text-blue-400 transition-colors">
                    {w.name}
                  </h4>
                  <p className="text-sm text-slate-400">Seed: {w.seed}</p>
                  <p className="text-xs text-slate-500 mt-2">
                    {new Date(w.created * 1000).toLocaleDateString('fr-FR')}
                  </p>
                </Link>
              ))}
            </div>
          )}
        </section>
      </main>

      {/* Modal de création */}
      {showCreator && (
        <WorldCreator
          onClose={() => { setShowCreator(false); setCreating(false); setJobInfo(null); setError(null); }}
          onCreate={handleCreate}
          creating={creating}
          jobInfo={jobInfo}
          error={error}
        />
      )}
    </div>
  );
}

// ============ Composant WorldCreator ============
function WorldCreator({ onClose, onCreate, creating, jobInfo, error }: any) {
  const [form, setForm] = useState({
    name: '', seed: 42, w: 20, h: 14, royaumes: 4, ans: 5, n_continents: 1,
  });

  const update = (k: string, v: any) => setForm({ ...form, [k]: v });

  return (
    <div className="fixed inset-0 bg-black/70 backdrop-blur-sm flex items-center justify-center z-50 p-4" onClick={onClose}>
      <div className="bg-slate-800 rounded-2xl max-w-2xl w-full max-h-[90vh] overflow-y-auto border border-slate-700 shadow-2xl" onClick={e => e.stopPropagation()}>
        <div className="p-6 border-b border-slate-700 flex items-center justify-between sticky top-0 bg-slate-800 z-10">
          <h3 className="text-xl font-bold text-white flex items-center gap-2">
            <Zap className="w-5 h-5 text-yellow-400" />
            Générer un nouveau monde
          </h3>
          <button onClick={onClose} className="text-slate-400 hover:text-white text-2xl leading-none">×</button>
        </div>

        <div className="p-6 space-y-4">
          <div>
            <label className="block text-sm font-medium text-slate-300 mb-1">Nom du monde</label>
            <input type="text" value={form.name} onChange={e => update('name', e.target.value)}
              placeholder="Ex: Terre du Milieu" className="w-full bg-slate-900 border border-slate-700 rounded-lg px-3 py-2 text-white focus:border-blue-500 focus:outline-none" />
          </div>

          <div className="grid grid-cols-2 md:grid-cols-3 gap-4">
            <div>
              <label className="block text-sm font-medium text-slate-300 mb-1">Seed</label>
              <input type="number" value={form.seed} onChange={e => update('seed', parseInt(e.target.value) || 0)}
                className="w-full bg-slate-900 border border-slate-700 rounded-lg px-3 py-2 text-white focus:border-blue-500 focus:outline-none" />
            </div>
            <div>
              <label className="block text-sm font-medium text-slate-300 mb-1">Largeur</label>
              <input type="number" value={form.w} onChange={e => update('w', parseInt(e.target.value) || 20)}
                className="w-full bg-slate-900 border border-slate-700 rounded-lg px-3 py-2 text-white focus:border-blue-500 focus:outline-none" />
            </div>
            <div>
              <label className="block text-sm font-medium text-slate-300 mb-1">Hauteur</label>
              <input type="number" value={form.h} onChange={e => update('h', parseInt(e.target.value) || 14)}
                className="w-full bg-slate-900 border border-slate-700 rounded-lg px-3 py-2 text-white focus:border-blue-500 focus:outline-none" />
            </div>
            <div>
              <label className="block text-sm font-medium text-slate-300 mb-1">Royaumes</label>
              <input type="number" value={form.royaumes} onChange={e => update('royaumes', parseInt(e.target.value) || 4)}
                className="w-full bg-slate-900 border border-slate-700 rounded-lg px-3 py-2 text-white focus:border-blue-500 focus:outline-none" />
            </div>
            <div>
              <label className="block text-sm font-medium text-slate-300 mb-1">Années simulées</label>
              <input type="number" value={form.ans} onChange={e => update('ans', parseInt(e.target.value) || 5)}
                className="w-full bg-slate-900 border border-slate-700 rounded-lg px-3 py-2 text-white focus:border-blue-500 focus:outline-none" />
            </div>
            <div>
              <label className="block text-sm font-medium text-slate-300 mb-1">Continents</label>
              <input type="number" value={form.n_continents} onChange={e => update('n_continents', parseInt(e.target.value) || 1)}
                className="w-full bg-slate-900 border border-slate-700 rounded-lg px-3 py-2 text-white focus:border-blue-500 focus:outline-none" />
            </div>
          </div>

          {error && (
            <div className="bg-red-900/30 border border-red-700 rounded-lg p-3 flex items-center gap-2 text-red-300 text-sm">
              <AlertCircle className="w-4 h-4 flex-shrink-0" />{error}
            </div>
          )}

          {creating && jobInfo && (
            <div className="bg-blue-900/30 border border-blue-700 rounded-lg p-4">
              <div className="flex items-center gap-2 mb-2">
                <Loader2 className="w-4 h-4 text-blue-400 animate-spin" />
                <span className="text-sm text-blue-200">{jobInfo.stage}</span>
              </div>
              <div className="w-full bg-slate-700 rounded-full h-2">
                <div className="bg-blue-500 h-2 rounded-full transition-all" style={{ width: `${jobInfo.pct}%` }} />
              </div>
              <p className="text-xs text-slate-400 mt-1">{jobInfo.pct}%</p>
            </div>
          )}

          <div className="flex gap-3 pt-4">
            <button onClick={onClose} disabled={creating}
              className="flex-1 bg-slate-700 hover:bg-slate-600 disabled:opacity-50 text-white py-3 rounded-lg transition-colors">
              Annuler
            </button>
            <button onClick={() => onCreate(form)} disabled={creating}
              className="flex-1 bg-blue-600 hover:bg-blue-700 disabled:opacity-50 text-white py-3 rounded-lg font-semibold transition-colors flex items-center justify-center gap-2">
              {creating ? <Loader2 className="w-4 h-4 animate-spin" /> : <CheckCircle2 className="w-4 h-4" />}
              {creating ? 'Génération...' : 'Générer'}
            </button>
          </div>
        </div>
      </div>
    </div>
  );
}
