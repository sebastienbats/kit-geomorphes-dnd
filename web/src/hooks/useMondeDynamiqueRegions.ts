'use client';

import { useState, useEffect, useCallback } from 'react';

export interface DynRegion {
  id: number;
  nom: string;
  moral: number;
  tension: number;
  richesse: number;
  population: number;
  biome_dominant?: string;
}

/**
 * Charge les régions du MONDE DYNAMIQUE (niveau tactique, IDs 0..N).
 *
 * ⚠️ Indépendant du niveau de carte affiché (Continent/Royaume/Duché/Tactique).
 *    Le monde dynamique est TOUJOURS ancré sur le niveau tactique.
 *
 * Les clés de `monde.regions` sont des STRINGS ("0","1"...) après json.load
 * côté Python. On les convertit en int pour l'UI.
 */
export function useMondeDynamiqueRegions(
  worldId: string,
  continentId: number,
) {
  const [regions, setRegions] = useState<DynRegion[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const url =
        `/api/worlds/${worldId}` +
        `/continent/${continentId}/data/monde_dynamique`;
      const res = await fetch(url);
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      const dyn = await res.json();

      const regs: DynRegion[] = Object.entries(dyn.regions || {})
        .map(([k, v]: [string, any]) => ({
          id: Number(k),
          nom: v.nom ?? `Région ${k}`,
          moral: v.moral ?? 0.5,
          tension: v.tension ?? 0.5,
          richesse: v.richesse ?? 500,
          population: v.population ?? 1000,
          biome_dominant: v.biome_dominant,
        }))
        .sort((a, b) => a.id - b.id);

      setRegions(regs);
    } catch (e) {
      setError(String(e));
      setRegions([]);
    } finally {
      setLoading(false);
    }
  }, [worldId, continentId]);

  useEffect(() => {
    load();
  }, [load]);

  return { regions, loading, error, reload: load };
}
