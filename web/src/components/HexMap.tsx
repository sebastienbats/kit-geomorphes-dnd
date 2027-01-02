'use client';

import { useState, useRef, useEffect, useMemo } from 'react';
import type { HexGrid, HexPosition, NavigationLevel } from '@/lib/types';
import { useWorldStore } from '@/lib/store';
import { getPolitique, getRegionsEnGuerre, getFichesHeraldique, getContinentData, getElevation } from '@/lib/api';
import TileTooltip from './TileTooltip';
import { HexOverlay, FRONTIER_COLORS } from './HexOverlay';
import { HydroOverlay } from './HydroOverlay';
import RegionLabels from './RegionLabels';
import WarZoneOverlay, { type WarLink } from './WarZoneOverlay';
import { useRegionCenters } from '@/hooks/useRegionCenters';

// ===========================================================================
// CONSTANTES : COULEURS ET ICÔNES PAR BIOME
// ===========================================================================

const BIOME_COLORS: Record<string, string> = {
  PL: '#8FBC8F', FO: '#2E8B57', MO: '#708090', DE: '#DEB887', MA: '#556B2F',
  EA: '#4682B4', JU: '#006400', TU: '#B0E0E6', VI: '#D2B48C', CD: '#A0522D',
  DN: '#4B0082', UD: '#191970',
};

const BIOME_ICONS: Record<string, string> = {
  PL: '🌾', FO: '🌲', MO: '⛰️', DE: '🏜️', MA: '🌿', EA: '🌊',
  JU: '🌴', TU: '❄️', VI: '🏘️', CD: '🏛️', DN: '⚔️', UD: '🕳️',
};

// ===========================================================================
// UTILITAIRES : CONVERSION DE COULEURS ET MODULATION PAR ALTITUDE
// ===========================================================================

function hexToRgb(hex: string): [number, number, number] {
  const result = /^#?([a-f\d]{2})([a-f\d]{2})([a-f\d]{2})$/i.exec(hex);
  if (!result) return [128, 128, 128];
  return [parseInt(result[1], 16), parseInt(result[2], 16), parseInt(result[3], 16)];
}

function rgbToHsl(r: number, g: number, b: number): [number, number, number] {
  r /= 255; g /= 255; b /= 255;
  const max = Math.max(r, g, b), min = Math.min(r, g, b);
  let h = 0, s = 0;
  const l = (max + min) / 2;
  if (max !== min) {
    const d = max - min;
    s = l > 0.5 ? d / (2 - max - min) : d / (max + min);
    switch (max) {
      case r: h = (g - b) / d + (g < b ? 6 : 0); break;
      case g: h = (b - r) / d + 2; break;
      case b: h = (r - g) / d + 4; break;
    }
    h /= 6;
  }
  return [h, s, l];
}

function hslToHex(h: number, s: number, l: number): string {
  const hue2rgb = (p: number, q: number, t: number) => {
    if (t < 0) t += 1;
    if (t > 1) t -= 1;
    if (t < 1/6) return p + (q - p) * 6 * t;
    if (t < 1/2) return q;
    if (t < 2/3) return p + (q - p) * (2/3 - t) * 6;
    return p;
  };
  let r, g, b;
  if (s === 0) {
    r = g = b = l;
  } else {
    const q = l < 0.5 ? l * (1 + s) : l + s - l * s;
    const p = 2 * l - q;
    r = hue2rgb(p, q, h + 1/3);
    g = hue2rgb(p, q, h);
    b = hue2rgb(p, q, h - 1/3);
  }
  const toHex = (x: number) => {
    const hex = Math.round(x * 255).toString(16);
    return hex.length === 1 ? '0' + hex : hex;
  };
  return `#${toHex(r)}${toHex(g)}${toHex(b)}`;
}

function modulateColorByElevation(hexColor: string, elevation: number): string {
  const [r, g, b] = hexToRgb(hexColor);
  const [h, s, l] = rgbToHsl(r, g, b);
  const factor = 0.65 + 0.45 * (1 - elevation);
  const newL = Math.min(1.0, Math.max(0.0, l * factor));
  return hslToHex(h, s, newL);
}

// ===========================================================================
// TYPES
// ===========================================================================

interface Props {
  grid: HexGrid;
  worldId: string;
  continentId: number;
  level: NavigationLevel;
}

// ===========================================================================
// COMPOSANT PRINCIPAL
// ===========================================================================

