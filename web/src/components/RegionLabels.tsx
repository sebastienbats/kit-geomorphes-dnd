'use client';

import { useMemo } from 'react';

interface RegionLabelsProps {
  realm: number[][];
  regionNames: Record<number, string>;
  hexToPixel: (x: number, y: number) => { x: number; y: number };
  hexSize: number;
  gridWidth: number;
  gridHeight: number;
}

export default function RegionLabels({
  realm,
  regionNames,
  hexToPixel,
  hexSize,
  gridWidth,
  gridHeight,
}: RegionLabelsProps) {
  // Calculer le centre de masse de chaque région
  const regionCenters = useMemo(() => {
    const centers: Record<number, { x: number; y: number; count: number }> = {};
    
    for (let y = 0; y < gridHeight; y++) {
      for (let x = 0; x < gridWidth; x++) {
        const regionId = realm[y]?.[x];
        if (regionId === undefined || regionId === -1) continue;
        
        if (!centers[regionId]) {
          centers[regionId] = { x: 0, y: 0, count: 0 };
        }
        
        centers[regionId].x += x;
        centers[regionId].y += y;
        centers[regionId].count += 1;
      }
    }
    
    // Calculer la moyenne
    const result: Record<number, { x: number; y: number }> = {};
    for (const [regionIdStr, data] of Object.entries(centers)) {
      const id = parseInt(regionIdStr);
      result[id] = {
        x: data.x / data.count,
        y: data.y / data.count,
      };
    }
    
    return result;
  }, [realm, gridWidth, gridHeight]);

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
            
            {/* Texte principal */}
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
