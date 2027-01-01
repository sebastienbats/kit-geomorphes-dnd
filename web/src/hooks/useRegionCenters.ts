'use client';

import { useMemo } from 'react';

export interface RegionCenter {
  x: number;
  y: number;
  count: number;
}

/**
 * Calcule le centre de masse de chaque région politique.
 * Réutilisé par RegionLabels ET WarZoneOverlay pour un tracé cohérent.
 */
export function useRegionCenters(
  realm: number[][] | null,
  gridWidth: number,
  gridHeight: number
): Record<number, RegionCenter> {
  return useMemo(() => {
    if (!realm) return {};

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
    for (const [idStr, data] of Object.entries(accum)) {
      result[parseInt(idStr)] = {
        x: data.x / data.count,
        y: data.y / data.count,
        count: data.count,
      };
    }
    return result;
  }, [realm, gridWidth, gridHeight]);
}
