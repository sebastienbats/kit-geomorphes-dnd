'use client';

import Link from 'next/link';
import { Home, Map, Crown, Castle, Swords } from 'lucide-react';
import type { NavigationLevel } from '@/lib/types';

interface BreadcrumbProps {
  level: NavigationLevel;
  worldId: string;
  worldName?: string;
  continentId: number;
  onLevelChange: (level: NavigationLevel) => void;
}

const LEVELS: { key: NavigationLevel; label: string; icon: any }[] = [
  { key: 'continent', label: 'Continent', icon: Map },
  { key: 'royaume', label: 'Royaume', icon: Crown },
  { key: 'duche', label: 'Duché', icon: Castle },
  { key: 'tactique', label: 'Tactique', icon: Swords },
];

export default function Breadcrumb({ 
  level, 
  worldId, 
  worldName, 
  continentId, 
  onLevelChange 
}: BreadcrumbProps) {
  const currentIndex = LEVELS.findIndex(l => l.key === level);

  return (
    <nav className="flex items-center gap-2 text-sm bg-slate-800/50 border border-slate-700 rounded-lg px-4 py-2 overflow-x-auto shadow-sm">
      {/* Racine : Lien vers la fiche du monde */}
      <Link
        href={`/worlds/${worldId}`}
        className="flex items-center gap-1.5 px-2 py-1 rounded text-slate-400 hover:text-white hover:bg-slate-700 transition-colors flex-shrink-0"
        title="Retour à la fiche du monde"
      >
        <Home className="w-4 h-4" />
        <span className="font-medium truncate max-w-[120px]">{worldName || 'Monde'}</span>
      </Link>

      {/* Niveaux fractals */}
      {LEVELS.map((l, idx) => {
        const Icon = l.icon;
        const isActive = idx === currentIndex;
        const isPast = idx < currentIndex;
        
        const separator = idx > 0 ? <span className="text-slate-600 mx-1 select-none">/</span> : null;

        // 1. Niveaux déjà traversés (Cliquables pour revenir en arrière)
        if (isPast) {
          return (
            <div key={l.key} className="flex items-center flex-shrink-0">
              {separator}
              <button
                onClick={() => onLevelChange(l.key)}
                className="flex items-center gap-1.5 px-2 py-1 rounded text-slate-400 hover:text-white hover:bg-slate-700 transition-colors"
              >
                <Icon className="w-4 h-4" />
                <span>{l.label}</span>
              </button>
            </div>
          );
        }

        // 2. Niveau actuel (Mis en évidence)
        if (isActive) {
          return (
            <div key={l.key} className="flex items-center flex-shrink-0">
              {separator}
              <span className="flex items-center gap-1.5 px-2 py-1 rounded bg-blue-600/20 text-blue-400 border border-blue-500/30 font-medium">
                <Icon className="w-4 h-4" />
                <span>{l.label}</span>
              </span>
            </div>
          );
        }

        // 3. Niveaux futurs (Grisés)
        return (
          <div key={l.key} className="flex items-center flex-shrink-0">
            {separator}
            <span className="flex items-center gap-1.5 px-2 py-1 text-slate-600">
              <Icon className="w-4 h-4" />
              <span>{l.label}</span>
            </span>
          </div>
        );
      })}
    </nav>
  );
}
