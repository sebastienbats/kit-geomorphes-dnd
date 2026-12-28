import axios from 'axios';
import type { 
  World, WorldDetails, HexGrid, PNJ, Quete, FicheHeraldique,
  MondeDynamique, Meteo, Bataille, Donjon, EvenementMJ 
} from './types';

const API_BASE = '/api';

const api = axios.create({
  baseURL: API_BASE,
  timeout: 30000,
});

// ===========================================================================
// Mondes
// ===========================================================================

export async function getWorlds(): Promise<World[]> {
  const response = await api.get('/worlds');
  return response.data;
}

export async function getWorldDetails(worldId: string, continentId: number = 0): Promise<WorldDetails> {
  const response = await api.get(`/worlds/${worldId}`, { params: { cid: continentId } });
  return response.data;
}

export async function createWorld(params: any): Promise<{ world_id: string; job_id: string }> {
  const response = await api.post('/worlds', params);
  return response.data;
}

// ===========================================================================
// Hexmaps
// ===========================================================================

export async function getHexGrid(worldId: string, level: string, continentId: number = 0): Promise<HexGrid> {
  const response = await api.get(`/worlds/${worldId}/hex/${level}`, { params: { cid: continentId } });
  return response.data;
}

export async function getTileInfo(worldId: string, x: number, y: number, continentId: number = 0): Promise<any> {
  const response = await api.get(`/worlds/${worldId}/tuile/${x}/${y}`, { params: { cid: continentId } });
  return response.data;
}

// ===========================================================================
// PNJ
// ===========================================================================

export async function getPNJAtPosition(worldId: string, x: number, y: number, type: string, continentId: number = 0): Promise<PNJ | null> {
  try {
    const response = await api.get(`/worlds/${worldId}/pnj/${x}/${y}/${type}`, { params: { cid: continentId } });
    return response.data.pnj || null;
  } catch (error) {
    return null;
  }
}

// ===========================================================================
// Quêtes
// ===========================================================================

export async function getQuests(worldId: string, continentId: number = 0, filters?: any): Promise<Quete[]> {
  const response = await api.get(`/worlds/${worldId}/quetes`, { 
    params: { cid: continentId, ...filters } 
  });
  return response.data;
}

export async function getQuestWithPNJ(worldId: string, questId: string, continentId: number = 0): Promise<Quete> {
  const response = await api.get(`/worlds/${worldId}/quetes/${questId}`, { params: { cid: continentId } });
  return response.data;
}

// ===========================================================================
// Héraldique
// ===========================================================================

export async function getHeraldique(worldId: string, continentId: number = 0): Promise<any> {
  const response = await api.get(`/worlds/${worldId}/heraldique`, { params: { cid: continentId } });
  return response.data;
}

// ===========================================================================
// Dynamique
// ===========================================================================

export async function getMondeDynamique(worldId: string, continentId: number = 0): Promise<MondeDynamique> {
  const response = await api.get(`/worlds/${worldId}/dynamique`, { params: { cid: continentId } });
  return response.data;
}

export async function getRegionsEnGuerre(worldId: string, continentId: number = 0): Promise<any[]> {
  const response = await api.get(`/worlds/${worldId}/dynamique/regions_guerre`, { params: { cid: continentId } });
  return response.data;
}

// ===========================================================================
// Chroniques
// ===========================================================================

export async function getChronique(worldId: string, continentId: number = 0, style: string = 'annales_royales'): Promise<string> {
  const response = await api.get(`/worlds/${worldId}/chronique/texte`, { 
    params: { cid: continentId, style } 
  });
  return response.data.texte;
}

// ===========================================================================
// Cours Royales
// ===========================================================================

export async function getCoursRoyales(worldId: string, continentId: number = 0): Promise<any> {
  const response = await api.get(`/worlds/${worldId}/cours`, { params: { cid: continentId } });
  return response.data;
}

export async function getSouverain(worldId: string, nom: string, niveau: string, continentId: number = 0): Promise<PNJ> {
  const response = await api.get(`/worlds/${worldId}/cours/${niveau}/${nom}/souverain`, { params: { cid: continentId } });
  return response.data;
}

// ===========================================================================
// Météo
// ===========================================================================

export async function getMeteo(worldId: string, x: number, y: number, continentId: number = 0): Promise<Meteo> {
  const response = await api.get(`/worlds/${worldId}/meteo/${x}/${y}`, { params: { cid: continentId } });
  return response.data;
}

export async function getBulletinMeteo(worldId: string, continentId: number = 0): Promise<string> {
  const response = await api.get(`/worlds/${worldId}/meteo/bulletin`, { params: { cid: continentId } });
  return response.data.bulletin;
}

// ===========================================================================
// Combats
// ===========================================================================

export async function getBatailles(worldId: string, continentId: number = 0): Promise<Bataille[]> {
  const response = await api.get(`/worlds/${worldId}/batailles`, { params: { cid: continentId } });
  return response.data;
}

export async function simulerBataille(worldId: string, regionAttId: number, regionDefId: number, continentId: number = 0): Promise<Bataille> {
  const response = await api.post(`/worlds/${worldId}/bataille`, {
    region_att_id: regionAttId,
    region_def_id: regionDefId,
  }, { params: { cid: continentId } });
  return response.data;
}

// ===========================================================================
// Donjons
// ===========================================================================

export async function getDonjons(worldId: string, continentId: number = 0): Promise<Donjon[]> {
  const response = await api.get(`/worlds/${worldId}/donjons`, { params: { cid: continentId } });
  return response.data;
}

export async function genererDonjon(worldId: string, x: number, y: number, difficulte: string, continentId: number = 0): Promise<Donjon> {
  const response = await api.post(`/worlds/${worldId}/donjon`, {
    x, y, difficulte
  }, { params: { cid: continentId } });
  return response.data;
}

// ===========================================================================
// Événements MJ
// ===========================================================================

export async function getEvenements(worldId: string, continentId: number = 0): Promise<EvenementMJ[]> {
  const response = await api.get(`/worlds/${worldId}/evenements`, { params: { cid: continentId } });
  return response.data;
}

export async function declencherEvenement(worldId: string, categorie: string, regionId?: number, continentId: number = 0): Promise<EvenementMJ> {
  const response = await api.post(`/worlds/${worldId}/evenement`, {
    categorie,
    region_id: regionId,
  }, { params: { cid: continentId } });
  return response.data;
}

// ===========================================================================
// Voyages
// ===========================================================================

export async function voyageEnrichi(worldId: string, dep: [number, number], arr: [number, number], continentId: number = 0): Promise<any> {
  const response = await api.post(`/worlds/${worldId}/voyage_enrichi`, {
    dep, arr, cid: continentId
  });
  return response.data;
}

// ===========================================================================
// Audit
// ===========================================================================

export async function getAudit(): Promise<{ ok: boolean; report: string }> {
  const response = await api.get('/audit');
  return response.data;
}
