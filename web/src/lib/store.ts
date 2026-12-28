import { create } from 'zustand';
import type { NavigationLevel, PanelTab, HexPosition, WorldDetails, HexGrid } from './types';

interface WorldState {
  worldId: string | null;
  continentId: number;
  level: NavigationLevel;
  selectedTile: HexPosition | null;
  activeTab: PanelTab;
  world: WorldDetails | null;
  grid: HexGrid | null;
  loading: boolean;
  error: string | null;

  setWorld: (id: string) => void;
  setContinent: (cid: number) => void;
  setLevel: (l: NavigationLevel) => void;
  selectTile: (pos: HexPosition | null) => void;
  setTab: (t: PanelTab) => void;
  setWorldData: (w: WorldDetails | null) => void;
  setGrid: (g: HexGrid | null) => void;
  setLoading: (b: boolean) => void;
  setError: (e: string | null) => void;
  reset: () => void;
}

export const useWorldStore = create<WorldState>((set) => ({
  worldId: null,
  continentId: 0,
  level: 'tactique',
  selectedTile: null,
  activeTab: 'pnj',
  world: null,
  grid: null,
  loading: false,
  error: null,

  setWorld: (id) => set({ worldId: id }),
  setContinent: (cid) => set({ continentId: cid, selectedTile: null }),
  setLevel: (l) => set({ level: l, selectedTile: null }),
  selectTile: (pos) => set({ selectedTile: pos }),
  setTab: (t) => set({ activeTab: t }),
  setWorldData: (w) => set({ world: w }),
  setGrid: (g) => set({ grid: g }),
  setLoading: (b) => set({ loading: b }),
  setError: (e) => set({ error: e }),
  reset: () => set({ worldId: null, continentId: 0, level: 'tactique', selectedTile: null, world: null, grid: null }),
}));
