import axios from 'axios';
import type {
  World, WorldDetails, HexGrid, PNJ, Quete, FicheHeraldique,
  MondeDynamique, Region, Meteo, Bataille, Donjon, EvenementMJ,
  JobStatus, NavigationLevel
} from './types';

const api = axios.create({ baseURL: '/api', timeout: 60000 });

// ============ MONDES ============
export const getWorlds = async (): Promise<World[]> =>
  (await api.get('/worlds')).data;

export const getWorldDetails = async (wid: string, cid = 0): Promise<WorldDetails> =>
  (await api.get(`/worlds/${wid}`, { params: { cid } })).data;

export const createWorld = async (params: {
  name?: string; seed?: number; w?: number; h?: number;
  royaumes?: number; ans?: number; n_continents?: number;
}): Promise<{ world_id: string; job_id: string; seed: number }> =>
  (await api.post('/worlds', params)).data;

export const getJobStatus = async (jid: string): Promise<JobStatus> =>
  (await api.get(`/jobs/${jid}`)).data;

// ============ HEXMAPS ============
export const getHexGrid = async (wid: string, level: NavigationLevel, cid = 0): Promise<HexGrid> =>
  (await api.get(`/worlds/${wid}/hex/${level}`, { params: { cid } })).data;

export const getTileInfo = async (wid: string, x: number, y: number, cid = 0) =>
  (await api.get(`/worlds/${wid}/tuile/${x}/${y}`, { params: { cid } })).data;

export const getInteriorImage = (wid: string, x: number, y: number, cid = 0): string =>
  `/api/worlds/${wid}/interieur/${x}/${y}?cid=${cid}`;

// ============ DYNAMIQUE ============
export const getMondeDynamique = async (wid: string, cid = 0): Promise<MondeDynamique> =>
  (await api.get(`/worlds/${wid}/dynamique`, { params: { cid } })).data;

export const getRegionsEnGuerre = async (wid: string, cid = 0) =>
  (await api.get(`/worlds/${wid}/dynamique/regions_guerre`, { params: { cid } })).data;

export const getRivalites = async (wid: string, cid = 0) =>
  (await api.get(`/worlds/${wid}/dynamique/rivalites`, { params: { cid } })).data;

export const getAlliances = async (wid: string, cid = 0) =>
  (await api.get(`/worlds/${wid}/dynamique/alliances`, { params: { cid } })).data;

export const simulerAnnees = async (wid: string, cid = 0, annees = 1) =>
  (await api.get(`/worlds/${wid}/dynamique/simuler`, { params: { cid, annees } })).data;

// ============ HÉRALDIQUE ============
export const getFichesHeraldique = async (wid: string, cid = 0) =>
  (await api.get(`/worlds/${wid}/heraldique`, { params: { cid } })).data;

// ============ COURS ROYALES ============
export const getCoursRoyales = async (wid: string, cid = 0) =>
  (await api.get(`/worlds/${wid}/cours`, { params: { cid } })).data;

export const getSouverain = async (wid: string, nom: string, niveau = 'royaume', cid = 0): Promise<PNJ> =>
  (await api.get(`/worlds/${wid}/cours/${niveau}/${nom}/souverain`, { params: { cid } })).data;

// ============ QUÊTES ============
export const getQuests = async (wid: string, cid = 0, filters?: any): Promise<Quete[]> =>
  (await api.get(`/worlds/${wid}/quetes`, { params: { cid, ...filters } })).data;

export const getQuestWithPNJ = async (wid: string, qid: string, cid = 0): Promise<Quete> =>
  (await api.get(`/worlds/${wid}/quetes/${qid}`, { params: { cid } })).data;

export const getQuestStats = async (wid: string, cid = 0) =>
  (await api.get(`/worlds/${wid}/quetes/stats`, { params: { cid } })).data;

// ============ CHRONIQUES ============
export const getChronique = async (wid: string, cid = 0, style = 'annales_royales'): Promise<string> =>
  (await api.get(`/worlds/${wid}/chronique/texte`, { params: { cid, style } })).data;

// ============ MÉTÉO ============
export const getMeteo = async (wid: string, x: number, y: number, cid = 0): Promise<Meteo> =>
  (await api.get(`/worlds/${wid}/meteo/${x}/${y}`, { params: { cid } })).data;

export const getMeteoRegion = async (wid: string, rid: number, cid = 0) =>
  (await api.get(`/worlds/${wid}/meteo/region/${rid}`, { params: { cid } })).data;

export const getMeteoBulletin = async (wid: string, cid = 0): Promise<string> =>
  (await api.get(`/worlds/${wid}/meteo/bulletin`, { params: { cid } })).data;

// ============ COMBATS ============
export const getBatailles = async (wid: string, cid = 0): Promise<Bataille[]> =>
  (await api.get(`/worlds/${wid}/batailles`, { params: { cid } })).data;

export const getBattleStats = async (wid: string, cid = 0) =>
  (await api.get(`/worlds/${wid}/batailles/stats`, { params: { cid } })).data;

export const simulerBataille = async (wid: string, attId: number, defId: number, cid = 0): Promise<Bataille> =>
  (await api.post(`/worlds/${wid}/bataille`, { region_att_id: attId, region_def_id: defId }, { params: { cid } })).data;

export const getBattleBulletin = async (wid: string, cid = 0): Promise<string> =>
  (await api.get(`/worlds/${wid}/batailles/bulletin`, { params: { cid } })).data;

// ============ DONJONS ============
export const getDonjons = async (wid: string, cid = 0): Promise<Donjon[]> =>
  (await api.get(`/worlds/${wid}/donjons`, { params: { cid } })).data;

export const genererDonjon = async (wid: string, x: number, y: number, difficulte = 'moyenne', cid = 0): Promise<Donjon> =>
  (await api.post(`/worlds/${wid}/donjon`, { x, y, difficulte }, { params: { cid } })).data;

export const getDonjon = async (wid: string, did: string, cid = 0): Promise<Donjon> =>
  (await api.get(`/worlds/${wid}/donjon/${did}`, { params: { cid } })).data;

// ============ ÉVÉNEMENTS MJ ============
export const getEvenements = async (wid: string, cid = 0): Promise<EvenementMJ[]> =>
  (await api.get(`/worlds/${wid}/evenements`, { params: { cid } })).data;

export const declencherEvenement = async (wid: string, categorie: string, regionId?: number, cid = 0): Promise<EvenementMJ> =>
  (await api.post(`/worlds/${wid}/evenement`, { categorie, region_id: regionId }, { params: { cid } })).data;

export const getEvenementStats = async (wid: string, cid = 0) =>
  (await api.get(`/worlds/${wid}/evenements/stats`, { params: { cid } })).data;

export const getEvenementBulletin = async (wid: string, cid = 0): Promise<string> =>
  (await api.get(`/worlds/${wid}/evenements/bulletin`, { params: { cid } })).data;

// ============ PNJ RENCONTRE ============
export const getPNJRencontre = async (wid: string, x: number, y: number, type: string, cid = 0): Promise<PNJ | null> => {
  try {
    const r = (await api.get(`/worlds/${wid}/pnj/${x}/${y}/${type}`, { params: { cid } })).data;
    return r.pnj || null;
  } catch { return null; }
};

// ============ AUDIT ============
export const getAudit = async () => (await api.get('/audit')).data;
