// ===========================================================================
// API Client — Kit Géomorphes Web v2.19.2
// ===========================================================================
// Client HTTP centralisé pour communiquer avec le backend FastAPI.
// Tous les endpoints REST sont exposés sous forme de fonctions asynchrones.
// ===========================================================================

import axios from 'axios';
import type {
  World,
  WorldDetails,
  HexGrid,
  PNJ,
  Quete,
  FicheHeraldique,
  MondeDynamique,
  Region,
  Meteo,
  Bataille,
  Donjon,
  EvenementMJ,
  JobStatus,
  NavigationLevel,
} from './types';

// ===========================================================================
// CONFIGURATION AXIOS
// ===========================================================================

const api = axios.create({
  baseURL: '/api',
  timeout: 60000, // 60s pour les générations longues
  headers: {
    'Content-Type': 'application/json',
  },
});

// Intercepteur pour logs en développement
if (process.env.NODE_ENV === 'development') {
  api.interceptors.request.use((config) => {
    console.debug(`[API] ${config.method?.toUpperCase()} ${config.url}`);
    return config;
  });
  api.interceptors.response.use(
    (response) => response,
    (error) => {
      console.error(`[API ERROR] ${error.response?.status} ${error.config?.url}`);
      return Promise.reject(error);
    }
  );
}

// ===========================================================================
// HELPERS — NORMALISATION BACKEND → FRONTEND
// ===========================================================================
// Le backend sérialise les grilles via GH.serialiser_grid_hex() qui peut
// produire plusieurs formats selon la version :
//   - { w, h, grid: [[ [tile, k, e], ... ], ...] }     (tuples)
//   - { w, h, grid: [[ {tile:{...}, k, e}, ... ], ...] } (objets enveloppants)
//   - { width, height, tiles: HexTile[][] }             (déjà normalisé)
// Ces helpers font la traduction et évitent les crashs "undefined .map".
// ===========================================================================

/**
 * Extrait un HexTile d'une cellule quel que soit son format :
 *   - tuple [tile, k, e]
 *   - objet { tile: {...}, k, e }
 *   - objet plat { id, nom, fam, edges, rotation }
 */
function extractTile(cell: any): any {
  if (cell == null) return null;

  // A) Tableau (tuple sérialisé) : [tile, k, e]
  if (Array.isArray(cell)) {
    const inner = cell[0];
    if (inner && typeof inner === 'object' && !Array.isArray(inner)) {
      return {
        id: inner.id ?? '',
        nom: inner.nom ?? inner.name ?? 'Inconnu',
        fam: inner.fam ?? inner.biome ?? 'PL',
        edges: Array.isArray(inner.edges) ? inner.edges : [],
        rotation: typeof cell[1] === 'number' ? cell[1] : (inner.rotation ?? 0),
      };
    }
    // Sous-forme : [ [id,nom,fam,edges], k, e ] (positionnel)
    if (Array.isArray(inner) && inner.length >= 3) {
      return {
        id: inner[0] ?? '',
        nom: inner[1] ?? 'Inconnu',
        fam: inner[2] ?? 'PL',
        edges: inner[3] ?? [],
        rotation: cell[1] ?? 0,
      };
    }
    return null;
  }

  // B) Objet enveloppant la tuile sous une clé
  if (typeof cell === 'object') {
    const wrapped = cell.tile ?? cell.t ?? cell.hex ?? cell.cell;
    if (wrapped && typeof wrapped === 'object') {
      return {
        id: wrapped.id ?? '',
        nom: wrapped.nom ?? wrapped.name ?? 'Inconnu',
        fam: wrapped.fam ?? wrapped.biome ?? 'PL',
        edges: Array.isArray(wrapped.edges) ? wrapped.edges : [],
        rotation: cell.k ?? wrapped.rotation ?? 0,
      };
    }
    // C) Objet plat
    if (cell.fam || cell.biome || cell.id || cell.nom) {
      return {
        id: cell.id ?? '',
        nom: cell.nom ?? cell.name ?? 'Inconnu',
        fam: cell.fam ?? cell.biome ?? 'PL',
        edges: Array.isArray(cell.edges) ? cell.edges : [],
        rotation: cell.rotation ?? cell.k ?? 0,
      };
    }
  }
  return null;
}

/**
 * Normalise la réponse backend en HexGrid { width, height, tiles }.
 * Gère les formats { w,h,grid }, { width,height,tiles }, { cells }, et tableau brut.
 */
