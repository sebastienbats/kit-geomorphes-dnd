'use client';

import { useState, useMemo } from 'react';

interface AltitudeLegendProps {
  /** Matrice d'élévation [y][x] ∈ [0,1] */
  elevation: number[][] | null;
  /** Palette de couleurs des biomes (pour référence visuelle) */
  biomeColors: Record<string, string>;
}

/**
 * Convertit une altitude [0,1] en couleur HSL modulée.
 * 0.0 = clair (mer), 1.0 = sombre (montagne)
 */
function altitudeToColor(elev: number): string {
  const factor = 0.65 + 0.45 * (1 - elev);
  const lightness = Math.min(100, Math.max(20, 70 * factor));
  return `hsl(200, 60%, ${lightness}%)`;
}

export default function AltitudeLegend({ elevation, biomeColors }: AltitudeLegendProps) {
  const [hoveredAlt, setHoveredAlt] = useState<number | null>(null);
  const [mousePos, setMousePos] = useState({ x: 0, y: 0 });

  // Générer le dégradé CSS pour la barre (20 niveaux)
  const gradient = useMemo(() => {
    const stops = Array.from({ length: 21 }, (_, i) => {
      const elev = i / 20;
      const color = altitudeToColor(elev);
      return `${color} ${elev * 100}%`;
    });
    return `linear-gradient(to top, ${stops.join(', ')})`;
  }, []);

  if (!elevation) return null;

  return (
    <div className="absolute bottom-4 right-4 z-10 flex flex-col items-center gap-2">
      {/* Titre */}
      <div className="bg-slate-800/90 backdrop-blur rounded-lg px-3 py-2 border border-slate-700 shadow-lg">
        <p className="text-xs font-bold text-slate-300 text-center">Altitude</p>
      </div>

      {/* Barre de légende */}
      <div
        className="relative bg-slate-800/90 backdrop-blur rounded-lg border border-slate-700 shadow-lg p-2"
        onMouseMove={(e) => {
          const rect = e.currentTarget.getBoundingClientRect();
          const y = e.clientY - rect.top;
          const height = rect.height - 16; // padding
          const alt = 1 - (y - 8) / height;
          const clamped = Math.max(0, Math.min(1, alt));
          setHoveredAlt(clamped);
          setMousePos({ x: e.clientX, y: e.clientY });
        }}
        onMouseLeave={() => setHoveredAlt(null)}
      >
        {/* Barre de dégradé */}
        <div
          className="w-8 h-48 rounded cursor-crosshair"
          style={{
            background: gradient,
            border: '2px solid #475569',
          }}
        />

        {/* Indicateur de position */}
        {hoveredAlt !== null && (
          <div
            className="absolute left-2 w-4 h-0.5 bg-white pointer-events-none"
            style={{
              top: `${(1 - hoveredAlt) * 100}%`,
              transform: 'translateY(-50%)',
            }}
          />
        )}

        {/* Étiquettes */}
        <div className="absolute right-10 top-2 bottom-2 flex flex-col justify-between text-xs text-slate-400 pointer-events-none">
          <span>1.0</span>
          <span>0.75</span>
          <span>0.5</span>
          <span>0.25</span>
          <span>0.0</span>
        </div>

        {/* Labels descriptifs */}
        <div className="absolute right-20 top-2 bottom-2 flex flex-col justify-between text-xs text-slate-500 pointer-events-none">
          <span>Montagne</span>
          <span>Collines</span>
          <span>Plateau</span>
          <span>Plaine</span>
          <span>Mer</span>
        </div>
      </div>

      {/* Tooltip altitude exacte */}
      {hoveredAlt !== null && (
        <div
          className="fixed z-50 bg-slate-900/95 backdrop-blur rounded-lg px-3 py-2 border border-cyan-500 shadow-lg pointer-events-none"
          style={{
            left: mousePos.x + 12,
            top: mousePos.y - 40,
          }}
        >
          <p className="text-xs font-bold text-cyan-400">
            Altitude: {(hoveredAlt * 100).toFixed(1)}%
          </p>
          <p className="text-xs text-slate-300">
            {hoveredAlt > 0.8 ? '⛰️ Montagne' :
             hoveredAlt > 0.6 ? '🏔️ Collines' :
             hoveredAlt > 0.4 ? '🌾 Plateau' :
             hoveredAlt > 0.2 ? '🌿 Plaine' :
             '🌊 Mer'}
          </p>
        </div>
      )}
    </div>
  );
}
