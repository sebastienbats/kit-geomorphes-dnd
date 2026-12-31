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
  /** Active l'animation de flux des rivières (défaut: true) */
  animateRivers?: boolean;
}

// ===========================================================================
// MARQUEURS (codes du backend)
// ===========================================================================
const RIVER_MARKERS = new Set(['v']);
const ROUTE_MARKERS = new Set(['r', 'c', 'k']);

// ===========================================================================
// TABLE DE VOISINS FLAT-TOP ODD-Q
// ===========================================================================
const EDGE_OFFSETS: Record<0 | 1, [number, number][]> = {
  0: [[0, -1], [1, -1], [1, 0], [0, 1], [-1, 0], [-1, -1]],
  1: [[0, -1], [1, 0], [1, 1], [0, 1], [-1, 1], [-1, 0]],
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

/** Sommets d'un hexagone flat-top (angle = i * 60°) */
function hexVerts(cx: number, cy: number, size: number): Pt[] {
  return Array.from({ length: 6 }, (_, i) => {
    const a = (Math.PI / 3) * i;
    return { x: cx + size * Math.cos(a), y: cy + size * Math.sin(a) };
  });
}

/** Arête i → indices des 2 sommets partagés : [(i+4)%6, (i+5)%6] */
function edgeToVerts(edgeIdx: number): [number, number] {
  return [(edgeIdx + 4) % 6, (edgeIdx + 5) % 6];
}

/** Milieu de l'arête edgeIdx de l'hexagone centré en `center` */
function midpointOfEdge(center: Pt, edgeIdx: number, size: number): Pt {
  const verts = hexVerts(center.x, center.y, size);
  const [v1, v2] = edgeToVerts(edgeIdx);
  return {
    x: (verts[v1].x + verts[v2].x) / 2,
    y: (verts[v1].y + verts[v2].y) / 2,
  };
}

/**
 * Calcule la largeur d'un segment de rivière selon l'altitude moyenne.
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
  const width = 1.5 + (1 - avgElev) * 2.5;
  return Math.min(4.5, Math.max(1.2, width));
}

/**
 * Calcule la durée d'animation selon l'altitude.
 */
function riverFlowDuration(
  elevation: number[][] | null | undefined,
  x1: number, y1: number,
  x2: number, y2: number
): number {
  if (!elevation) return 1.0;
  const e1 = elevation[y1]?.[x1] ?? 0.5;
  const e2 = elevation[y2]?.[x2] ?? 0.5;
  const avgElev = (e1 + e2) / 2;
  return 1.6 - avgElev * 1.2;
}

/** Catmull-Rom → path SVG */
function catmullRom(pts: Pt[]): string {
  if (pts.length === 0) return '';
  if (pts.length === 1) return `M ${pts[0].x} ${pts[0].y}`;
  if (pts.length === 2) return `M ${pts[0].x} ${pts[0].y} L ${pts[1].x} ${pts[1].y}`;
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
type Segment = {
  a: Pt; b: Pt;
  x1: number; y1: number;
  x2: number; y2: number;
  edgeIdx: number;  // Indice de l'arête partagée (0-5)
  fam1: string;     // Biome de la tuile source
  fam2: string;     // Biome de la tuile destination
};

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
          ? `${x},${y}|${nx},${ny}` : `${nx},${ny}|${x},${y}`;
        if (seen.has(canonical)) continue;
        seen.add(canonical);

        // Récupérer le biome de la tuile destination
        const destTile = grid.tiles[ny]?.[nx];
        const fam2 = (destTile && typeof destTile === 'object' && 'fam' in destTile)
          ? String((destTile as any).fam ?? '')
          : '';

        segs.push({
          a: hexToPixel(x, y),
          b: hexToPixel(nx, ny),
          x1: x, y1: y,
          x2: nx, y2: ny,
          edgeIdx: e,
          fam1: t.fam ?? '',
          fam2,
        });
      }
    }
  }
  return segs;
}

// ===========================================================================
// GRAPHE D'ADJACENCE (pour les routes)
// ===========================================================================
function buildGraph(segs: Segment[]) {
  const adj = new Map<string, string[]>();
  const pos = new Map<string, Pt>();
  const add = (p: Pt) => { const k = key(p.x, p.y); if (!pos.has(k)) pos.set(k, p); return k; };
  for (const s of segs) {
    const ka = add(s.a), kb = add(s.b);
    if (!adj.has(ka)) adj.set(ka, []);
    if (!adj.has(kb)) adj.set(kb, []);
    if (!adj.get(ka)!.includes(kb)) adj.get(ka)!.push(kb);
    if (!adj.get(kb)!.includes(ka)) adj.get(kb)!.push(ka);
  }
  return { adj, pos };
}

