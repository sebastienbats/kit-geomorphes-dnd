'use client';

import { useMemo } from 'react';
import type { RegionCenter } from '@/hooks/useRegionCenters';

// ===========================================================================
// TYPES
// ===========================================================================

interface RegionLabelsProps {
  realm: number[][];
  regionNames: Record<number, string>;
  hexToPixel: (x: number, y: number) => { x: number; y: number };
  hexSize: number;
  gridWidth: number;
  gridHeight: number;
  // NOUVEAU v2.19.17 : Centres partagés avec WarZoneOverlay (optionnel)
  // Si fourni, évite le recalcul et garantit l'alignement parfait avec les
  // vecteurs de guerre. Sinon, fallback sur calcul interne (rétrocompatible).
  regionCenters?: Record<number, RegionCenter>;
}

// ===========================================================================
// COMPOSANT
// ===========================================================================

export default function RegionLabels({
  realm,
  regionNames,
  hexToPixel,
  hexSize,
  gridWidth,
  gridHeight,
  regionCenters: externalCenters,
}: RegionLabelsProps) {
  // ===========================================================================
  // NOUVEAU v2.19.17 : Calcul des centres avec fallback
  // ===========================================================================
  // Stratégie :
  //   1. Si le parent fournit `regionCenters` → les utiliser directement
  //      (partagés avec WarZoneOverlay → alignement parfait garanti)
  //   2. Sinon → calculer les centres de masse (rétrocompatibilité)
  // ===========================================================================
  const regionCenters = useMemo(() => {
    // Cas 1 : centres fournis par le parent (HexMap via useRegionCenters)
    if (externalCenters && Object.keys(externalCenters).length > 0) {
      return externalCenters;
    }

    // Cas 2 : fallback — calcul interne (usage standalone / tests)
    const accum: Record<number, { x: number; y: number; count: number }> = {};

    for (let y = 0; y < gridHeight; y++) {
      for (let x = 0; x < gridWidth; x++) {
        const regionId = realm[y]?.[x];
        if (regionId === undefined || regionId === -1) continue;

        if (!accum[regionId]) {
          accum[regionId] = { x: 0, y: 0, count: 0 };
        }

        accum[regionId].x += x;
        accum[regionId].y += y;
        accum[regionId].count += 1;
      }
    }

    const result: Record<number, RegionCenter> = {};
    for (const [regionIdStr, data] of Object.entries(accum)) {
      const id = parseInt(regionIdStr);
      result[id] = {
        x: data.x / data.count,
        y: data.y / data.count,
        count: data.count,
      };
    }

    return result;
  }, [externalCenters, realm, gridWidth, gridHeight]);

  // ===========================================================================
  // RENDU SVG
  // ===========================================================================
  return (
    <g className="region-labels">
      {Object.entries(regionCenters).map(([regionIdStr, center]) => {
        const regionId = parseInt(regionIdStr);
        const name = regionNames[regionId];

        if (!name) return null;

        // Convertir les coordonnées hex en pixels
        const pixelPos = hexToPixel(center.x, center.y);

        return (
          <g key={regionId}>
            {/* Ombre du texte pour lisibilité */}
            <text
              x={pixelPos.x + 1}
              y={pixelPos.y + 1}
              textAnchor="middle"
              dominantBaseline="middle"
              fontSize={hexSize * 0.4}
              fontWeight="bold"
              fill="#000"
              opacity={0.7}
              className="pointer-events-none select-none"
              style={{ textShadow: '0 0 3px rgba(0,0,0,0.8)' }}
            >
              {name}
            </text>

            {/* Texte principal (or avec contour noir) */}
            <text
              x={pixelPos.x}
              y={pixelPos.y}
              textAnchor="middle"
              dominantBaseline="middle"
              fontSize={hexSize * 0.4}
              fontWeight="bold"
              fill="#FFD700"
              className="pointer-events-none select-none"
              style={{
                textShadow: '0 0 4px rgba(0,0,0,0.9), 0 0 8px rgba(0,0,0,0.7)',
                paintOrder: 'stroke fill',
                stroke: '#000',
                strokeWidth: '0.5px',
              }}
            >
              {name}
            </text>
          </g>
        );
      })}
    </g>
  );
}
