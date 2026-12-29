'use client';

import { Globe, Map, Crown, Castle, Swords } from 'lucide-react';
import type { NavigationLevel } from '@/lib/types';

// ===========================================================================
// TYPES
// ===========================================================================

interface BreadcrumbProps {
  level: NavigationLevel;
  worldId: string;
  worldName?: string;
  continentId: number;
  onLevelChange: (level: NavigationLevel) => void;
}

// ===========================================================================
// ÉCHELLES DE NAVIGATION (ordre hiérarchique)
// ===========================================================================
// 'monde' est la racine cliquable qui ouvre la galerie WorldView.
// Les 4 autres niveaux sont les échelles fractales classiques.
// FIX v2.19.6 : toutes les échelles sont TOUJOURS cliquables (navigation
// libre monde↔tactique), seul le niveau actif est mis en évidence.
// ===========================================================================

const LEVELS: { key: NavigationLevel; label: string; icon: any }[] = [
  { key: 'monde',     label: 'Monde',     icon: Globe },
  { key: 'continent', label: 'Continent', icon: Map },
  { key: 'royaume',   label: 'Royaume',   icon: Crown },
  { key: 'duche',     label: 'Duché',     icon: Castle },
  { key: 'tactique',  label: 'Tactique',  icon: Swords },
];

// ===========================================================================
// COMPOSANT PRINCIPAL
// ===========================================================================

export default function Breadcrumb({
  level,
  worldId,
  worldName,
  continentId,
  onLevelChange,
}: BreadcrumbProps) {
  const currentIndex = LEVELS.findIndex((l) => l.key === level);

  return (
    <nav className="flex items-center gap-2 text-sm bg-slate-800/50 border border-slate-700 rounded-lg px-4 py-2 overflow-x-auto shadow-sm">
      {LEVELS.map((l, idx) => {
        const Icon = l.icon;
        const isActive = idx === currentIndex;

        // Séparateur entre niveaux (pas avant le premier)
        const separator = idx > 0 ? (
          <span className="text-slate-600 mx-1 select-none">/</span>
        ) : null;

        // Étiquette : pour "Monde" on affiche le nom du monde, sinon le label
        const label = idx === 0 ? (worldName || 'Monde') : l.label;

        // FIX v2.19.6 : toutes les échelles fractales sont TOUJOURS cliquables.
        // Dans une navigation zoom monde↔tactique, on peut monter ET descendre
        // librement. On ne grise plus les "niveaux futurs".
        return (
          <div key={l.key} className="flex items-center flex-shrink-0">
            {separator}
            <button
              onClick={() => onLevelChange(l.key)}
              className={`flex items-center gap-1.5 px-2 py-1 rounded transition-colors ${
                isActive
                  ? 'bg-blue-600/20 text-blue-400 border border-blue-500/30 font-medium'
                  : 'text-slate-400 hover:text-white hover:bg-slate-700'
              }`}
              title={
                l.key === 'monde'
                  ? 'Vue d’ensemble des continents'
                  : `Aller à l’échelle ${l.label}`
              }
            >
              <Icon className="w-4 h-4" />
              <span className="truncate max-w-[120px]">{label}</span>
            </button>
          </div>
        );
      })}
    </nav>
  );
}
