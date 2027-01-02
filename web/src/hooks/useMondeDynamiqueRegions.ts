'use client';

import { useState, useEffect, useCallback } from 'react';

export interface DynRegion {
  id: number;        // ✅ toujours un int (0..N)
  nom: string;
  moral: number;
  tension: number;
  richesse: number;
  population: number;
}

/**
 * Charge les régions du MONDE DYNAMIQUE (niveau tactique, IDs 0..7),
 * indépendamment du niveau de carte affiché.
 *
 * ⚠️ Les clés de `monde.regions` sont des STRINGS ("0","1"...) après
 *    json.load côté Python. On les convertit en int pour l'UI.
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
        `http://localhost:8000/api/worlds/${worldId}` +
        `/continent/${continentId}/data/monde_dynamique`;
      const res = await fetch(url);
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      const dyn = await res.json();

      const regs: DynRegion[] = Object.entries(dyn.regions || {})
        .map(([k, v]: [string, any]) => ({
          id: Number(k),          // ✅ "0" -> 0
          nom: v.nom,
          moral: v.moral,
          tension: v.tension,
          richesse: v.richesse,
          population: v.population,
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

  useEffect(() => { load(); }, [load]);

  return { regions, loading, error, reload: load };
}