function normalizeHexGrid(data: any): HexGrid {
  if (!data) return { width: 0, height: 0, tiles: [] };

  // Localiser la grille brute dans le payload
  let rawGrid: any[] | null = null;
  if (Array.isArray(data)) rawGrid = data;
  else if (Array.isArray(data.grid)) rawGrid = data.grid;
  else if (Array.isArray(data.tiles)) rawGrid = data.tiles;
  else if (Array.isArray(data.cells)) rawGrid = data.cells;

  if (!rawGrid) return { width: 0, height: 0, tiles: [] };

  const height = rawGrid.length;
  const width = height > 0 ? (rawGrid[0]?.length ?? 0) : 0;

  const tiles: any[][] = rawGrid.map((row: any[]) =>
    (row ?? []).map((cell: any) =>
      extractTile(cell) ?? {
        id: '',
        nom: 'Inconnu',
        fam: 'PL',
        edges: [],
        rotation: 0,
      }
    )
  );

  return {
    width: data.width ?? data.w ?? width,
    height: data.height ?? data.h ?? height,
    tiles,
  };
}

/**
 * Normalise un fichier de politique (pol_*.json / monde_hex.json).
 * Le backend stocke les régions sous la clé "royaumes" ; on les mappe
 * en "regions" pour le frontend. Gère aussi un payload de type grille
 * (fallback) et un objet déjà au bon format.
 */
function normalizePolitique(data: any): {
  realm: number[][];
  caps: [number, number][];
  regions: any[];
  bords?: any[];
  peages?: any[];
} {
  if (!data) return { realm: [], caps: [], regions: [] };
  const realm = Array.isArray(data.realm) ? data.realm : [];
  const caps = Array.isArray(data.caps)
    ? data.caps.map((c: any) => (Array.isArray(c) ? [c[0], c[1]] : c))
    : [];
  const regions = Array.isArray(data.regions)
    ? data.regions
    : Array.isArray(data.royaumes)
    ? data.royaumes
    : [];

  return {
    realm,
    caps,
    regions,
    bords: Array.isArray(data.bords) ? data.bords : [],
    peages: Array.isArray(data.peages) ? data.peages : [],
  };
}

// ===========================================================================
// MONDES / JOBS
// ===========================================================================

/** Liste tous les mondes disponibles */
export const getWorlds = async (): Promise<World[]> =>
  (await api.get('/worlds')).data;

/** Récupère les détails d'un monde */
export const getWorldDetails = async (wid: string, cid = 0): Promise<WorldDetails> =>
  (await api.get(`/worlds/${wid}`, { params: { cid } })).data;

/** Crée un nouveau monde (job asynchrone) */
export const createWorld = async (params: {
  name?: string;
  seed?: number;
  w?: number;
  h?: number;
  royaumes?: number;
  ans?: number;
  n_continents?: number;
  continents_sizes?: { w: number; h: number; royaumes: number }[];
}): Promise<{ world_id: string; job_id: string; seed: number; n_continents: number }> =>
  (await api.post('/worlds', params)).data;

/** Supprime un monde (si l'endpoint existe côté backend) */
export const deleteWorld = async (wid: string): Promise<void> =>
  await api.delete(`/worlds/${wid}`);

/** Récupère le statut d'un job de génération */
export const getJobStatus = async (jid: string): Promise<JobStatus> =>
  (await api.get(`/jobs/${jid}`)).data;

// ===========================================================================
// HEXMAPS & POLITIQUE
// ===========================================================================

/**
 * Récupère une carte hexagonale à un niveau donné.
 * FIX v2.19.2 :
 *   1. utilise l'endpoint multi-continents (respecte cid + gzip backend)
 *   2. normalise le format backend (tuples/objets w/h/grid) → frontend (width/height/tiles)
 */
export const getHexGrid = async (
  wid: string,
  level: NavigationLevel,
  cid = 0
): Promise<HexGrid> => {
  const raw = (await api.get(`/worlds/${wid}/continent/${cid}/hex/${level}`)).data;
  return normalizeHexGrid(raw);
};

/** Récupère les infos d'une tuile spécifique */
export const getTileInfo = async (
  wid: string,
  x: number,
  y: number,
  cid = 0
) =>
  (await api.get(`/worlds/${wid}/tuile/${x}/${y}`, { params: { cid } })).data;

