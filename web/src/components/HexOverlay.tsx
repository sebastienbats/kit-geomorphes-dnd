'use client';

import { useMemo } from 'react';
import type { HexGrid } from '@/lib/types';

// ===========================================================================
// PALETTE DE COULEURS PAR NIVEAU FRACTAL (NOUVEAU v2.19.26)
// ===========================================================================
// Chaque niveau politique utilise une couleur, une épaisseur et une opacité
// distinctes pour une hiérarchie visuelle immédiate.
// ===========================================================================
export interface FrontierConfig {
  stroke: string;
  strokeWidth: number;
  opacity: number;
  glow: string;
  label: string;
}

export const FRONTIER_COLORS: Record<string, FrontierConfig> = {
  continent: {
    stroke: '#FFD700',            // Or
    strokeWidth: 3,
    opacity: 0.95,
    glow: 'rgba(255, 215, 0, 0.35)',
    label: 'Frontières de royaumes',
  },
  royaume: {
    stroke: '#DC2626',            // Rouge
    strokeWidth: 2.5,
    opacity: 0.90,
    glow: 'rgba(220, 38, 38, 0.25)',
    label: 'Frontières de duchés',
  },
  duche: {
    stroke: '#2563EB',            // Bleu
    strokeWidth: 2,
    opacity: 0.85,
    glow: 'rgba(37, 99, 235, 0.20)',
    label: 'Frontières de baronnies',
  },
  tactique: {
    stroke: '#7C3AED',            // Violet
    strokeWidth: 1.5,
    opacity: 0.80,
    glow: 'rgba(124, 58, 237, 0.15)',
    label: 'Frontières tactiques',
  },
};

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
  
  /** NOUVEAU v2.19.26 : Niveau fractal pour personnaliser les couleurs */
  frontierLevel?: 'continent' | 'royaume' | 'duche' | 'tactique';
}

// ===========================================================================
// GÉOMÉTRIE FLAT-TOP ODD-Q (identique à hex_utils.py)
// ===========================================================================
// Le backend utilise flat-top odd-q :
//   - Hexagones avec pointes à gauche/droite (angles 0°, 60°, 120°...)
//   - Colonnes impaires (x%2==1) décalées vers le BAS
//   - Offsets voisins : EDGE_OFFSETS[0] pour colonnes paires, [1] pour impaires
//
// Sommets (angle = i*60°, i=0..5) :
//   0=droite(E)  1=bas-droite(SE)  2=bas-gauche(SW)
//   3=gauche(W)  4=haut-gauche(NW)  5=haut-droite(NE)
//
// Arêtes du backend (EDGE_ANGLE_DEG = [270,330,30,90,150,210]) :
//   edge 0=N   → sommets [4,5]  (NW→NE)
//   edge 1=NE  → sommets [5,0]  (NE→E)
//   edge 2=SE  → sommets [0,1]  (E→SE)
//   edge 3=S   → sommets [1,2]  (SE→SW)
//   edge 4=SW  → sommets [2,3]  (SW→W)
//   edge 5=NW  → sommets [3,4]  (W→NW)
//
// Formule générale : arête i → sommets [(i+4)%6, (i+5)%6]
// ===========================================================================

/**
 * Calcule les 6 sommets d'un hexagone FLAT-TOP.
 * Angle de départ 0° (droite), puis 60°, 120°, 180°, 240°, 300°.
 */
function hexVerts(cx: number, cy: number, size: number): { x: number; y: number }[] {
  return Array.from({ length: 6 }, (_, i) => {
    const a = (Math.PI / 3) * i;
    return { x: cx + size * Math.cos(a), y: cy + size * Math.sin(a) };
  });
}

/**
 * Arête i → sommets [(i+4)%6, (i+5)%6]
 * Utilisée pour dessiner l'arête entre deux cellules voisines.
 */
function edgeToVerts(edgeIdx: number): [number, number] {
  return [(edgeIdx + 4) % 6, (edgeIdx + 5) % 6];
}

/**
 * Offsets voisins FLAT-TOP ODD-Q (identiques à hex_utils.py EDGE_OFFSETS).
 * edge 0=N, 1=NE, 2=SE, 3=S, 4=SW, 5=NW
 */
const EDGE_OFFSETS: Record<0 | 1, [number, number][]> = {
  0: [[0, -1], [1, -1], [1, 0], [0, 1], [-1, 0], [-1, -1]],  // colonnes paires
  1: [[0, -1], [1, 0], [1, 1], [0, 1], [-1, 1], [-1, 0]],    // colonnes impaires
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
  frontierLevel = 'continent',  // NOUVEAU v2.19.26 : défaut = continent
}: HexOverlayProps) {
  // Récupérer la configuration de couleur selon le niveau fractal
  const config = FRONTIER_COLORS[frontierLevel] || FRONTIER_COLORS.continent;

  const borders = useMemo(
    () => computeBorders(grid, realm, hexToPixel, hexSize, config),
    [grid, realm, hexToPixel, hexSize, frontierLevel]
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
      {borders}
      {warZones}
      {showRegionNames && regionLabels}
    </g>
  );
}

