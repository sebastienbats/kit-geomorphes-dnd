'use client';

import { useMemo } from 'react';

// ===========================================================================
// TYPES EXPORTÉS (utilisés par HexMap.tsx)
// ===========================================================================

export interface WarLink {
  x1: number;
  y1: number;
  nom1: string;
  x2: number;
  y2: number;
  nom2: string;
  /** true = guerre active (plein + glow), false = bataille récente (pointillé atténué) */
  active: boolean;
}

interface Props {
  warLinks: WarLink[];
  hexToPixel: (x: number, y: number) => { x: number; y: number };
  hexSize: number;
}

// ===========================================================================
// COMPOSANT
// ===========================================================================

export default function WarZoneOverlay({ warLinks, hexToPixel, hexSize }: Props) {
  // Déduplication défensive (au cas où le parent envoie des doublons)
  const links = useMemo(() => {
    const seen = new Set<string>();
    const out: WarLink[] = [];
    for (const w of warLinks) {
      if (!w.nom1 || !w.nom2 || w.nom1 === w.nom2) continue;
      const key = [w.nom1, w.nom2].sort().join('|');
      if (seen.has(key)) continue;
      seen.add(key);
      out.push(w);
    }
    return out;
  }, [warLinks]);

  if (links.length === 0) return null;

  return (
    <g className="war-zones">
      {links.map((war, idx) => {
        const a = hexToPixel(war.x1, war.y1);
        const d = hexToPixel(war.x2, war.y2);

        // Point de contrôle pour courbe quadratique (effet "arc de guerre")
        const midX = (a.x + d.x) / 2;
        const midY = (a.y + d.y) / 2;
        const dx = d.x - a.x;
        const dy = d.y - a.y;
        // Perpendiculaire pour courber légèrement la ligne
        const curvature = 0.15;
        const cx = midX - dy * curvature;
        const cy = midY + dx * curvature;

        // Angle pour la flèche directionnelle
        const angle = Math.atan2(d.y - a.y, d.x - a.x) * (180 / Math.PI);

        const gradientId = `war-grad-${idx}`;
        const path = `M ${a.x} ${a.y} Q ${cx} ${cy} ${d.x} ${d.y}`;

        // Styles selon statut (guerre active vs bataille récente)
        const strokeColor = war.active ? `url(#${gradientId})` : '#f87171';
        const strokeWidth = war.active ? 3 : 2;
        const dashArray = war.active ? '8 4' : '3 5';
        const lineOpacity = war.active ? 0.85 : 0.45;
        const badgeR = war.active ? 14 : 11;
        const labelOpacity = war.active ? 0.9 : 0.6;

        return (
          <g key={idx}>
            {/* Accessibilité : tooltip natif au survol */}
            <title>
              {war.active
                ? `⚔️ ${war.nom1} attaque 🛡️ ${war.nom2} (guerre active)`
                : `⚔️ ${war.nom1} vs 🛡️ ${war.nom2} (bataille récente)`}
            </title>

            <defs>
              <linearGradient
                id={gradientId}
                x1={a.x} y1={a.y} x2={d.x} y2={d.y}
                gradientUnits="userSpaceOnUse"
              >
                <stop offset="0%" stopColor="#ef4444" />
                <stop offset="100%" stopColor="#f97316" />
              </linearGradient>
            </defs>

            {/* Halo lumineux (guerre active uniquement) */}
            {war.active && (
              <path
                d={path}
                stroke="#ef4444"
                strokeWidth={7}
                fill="none"
                opacity={0.2}
                className="animate-pulse"
              />
            )}

            {/* Ligne principale courbe */}
            <path
              d={path}
              stroke={strokeColor}
              strokeWidth={strokeWidth}
              fill="none"
              strokeDasharray={dashArray}
              opacity={lineOpacity}
              className="war-line"
            />

            {/* Flèche directionnelle au milieu */}
            <g transform={`translate(${cx}, ${cy}) rotate(${angle})`}>
              <polygon
                points="-8,-6 8,0 -8,6"
                fill={war.active ? '#f97316' : '#f87171'}
                stroke="#000"
                strokeWidth={1}
                opacity={lineOpacity + 0.1}
              />
            </g>

            {/* Badge ATTAQUANT ⚔️ */}
            <g transform={`translate(${a.x}, ${a.y})`} opacity={war.active ? 1 : 0.75}>
              <circle r={badgeR} fill="#dc2626" stroke="#fff" strokeWidth={2} />
              {war.active && (
                <circle
                  r={badgeR + 4}
                  fill="none"
                  stroke="#dc2626"
                  strokeWidth={1}
                  opacity={0.5}
                  className="animate-ping"
                />
              )}
              <text
                textAnchor="middle"
                dominantBaseline="central"
                fontSize={badgeR}
                className="pointer-events-none select-none"
              >
                ⚔️
              </text>
              {/* Label attaquant */}
              <g transform={`translate(0, ${-hexSize * 0.9})`}>
                <rect
                  x={-war.nom1.length * 3.5 - 6}
                  y={-9}
                  width={war.nom1.length * 7 + 12}
                  height={18}
                  rx={4}
                  fill="#dc2626"
                  opacity={labelOpacity}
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
                  {war.nom1}
                </text>
              </g>
            </g>

            {/* Badge DÉFENSEUR 🛡️ */}
            <g transform={`translate(${d.x}, ${d.y})`} opacity={war.active ? 1 : 0.75}>
              <circle r={badgeR} fill="#2563eb" stroke="#fff" strokeWidth={2} />
              {war.active && (
                <circle
                  r={badgeR + 4}
                  fill="none"
                  stroke="#2563eb"
                  strokeWidth={1}
                  opacity={0.5}
                  className="animate-ping"
                />
              )}
              <text
                textAnchor="middle"
                dominantBaseline="central"
                fontSize={badgeR}
                className="pointer-events-none select-none"
              >
                🛡️
              </text>
              {/* Label défenseur */}
              <g transform={`translate(0, ${hexSize * 0.9})`}>
                <rect
                  x={-war.nom2.length * 3.5 - 6}
                  y={-9}
                  width={war.nom2.length * 7 + 12}
                  height={18}
                  rx={4}
                  fill="#2563eb"
                  opacity={labelOpacity}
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
                  {war.nom2}
                </text>
              </g>
            </g>
          </g>
        );
      })}
    </g>
  );
}
