'use client';

import { useMemo } from 'react';
import type { HexGrid } from '@/lib/types';

// ===========================================================================
// TYPES
// ===========================================================================
export interface HydroOverlayProps {
  grid: HexGrid;
  hexToPixel: (x: number, y: number) => { x: number; y: number };
  hexSize: number;
  showRivers?: boolean;
  showRoutes?: boolean;
  smoothRivers?: boolean;
  /** Matrice d'élévation [y][x] ∈ [0,1] (0 = mer, 1 = montagne) */
  elevation?: number[][] | null;
}

// ===========================================================================
// MARQUEURS (codes du backend)
// ===========================================================================
// v = rivière/chenal (traversée "v")
// r = route (traversée "r")
// c = chemin/piste (traversée "c")
// k = couloir de donjon (traversée "k")
// ===========================================================================
const RIVER_MARKERS = new Set(['v']);
const ROUTE_MARKERS = new Set(['r', 'c', 'k']);

// ===========================================================================
// TABLE DE VOISINS FLAT-TOP ODD-Q (identique à hex_utils.py EDGE_OFFSETS)
// ===========================================================================
const EDGE_OFFSETS: Record<0 | 1, [number, number][]> = {
  0: [[0, -1], [1, -1], [1, 0], [0, 1], [-1, 0], [-1, -1]],  // colonnes paires
  1: [[0, -1], [1, 0], [1, 1], [0, 1], [-1, 1], [-1, 0]],    // colonnes impaires
};

function neighborBackend(x: number, y: number, edgeIdx: number): [number, number] {
  const offsets = EDGE_OFFSETS[(x % 2 === 0 ? 0 : 1) as 0 | 1];
  const [dx, dy] = offsets[edgeIdx];
  return [x + dx, y + dy];
}

// ===========================================================================
// HELPERS GÉOMÉTRIQUES
// ===========================================================================
type Pt = { x: number; y: number };
const key = (x: number, y: number) => `${x},${y}`;

/**
 * Calcule la largeur d'un segment de rivière selon l'altitude moyenne.
 * Altitude haute (montagne, ~1.0) → trait fin (~1.5px)
 * Altitude basse (plaine/eau, ~0.0) → trait large (~4px)
 * Formule : width = 1.5 + (1 - avgElev) * 2.5
 */
function riverWidth(
  elevation: number[][] | null | undefined,
  x1: number, y1: number,
  x2: number, y2: number,
  baseSize: number
): number {
  if (!elevation) return Math.max(1.6, baseSize * 0.09);
  
  const e1 = elevation[y1]?.[x1] ?? 0.5;
  const e2 = elevation[y2]?.[x2] ?? 0.5;
  const avgElev = (e1 + e2) / 2;
  
  // Plus l'altitude est basse, plus la rivière est large
  const width = 1.5 + (1 - avgElev) * 2.5;
  return Math.min(4.5, Math.max(1.2, width));
}

/** Catmull-Rom → path SVG (courbe fluide passant par tous les points) */
function catmullRom(pts: Pt[]): string {
  if (pts.length === 0) return '';
  if (pts.length === 1) return `M ${pts[0].x} ${pts[0].y}`;
  if (pts.length === 2)
    return `M ${pts[0].x} ${pts[0].y} L ${pts[1].x} ${pts[1].y}`;
  let d = `M ${pts[0].x} ${pts[0].y}`;
  for (let i = 0; i < pts.length - 1; i++) {
    const p0 = pts[i - 1] || pts[i];
    const p1 = pts[i];
    const p2 = pts[i + 1];
    const p3 = pts[i + 2] || p2;
    const c1x = p1.x + (p2.x - p0.x) / 6;
    const c1y = p1.y + (p2.y - p0.y) / 6;
    const c2x = p2.x - (p3.x - p1.x) / 6;
    const c2y = p2.y - (p3.y - p1.y) / 6;
    d += ` C ${c1x} ${c1y}, ${c2x} ${c2y}, ${p2.x} ${p2.y}`;
  }
  return d;
}

// ===========================================================================
// EXTRACTION DES SEGMENTS MARQUÉS
// ===========================================================================
type Segment = { a: Pt; b: Pt; x1: number; y1: number; x2: number; y2: number };

function collectSegments(
  grid: HexGrid,
  hexToPixel: (x: number, y: number) => Pt,
  markers: Set<string>
): Segment[] {
  const seen = new Set<string>();
  const segs: Segment[] = [];
  for (let y = 0; y < grid.height; y++) {
    const row = grid.tiles[y];
    if (!row) continue;
    for (let x = 0; x < grid.width; x++) {
      const t = row[x];
      if (!t || !Array.isArray(t.edges)) continue;
      for (let e = 0; e < 6; e++) {
        const edge = t.edges[e];
        if (!Array.isArray(edge) || edge.length < 2) continue;
        const m = String(edge[1] ?? '').toLowerCase();
        if (!markers.has(m)) continue;
        const [nx, ny] = neighborBackend(x, y, e);
        if (nx < 0 || ny < 0 || nx >= grid.width || ny >= grid.height) continue;
        const canonical = x < nx || (x === nx && y < ny)
          ? `${x},${y}|${nx},${ny}`
          : `${nx},${ny}|${x},${y}`;
        if (seen.has(canonical)) continue;
        seen.add(canonical);
        segs.push({
          a: hexToPixel(x, y),
          b: hexToPixel(nx, ny),
          x1: x, y1: y,
          x2: nx, y2: ny,
        });
      }
    }
  }
  return segs;
}