/** URL de l'image PNG d'un intérieur de tuile */
export const getInteriorImageUrl = (
  wid: string,
  x: number,
  y: number,
  cid = 0,
  sat = 1.0
): string =>
  `/api/worlds/${wid}/interieur/${x}/${y}?cid=${cid}&sat=${sat}`;

/**
 * Récupère la politique (realm) d'un continent pour dessiner les frontières.
 * FIX v2.19.2 : pointe sur /data/pol_{level} (pol_continent.json, pol_royaume.json, etc.)
 * avec fallback sur /data/monde_hex pour le realm tactique.
 */
export const getPolitique = async (
  wid: string,
  level: NavigationLevel,
  cid = 0
): Promise<{ realm: number[][]; caps: [number, number][]; regions: any[]; bords?: any[]; peages?: any[] }> => {
  try {
    const raw = (await api.get(`/worlds/${wid}/continent/${cid}/data/pol_${level}`)).data;
    return normalizePolitique(raw);
  } catch {
    // Fallback : monde_hex (realm tactique)
    try {
      const raw = (await api.get(`/worlds/${wid}/continent/${cid}/data/monde_hex`)).data;
      return normalizePolitique(raw);
    } catch {
      return normalizePolitique(null);
    }
  }
};

/** Récupère les données brutes d'un continent */
export const getContinentData = async (
  wid: string,
  cid: number,
  key: string
): Promise<any> =>
  (await api.get(`/worlds/${wid}/continent/${cid}/data/${key}`)).data;

// ===========================================================================
// DYNAMIQUE
// ===========================================================================

/** Récupère les statistiques du monde dynamique */
export const getMondeDynamique = async (
  wid: string,
  cid = 0
): Promise<MondeDynamique> =>
  (await api.get(`/worlds/${wid}/dynamique`, { params: { cid } })).data;

/** Récupère la liste des régions en guerre */
export const getRegionsEnGuerre = async (
  wid: string,
  cid = 0
): Promise<[number, number, string, string][]> =>
  (await api.get(`/worlds/${wid}/dynamique/regions_guerre`, { params: { cid } })).data;

/** Récupère la liste des rivalités */
export const getRivalites = async (wid: string, cid = 0) =>
  (await api.get(`/worlds/${wid}/dynamique/rivalites`, { params: { cid } })).data;

/** Récupère la liste des alliances */
export const getAlliances = async (wid: string, cid = 0) =>
  (await api.get(`/worlds/${wid}/dynamique/alliances`, { params: { cid } })).data;

/** Simule N années supplémentaires */
export const simulerAnnees = async (
  wid: string,
  cid = 0,
  annees = 1,
  style = 'annales_royales'
) =>
  (await api.get(`/worlds/${wid}/dynamique/simuler`, {
    params: { cid, annees, style },
  })).data;

// ===========================================================================
// HÉRALDIQUE
// ===========================================================================

/** Récupère les fiches héraldiques complètes */
export const getFichesHeraldique = async (
  wid: string,
  cid = 0
): Promise<{
  continent: FicheHeraldique;
  royaumes: FicheHeraldique[];
  duches: FicheHeraldique[];
  baronnies: FicheHeraldique[];
}> => (await api.get(`/worlds/${wid}/heraldique`, { params: { cid } })).data;

/** Récupère la feuille de blasons (texte) */
export const getFeuilleBlasons = async (wid: string, cid = 0) =>
  (await api.get(`/worlds/${wid}/heraldique/blasons`, { params: { cid } })).data;

// ===========================================================================
// COURS ROYALES
// ===========================================================================

/** Récupère toutes les cours royales */
export const getCoursRoyales = async (wid: string, cid = 0) =>
  (await api.get(`/worlds/${wid}/cours`, { params: { cid } })).data;

/** Récupère le résumé textuel des cours royales */
export const getCoursResume = async (wid: string, cid = 0) =>
  (await api.get(`/worlds/${wid}/cours/resume`, { params: { cid } })).data;

/** Récupère une cour spécifique (royaume, duche, baronnie) */
export const getCourSpecifique = async (
  wid: string,
  niveau: string,
  nom: string,
  cid = 0
) =>
  (await api.get(`/worlds/${wid}/cours/${niveau}/${nom}`, { params: { cid } })).data;

