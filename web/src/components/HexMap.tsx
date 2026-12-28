'use client';

import { useState, useRef } from 'react';
import type { HexGrid, HexPosition, NavigationLevel } from '@/lib/types';
import { useWorldStore } from '@/lib/store';
import TileTooltip from './TileTooltip';

const BIOME_COLORS: Record<string, string> = {
  PL: '#8FBC8F', FO: '#2E8B57', MO: '#708090', DE: '#DEB887', MA: '#556B2F',
  EA: '#4682B4', JU: '#006400', TU: '#B0E0E6', VI: '#D2B48C', CD: '#A0522D',
  DN: '#4B0082', UD: '#191970',
};

const BIOME_ICONS: Record<string, string> = {
  PL: '🌾', FO: '🌲', MO: '⛰️', DE: '🏜️', MA: '🌿', EA: '🌊',
  JU: '🌴', TU: '❄️', VI: '🏘️', CD: '🏛️', DN: '⚔️', UD: '🕳️',
};

interface Props {
  grid: HexGrid;
  worldId: string;
  continentId: number;
  level: NavigationLevel;
}

export default function HexMap({ grid, worldId, continentId, level }: Props) {
  const { selectedTile, selectTile } = useWorldStore();
  const [zoom, setZoom] = useState(1);
  const [pan, setPan] = useState({ x: 0, y: 0 });
  const [hovered, setHovered] = useState<HexPosition | null>(null);
  const dragging = useRef(false);
  const start = useRef({ x: 0, y: 0 });

  const size = 30;
  const w = Math.sqrt(3) * size;
  const h = 2 * size;

  const hexToPixel = (x: number, y: number) => ({
    x: w * (x + 0.5 * (y % 2)),
    y: h * 0.75 * y,
  });

  const totalW = grid.width * w + w / 2;
  const totalH = h * 0.75 * (grid.height - 1) + h;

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

  const onMouseUp = () => { dragging.current = false; };

  const tile = hovered ? grid.tiles[hovered.y]?.[hovered.x] : null;

  return (
    <div className="absolute inset-0 overflow-hidden bg-slate-950">
      {/* Contrôles */}
      <div className="absolute top-4 right-4 z-10 flex flex-col gap-2">
        <button onClick={() => setZoom(z => Math.min(4, z * 1.3))}
          className="bg-slate-800 hover:bg-slate-700 text-white w-10 h-10 rounded-lg border border-slate-600 shadow-lg">+</button>
        <button onClick={() => setZoom(z => Math.max(0.3, z * 0.7))}
          className="bg-slate-800 hover:bg-slate-700 text-white w-10 h-10 rounded-lg border border-slate-600 shadow-lg">−</button>
        <button onClick={() => { setZoom(1); setPan({ x: 0, y: 0 }); }}
          className="bg-slate-800 hover:bg-slate-700 text-white w-10 h-10 rounded-lg border border-slate-600 shadow-lg text-xs">⟲</button>
      </div>

      {/* Légende */}
      <div className="absolute bottom-4 left-4 z-10 bg-slate-800/90 backdrop-blur rounded-lg p-3 border border-slate-700 shadow-lg max-w-xs">
        <p className="text-xs font-bold text-slate-300 mb-2">Niveaux de zoom: {level}</p>
        <div className="grid grid-cols-4 gap-1 text-xs">
          {Object.entries(BIOME_ICONS).map(([b, ic]) => (
            <div key={b} className="flex items-center gap-1">
              <div className="w-3 h-3 rounded" style={{ background: BIOME_COLORS[b] }} />
              <span className="text-slate-300">{ic}</span>
            </div>
          ))}
        </div>
      </div>

      {/* SVG */}
      <svg
        width="100%" height="100%"
        onWheel={onWheel} onMouseDown={onMouseDown} onMouseMove={onMouseMove}
        onMouseUp={onMouseUp} onMouseLeave={onMouseUp}
        className="cursor-grab active:cursor-grabbing select-none"
      >
        <g transform={`translate(${pan.x}, ${pan.y}) scale(${zoom})`}>
          {grid.tiles.map((row, y) =>
            row.map((t, x) => {
              const { x: px, y: py } = hexToPixel(x, y);
              const points = Array.from({ length: 6 }, (_, i) => {
                const a = (Math.PI / 3) * i - Math.PI / 6;
                return `${px + size * Math.cos(a)},${py + size * Math.sin(a)}`;
              }).join(' ');
              const isSel = selectedTile?.x === x && selectedTile?.y === y;
              const isHov = hovered?.x === x && hovered?.y === y;
              return (
                <g key={`${x}-${y}`}
                  onClick={() => selectTile({ x, y })}
                  onMouseEnter={() => setHovered({ x, y })}
                  onMouseLeave={() => setHovered(null)}
                  className="cursor-pointer">
                  <polygon points={points}
                    fill={BIOME_COLORS[t.fam] || '#888'}
                    stroke={isSel ? '#FFD700' : isHov ? '#fff' : '#1e293b'}
                    strokeWidth={isSel ? 2.5 : isHov ? 1.5 : 0.5}
                    opacity={isHov ? 0.9 : 1}
                    className="transition-opacity" />
                  {(t.fam === 'DN' || t.fam === 'UD' || t.fam === 'CD' || t.fam === 'VI') && (
                    <text x={px} y={py + 4} textAnchor="middle" fontSize={size * 0.5} className="pointer-events-none">
                      {BIOME_ICONS[t.fam]}
                    </text>
                  )}
                </g>
              );
            })
          )}
        </g>
      </svg>

      {/* Tooltip */}
      {hovered && tile && (
        <TileTooltip tile={tile} pos={hovered} worldId={worldId} continentId={continentId} level={level} />
      )}
    </div>
  );
}
