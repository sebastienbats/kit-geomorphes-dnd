import type { HexGrid } from '@/lib/types';

interface HexOverlayProps {
  grid: HexGrid;
  overlayData: any;
  hexToPixel: (x: number, y: number) => { x: number; y: number };
  hexSize: number;
}

export function HexOverlay({ grid, overlayData, hexToPixel, hexSize }: HexOverlayProps) {
  // overlayData peut contenir:
  // - regions: carte des régions (realm)
  // - guerre: paires de régions en guerre
  // - alliances: paires de régions alliées

  const renderBorders = () => {
    if (!overlayData.regions) return null;

    const borders: JSX.Element[] = [];
    const realm = overlayData.regions;

    // Dessiner les bordures entre régions différentes
    for (let y = 0; y < grid.height; y++) {
      for (let x = 0; x < grid.width; x++) {
        const currentRegion = realm[y]?.[x];
        if (currentRegion === undefined) continue;

        const { x: px, y: py } = hexToPixel(x, y);

        // Vérifier les voisins
        const neighbors = [
          { dx: 1, dy: 0 },
          { dx: -1, dy: 0 },
          { dx: 0, dy: 1 },
          { dx: 0, dy: -1 },
          { dx: 1, dy: y % 2 === 0 ? -1 : 1 },
          { dx: -1, dy: y % 2 === 0 ? -1 : 1 },
        ];

        neighbors.forEach(({ dx, dy }) => {
          const nx = x + dx;
          const ny = y + dy;
          if (nx < 0 || nx >= grid.width || ny < 0 || ny >= grid.height) return;

          const neighborRegion = realm[ny]?.[nx];
          if (neighborRegion !== undefined && neighborRegion !== currentRegion) {
            // Dessiner une ligne entre les deux tuiles
            const { x: npx, y: npy } = hexToPixel(nx, ny);
            borders.push(
              <line
                key={`border-${x}-${y}-${nx}-${ny}`}
                x1={px}
                y1={py}
                x2={npx}
                y2={npy}
                stroke="#FF0000"
                strokeWidth={2}
                strokeDasharray="5,5"
                opacity={0.6}
                className="pointer-events-none"
              />
            );
          }
        });
      }
    }

    return borders;
  };

  const renderWarZones = () => {
    if (!overlayData.guerre) return null;

    return overlayData.guerre.map(([r1, r2, n1, n2]: any, idx: number) => {
      // Trouver une tuile représentative pour chaque région
      const realm = overlayData.regions;
      let pos1 = null, pos2 = null;

      for (let y = 0; y < grid.height && !pos1; y++) {
        for (let x = 0; x < grid.width && !pos1; x++) {
          if (realm[y]?.[x] === r1) {
            pos1 = hexToPixel(x, y);
          }
        }
      }

      for (let y = 0; y < grid.height && !pos2; y++) {
        for (let x = 0; x < grid.width && !pos2; x++) {
          if (realm[y]?.[x] === r2) {
            pos2 = hexToPixel(x, y);
          }
        }
      }

      if (!pos1 || !pos2) return null;

      return (
        <g key={`war-${idx}`}>
          <line
            x1={pos1.x}
            y1={pos1.y}
            x2={pos2.x}
            y2={pos2.y}
            stroke="#FF0000"
            strokeWidth={4}
            opacity={0.8}
            className="pointer-events-none"
          />
          <text
            x={(pos1.x + pos2.x) / 2}
            y={(pos1.y + pos2.y) / 2}
            textAnchor="middle"
            fontSize={12}
            fill="#FF0000"
            fontWeight="bold"
            className="pointer-events-none"
          >
            ⚔️
          </text>
        </g>
      );
    });
  };

  return (
    <g className="overlay">
      {renderBorders()}
      {renderWarZones()}
    </g>
  );
}