/** Récupère le souverain d'un territoire */
export const getSouverain = async (
  wid: string,
  nom: string,
  niveau = 'royaume',
  cid = 0
): Promise<PNJ> =>
  (await api.get(`/worlds/${wid}/cours/${niveau}/${nom}/souverain`, {
    params: { cid },
  })).data;

/** Récupère les conseillers d'un territoire */
export const getConseillers = async (
  wid: string,
  nom: string,
  niveau = 'royaume',
  cid = 0
) =>
  (await api.get(`/worlds/${wid}/cours/${niveau}/${nom}/conseillers`, {
    params: { cid },
  })).data;

// ===========================================================================
// QUÊTES
// ===========================================================================

/** Récupère les quêtes avec filtres optionnels */
export const getQuests = async (
  wid: string,
  cid = 0,
  filters?: {
    type_contexte?: string;
    difficulte?: string;
    statut?: string;
    region_id?: number;
    race_donneur?: string;
  }
): Promise<Quete[]> =>
  (await api.get(`/worlds/${wid}/quetes`, { params: { cid, ...filters } })).data;

/** Récupère une quête spécifique avec son PNJ donneur */
export const getQuestWithPNJ = async (
  wid: string,
  qid: string,
  cid = 0
): Promise<Quete> =>
  (await api.get(`/worlds/${wid}/quetes/${qid}`, { params: { cid } })).data;

/** Récupère les statistiques des quêtes */
export const getQuestStats = async (wid: string, cid = 0) =>
  (await api.get(`/worlds/${wid}/quetes/stats`, { params: { cid } })).data;

/** Met à jour le statut d'une quête */
export const updateQuestStatus = async (
  wid: string,
  qid: string,
  nouveauStatut: string,
  cid = 0
) =>
  (await api.patch(`/worlds/${wid}/quetes/${qid}`, { statut: nouveauStatut }, {
    params: { cid },
  })).data;

// ===========================================================================
// CHRONIQUES  (FIX v2.19.2 : extraction .texte si objet)
// ===========================================================================

/** Récupère la chronique brute (JSON) */
export const getChroniqueBrute = async (wid: string, cid = 0) =>
  (await api.get(`/worlds/${wid}/chronique`, { params: { cid } })).data;

/** Récupère la chronique sous forme de texte narratif */
export const getChronique = async (
  wid: string,
  cid = 0,
  style = 'annales_royales'
): Promise<string> => {
  const d = (await api.get(`/worlds/${wid}/chronique/texte`, { params: { cid, style } })).data;
  return typeof d === 'string' ? d : (d?.texte ?? '');
};

/** Récupère la chronique d'une région spécifique */
export const getChroniqueRegion = async (
  wid: string,
  regionId: number,
  cid = 0,
  style = 'annales_royales'
): Promise<string> => {
  const d = (await api.get(`/worlds/${wid}/chronique/region/${regionId}`, { params: { cid, style } })).data;
  return typeof d === 'string' ? d : (d?.texte ?? '');
};

// ===========================================================================
// MÉTÉO  (FIX v2.19.2 : extraction .bulletin si objet)
// ===========================================================================

/** Récupère la météo actuelle à une position (x, y) */
export const getMeteo = async (
  wid: string,
  x: number,
  y: number,
  cid = 0
): Promise<Meteo> =>
  (await api.get(`/worlds/${wid}/meteo/${x}/${y}`, { params: { cid } })).data;

/** Récupère la météo d'une région */
export const getMeteoRegion = async (
  wid: string,
  regionId: number,
  cid = 0
) =>
  (await api.get(`/worlds/${wid}/meteo/region/${regionId}`, {
    params: { cid },
  })).data;

/** Récupère les prévisions météo pour N mois */
export const getMeteoPrevision = async (
  wid: string,
  x: number,
  y: number,
  nbMois = 3,
  cid = 0
) =>
  (await api.get(`/worlds/${wid}/meteo/prevision/${x}/${y}`, {
    params: { cid, nb_mois: nbMois },
  })).data;

/** Récupère le bulletin météo complet du continent */
export const getMeteoBulletin = async (
  wid: string,
  cid = 0
): Promise<string> => {
  const d = (await api.get(`/worlds/${wid}/meteo/bulletin`, { params: { cid } })).data;
  return typeof d === 'string' ? d : (d?.bulletin ?? '');
};

// ===========================================================================
// COMBATS
// ===========================================================================

