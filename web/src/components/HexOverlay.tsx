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
// GÉOMÉTRIE HEXAGONALE (FLAT-TOP ODD-Q — alignée sur le backend)
// ===========================================================================
// Le backend utilise flat-top odd-q :
//   - Hexagones avec pointes à gauche/droite (angles 0°, 60°, 120°...)
//   - Colonnes impaires (x%2==1) décalées vers le BAS
//   - Offsets voisins : EDGE_OFFSETS[0] pour colonnes paires, [1] pour impaires
// ===========================================================================

/**
 * Calcule les 6 sommets d'un hexagone FLAT-TOP.
 * Angle de départ 0° (droite), puis 60°, 120°, 180°, 240°, 300°.
 * Indices : 0=droite, 1=bas-droite, 2=bas-gauche, 3=gauche, 4=haut-gauche, 5=haut-droite
 */
function hexVerts(cx: number, cy: number, size: number): { x: number; y: number }[] {
  return Array.from({ length: 6 }, (_, i) => {
    const a = (Math.PI / 3) * i;  // ← 0° au lieu de -30°
    return { x: cx + size * Math.cos(a), y: cy + size * Math.sin(a) };
  });
}

/**
 * Table des 3 directions "avant" (N, NE, SE) avec les indices des 2 sommets partagés.
 * Les 3 directions inverses (S, SW, NW) sont couvertes depuis l'autre cellule,
 * ce qui évite tout doublon.
 * 
 * Basé sur EDGE_OFFSETS du backend (flat-top odd-q) :
 *   - Colonnes paires (x%2==0) : N=[0,-1], NE=[1,-1], SE=[1,0]
 *   - Colonnes impaires (x%2==1) : N=[0,-1], NE=[1,0], SE=[1,1]
 * 
 * Sommets partagés :
 *   - Edge 0 (N) : sommets 5-0
 *   - Edge 1 (NE) : sommets 0-1
 *   - Edge 2 (SE) : sommets 1-2
 */
const FORWARD_DIRS = (x: number) => {  // ← x au lieu de y
  const even = x % 2 === 0;
  return [
    { dx: 0, dy: -1, v: [5, 0] as [number, number] },            // N : sommets 5-0
    { dx: even ? 1 : 1, dy: even ? -1 : 0, v: [0, 1] as [number, number] }, // NE : sommets 0-1
    { dx: even ? 1 : 1, dy: even ? 0 : 1, v: [1, 2] as [number, number] },  // SE : sommets 1-2
  ];
};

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
// CALCUL DES FRONTIÈRES POLITIQUES (flat-top odd-q)
// ===========================================================================
function computeBorders(
  grid: HexGrid,
  realm?: number[][],
  hexToPixel?: (x: number, y: number) => { x: number; y: number },
  hexSize?: number
) {
  if (!realm || !hexToPixel || !hexSize) return null;

  const lines: JSX.Element[] = [];

  for (let y = 0; y < grid.height; y++) {
    for (let x = 0; x < grid.width; x++) {
      const rA = realm[y]?.[x];
      if (rA === undefined || rA === null || rA < 0) continue;

      const cA = hexToPixel(x, y);
      const vertsA = hexVerts(cA.x, cA.y, hexSize);

      for (const d of FORWARD_DIRS(x)) {  // ← x au lieu de y
        const nx = x + d.dx;
        const ny = y + d.dy;
        if (nx < 0 || nx >= grid.width || ny < 0 || ny >= grid.height) continue;

        const rB = realm[ny]?.[nx];
        if (rB === undefined || rB === null || rB < 0 || rB === rA) continue;

        // Les 2 sommets partagés sont connus par construction
        const [i, j] = d.v;
        lines.push(
          <line
            key={`b-${x}-${y}-${d.dx}-${d.dy}`}
            x1={vertsA[i].x}
            y1={vertsA[i].y}
            x2={vertsA[j].x}
            y2={vertsA[j].y}
            stroke="#FFD700"
            strokeWidth={2}
            strokeLinecap="round"
            opacity={0.75}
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
      if (regionId === undefined || regionId === null || regionId < 0) continue;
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