// ===========================================================================
// CALCUL DES FRONTIÈRES POLITIQUES (NOUVEAU v2.19.26 : couleurs dynamiques)
// Logique identique à hex_utils.get_borders() :
//   - Parcours TOUTES les cellules et TOUTES les 6 arêtes
//   - Clé canonique pour éviter les doublons (chaque arête dessinée 1 fois)
//   - Utilise EDGE_OFFSETS pour trouver le voisin
//   - Utilise edgeToVerts pour placer les sommets
//   - NOUVEAU : couleur/épaisseur/opacité selon frontierLevel
// ===========================================================================
function computeBorders(
  grid: HexGrid,
  realm?: number[][],
  hexToPixel?: (x: number, y: number) => { x: number; y: number },
  hexSize?: number,
  config?: FrontierConfig
) {
  if (!realm || !hexToPixel || !hexSize) return null;

  // Fallback sur la config continent si non fournie
  const cfg = config || FRONTIER_COLORS.continent;

  const glowLines: JSX.Element[] = [];
  const borderLines: JSX.Element[] = [];
  const seen = new Set<string>(); // Clé canonique pour éviter les doublons

  for (let y = 0; y < grid.height; y++) {
    for (let x = 0; x < grid.width; x++) {
      const rA = realm[y]?.[x];
      if (rA === undefined || rA === null || rA < 0) continue;

      const offsets = EDGE_OFFSETS[(x % 2 === 0 ? 0 : 1) as 0 | 1];

      for (let edgeIdx = 0; edgeIdx < 6; edgeIdx++) {
        const [dx, dy] = offsets[edgeIdx];
        const nx = x + dx;
        const ny = y + dy;

        if (nx < 0 || nx >= grid.width || ny < 0 || ny >= grid.height) continue;

        const rB = realm[ny]?.[nx];
        if (rB === undefined || rB === null || rB < 0 || rB === rA) continue;

        // Clé canonique : toujours (min, max) pour éviter les doublons
        const keyA = `${x},${y}`;
        const keyB = `${nx},${ny}`;
        const canonical = keyA < keyB ? `${keyA}|${keyB}` : `${keyB}|${keyA}`;

        if (seen.has(canonical)) continue;
        seen.add(canonical);

        // Dessiner l'arête entre les sommets correspondants
        const cA = hexToPixel(x, y);
        const vertsA = hexVerts(cA.x, cA.y, hexSize);
        const [i, j] = edgeToVerts(edgeIdx);

        // NOUVEAU v2.19.26 : Glow subtil derrière chaque frontière
        glowLines.push(
          <line
            key={`g-${canonical}`}
            x1={vertsA[i].x}
            y1={vertsA[i].y}
            x2={vertsA[j].x}
            y2={vertsA[j].y}
            stroke={cfg.glow}
            strokeWidth={cfg.strokeWidth + 3}
            strokeLinecap="round"
            opacity={0.6}
          />
        );

        // Frontière principale avec couleur du niveau
        borderLines.push(
          <line
            key={`b-${canonical}`}
            x1={vertsA[i].x}
            y1={vertsA[i].y}
            x2={vertsA[j].x}
            y2={vertsA[j].y}
            stroke={cfg.stroke}
            strokeWidth={cfg.strokeWidth}
            strokeLinecap="round"
            opacity={cfg.opacity}
          />
        );
      }
    }
  }

  if (glowLines.length === 0 && borderLines.length === 0) return null;

  return (
    <g className="borders">
      {/* Glow rendu en premier (derrière) */}
      {glowLines.length > 0 && <g>{glowLines}</g>}
      {/* Frontières principales par-dessus */}
      {borderLines.length > 0 && <g>{borderLines}</g>}
    </g>
  );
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
        <line x1={pos1.x} y1={pos1.y} x2={pos2.x} y2={pos2.y}
          stroke="#FF0000" strokeWidth={3} opacity={0.7} strokeDasharray="8,4" />
        <line x1={pos1.x} y1={pos1.y} x2={pos2.x} y2={pos2.y}
          stroke="#FF0000" strokeWidth={8} opacity={0.15} />
        <text x={midX} y={midY} textAnchor="middle" dominantBaseline="middle"
          fontSize={hexSize * 0.8} className="war-icon">⚔️</text>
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
          <rect x={px - 34} y={py - 9} width={68} height={18}
            fill="rgba(15, 23, 42, 0.85)" rx={4} />
          <text x={px} y={py + 4} textAnchor="middle" fontSize={11}
            fill="#FFD700" fontWeight="bold" className="pointer-events-none select-none">
            {name.length > 14 ? name.slice(0, 14) + '…' : name}
          </text>
        </g>
      );
    }
  }

  return labels.length > 0 ? <g>{labels}</g> : null;
}