// ===========================================================================
// GRAPHE D'ADJACENCE (tuile → voisines)
// ===========================================================================
function buildGraph(segs: Segment[]) {
  const adj = new Map<string, string[]>();
  const pos = new Map<string, Pt>();
  const add = (p: Pt) => {
    const k = key(p.x, p.y);
    if (!pos.has(k)) pos.set(k, p);
    return k;
  };
  for (const s of segs) {
    const ka = add(s.a), kb = add(s.b);
    if (!adj.has(ka)) adj.set(ka, []);
    if (!adj.has(kb)) adj.set(kb, []);
    if (!adj.get(ka)!.includes(kb)) adj.get(ka)!.push(kb);
    if (!adj.get(kb)!.includes(ka)) adj.get(kb)!.push(ka);
  }
  return { adj, pos };
}

// ===========================================================================
// EXTRACTION DES CHEMINS (composantes où tous les nœuds ont degré ≤ 2)
// ===========================================================================
function extractPaths(adj: Map<string, string[]>, pos: Map<string, Pt>): Pt[][] {
  const visited = new Set<string>();
  const paths: Pt[][] = [];
  for (const start of adj.keys()) {
    if (visited.has(start)) continue;
    const comp: string[] = [];
    const stack = [start];
    while (stack.length) {
      const n = stack.pop()!;
      if (visited.has(n)) continue;
      visited.add(n);
      comp.push(n);
      for (const nb of adj.get(n)!) if (!visited.has(nb)) stack.push(nb);
    }
    const simple = comp.every((n) => (adj.get(n)?.length ?? 0) <= 2);
    if (!simple) continue;
    const head = comp.find((n) => (adj.get(n)?.length ?? 0) <= 1) ?? comp[0];
    const ordered: Pt[] = [];
    const localSeen = new Set<string>();
    let cur: string | undefined = head;
    while (cur && !localSeen.has(cur)) {
      localSeen.add(cur);
      ordered.push(pos.get(cur)!);
      const next = adj.get(cur)?.find((n) => !localSeen.has(n));
      cur = next;
    }
    if (ordered.length >= 2) paths.push(ordered);
  }
  return paths;
}

// ===========================================================================
// COMPOSANT PRINCIPAL
// ===========================================================================
export function HydroOverlay({
  grid, hexToPixel, hexSize,
  showRivers = true, showRoutes = true, smoothRivers = true,
  elevation = null,
}: HydroOverlayProps) {
  // --- RIVIÈRES ---
  // Pour les rivières, on dessine chaque segment individuellement avec sa
  // propre largeur (pondérée par altitude) pour un effet "tapering" naturel.
  // On ne lisse pas en Catmull-Rom pour préserver la variation de largeur.
  const river = useMemo(() => {
    if (!showRivers || !grid?.tiles?.length) return null;
    const segs = collectSegments(grid, hexToPixel, RIVER_MARKERS);
    if (!segs.length) return null;
    
    return (
      <g className="rivers">
        {segs.map((s, i) => {
          const w = riverWidth(elevation, s.x1, s.y1, s.x2, s.y2, hexSize);
          return (
            <line key={`rv-${i}`}
              x1={s.a.x} y1={s.a.y} x2={s.b.x} y2={s.b.y}
              stroke="#38bdf8"
              strokeWidth={w}
              strokeLinecap="round"
              opacity={0.92} />
          );
        })}
      </g>
    );
  }, [grid, hexToPixel, hexSize, showRivers, elevation]);

  // --- ROUTES ---
  // Les routes ont une largeur uniforme, on peut donc utiliser Catmull-Rom
  // pour des chemins fluides.
  const route = useMemo(() => {
    if (!showRoutes || !grid?.tiles?.length) return null;
    const segs = collectSegments(grid, hexToPixel, ROUTE_MARKERS);
    if (!segs.length) return null;
    const { adj, pos } = buildGraph(segs);
    const paths = extractPaths(adj, pos);
    const covered = new Set<string>();
    for (const p of paths) for (const pt of p) covered.add(key(pt.x, pt.y));
    const leftovers = segs.filter(
      (s) => !covered.has(key(s.a.x, s.a.y)) || !covered.has(key(s.b.x, s.b.y))
    );
    return (
      <g className="routes">
        {paths.map((p, i) => (
          <path key={`rt-${i}`}
            d={smoothRivers ? catmullRom(p) : `M ${p.map((q) => `${q.x} ${q.y}`).join(' L ')}`}
            fill="none"
            stroke="#d97706"
            strokeWidth={Math.max(1.2, hexSize * 0.07)}
            strokeLinecap="round"
            strokeLinejoin="round"
            strokeDasharray="3,3"
            opacity={0.85} />
        ))}
        {leftovers.map((s, i) => (
          <line key={`rtl-${i}`} x1={s.a.x} y1={s.a.y} x2={s.b.x} y2={s.b.y}
            stroke="#d97706" strokeWidth={Math.max(1.2, hexSize * 0.07)}
            strokeLinecap="round" strokeDasharray="3,3" opacity={0.85} />
        ))}
      </g>
    );
  }, [grid, hexToPixel, hexSize, showRoutes, smoothRivers]);

  return <g className="hex-overlay" pointerEvents="none">{river}{route}</g>;
}