function extractPaths(adj: Map<string, string[]>, pos: Map<string, Pt>): Pt[][] {
  const visited = new Set<string>();
  const paths: Pt[][] = [];
  for (const start of adj.keys()) {
    if (visited.has(start)) continue;
    const comp: string[] = []; const stack = [start];
    while (stack.length) {
      const n = stack.pop()!; if (visited.has(n)) continue;
      visited.add(n); comp.push(n);
      for (const nb of adj.get(n)!) if (!visited.has(nb)) stack.push(nb);
    }
    if (!comp.every((n) => (adj.get(n)?.length ?? 0) <= 2)) continue;
    const head = comp.find((n) => (adj.get(n)?.length ?? 0) <= 1) ?? comp[0];
    const ordered: Pt[] = []; const local = new Set<string>();
    let cur: string | undefined = head;
    while (cur && !local.has(cur)) {
      local.add(cur); ordered.push(pos.get(cur)!);
      cur = adj.get(cur)?.find((n) => !local.has(n));
    }
    if (ordered.length >= 2) paths.push(ordered);
  }
  return paths;
}

// ===========================================================================
// KEYFRAMES CSS POUR L'ANIMATION DE FLUX
// ===========================================================================
const FLOW_KEYFRAMES = `
@keyframes riverFlow {
  from { stroke-dashoffset: 0; }
  to   { stroke-dashoffset: -12; }
}
`;

// ===========================================================================
// COMPOSANT PRINCIPAL
// ===========================================================================
export function HydroOverlay({
  grid, hexToPixel, hexSize,
  showRivers = true, showRoutes = true, smoothRivers = true,
  elevation = null,
  animateRivers = true,
}: HydroOverlayProps) {
  // --- RIVIÈRES ---
  // Règle : si une extrémité du segment touche un biome EA (eau),
  // le segment s'arrête au milieu de l'arête partagée (pas au centre).
  // Si les deux extrémités sont EA, ne rien dessiner.
  const river = useMemo(() => {
    if (!showRivers || !grid?.tiles?.length) return null;
    const segs = collectSegments(grid, hexToPixel, RIVER_MARKERS);
    if (!segs.length) return null;

    return (
      <g className="rivers">
        {segs.map((s, i) => {
          const w = riverWidth(elevation, s.x1, s.y1, s.x2, s.y2, hexSize);
          const duration = riverFlowDuration(elevation, s.x1, s.y1, s.x2, s.y2);

          const startsOnWater = s.fam1 === 'EA';
          const endsOnWater = s.fam2 === 'EA';

          // Si les deux extrémités sont sur l'eau → ne rien dessiner
          if (startsOnWater && endsOnWater) return null;

          // Milieu de l'arête partagée entre les deux tuiles
          const sharedEdgeMidpoint = midpointOfEdge(s.a, s.edgeIdx, hexSize);

          // Point de départ : milieu d'arête si source = EA, sinon centre
          const startPt = startsOnWater ? sharedEdgeMidpoint : s.a;
          // Point d'arrivée : milieu d'arête si destination = EA, sinon centre
          const endPt = endsOnWater ? sharedEdgeMidpoint : s.b;

          return (
            <line
              key={`rv-${i}`}
              x1={startPt.x} y1={startPt.y}
              x2={endPt.x} y2={endPt.y}
              stroke="#38bdf8"
              strokeWidth={w}
              strokeLinecap="round"
              opacity={0.92}
              strokeDasharray="8,4"
              style={animateRivers ? {
                animation: `riverFlow ${duration.toFixed(2)}s linear infinite`,
              } : undefined}
            />
          );
        })}
      </g>
    );
  }, [grid, hexToPixel, hexSize, showRivers, elevation, animateRivers]);

  // --- ROUTES ---
  // Règle : masquer tout segment touchant un biome EA (eau).
  // Les routes ne traversent pas la mer.
  const route = useMemo(() => {
    if (!showRoutes || !grid?.tiles?.length) return null;
    const allSegs = collectSegments(grid, hexToPixel, ROUTE_MARKERS);
    if (!allSegs.length) return null;

    // Filtrer : garder uniquement les segments entre tuiles terrestres
    const segs = allSegs.filter(s => s.fam1 !== 'EA' && s.fam2 !== 'EA');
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

  return (
    <>
      <style>{FLOW_KEYFRAMES}</style>
      <g className="hex-overlay" pointerEvents="none">{river}{route}</g>
    </>
  );
}
