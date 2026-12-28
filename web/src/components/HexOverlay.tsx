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
// GÉOMÉTRIE HEXAGONALE (pointy-top, même convention que HexMap)
// ===========================================================================

/**
 * Calcule les 6 sommets d'un hexagone pointy-top.
 * Convention identique à HexMap.tsx : angle de départ -π/6.
 */
function hexVerts(cx: number, cy: number, size: number): { x: number; y: number }[] {
  return Array.from({ length: 6 }, (_, i) => {
    const a = (Math.PI / 3) * i - Math.PI / 6;
    return { x: cx + size * Math.cos(a), y: cy + size * Math.sin(a) };
  });
}

/**
 * Voisins d'une cellule (offset pair-récolonne, pointy-top).
 * Même convention que HexMap.tsx.
 */
const NEIGHBORS = (y: number) => [
  { dx: 1, dy: 0 },
  { dx: -1, dy: 0 },
  { dx: 0, dy: 1 },
  { dx: 0, dy: -1 },
  { dx: 1, dy: y % 2 === 0 ? -1 : 1 },
  { dx: -1, dy: y % 2 === 0 ? -1 : 1 },
];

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
  const borders = useMemo(
    () => computeBorders(grid, realm, hexToPixel, hexSize),
    [grid, realm, hexToPixel, hexSize]
  );
  const warZones = useMemo(
    () => computeWarZones(grid, realm, zonesGuerre, hexToPixel, hexSize),
    [grid, realm, zonesGuerre, hexToPixel, hexSize]
  );
  const regionLabels = useMemo(
    () => computeRegionLabels(grid, realm, hexToPixel, regionNames),
    [grid, realm, hexToPixel, regionNames]
  );

  return (
    <g className="hex-overlay" pointerEvents="none">
      {/* Bordures politiques (sur les arêtes partagées) */}
      {borders}
      
      {/* Zones de guerre */}
      {warZones}
      
      {/* Noms des régions (optionnel) */}
      {showRegionNames && regionLabels}
    </g>
  );
}

// ===========================================================================
// CALCUL DES FRONTIÈRES POLITIQUES (FIX : arêtes partagées)
// ===========================================================================
/**
 * Dessine les frontières politiques en suivant les ARÊTES PARTAGÉES
 * entre hexagones de régions différentes (au lieu de relier les centres).
 * 
 * Algorithme :
 * 1. Pour chaque paire de cellules adjacentes de régions différentes
 * 2. Calculer les 6 sommets de chaque hexagone
 * 3. Trouver les 2 sommets communs (distance < 1.5px)
 * 4. Dessiner une ligne entre ces 2 sommets = l'arête partagée
 */
function computeBorders(
  grid: HexGrid,
  realm?: number[][],
  hexToPixel?: (x: number, y: number) => { x: number; y: number },
  hexSize?: number
) {
  if (!realm || !hexToPixel || !hexSize) return null;

  const lines: JSX.Element[] = [];
  const drawn = new Set<string>();

  for (let y = 0; y < grid.height; y++) {
    for (let x = 0; x < grid.width; x++) {
      const rA = realm[y]?.[x];
      if (rA === undefined || rA === -1) continue;

      const cA = hexToPixel(x, y);
      const vertsA = hexVerts(cA.x, cA.y, hexSize);

      for (const { dx, dy } of NEIGHBORS(y)) {
        const nx = x + dx;
        const ny = y + dy;
        if (nx < 0 || nx >= grid.width || ny < 0 || ny >= grid.height) continue;

        const rB = realm[ny]?.[nx];
        if (rB === undefined || rB === -1 || rB === rA) continue;

        // Clé canonique pour ne dessiner chaque arête qu'une fois
        const key = x < nx || (x === nx && y < ny)
          ? `${x}-${y}-${nx}-${ny}`
          : `${nx}-${ny}-${x}-${y}`;
        if (drawn.has(key)) continue;
        drawn.add(key);

        // Trouver les 2 sommets communs entre A et B = l'arête partagée
        const cB = hexToPixel(nx, ny);
        const vertsB = hexVerts(cB.x, cB.y, hexSize);
        const common: { x: number; y: number }[] = [];
        
        for (const va of vertsA) {
          for (const vb of vertsB) {
            if (Math.hypot(va.x - vb.x, va.y - vb.y) < 1.5) {
              common.push(va);
              break;
            }
          }
        }
        
        if (common.length < 2) continue;

        lines.push(
          <line
            key={`border-${key}`}
            x1={common[0].x}
            y1={common[0].y}
            x2={common[1].x}
            y2={common[1].y}
            stroke="#FFD700"
            strokeWidth={2}
            opacity={0.7}
          />
        );
      }
    }
  }

  return lines.length > 0 ? <g className="borders">{lines}</g> : null;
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
      const name = regionNames?.[regionId] || `Région ${regionId}`;

      labels.push(
        <g key={`label-${regionId}`} className="region-label">
          <rect
            x={px - 34}
            y={py - 9}
            width={68}
            height={18}
            fill="rgba(15, 23, 42, 0.85)"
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
            {name.length > 14 ? name.slice(0, 14) + '…' : name}
          </text>
        </g>
      );
    }
  }

  return labels.length > 0 ? <g>{labels}</g> : null;
}
