'use client';

import { useState, useEffect } from 'react';
import type { HexTile, HexPosition, NavigationLevel } from '@/lib/types';
import { getMeteo, getTileInfo } from '@/lib/api';

// ===========================================================================
// TYPES
// ===========================================================================
interface Props {
  tile: HexTile;
  pos: HexPosition;
  worldId: string;
  continentId: number;
  level: NavigationLevel;
  /** Altitude normalisée [0,1] de la tuile survolée (null si indisponible) */
  altitude?: number | null;
}

// ===========================================================================
// HELPERS ALTITUDE
// ===========================================================================

/** Description textuelle d'une altitude */
function altitudeLabel(elev: number): string {
  if (elev > 0.8) return '⛰️ Montagne';
  if (elev > 0.6) return '🏔️ Collines';
  if (elev > 0.4) return '🌾 Plateau';
  if (elev > 0.2) return '🌿 Plaine';
  return '🌊 Mer';
}

/** Couleur d'accent selon l'altitude (cohérente avec le relief ombré) */
function altitudeAccent(elev: number): string {
  if (elev > 0.8) return '#a78bfa'; // violet (montagne)
  if (elev > 0.6) return '#60a5fa'; // bleu (collines)
  if (elev > 0.4) return '#34d399'; // vert (plateau)
  if (elev > 0.2) return '#fbbf24'; // ambre (plaine)
  return '#22d3ee'; // cyan (mer)
}

// ===========================================================================
// COMPOSANT
// ===========================================================================
export default function TileTooltip({
  tile, pos, worldId, continentId, level, altitude = null,
}: Props) {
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
      {/* ---------------------------------------------------------------- */}
      {/* EN-TÊTE : Nom + position */}
      {/* ---------------------------------------------------------------- */}
      <div className="flex items-center justify-between mb-2">
        <h4 className="font-bold text-white">{tile.nom}</h4>
        <span className="text-xs font-mono text-slate-400">({pos.x},{pos.y})</span>
      </div>

      {/* ---------------------------------------------------------------- */}
      {/* BIOME */}
      {/* ---------------------------------------------------------------- */}
      <p className="text-xs text-slate-400 mb-2">
        Biome: <span className="text-white font-semibold">{tile.fam}</span>
      </p>

      {/* ---------------------------------------------------------------- */}
      {/* NOUVEAU : ALTITUDE (fusionnée ici, au lieu d'un tooltip séparé) */}
      {/* ---------------------------------------------------------------- */}
      {altitude !== null && altitude !== undefined && (
        <div className="bg-slate-900/50 rounded p-2 mb-2">
          <p
            className="text-xs font-bold"
            style={{ color: altitudeAccent(altitude) }}
          >
            Altitude : {(altitude * 100).toFixed(1)}%
          </p>
          <p className="text-xs text-slate-300 mt-0.5">
            {altitudeLabel(altitude)}
          </p>
        </div>
      )}

      {/* ---------------------------------------------------------------- */}
      {/* MÉTÉO (uniquement en échelle tactique) */}
      {/* ---------------------------------------------------------------- */}
      {meteo && (
        <div className="bg-slate-900/50 rounded p-2 mb-2">
          <p className="text-xs text-slate-300">
            {meteo.icon} <span className="font-semibold">{meteo.condition}</span> • {meteo.saison}
          </p>
          <p className="text-xs text-slate-400 italic mt-1">{meteo.description_base}</p>
        </div>
      )}

      {/* ---------------------------------------------------------------- */}
      {/* TUILE OUVRABLE */}
      {/* ---------------------------------------------------------------- */}
      {info?.ouvrable && (
        <div className="bg-purple-900/30 border border-purple-700 rounded p-2">
          <p className="text-xs text-purple-300">
            🚪 Tuile ouvrable — cliquez pour voir l'intérieur
          </p>
        </div>
      )}
    </div>
  );
}
