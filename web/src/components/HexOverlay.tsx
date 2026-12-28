'use client';

import { useMemo } from 'react';
import type { HexGrid } from '@/lib/types';

// ===========================================================================
// TYPES
// ===========================================================================
export interface HexOverlayProps {
  /** Grille hexagonale (pour connaître width/height) */
  grid: HexGrid;
  
  /** Carte des régions : realm[y][x] = regionId (-1 = hors région) */
  realm?: number[][];
  
  /** Zones de guerre : [[r1, r2, nom1, nom2], ...] */
  zonesGuerre?: [number, number, string, string][];
  
  /** Fonction de conversion coordonnées hex → pixel SVG */
  hexToPixel: (x: number, y: number) => { x: number; y: number };
  
  /** Rayon d'un hexagone (pour calculer la taille du texte) */
  hexSize: number;
  
  /** Afficher les noms des régions au centre (optionnel) */
  showRegionNames?: boolean;
  
  /** Noms des régions pour l'affichage (regionId → nom) */
  regionNames?: Record<number, string>;
}

// ===========================================================================
// COMPOSANT PRINCIPAL
// ===========================================================================
export function HexOverlay({
  grid,
  realm,
  zonesGuerre,
  hexToPixel,
  hexSize,
  showRegionNames = false,
  regionNames = {},
}: HexOverlayProps) {
  // Mémoïsation pour éviter les recalculs inutiles
  const borders = useMemo(() => computeBorders(grid, realm, hexToPixel), [grid, realm, hexToPixel]);
  const warZones = useMemo(() => computeWarZones(grid, realm, zonesGuerre, hexToPixel, hexSize), [grid, realm, zonesGuerre, hexToPixel, hexSize]);
  const regionLabels = useMemo(() => computeRegionLabels(grid, realm, hexToPixel, regionNames), [grid, realm, hexToPixel, regionNames]);

  return (
    <g className="hex-overlay" pointerEvents="none">
      {/* Bordures politiques */}
      {borders}
      
      {/* Zones de guerre */}
      {warZones}
      
      {/* Noms des régions (optionnel) */}
      {showRegionNames && regionLabels}
    </g>
  );
}

// ===========================================================================
// CALCUL DES FRONTIÈRES POLITIQUES
// ===========================================================================
function computeBorders(
  grid: HexGrid,
  realm?: number[][],
  hexToPixel?: (x: number, y: number) => { x: number; y: number }
) {
  if (!realm || !hexToPixel) return null;

  const borders: JSX.Element[] = [];
  const drawn = new Set<string>();

  for (let y = 0; y < grid.height; y++) {
    for (let x = 0; x < grid.width; x++) {
      const currentRegion = realm[y]?.[x];
      if (currentRegion === undefined || currentRegion === -1) continue;

      const { x: px, y: py } = hexToPixel(x, y);

      // Voisins à tester (uniquement droite, bas, bas-droite pour éviter les doublons)
      const neighbors = [
        { dx: 1, dy: 0 },
        { dx: 0, dy: 1 },
        { dx: 1, dy: y % 2 === 0 ? -1 : 1 },
      ];

      for (const { dx, dy } of neighbors) {
        const nx = x + dx;
        const ny = y + dy;
        if (nx < 0 || nx >= grid.width || ny < 0 || ny >= grid.height) continue;

        const neighborRegion = realm[ny]?.[nx];
        if (neighborRegion === undefined || neighborRegion === -1) continue;
        if (neighborRegion === currentRegion) continue;

        // Clé unique pour éviter les doublons
        const key = `${Math.min(x, nx)}-${Math.min(y, ny)}-${Math.max(x, nx)}-${Math.max(y, ny)}`;
        if (drawn.has(key)) continue;
        drawn.add(key);

        const { x: npx, y: npy } = hexToPixel(nx, ny);
        borders.push(
          <line
            key={`border-${key}`}
            x1={px}
            y1={py}
            x2={npx}
            y2={npy}
            stroke="#FFD700"
            strokeWidth={1.5}
            strokeDasharray="4,4"
            opacity={0.5}
          />
        );
      }
    }
  }

  return borders.length > 0 ? <g className="borders">{borders}</g> : null;
}