/** Récupère l'historique des batailles */
export const getBatailles = async (
  wid: string,
  cid = 0,
  filters?: { region_id?: number; annee?: number }
): Promise<Bataille[]> =>
  (await api.get(`/worlds/${wid}/batailles`, {
    params: { cid, ...filters },
  })).data;

/** Récupère les statistiques globales des batailles */
export const getBattleStats = async (wid: string, cid = 0) =>
  (await api.get(`/worlds/${wid}/batailles/stats`, { params: { cid } })).data;

/** Simule une bataille entre deux régions */
export const simulerBataille = async (
  wid: string,
  attId: number,
  defId: number,
  cid = 0,
  typeBataille?: string,
  echelle = 'mixte'
): Promise<Bataille> =>
  (await api.post(
    `/worlds/${wid}/bataille`,
    {
      region_att_id: attId,
      region_def_id: defId,
      type_bataille: typeBataille,
      echelle,
    },
    { params: { cid } }
  )).data;

/** Récupère le récit narratif d'une bataille */
export const getRecitBataille = async (
  wid: string,
  batailleId: string,
  cid = 0,
  style = 'annales_royales'
): Promise<string> => {
  const d = (await api.get(`/worlds/${wid}/batailles/${batailleId}/recit`, {
    params: { cid, style },
  })).data;
  return typeof d === 'string' ? d : (d?.texte ?? '');
};

/** Récupère le bulletin textuel des dernières batailles */
export const getBattleBulletin = async (
  wid: string,
  cid = 0,
  maxBatailles = 10
): Promise<string> => {
  const d = (await api.get(`/worlds/${wid}/batailles/bulletin`, {
    params: { cid, max_batailles: maxBatailles },
  })).data;
  return typeof d === 'string' ? d : (d?.bulletin ?? '');
};

// ===========================================================================
// DONJONS
// ===========================================================================

/** Liste tous les donjons générés pour un monde */
export const getDonjons = async (
  wid: string,
  cid = 0
): Promise<Donjon[]> =>
  (await api.get(`/worlds/${wid}/donjons`, { params: { cid } })).data;

/** Génère un donjon à une position donnée */
export const genererDonjon = async (
  wid: string,
  x: number,
  y: number,
  difficulte = 'moyenne',
  cid = 0,
  typeDonjon?: string
): Promise<Donjon> =>
  (await api.post(
    `/worlds/${wid}/donjon`,
    { x, y, difficulte, type_donjon: typeDonjon },
    { params: { cid } }
  )).data;

/** Récupère un donjon existant par son ID */
export const getDonjon = async (
  wid: string,
  donjonId: string,
  cid = 0
): Promise<Donjon> =>
  (await api.get(`/worlds/${wid}/donjon/${donjonId}`, {
    params: { cid },
  })).data;

/** Régénère les monstres d'un donjon */
export const regenDonjonMonstres = async (
  wid: string,
  donjonId: string,
  cid = 0
): Promise<Donjon> =>
  (await api.post(`/worlds/${wid}/donjon/${donjonId}/regen`, {}, {
    params: { cid },
  })).data;

/** Récupère le résumé textuel d'un donjon */
export const getDonjonResume = async (
  wid: string,
  donjonId: string,
  cid = 0
): Promise<string> => {
  const d = (await api.get(`/worlds/${wid}/donjon/${donjonId}/resume`, {
    params: { cid },
  })).data;
  return typeof d === 'string' ? d : (d?.resume ?? '');
};

/** Récupère les statistiques d'un donjon */
export const getDonjonStats = async (
  wid: string,
  donjonId: string,
  cid = 0
) =>
  (await api.get(`/worlds/${wid}/donjon/${donjonId}/stats`, {
    params: { cid },
  })).data;

// ===========================================================================
// ÉVÉNEMENTS MJ
// ===========================================================================

/** Récupère les événements, éventuellement filtrés */
export const getEvenements = async (
  wid: string,
  cid = 0,
  filters?: { categorie?: string; region_id?: number }
): Promise<EvenementMJ[]> =>
  (await api.get(`/worlds/${wid}/evenements`, {
    params: { cid, ...filters },
  })).data;

