'use client';

import { useMemo } from 'react';
import type { RegionCenter } from '@/hooks/useRegionCenters';

interface WarZone {
  attackerId: number;
  defenderId: number;
  attackerName: string;
  defenderName: string;
}

interface Props {
  zonesGuerre: [number, number, string, string][]; // [x1, y1, nom1, nom2]
  regionCenters: Record<number, RegionCenter>;
  regionNames: Record<number, string>;
  hexToPixel: (x: number, y: number) => { x: number; y: number };
  hexSize: number;
}

export default function WarZoneOverlay({
  zonesGuerre,
  regionCenters,
  regionNames,
  hexToPixel,
  hexSize,
}: Props) {
  // Résoudre les positions des guerres via les centres de régions
  const resolvedWars = useMemo(() => {
    // Construire un index nom → regionId pour retrouver les régions
    const nameToId: Record<string, number> = {};
    Object.entries(regionNames).forEach(([id, name]) => {
      nameToId[name] = parseInt(id);
    });

    const wars: WarZone[] = [];

    zonesGuerre.forEach(([x1, y1, nom1, nom2]) => {
      // Stratégie de résolution (par ordre de priorité) :
      // 1. Le nom correspond directement à une région → utiliser son centre
      // 2. Sinon, trouver la région la plus proche de (x1, y1)
      let attackerId = nameToId[nom1];
      let defenderId = nameToId[nom2];

      // Fallback : région la plus proche des coordonnées fournies
      if (attackerId === undefined) {
        attackerId = findNearestRegion(x1, y1, regionCenters);
      }
      if (defenderId === undefined) {
        defenderId = findNearestRegion(x1, y1, regionCenters);
      }

      if (attackerId === undefined || defenderId === undefined) return;
      if (attackerId === defenderId) return;

      wars.push({
        attackerId,
        defenderId,
        attackerName: regionNames[attackerId] || nom1,
        defenderName: regionNames[defenderId] || nom2,
      });
    });

    return wars;
  }, [zonesGuerre, regionCenters, regionNames]);

  if (resolvedWars.length === 0) return null;

  return (
    <g className="war-zones">
      {resolvedWars.map((war, idx) => {
        const attackerCenter = regionCenters[war.attackerId];
        const defenderCenter = regionCenters[war.defenderId];
        if (!attackerCenter || !defenderCenter) return null;

        const a = hexToPixel(attackerCenter.x, attackerCenter.y);
        const d = hexToPixel(defenderCenter.x, defenderCenter.y);

        // Point de contrôle pour courbe quadratique (effet "arc de guerre")
        const midX = (a.x + d.x) / 2;
        const midY = (a.y + d.y) / 2;
        const dx = d.x - a.x;
        const dy = d.y - a.y;
        const dist = Math.sqrt(dx * dx + dy * dy);
        // Perpendiculaire pour courber légèrement la ligne
        const curvature = 0.15;
        const cx = midX - dy * curvature;
        const cy = midY + dx * curvature;

        // Angle pour la flèche directionnelle
        const angle = Math.atan2(d.y - a.y, d.x - a.x) * (180 / Math.PI);

        const pathId = `war-path-${idx}`;
        const gradientId = `war-grad-${idx}`;

        return (
          <g key={idx}>
            {/* Définitions : gradient rouge → orange (direction du conflit) */}
            <defs>
              <linearGradient id={gradientId} x1={a.x} y1={a.y} x2={d.x} y2={d.y} gradientUnits="userSpaceOnUse">
                <stop offset="0%" stopColor="#ef4444" />
                <stop offset="100%" stopColor="#f97316" />
              </linearGradient>
            </defs>

            {/* Ligne principale courbe */}
            <path
              id={pathId}
              d={`M ${a.x} ${a.y} Q ${cx} ${cy} ${d.x} ${d.y}`}
              stroke={`url(#${gradientId})`}
              strokeWidth={3}
              fill="none"
              strokeDasharray="8 4"
              opacity={0.85}
              className="war-line"
            />

            {/* Halo lumineux (glow agressif) */}
            <path
              d={`M ${a.x} ${a.y} Q ${cx} ${cy} ${d.x} ${d.y}`}
              stroke="#ef4444"
              strokeWidth={7}
              fill="none"
              opacity={0.2}
              className="animate-pulse"
            />

            {/* Flèche directionnelle au milieu */}
            <g transform={`translate(${cx}, ${cy}) rotate(${angle})`}>
              <polygon
                points="-8,-6 8,0 -8,6"
                fill="#f97316"
                stroke="#000"
                strokeWidth={1}
                opacity={0.9}
              />
            </g>

            {/* Badge ATTAQUANT ⚔️ */}
            <g transform={`translate(${a.x}, ${a.y})`}>
              {/* Fond du badge */}
              <circle r={14} fill="#dc2626" stroke="#fff" strokeWidth={2} />
              <circle r={18} fill="none" stroke="#dc2626" strokeWidth={1} opacity={0.5} className="animate-ping" />
              <text
                textAnchor="middle"
                dominantBaseline="central"
                fontSize={16}
                className="pointer-events-none select-none"
              >
                ⚔️
              </text>
              {/* Label attaquant */}
              <g transform={`translate(0, ${-hexSize * 0.9})`}>
                <rect
                  x={-war.attackerName.length * 3.5 - 6}
                  y={-9}
                  width={war.attackerName.length * 7 + 12}
                  height={18}
                  rx={4}
                  fill="#dc2626"
                  opacity={0.9}
                  stroke="#fff"
                  strokeWidth={0.5}
                />
                <text
                  textAnchor="middle"
                  dominantBaseline="central"
                  fontSize={10}
                  fontWeight="bold"
                  fill="#fff"
                  className="pointer-events-none select-none"
                >
                  {war.attackerName}
                </text>
              </g>
            </g>

            {/* Badge DÉFENSEUR 🛡️ */}
            <g transform={`translate(${d.x}, ${d.y})`}>
              <circle r={14} fill="#2563eb" stroke="#fff" strokeWidth={2} />
              <circle r={18} fill="none" stroke="#2563eb" strokeWidth={1} opacity={0.5} className="animate-ping" />
              <text
                textAnchor="middle"
                dominantBaseline="central"
                fontSize={16}
                className="pointer-events-none select-none"
              >
                🛡️
              </text>
              {/* Label défenseur */}
              <g transform={`translate(0, ${hexSize * 0.9})`}>
                <rect
                  x={-war.defenderName.length * 3.5 - 6}
                  y={-9}
                  width={war.defenderName.length * 7 + 12}
                  height={18}
                  rx={4}
                  fill="#2563eb"
                  opacity={0.9}
                  stroke="#fff"
                  strokeWidth={0.5}
                />
                <text
                  textAnchor="middle"
                  dominantBaseline="central"
                  fontSize={10}
                  fontWeight="bold"
                  fill="#fff"
                  className="pointer-events-none select-none"
                >
                  {war.defenderName}
                </text>
              </g>
            </g>
          </g>
        );
      })}
    </g>
  );
}

/** Trouve la région dont le centre est le plus proche de (x, y) */
function findNearestRegion(
  x: number,
  y: number,
  centers: Record<number, RegionCenter>
): number | undefined {
  let best: number | undefined;
  let bestDist = Infinity;
  for (const [idStr, c] of Object.entries(centers)) {
    const dist = (c.x - x) ** 2 + (c.y - y) ** 2;
    if (dist < bestDist) {
      bestDist = dist;
      best = parseInt(idStr);
    }
  }
  return best;
}
