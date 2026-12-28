'use client';

import { useState, useEffect } from 'react';
import type { HexTile, HexPosition, NavigationLevel } from '@/lib/types';
import { getMeteo, getTileInfo } from '@/lib/api';

interface Props {
  tile: HexTile;
  pos: HexPosition;
  worldId: string;
  continentId: number;
  level: NavigationLevel;
}

export default function TileTooltip({ tile, pos, worldId, continentId, level }: Props) {
  const [meteo, setMeteo] = useState<any>(null);
  const [info, setInfo] = useState<any>(null);

  useEffect(() => {
    let cancel = false;
    if (level === 'tactique') {
      Promise.all([
        getMeteo(worldId, pos.x, pos.y, continentId).catch(() => null),
        getTileInfo(worldId, pos.x, pos.y, continentId).catch(() => null),
      ]).then(([m, i]) => { if (!cancel) { setMeteo(m); setInfo(i); } });
    }
    return () => { cancel = true; };
  }, [worldId, continentId, level, pos.x, pos.y]);

  return (
    <div className="absolute top-4 left-4 z-10 bg-slate-800/95 backdrop-blur border border-slate-600 rounded-lg p-4 shadow-2xl max-w-xs text-sm">
      <div className="flex items-center justify-between mb-2">
        <h4 className="font-bold text-white">{tile.nom}</h4>
        <span className="text-xs font-mono text-slate-400">({pos.x},{pos.y})</span>
      </div>
      <p className="text-xs text-slate-400 mb-2">Biome: <span className="text-white font-semibold">{tile.fam}</span></p>

      {meteo && (
        <div className="bg-slate-900/50 rounded p-2 mb-2">
          <p className="text-xs text-slate-300">{meteo.icon} <span className="font-semibold">{meteo.condition}</span> • {meteo.saison}</p>
          <p className="text-xs text-slate-400 italic mt-1">{meteo.description_base}</p>
        </div>
      )}

      {info?.ouvrable && (
        <div className="bg-purple-900/30 border border-purple-700 rounded p-2">
          <p className="text-xs text-purple-300">🚪 Tuile ouvrable — cliquez pour voir l'intérieur</p>
        </div>
      )}
    </div>
  );
}