/** Déclenche manuellement un événement MJ */
export const declencherEvenement = async (
  wid: string,
  categorie: 'crise' | 'opportunite' | 'mystere' | 'social' | 'naturel' | 'magique',
  regionId?: number,
  intensite?: 'mineure' | 'moyenne' | 'majeure',
  cid = 0
): Promise<EvenementMJ> =>
  (await api.post(
    `/worlds/${wid}/evenement`,
    { categorie, region_id: regionId, intensite },
    { params: { cid } }
  )).data;

/** Récupère les statistiques globales des événements */
export const getEvenementStats = async (wid: string, cid = 0) =>
  (await api.get(`/worlds/${wid}/evenements/stats`, { params: { cid } })).data;

/** Récupère les chaînes narratives actives */
export const getChainesActives = async (wid: string, cid = 0) =>
  (await api.get(`/worlds/${wid}/evenements/chaines`, { params: { cid } })).data;

/** Récupère l'historique d'une chaîne spécifique */
export const getChaineEvenements = async (
  wid: string,
  chaineId: string,
  cid = 0
) =>
  (await api.get(`/worlds/${wid}/evenements/chaines/${chaineId}`, {
    params: { cid },
  })).data;

/** Récupère le bulletin textuel des événements */
export const getEvenementBulletin = async (
  wid: string,
  cid = 0,
  maxEvenements = 10
): Promise<string> => {
  const d = (await api.get(`/worlds/${wid}/evenements/bulletin`, {
    params: { cid, max_evenements: maxEvenements },
  })).data;
  return typeof d === 'string' ? d : (d?.bulletin ?? '');
};

// ===========================================================================
// PNJ DE RENCONTRE
// ===========================================================================

/** Génère un PNJ pour une rencontre à une position donnée */
export const getPNJRencontre = async (
  wid: string,
  x: number,
  y: number,
  type: string,
  cid = 0
): Promise<PNJ | null> => {
  try {
    const r = (await api.get(`/worlds/${wid}/pnj/${x}/${y}/${type}`, {
      params: { cid },
    })).data;
    return r.pnj || null;
  } catch {
    return null;
  }
};

// ===========================================================================
// VOYAGES
// ===========================================================================

/** Voyage simple (sans PNJ) */
export const voyage = async (
  wid: string,
  dep: [number, number],
  arr: [number, number],
  cid = 0
) =>
  (await api.post(`/worlds/${wid}/voyage`, { dep, arr, cid })).data;

/** Voyage enrichi avec PNJ rencontrés */
export const voyageEnrichi = async (
  wid: string,
  dep: [number, number],
  arr: [number, number],
  cid = 0
) =>
  (await api.post(`/worlds/${wid}/voyage_enrichi`, { dep, arr, cid })).data;

/** Récupère le récit textuel d'un voyage */
export const getRecitVoyage = async (
  wid: string,
  dep: [number, number],
  arr: [number, number],
  cid = 0,
  style = 'annales_royales'
): Promise<string> => {
  const d = (await api.get(`/worlds/${wid}/voyage/recit`, {
    params: {
      cid,
      dep_x: dep[0],
      dep_y: dep[1],
      arr_x: arr[0],
      arr_y: arr[1],
      style,
    },
  })).data;
  return typeof d === 'string' ? d : (d?.texte ?? '');
};

// ===========================================================================
// TABLES LOCALES
// ===========================================================================

/** Récupère la table locale à une position */
export const getTableLocale = async (
  wid: string,
  x: number,
  y: number,
  cid = 0
) =>
  (await api.get(`/worlds/${wid}/tables/local`, {
    params: { cid, x, y },
  })).data;

// ===========================================================================
// EXPORTS
// ===========================================================================

/** Déclenche la génération de l'atlas PDF */
export const triggerAtlas = async (wid: string) =>
  (await api.post(`/worlds/${wid}/atlas`)).data;

/** Déclenche la génération du module Foundry */
export const triggerFoundry = async (wid: string) =>
  (await api.post(`/worlds/${wid}/foundry`)).data;

// ===========================================================================
// AUDIT
// ===========================================================================

/** Audit de l'intégrité des modules hexagonaux */
export const getAudit = async (): Promise<{ ok: boolean; report: string }> =>
  (await api.get('/audit')).data;

// ===========================================================================
// CATALOGUE
// ===========================================================================

/** Catalogue des tuiles hexagonales */
export const getCatalog = async () =>
  (await api.get('/catalog')).data;

/** Liste des IDs de tuiles ouvrables */
export const getOpenable = async () =>
  (await api.get('/openable')).data;
