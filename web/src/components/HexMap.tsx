'use client';

import { useState, useRef, useEffect, useMemo } from 'react';
import type { HexGrid, HexPosition, NavigationLevel } from '@/lib/types';
import { useWorldStore } from '@/lib/store';
import { getPolitique, getRegionsEnGuerre, getFichesHeraldique, getContinentData, getElevation } from '@/lib/api';
import TileTooltip from './TileTooltip';
import { HexOverlay } from './HexOverlay';
import { HydroOverlay } from './HydroOverlay';

// ===========================================================================
// CONSTANTES : COULEURS ET ICÔNES PAR BIOME
// ===========================================================================

const BIOME_COLORS: Record<string, string> = {
  PL: '#8FBC8F', // Plaines - vert sauge
  FO: '#2E8B57', // Forêt - vert mer
  MO: '#708090', // Montagne - gris ardoise
  DE: '#DEB887', // Désert - bois clair
  MA: '#556B2F', // Marais - olive foncé
  EA: '#4682B4', // Océan - bleu acier
  JU: '#006400', // Jungle - vert foncé
  TU: '#B0E0E6', // Toundra - cyan clair
  VI: '#D2B48C', // Village - tan
  CD: '#A0522D', // Cité - brun
  DN: '#4B0082', // Donjon - indigo
  UD: '#191970', // Underdark - bleu nuit
};