export default function HexMap({ grid, worldId, continentId, level }: Props) {
  const { selectedTile, selectTile } = useWorldStore();

  const [zoom, setZoom] = useState(1);
  const [pan, setPan] = useState({ x: 0, y: 0 });
  const [hovered, setHovered] = useState<HexPosition | null>(null);
  const dragging = useRef(false);
  const start = useRef({ x: 0, y: 0 });

  const [realm, setRealm] = useState<number[][] | null>(null);
  const [zonesGuerre, setZonesGuerre] = useState<[number, number, string, string][] | null>(null);
  const [regionNames, setRegionNames] = useState<Record<number, string>>({});
  const [elevation, setElevation] = useState<number[][] | null>(null);
  const [mondeDyn, setMondeDyn] = useState<any | null>(null);
  const [showBorders, setShowBorders] = useState(true);
  const [showWars, setShowWars] = useState(true);
  const [showLabels, setShowLabels] = useState(false);
  const [showHydro, setShowHydro] = useState(true);
  const [showRelief, setShowRelief] = useState(true);
  const [loadingOverlays, setLoadingOverlays] = useState(false);

  // Légende dynamique (v2.19.16)
  const [hoveredBiome, setHoveredBiome] = useState<string | null>(null);

  // Centres de régions partagés (v2.19.17)
  const regionCenters = useRegionCenters(realm, grid.width, grid.height);

  // ===========================================================================
  // CALCULS GÉOMÉTRIQUES — FLAT-TOP ODD-Q
  // ===========================================================================
  const size = 30;
  const w = 1.5 * size;
  const h = Math.sqrt(3) * size;

  const hexToPixel = useMemo(() => (x: number, y: number) => ({
    x: w * x,
    y: h * (y + 0.5 * (x % 2)),
  }), [w, h]);

  const colorCache = useMemo(() => {
    const cache = new Map<string, string>();
    return {
      get: (biome: string, elev: number): string => {
        const quantized = Math.round(elev * 20) / 20;
        const key = `${biome}_${quantized}`;
        if (!cache.has(key)) {
          cache.set(key, modulateColorByElevation(BIOME_COLORS[biome] || '#888', quantized));
        }
        return cache.get(key)!;
      },
    };
  }, []);

  // ===========================================================================
  // CHARGEMENT DES DONNÉES
  // ===========================================================================
  useEffect(() => {
    setRealm(null);
    setZonesGuerre(null);
    setRegionNames({});
    setElevation(null);
    setMondeDyn(null);
    setLoadingOverlays(true);

    Promise.all([
      getPolitique(worldId, level, continentId).catch(() => null),
      getRegionsEnGuerre(worldId, continentId).catch(() => null),
      getContinentData(worldId, continentId, 'monde_dynamique').catch(() => null),
      getFichesHeraldique(worldId, continentId).catch(() => null),
      getElevation(worldId, level, continentId).catch(() => null),
    ]).then(([politique, guerres, dynamique, heraldique, elev]) => {
      // 1. Frontières politiques
      if (
        politique?.realm &&
        Array.isArray(politique.realm) &&
        politique.realm.length === grid.height &&
        (politique.realm[0]?.length ?? 0) === grid.width
      ) {
        setRealm(politique.realm);
      } else {
        setRealm(null);
      }

      // 2. Zones de guerre (fallback)
      if (Array.isArray(guerres)) {
        setZonesGuerre(guerres);
      }

      // 3. Noms des régions
      const names: Record<number, string> = {};
      if (dynamique) {
        const regs = Array.isArray(dynamique.regions)
          ? dynamique.regions
          : typeof dynamique.regions === 'object'
          ? Object.values(dynamique.regions)
          : [];
        (regs as any[]).forEach((r: any) => {
          if (r && r.id != null && r.nom) names[r.id] = r.nom;
        });
      }
      if (Object.keys(names).length === 0 && heraldique) {
        let idx = 0;
        heraldique.royaumes?.forEach((f: any) => { names[idx++] = f.nom; });
        heraldique.duches?.forEach((f: any) => { names[idx++] = f.nom; });
        heraldique.baronnies?.forEach((f: any) => { names[idx++] = f.nom; });
      }
      setRegionNames(names);

      // 4. Conserver le monde dynamique brut (batailles + en_guerre)
      setMondeDyn(dynamique ?? null);

      // 5. Élévation
      if (elev && Array.isArray(elev.elev)) {
        setElevation(elev.elev);
      } else {
        setElevation(null);
      }
    }).finally(() => {
      setLoadingOverlays(false);
    });
  }, [worldId, continentId, level, grid.height, grid.width]);

  // ===========================================================================
  // NOUVEAU v2.19.18 : Liens de guerre fusionnés (champs RÉELS du backend)
  // ===========================================================================
  const warLinks = useMemo<WarLink[]>(() => {
    const links: WarLink[] = [];
    const seen = new Set<string>();

    const addLink = (
      a: number, b: number, active: boolean,
      nomA?: string, nomB?: string
    ) => {
      if (a === b || a == null || b == null) return;
      const key = [a, b].sort((x, y) => x - y).join('|');
      if (seen.has(key)) return;
      seen.add(key);

      const ra = regionsById[a];
      const rb = regionsById[b];

      // Fallback : capitale → centre de masse
      const posA = ra?.capital
        ? { x: ra.capital[0], y: ra.capital[1] }
        : regionCenters[a] ?? null;
      const posB = rb?.capital
        ? { x: rb.capital[0], y: rb.capital[1] }
        : regionCenters[b] ?? null;

      if (!posA || !posB) return;

      links.push({
        x1: posA.x, y1: posA.y, nom1: nomA ?? ra?.nom ?? `Région ${a}`,
        x2: posB.x, y2: posB.y, nom2: nomB ?? rb?.nom ?? `Région ${b}`,
        active,
      });
    };

    // Fallback : ancien format zonesGuerre
    if (!mondeDyn?.regions) {
      if (Array.isArray(zonesGuerre)) {
        for (const [x1, y1, nom1, nom2] of zonesGuerre) {
          const key = [nom1, nom2].sort().join('|');
          if (seen.has(key)) continue;
          seen.add(key);
          links.push({ x1, y1, nom1, x2: x1, y2: y1, nom2, active: true });
        }
      }
      return links;
    }

    // Index des régions par id (objet ou tableau selon backend)
    const regionsById: Record<number, any> = Array.isArray(mondeDyn.regions)
      ? Object.fromEntries(mondeDyn.regions.map((r: any) => [r.id, r]))
      : mondeDyn.regions;

    // 1. Guerres actives : en_guerre / guerres / wars / enemies
    for (const [idStr, r] of Object.entries(regionsById)) {
      const id = parseInt(idStr);
      const enemies: number[] =
        (r as any).en_guerre ??
        (r as any).guerres ??
        (r as any).wars ??
        (r as any).enemies ??
        (r as any).at_war_with ??
        [];
      for (const enemyId of enemies) addLink(id, enemyId, true);
    }

    // 2. Batailles récentes : champs RÉELS identifiés dans le JSON
    const annee = mondeDyn.annee ?? mondeDyn.year ?? 0;
    const batailles: any[] =
      mondeDyn.batailles ??
      mondeDyn.battles ??
      mondeDyn.combats ??
      [];

    for (const b of batailles) {
      const an = b.annee ?? b.year ?? b.an ?? 0;
      if (an < annee - 2) continue;  // Fenêtre élargie à 2 ans

      // ✅ Champs RÉELS du backend (identifiés par diagnostic)
      const att = b.region_att_id ?? b.attacker_id ?? b.att_id ?? b.att ?? null;
      const def = b.region_def_id ?? b.defender_id ?? b.def_id ?? b.def ?? null;

      if (att == null || def == null) {
        console.warn('[WarLinks] Bataille sans IDs:', b);
        continue;
      }

      // Noms explicites depuis la bataille
      const nomAtt = b.region_att_nom ?? b.attacker_name ?? undefined;
      const nomDef = b.region_def_nom ?? b.defender_name ?? undefined;

      addLink(parseInt(att), parseInt(def), false, nomAtt, nomDef);
    }

    console.log(
      `[WarLinks] ${links.length} liens générés ` +
      `(${links.filter(l => l.active).length} actifs, ` +
      `${links.filter(l => !l.active).length} récents)`
    );
    return links;
  }, [mondeDyn, zonesGuerre, regionCenters]);

  // ===========================================================================
  // GESTIONNAIRES D'ÉVÉNEMENTS SOURIS
  // ===========================================================================
  const onWheel = (e: React.WheelEvent) => {
    e.preventDefault();
    setZoom(z => Math.max(0.3, Math.min(4, z * (e.deltaY > 0 ? 0.9 : 1.1))));
  };

  const onMouseDown = (e: React.MouseEvent) => {
    dragging.current = true;
    start.current = { x: e.clientX - pan.x, y: e.clientY - pan.y };
  };

  const onMouseMove = (e: React.MouseEvent) => {
    if (dragging.current) {
      setPan({ x: e.clientX - start.current.x, y: e.clientY - start.current.y });
    }
  };

  const onMouseUp = () => {
    dragging.current = false;
  };

  const tile = hovered
    ? grid?.tiles?.[hovered.y]?.[hovered.x] ?? null
    : null;

  const hoveredAltitude = hovered && elevation
    ? (elevation[hovered.y]?.[hovered.x] ?? null)
    : null;

  const showWarsEnabled = showWars && level !== 'tactique';
  const hasTiles = grid?.tiles && grid.tiles.length > 0;

  // NOUVEAU v2.19.26 : Configuration de frontière selon le niveau fractal
  const frontierConfig = FRONTIER_COLORS[level] || FRONTIER_COLORS.continent;

  return (
    <div className="absolute inset-0 overflow-hidden bg-slate-950">
      {/* =================================================================== */}
      {/* CONTRÔLES (zoom + overlays) */}
      {/* =================================================================== */}
      <div className="absolute top-4 right-4 z-10 flex flex-col gap-2">
        <button
          onClick={() => setZoom(z => Math.min(4, z * 1.3))}
          className="bg-slate-800 hover:bg-slate-700 text-white w-10 h-10 rounded-lg border border-slate-600 shadow-lg text-lg font-bold transition-colors"
          title="Zoom +"
        >
          +
        </button>
        <button
          onClick={() => setZoom(z => Math.max(0.3, z * 0.7))}
          className="bg-slate-800 hover:bg-slate-700 text-white w-10 h-10 rounded-lg border border-slate-600 shadow-lg text-lg font-bold transition-colors"
          title="Zoom −"
        >
          −
        </button>
        <button
          onClick={() => { setZoom(1); setPan({ x: 0, y: 0 }); }}
          className="bg-slate-800 hover:bg-slate-700 text-white w-10 h-10 rounded-lg border border-slate-600 shadow-lg text-xs transition-colors"
          title="Réinitialiser la vue"
        >
          ⟲
        </button>

        <div className="h-px bg-slate-600 my-1" />

        <button
          onClick={() => setShowBorders(!showBorders)}
          className={`bg-slate-800 hover:bg-slate-700 text-white w-10 h-10 rounded-lg border shadow-lg text-xs transition-colors ${
            showBorders ? 'border-yellow-500' : 'border-slate-600'
          }`}
          title="Frontières politiques"
          style={{ borderColor: showBorders ? frontierConfig.stroke : undefined }}
        >
          🗺️
        </button>
        <button
          onClick={() => setShowWars(!showWars)}
          className={`bg-slate-800 hover:bg-slate-700 text-white w-10 h-10 rounded-lg border shadow-lg text-xs transition-colors ${
            showWars ? 'border-red-500' : 'border-slate-600'
          }`}
          title="Zones de guerre"
        >
          ⚔️
        </button>
        <button
          onClick={() => setShowLabels(!showLabels)}
          className={`bg-slate-800 hover:bg-slate-700 text-white w-10 h-10 rounded-lg border shadow-lg text-xs transition-colors ${
            showLabels ? 'border-blue-500' : 'border-slate-600'
          }`}
          title="Noms des régions"
        >
          🏷️
        </button>
        <button
          onClick={() => setShowHydro(!showHydro)}
          className={`bg-slate-800 hover:bg-slate-700 text-white w-10 h-10 rounded-lg border shadow-lg text-xs transition-colors ${
            showHydro ? 'border-cyan-500' : 'border-slate-600'
          }`}
          title="Rivières & routes"
        >
          💧
        </button>
        <button
          onClick={() => setShowRelief(!showRelief)}
          className={`bg-slate-800 hover:bg-slate-700 text-white w-10 h-10 rounded-lg border shadow-lg text-xs transition-colors ${
            showRelief ? 'border-purple-500' : 'border-slate-600'
          }`}
          title="Relief ombré (altitude)"
        >
          🏔️
        </button>
      </div>

      {/* =================================================================== */}
      {/* LÉGENDE DYNAMIQUE (apparaît au survol d'un biome) */}
      {/* =================================================================== */}
      <div
        className={`absolute bottom-4 left-4 z-10 transition-all duration-300 ease-out ${
          hoveredBiome
            ? 'opacity-100 translate-y-0'
            : 'opacity-0 translate-y-2 pointer-events-none'
        }`}
      >
        <div className="bg-slate-800/95 backdrop-blur rounded-lg p-3 border border-slate-700 shadow-lg min-w-[200px]">
          <div className="flex items-center justify-between mb-2 pb-2 border-b border-slate-700">
            <p className="text-xs font-bold text-slate-300">
              Niveau : <span className="text-blue-400">{level}</span>
            </p>
            {hoveredBiome && (
              <div className="flex items-center gap-1.5">
                <span
                  className="w-2.5 h-2.5 rounded-full border border-white/30 animate-pulse"
                  style={{ background: BIOME_COLORS[hoveredBiome] || '#888' }}
                />
                <span className="text-[10px] font-mono text-yellow-400 font-bold">
                  {hoveredBiome}
                </span>
              </div>
            )}
          </div>

          <div className="grid grid-cols-4 gap-1.5 text-xs">
            {Object.entries(BIOME_ICONS).map(([b, ic]) => {
              const isHovered = b === hoveredBiome;
              return (
                <div
                  key={b}
                  className={`flex items-center gap-1 px-1.5 py-1 rounded transition-all duration-200 ${
                    isHovered
                      ? 'bg-yellow-500/20 border border-yellow-500/60 scale-110 shadow-lg shadow-yellow-500/20'
                      : 'border border-transparent hover:border-slate-600'
                  }`}
                >
                  <div
                    className={`w-3 h-3 rounded border transition-all duration-200 ${
                      isHovered
                        ? 'border-yellow-400 shadow-sm shadow-yellow-400/50'
                        : 'border-slate-600'
                    }`}
                    style={{ background: BIOME_COLORS[b] }}
                  />
                  <span className={`text-[10px] ${isHovered ? 'text-white font-bold' : 'text-slate-400'}`}>
                    {ic}
                  </span>
                </div>
              );
            })}
          </div>

          {/* NOUVEAU v2.19.26 : Indicateur de couleur de frontière selon le niveau */}
          {showBorders && (
            <div className="mt-2 pt-2 border-t border-slate-700 flex items-center gap-2">
              <div
                className="rounded-full"
                style={{ 
                  background: frontierConfig.stroke,
                  width: '16px',
                  height: `${Math.max(3, frontierConfig.strokeWidth)}px`,
                  boxShadow: `0 0 6px ${frontierConfig.glow}`,
                }}
              />
              <span className="text-[9px] text-slate-400 font-mono">
                {frontierConfig.label}
              </span>
              <span className="text-[8px] text-slate-500 ml-auto">
                {frontierConfig.strokeWidth}px • {Math.round(frontierConfig.opacity * 100)}%
              </span>
            </div>
          )}

          <p className="text-[9px] text-slate-500 mt-2 text-center font-mono">
            Zoom : {(zoom * 100).toFixed(0)}%
          </p>
        </div>
      </div>

      {/* =================================================================== */}
      {/* INDICATEUR DE CHARGEMENT DES OVERLAYS */}
      {/* =================================================================== */}
      {loadingOverlays && realm === null && (
        <div className="absolute top-4 left-4 z-10 bg-slate-800/90 backdrop-blur rounded-lg px-3 py-2 border border-slate-700 shadow-lg text-xs text-slate-300">
          Chargement des frontières...
        </div>
      )}

      {/* =================================================================== */}
      {/* SVG CANVAS */}
      {/* =================================================================== */}
      <svg
        width="100%"
        height="100%"
        onWheel={onWheel}
        onMouseDown={onMouseDown}
        onMouseMove={onMouseMove}
        onMouseUp={onMouseUp}
        onMouseLeave={onMouseUp}
        className="cursor-grab active:cursor-grabbing select-none"
      >
        <g transform={`translate(${pan.x}, ${pan.y}) scale(${zoom})`}>
          {/* ---------------------------------------------------------------- */}
          {/* RENDU DES TUILES */}
          {/* ---------------------------------------------------------------- */}
          {hasTiles ? (
            grid.tiles.map((row, y) =>
              row?.map?.((t, x) => {
                if (!t) return null;

                const { x: px, y: py } = hexToPixel(x, y);
                const points = Array.from({ length: 6 }, (_, i) => {
                  const a = (Math.PI / 3) * i;
                  return `${px + size * Math.cos(a)},${py + size * Math.sin(a)}`;
                }).join(' ');

                const isSel = selectedTile?.x === x && selectedTile?.y === y;
                const isHov = hovered?.x === x && hovered?.y === y;

                let fillColor = BIOME_COLORS[t.fam] || '#888';
                if (showRelief && elevation) {
                  const elev = elevation[y]?.[x] ?? 0.5;
                  fillColor = colorCache.get(t.fam, elev);
                }

                return (
                  <g
                    key={`${x}-${y}`}
                    onClick={() => selectTile({ x, y })}
                    onMouseEnter={() => {
                      setHovered({ x, y });
                      setHoveredBiome(t.fam);
                    }}
                    onMouseLeave={() => {
                      setHovered(null);
                      setHoveredBiome(null);
                    }}
                    className="cursor-pointer"
                  >
                    <polygon
                      points={points}
                      fill={fillColor}
                      stroke={isSel ? '#FFD700' : isHov ? '#fff' : '#1e293b'}
                      strokeWidth={isSel ? 2.5 : isHov ? 1.5 : 0.5}
                      opacity={isHov ? 0.9 : 1}
                      className="transition-opacity"
                    />

                    {(t.fam === 'DN' || t.fam === 'UD' || t.fam === 'CD' || t.fam === 'VI') && (
                      <text
                        x={px}
                        y={py + 4}
                        textAnchor="middle"
                        fontSize={size * 0.5}
                        className="pointer-events-none select-none"
                      >
                        {BIOME_ICONS[t.fam]}
                      </text>
                    )}
                  </g>
                );
              })
            )
          ) : (
            <text
              x={400}
              y={300}
              fill="#64748b"
              fontSize={16}
              textAnchor="middle"
              className="pointer-events-none select-none"
            >
              Aucune tuile à afficher
            </text>
          )}

          {/* ---------------------------------------------------------------- */}
          {/* FRONTIÈRES POLITIQUES (NOUVEAU v2.19.26 : couleurs selon niveau) */}
          {/* ---------------------------------------------------------------- */}
          {showBorders && realm && (
            <HexOverlay
              grid={grid}
              realm={realm}
              zonesGuerre={undefined}
              hexToPixel={hexToPixel}
              hexSize={size}
              showRegionNames={false}
              regionNames={regionNames}
              frontierLevel={level}  // ← NOUVEAU v2.19.26 : couleur selon niveau fractal
            />
          )}

          {/* ---------------------------------------------------------------- */}
          {/* VECTEURS DE GUERRE FUSIONNÉS (v2.19.18 — champs réels) */}
          {/* ---------------------------------------------------------------- */}
          {showWarsEnabled && warLinks.length > 0 && (
            <WarZoneOverlay
              warLinks={warLinks}
              hexToPixel={hexToPixel}
              hexSize={size}
            />
          )}

          {/* ---------------------------------------------------------------- */}
          {/* LABELS CENTRÉS SUR LES RÉGIONS */}
          {/* ---------------------------------------------------------------- */}
          {showLabels && realm && (
            <RegionLabels
              realm={realm}
              regionNames={regionNames}
              hexToPixel={hexToPixel}
              hexSize={size}
              gridWidth={grid.width}
              gridHeight={grid.height}
              regionCenters={regionCenters}
            />
          )}

          {/* ---------------------------------------------------------------- */}
          {/* OVERLAY HYDRO */}
          {/* ---------------------------------------------------------------- */}
          {showHydro && (
            <HydroOverlay
              grid={grid}
              hexToPixel={hexToPixel}
              hexSize={size}
              showRivers={true}
              showRoutes={true}
              elevation={elevation}
            />
          )}
        </g>
      </svg>

      {/* =================================================================== */}
      {/* TOOLTIP UNIQUE AU SURVOL */}
      {/* =================================================================== */}
      {hovered && tile && (
        <TileTooltip
          tile={tile}
          pos={hovered}
          worldId={worldId}
          continentId={continentId}
          level={level}
          altitude={hoveredAltitude}
        />
      )}
    </div>
  );
}