// ===========================================================================
// CALCUL DES ZONES DE GUERRE
// ===========================================================================
function computeWarZones(
  grid: HexGrid,
  realm?: number[][],
  zonesGuerre?: [number, number, string, string][],
  hexToPixel?: (x: number, y: number) => { x: number; y: number },
  hexSize?: number
) {
  if (!realm || !zonesGuerre || !hexToPixel || !hexSize) return null;

  return zonesGuerre.map(([r1, r2, n1, n2], idx) => {
    let pos1: { x: number; y: number } | null = null;
    let pos2: { x: number; y: number } | null = null;

    // Trouver une tuile représentative pour chaque région
    for (let y = 0; y < grid.height && (!pos1 || !pos2); y++) {
      for (let x = 0; x < grid.width && (!pos1 || !pos2); x++) {
        const region = realm[y]?.[x];
        if (region === r1 && !pos1) pos1 = hexToPixel(x, y);
        if (region === r2 && !pos2) pos2 = hexToPixel(x, y);
      }
    }

    if (!pos1 || !pos2) return null;

    const midX = (pos1.x + pos2.x) / 2;
    const midY = (pos1.y + pos2.y) / 2;

    return (
      <g key={`war-${idx}`} className="war-zone">
        {/* Ligne de conflit */}
        <line
          x1={pos1.x}
          y1={pos1.y}
          x2={pos2.x}
          y2={pos2.y}
          stroke="#FF0000"
          strokeWidth={3}
          opacity={0.7}
          strokeDasharray="8,4"
        />
        
        {/* Halo rouge autour de la ligne */}
        <line
          x1={pos1.x}
          y1={pos1.y}
          x2={pos2.x}
          y2={pos2.y}
          stroke="#FF0000"
          strokeWidth={8}
          opacity={0.15}
        />
        
        {/* Icône de combat au milieu */}
        <text
          x={midX}
          y={midY}
          textAnchor="middle"
          dominantBaseline="middle"
          fontSize={hexSize * 0.8}
          className="war-icon"
        >
          ⚔️
        </text>
        
        {/* Tooltip avec les noms des régions */}
        <title>{`${n1} ⚔️ ${n2}`}</title>
      </g>
    );
  });
}

// ===========================================================================
// CALCUL DES NOMS DE RÉGIONS (optionnel)
// ===========================================================================
function computeRegionLabels(
  grid: HexGrid,
  realm?: number[][],
  hexToPixel?: (x: number, y: number) => { x: number; y: number },
  regionNames?: Record<number, string>
) {
  if (!realm || !hexToPixel) return null;

  const labels: JSX.Element[] = [];
  const drawn = new Set<number>();

  for (let y = 0; y < grid.height; y++) {
    for (let x = 0; x < grid.width; x++) {
      const regionId = realm[y]?.[x];
      if (regionId === undefined || regionId === -1) continue;
      if (drawn.has(regionId)) continue;
      drawn.add(regionId);

      const { x: px, y: py } = hexToPixel(x, y);
      const name = regionNames[regionId] || `Région ${regionId}`;

      labels.push(
        <g key={`label-${regionId}`} className="region-label">
          <rect
            x={px - 30}
            y={py - 10}
            width={60}
            height={20}
            fill="rgba(15, 23, 42, 0.8)"
            rx={4}
          />
          <text
            x={px}
            y={py + 4}
            textAnchor="middle"
            fontSize={11}
            fill="#FFD700"
            fontWeight="bold"
            className="pointer-events-none select-none"
          >
            {name.length > 12 ? name.slice(0, 12) + '…' : name}
          </text>
        </g>
      );
    }
  }

  return labels.length > 0 ? <g>{labels}</g> : null;
}

// ===========================================================================
// STYLES CSS (à ajouter dans globals.css)
// ===========================================================================
/*
.hex-overlay {
  pointer-events: none;
}

.war-zone {
  animation: pulse-war 2s ease-in-out infinite;
}

@keyframes pulse-war {
  0%, 100% { opacity: 0.7; }
  50% { opacity: 1; }
}

.war-icon {
  filter: drop-shadow(0 0 4px rgba(255, 0, 0, 0.8));
}

.region-label text {
  text-shadow: 1px 1px 2px rgba(0, 0, 0, 0.8);
}
*/
