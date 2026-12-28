'use client';

import Link from 'next/link';
import type { NavigationLevel } from '@/lib/types';

interface BreadcrumbProps {
  level: NavigationLevel;
  worldId: string | null;
  worldName?: string;
  continentId: number | null;
  regionId: number | null;
  regionName?: string;
}

const LEVELS: { key: NavigationLevel; label: string; icon: string }[] = [
  { key: 'monde', label: 'Monde', icon: '🌍' },
  { key: 'continent', label: 'Continent', icon: '🗺️' },
  { key: 'royaume', label: 'Royaume', icon: '👑' },
  { key: 'duche', label: 'Duché', icon: '🏰' },
  { key: 'tactique', label: 'Tactique', icon: '⚔️' },
  { key: 'interieur', label: 'Intérieur', icon: '🚪' },
];

export function Breadcrumb({ level, worldId, worldName, continentId, regionId, regionName }: BreadcrumbProps) {
  const currentIndex = LEVELS.findIndex(l => l.key === level);

  return (
    <nav className="flex items-center space-x-2 text-sm bg-slate-800 px-4 py-2 rounded-lg">
      {LEVELS.map((l, idx) => {
        const isActive = idx === currentIndex;
        const isPast = idx < currentIndex;
        const isFuture = idx > currentIndex;

        let href = '#';
        let label = l.label;

        if (idx === 0 && worldId) {
          href = `/worlds/${worldId}`;
          label = worldName || l.label;
        } else if (idx === 1 && worldId && continentId !== null) {
          href = `/worlds/${worldId}?cid=${continentId}`;
        } else if (idx === 2 && worldId && regionId !== null) {
          href = `/worlds/${worldId}?cid=${continentId}&rid=${regionId}`;
          label = regionName || l.label;
        }

        return (
          <div key={l.key} className="flex items-center">
            {idx > 0 && <span className="mx-2 text-slate-600">/</span>}
            
            {isPast || isActive ? (
              <Link
                href={href}
                className={`flex items-center space-x-1 px-2 py-1 rounded transition-colors ${
                  isActive
                    ? 'bg-blue-600 text-white'
                    : 'text-slate-400 hover:text-white hover:bg-slate-700'
                }`}
              >
                <span>{l.icon}</span>
                <span>{label}</span>
              </Link>
            ) : (
              <span className="flex items-center space-x-1 px-2 py-1 text-slate-600">
                <span>{l.icon}</span>
                <span>{label}</span>
              </span>
            )}
          </div>
        );
      })}
    </nav>
  );
}
