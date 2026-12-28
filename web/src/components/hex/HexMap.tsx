'use client';

import { useState, useEffect, useRef } from 'react';
import { HexTile } from './HexTile';
import { HexOverlay } from './HexOverlay';
import type { HexGrid, HexPosition, NavigationLevel } from '@/lib/types';

interface HexMapProps {
  grid: HexGrid;
  level: NavigationLevel;
  onTileClick?: (pos: HexPosition) => void;
  showOverlay?: boolean;
  overlayData?: any;
}

export function HexMap({ grid, level, onTileClick, showOverlay = false, overlayData }: HexMapProps) {
  const [zoom, setZoom] = useState(1);
  const [pan, setPan] = useState({ x: 0, y: 0 });
  const [selectedTile, setSelectedTile] = useState<HexPosition | null>(null);
  const svgRef = useRef<SVGSVGElement>(null);

  // Dimensions d'une tuile hexagonale (pointy-top)
  const hexSize = 40; // Rayon
  const hexWidth = Math.sqrt(3) * hexSize;
  const hexHeight = 2 * hexSize;

  // Calculer les dimensions totales
  const totalWidth = grid.width * hexWidth;
  const totalHeight = grid.height * hexHeight * 0.75 + hexHeight * 0.25;

  const handleWheel = (e: React.WheelEvent) => {
    e.preventDefault();
    const delta = e.deltaY > 0 ? 0.9 : 1.1;
    setZoom(z => Math.max(0.5, Math.min(3, z * delta)));
  };

  const handleMouseDown = (e: React.MouseEvent) => {
    if (e.button === 1 || e.button === 2) { // Bouton du milieu ou droit
      e.preventDefault();
      const startX = e.clientX - pan.x;
      const startY = e.clientY - pan.y;

      const handleMouseMove = (e: MouseEvent) => {
        setPan({
          x: e.clientX - startX,
          y: e.clientY - startY,
        });
      };

      const handleMouseUp = () => {
        document.removeEventListener('mousemove', handleMouseMove);
        document.removeEventListener('mouseup', handleMouseUp);
      };

      document.addEventListener('mousemove', handleMouseMove);
      document.addEventListener('mouseup', handleMouseUp);
    }
  };

  const handleTileClick = (pos: HexPosition) => {
    setSelectedTile(pos);
    onTileClick?.(pos);
  };

  // Convertir coordonnées grille en coordonnées SVG
  const hexToPixel = (x: number, y: number) => {
    const px = hexWidth * (x + 0.5 * (y % 2));
    const py = hexHeight * 0.75 * y;
    return { x: px, y: py };
  };

  return (
    <div className="relative w-full h-full overflow-hidden bg-slate-900">
      {/* Contrôles de zoom */}
      <div className="absolute top-4 right-4 z-10 flex flex-col gap-2">
        <button
          onClick={() => setZoom(z => Math.min(3, z * 1.2))}
          className="bg-slate-800 text-white px-3 py-2 rounded hover:bg-slate-700"
        >
          +
        </button>
        <button
          onClick={() => setZoom(z => Math.max(0.5, z * 0.8))}
          className="bg-slate-800 text-white px-3 py-2 rounded hover:bg-slate-700"
        >
          −
        </button>
        <button
          onClick={() => { setZoom(1); setPan({ x: 0, y: 0 }); }}
          className="bg-slate-800 text-white px-3 py-2 rounded hover:bg-slate-700 text-xs"
        >
          Reset
        </button>
      </div>

      {/* Info tuile sélectionnée */}
      {selectedTile && (
        <div className="absolute bottom-4 left-4 z-10 bg-slate-800 text-white px-4 py-2 rounded shadow-lg">
          <p className="text-sm">
            Position: ({selectedTile.x}, {selectedTile.y})
          </p>
          <p className="text-xs text-slate-400">
            {grid.tiles[selectedTile.y]?.[selectedTile.x]?.nom || 'Inconnu'}
          </p>
        </div>
      )}

      {/* SVG Canvas */}
      <svg
        ref={svgRef}
        width="100%"
        height="100%"
        onWheel={handleWheel}
        onMouseDown={handleMouseDown}
        className="cursor-grab active:cursor-grabbing"
      >
        <g transform={`translate(${pan.x}, ${pan.y}) scale(${zoom})`}>
          {/* Rendu des tuiles */}
          {grid.tiles.map((row, y) =>
            row.map((tile, x) => {
              const { x: px, y: py } = hexToPixel(x, y);
              return (
                <HexTile
                  key={`${x}-${y}`}
                  tile={tile}
                  x={px}
                  y={py}
                  size={hexSize}
                  isSelected={selectedTile?.x === x && selectedTile?.y === y}
                  onClick={() => handleTileClick({ x, y })}
                />
              );
            })
          )}

          {/* Overlay politique/guerre */}
          {showOverlay && overlayData && (
            <HexOverlay
              grid={grid}
              overlayData={overlayData}
              hexToPixel={hexToPixel}
              hexSize={hexSize}
            />
          )}
        </g>
      </svg>
    </div>
  );
}