const BIOME_ICONS: Record<string, string> = {
  PL: '🌾', FO: '🌲', MO: '⛰️', DE: '🏜️', MA: '🌿', EA: '🌊',
  JU: '🌴', TU: '❄️', VI: '🏘️', CD: '🏛️', DN: '⚔️', UD: '🕳️',
};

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
  // Store Zustand
  const { selectedTile, selectTile } = useWorldStore();

  // État de la vue (zoom/pan)
  const [zoom, setZoom] = useState(1);
  const [pan, setPan] = useState({ x: 0, y: 0 });
  const [hovered, setHovered] = useState<HexPosition | null>(null);
  const dragging = useRef(false);
  const start = useRef({ x: 0, y: 0 });

  // État des overlays
  const [realm, setRealm] = useState<number[][] | null>(null);
  const [zonesGuerre, setZonesGuerre] = useState<[number, number, string, string][] | null>(null);
  const [regionNames, setRegionNames] = useState<Record<number, string>>({});
  const [elevation, setElevation] = useState<number[][] | null>(null);
  const [showBorders, setShowBorders] = useState(true);
  const [showWars, setShowWars] = useState(true);
  const [showLabels, setShowLabels] = useState(false);
  const [showHydro, setShowHydro] = useState(true);
  const [loadingOverlays, setLoadingOverlays] = useState(false);

  // ===========================================================================
  // CALCULS GÉOMÉTRIQUES — FLAT-TOP ODD-Q (aligné sur le backend)
  // ===========================================================================
  const size = 30; // Rayon d'un hexagone en pixels
  const w = 1.5 * size;                // pas horizontal entre colonnes
  const h = Math.sqrt(3) * size;       // hauteur d'un hexagone flat-top

  // Conversion coordonnées hex → pixel SVG (flat-top odd-q)
  const hexToPixel = useMemo(() => (x: number, y: number) => ({
    x: w * x,
    y: h * (y + 0.5 * (x % 2)),
  }), [w, h]);

  // Dimensions totales de la grille
  const totalW = w * (grid.width - 1) + 2 * size;
  const totalH = h * grid.height + h / 2;

  // ===========================================================================
  // CHARGEMENT DES DONNÉES (politique, guerre, noms, élévation)
  // ===========================================================================

  useEffect(() => {
    setRealm(null);
    setZonesGuerre(null);
    setRegionNames({});
    setElevation(null);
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

      // 2. Zones de guerre
      if (Array.isArray(guerres)) {
        setZonesGuerre(guerres);
      }

      // 3. Noms des régions (source fiable = monde_dynamique.regions)
      const names: Record<number, string> = {};
      if (dynamique && Array.isArray(dynamique.regions)) {
        dynamique.regions.forEach((r: any) => {
          if (r && r.id != null && r.nom) {
            names[r.id] = r.nom;
          }
        });
      }
      if (Object.keys(names).length === 0 && heraldique) {
        let idx = 0;
        heraldique.royaumes?.forEach((f: any) => { names[idx++] = f.nom; });
        heraldique.duches?.forEach((f: any) => { names[idx++] = f.nom; });
        heraldique.baronnies?.forEach((f: any) => { names[idx++] = f.nom; });
      }
      setRegionNames(names);

      // 4. Élévation (matrice [y][x] ∈ [0,1])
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
      setPan({
        x: e.clientX - start.current.x,
        y: e.clientY - start.current.y,
      });
    }
  };

  const onMouseUp = () => {
    dragging.current = false;
  };

  const tile = hovered
    ? grid?.tiles?.[hovered.y]?.[hovered.x] ?? null
    : null;

  // ===========================================================================
  // RENDU
  // ===========================================================================

  const hasTiles = grid?.tiles && grid.tiles.length > 0;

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
      </div>

      {/* =================================================================== */}
      {/* LÉGENDE DES BIOMES */}
      {/* =================================================================== */}
      <div className="absolute bottom-4 left-4 z-10 bg-slate-800/90 backdrop-blur rounded-lg p-3 border border-slate-700 shadow-lg max-w-xs">
        <p className="text-xs font-bold text-slate-300 mb-2">
          Niveau : <span className="text-blue-400">{level}</span> • Zoom : {(zoom * 100).toFixed(0)}%
        </p>
        <div className="grid grid-cols-4 gap-1 text-xs">
          {Object.entries(BIOME_ICONS).map(([b, ic]) => (
            <div key={b} className="flex items-center gap-1">
              <div
                className="w-3 h-3 rounded border border-slate-600"
                style={{ background: BIOME_COLORS[b] }}
              />
              <span className="text-slate-300">{ic}</span>
            </div>
          ))}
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
          {/* RENDU DES TUILES (flat-top : angle de départ 0°) */}
          {/* ---------------------------------------------------------------- */}
          {hasTiles ? (
            grid.tiles.map((row, y) =>
              row?.map?.((t, x) => {
                if (!t) return null;

                const { x: px, y: py } = hexToPixel(x, y);
                // FLAT-TOP : sommets à 0°, 60°, 120°, 180°, 240°, 300°
                const points = Array.from({ length: 6 }, (_, i) => {
                  const a = (Math.PI / 3) * i;
                  return `${px + size * Math.cos(a)},${py + size * Math.sin(a)}`;
                }).join(' ');

                const isSel = selectedTile?.x === x && selectedTile?.y === y;
                const isHov = hovered?.x === x && hovered?.y === y;

                return (
                  <g
                    key={`${x}-${y}`}
                    onClick={() => selectTile({ x, y })}
                    onMouseEnter={() => setHovered({ x, y })}
                    onMouseLeave={() => setHovered(null)}
                    className="cursor-pointer"
                  >
                    <polygon
                      points={points}
                      fill={BIOME_COLORS[t.fam] || '#888'}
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
          {/* OVERLAY : FRONTIÈRES + GUERRES + ÉTIQUETTES */}
          {/* ---------------------------------------------------------------- */}
          {(showBorders || showWars || showLabels) && realm && (
            <HexOverlay
              grid={grid}
              realm={showBorders ? realm : undefined}
              zonesGuerre={showWars ? zonesGuerre : undefined}
              hexToPixel={hexToPixel}
              hexSize={size}
              showRegionNames={showLabels}
              regionNames={regionNames}
            />
          )}

          {/* ---------------------------------------------------------------- */}
          {/* OVERLAY HYDRO (rivières, routes) avec pondération altitude */}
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
      {/* TOOLTIP AU SURVOL */}
      {/* =================================================================== */}
      {hovered && tile && (
        <TileTooltip
          tile={tile}
          pos={hovered}
          worldId={worldId}
          continentId={continentId}
          level={level}
        />
      )}
    </div>
  );
}
