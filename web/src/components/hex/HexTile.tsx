import type { HexTile as HexTileType } from '@/lib/types';

interface HexTileProps {
  tile: HexTileType;
  x: number;
  y: number;
  size: number;
  isSelected: boolean;
  onClick: () => void;
}

// Couleurs par biome
const BIOME_COLORS: Record<string, string> = {
  PL: '#90EE90', // Plaines - vert clair
  FO: '#228B22', // Forêt - vert foncé
  MO: '#808080', // Montagne - gris
  DE: '#F4A460', // Désert - sable
  MA: '#556B2F', // Marais - olive
  EA: '#4682B4', // Océan - bleu
  JU: '#006400', // Jungle - vert très foncé
  TU: '#E0FFFF', // Toundra - cyan clair
  VI: '#DEB887', // Village - brun clair
  CD: '#D2691E', // Cité - brun
  DN: '#4B0082', // Donjon - indigo
  UD: '#191970', // Underdark - bleu nuit
};

export function HexTile({ tile, x, y, size, isSelected, onClick }: HexTileProps) {
  // Générer les points d'un hexagone pointy-top
  const points = Array.from({ length: 6 }, (_, i) => {
    const angle = (Math.PI / 3) * i - Math.PI / 6;
    const px = x + size * Math.cos(angle);
    const py = y + size * Math.sin(angle);
    return `${px},${py}`;
  }).join(' ');

  const color = BIOME_COLORS[tile.fam] || '#CCCCCC';
  const strokeColor = isSelected ? '#FFD700' : '#333333';
  const strokeWidth = isSelected ? 3 : 1;

  return (
    <g onClick={onClick} className="cursor-pointer hover:opacity-80 transition-opacity">
      {/* Hexagone principal */}
      <polygon
        points={points}
        fill={color}
        stroke={strokeColor}
        strokeWidth={strokeWidth}
      />
      
      {/* Icône ou texte du biome */}
      <text
        x={x}
        y={y}
        textAnchor="middle"
        dominantBaseline="middle"
        fontSize={size * 0.3}
        fill="#000000"
        fontWeight="bold"
        className="pointer-events-none"
      >
        {tile.fam}
      </text>

      {/* Indicateur de rotation si nécessaire */}
      {tile.rotation !== 0 && (
        <circle
          cx={x}
          cy={y - size * 0.6}
          r={size * 0.1}
          fill="#FF0000"
          className="pointer-events-none"
        />
      )}
    </g>
  );
}
