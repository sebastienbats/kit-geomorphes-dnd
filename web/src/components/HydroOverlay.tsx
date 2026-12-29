'use client';

import { useMemo } from 'react';
import type { HexGrid } from '@/lib/types';

export interface HydroOverlayProps {
  grid: HexGrid;
  hexToPixel: (x: number, y: number) => { x: number; y: number };
  hexSize: number;
  showRivers?: boolean;
  showRoutes?: boolean;
}

// Sommets 0..5 (angle = i*60° - 30°), convention HexMap.tsx.
function hexVerts(cx: number, cy: number, size: number) {
  return Array.from({ length: 6 }, (_, i) => {
    const a = (Math.PI / 3) * i - Math.PI / 6;
    return { x: cx + size * Math.cos(a), y: cy + size * Math.sin(a) };
  });
}

// 3 directions "avant" → index d'edge de la tuile courante.
const FORWARD_EDGES = (y: number) => {
  const even = y % 2 === 0;
  return [
    { edge: 0, dx: 1,  dy: 0 },
    { edge: 1, dx: even ? 0 : 1,  dy: 1 },
    { edge: 2, dx: even ? -1 : 0, dy: 1 },
  ];
};

// Styles par marqueur d'arête (codes réels du backend)
const MARKER_STYLE: Record<string, { color: string; width: number; type: 'river' | 'route' | 'bridge' }> = {
  c:   { color: '#38bdf8', width: 2.5, type: 'river' },    // cours d'eau (rivière)
  r:   { color: '#0ea5e9', width: 2.0, type: 'river' },     // rivière (variante)
  v:   { color: '#d97706', width: 2.0, type: 'route' },     // voie (route)
  k:   { color: '#a78bfa', width: 2.5, type: 'bridge' },    // pont/gué
};
const FALLBACK = { color: '#22d3ee', width: 2.0, type: 'river' as const };

function styleFor(marker: string) {
  const k = String(marker).toLowerCase();
  return MARKER_STYLE[k] || FALLBACK;
}

export function HydroOverlay({ 
  grid, 
  hexToPixel, 
  hexSize, 
  showRivers = true, 
  showRoutes = true 
}: HydroOverlayProps) {
  const lines = useMemo(() => {
    if (!grid?.tiles?.length) return null;
    const out: JSX.Element[] = [];

    for (let y = 0; y < grid.height; y++) {
      const row = grid.tiles[y];
      if (!row) continue;
      for (let x = 0; x < grid.width; x++) {
        const t = row[x];
        if (!t || !Array.isArray(t.edges)) continue;

        const c = hexToPixel(x, y);
        const verts = hexVerts(c.x, c.y, hexSize);

        for (const { edge, dx, dy } of FORWARD_EDGES(y)) {
          const e = t.edges[edge];
          if (!Array.isArray(e) || e.length < 2) continue;
          const marker = e[1];
          if (marker == null || marker === '') continue;

          const style = styleFor(marker);
          
          // Filtres rivière/route
          if (!showRivers && style.type === 'river') continue;
          if (!showRoutes && style.type === 'route') continue;
          if (!showRoutes && style.type === 'bridge') continue; // pont = route

          const a = verts[edge];
          const b = verts[(edge + 1) % 6];

          out.push(
            <line
              key={`h-${x}-${y}-${edge}`}
              x1={a.x} y1={a.y} x2={b.x} y2={b.y}
              stroke={style.color}
              strokeWidth={style.width}
              strokeLinecap="round"
              opacity={0.9}
            />
          );
        }
      }
    }
    return out.length > 0 ? <g className="hydro">{out}</g> : null;
  }, [grid, hexToPixel, hexSize, showRivers, showRoutes]);

  return <g className="hex-overlay" pointerEvents="none">{lines}</g>;
}
