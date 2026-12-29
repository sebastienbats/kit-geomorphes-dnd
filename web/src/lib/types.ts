// ===========================================================================
// Types pour l'API REST — synchronisés avec server/app.py v2.19.3
// ===========================================================================
// Ce fichier définit tous les types TypeScript utilisés par le frontend
// pour communiquer avec l'API backend FastAPI.
// ===========================================================================

// ===========================================================================
// MONDES
// ===========================================================================

export interface World {
  id: string;
  name: string;
  seed: number;
  created: number;
  params: any;
}

export interface WorldDetails {
  id: string;
  cid: number;
  meta: WorldMeta;
  seed: number;
  heraldique: {
    continent: string;
    royaumes_count: number;
    duches_count: number;
    baronnies_count: number;
  };
  quetes_count: number;
  dynamique_disponible: boolean;
  cours_royales_disponibles: boolean;
}

export interface WorldMeta {
  seed: number;
  w: number;
  h: number;
  royaumes: number;
  ans: number;
  name: string;
  created: number;
  levels: Record<string, { w: number; h: number; scale: string }>;
}

// ===========================================================================
// GRILLES HEXAGONALES
// ===========================================================================

export interface HexTile {
  id: string;
  nom: string;
  fam: string;
  edges: [string, string | null][];
  rotation: number;
}

export interface HexGrid {
  width: number;
  height: number;
  tiles: HexTile[][];
}

export interface HexPosition {
  x: number;
  y: number;
}

// ===========================================================================
// NAVIGATION (NOUVEAU v2.19.3 : ajout de 'monde')
// ===========================================================================

/**
 * Niveaux de navigation fractale.
 * Ordre hiérarchique : monde → continent → royaume → duché → tactique
 * 
 * - 'monde'     : vue d'ensemble des continents (galerie WorldView)
 * - 'continent' : vue continentale (grille ~20×14)
 * - 'royaume'   : vue royaume (grille ~10×7)
 * - 'duche'     : vue duché (grille ~10×10)
 * - 'tactique'  : vue tactique (grille 20×20)
 */
export type NavigationLevel = 'monde' | 'continent' | 'royaume' | 'duche' | 'tactique';

// ===========================================================================
// PANNEAUX LATÉRAUX
// ===========================================================================

export type PanelTab = 'pnj' | 'chronicle' | 'quests' | 'weather' | 'battles' | 'dungeons' | 'mj';

// ===========================================================================
// PNJ & QUÊTES
// ===========================================================================

export interface PNJ {
  id?: string;
  nom: string;
  race: string;
  role: string;
  humeur?: string;
  dialogue_intro?: string;
  dialogue_quete?: string;
  dialogue_rencontre?: string;
  titre_complet?: string;
  titre_donneur?: string;
}

export interface Quete {
  id: string;
  titre: string;
  description: string;
  type_contexte: string;
  difficulte: string;
  statut: string;
  region_id: number;
  pnj_donneur?: PNJ;
}

// ===========================================================================
// HÉRALDIQUE
// ===========================================================================

export interface FicheHeraldique {
  nom: string;
  titre: { titre_complet: string };
  devise: string;
  blason: { description: string };
}

// ===========================================================================
// MONDE DYNAMIQUE & RÉGIONS
// ===========================================================================

export interface MondeDynamique {
  annee: number;
  nb_regions: number;
  population_totale: number;
  moral_moyen: number;
  richesse_totale: number;
  tension_moyenne: number;
  nb_guerres: number;
  nb_alliances: number;
  nb_paix: number;
  nb_rivalites: number;
  regions?: Region[]; // ← NOUVEAU v2.19.3 : utilisé pour les noms de régions
}

export interface Region {
  id: number;
  nom: string;
  population: number;
  moral: number;
  richesse: number;
  tension: number;
  occupation?: { par_region_nom: string; fin_annee: number };
}

// ===========================================================================
// MÉTÉO
// ===========================================================================

export interface Meteo {
  condition: string;
  icon: string;
  intensite: string;
  saison: string;
  mois: string;
  description_base: string;
  impacts: { voyage: number; moral: number; recolte: number };
}

// ===========================================================================
// COMBATS
// ===========================================================================

export interface Bataille {
  id: string;
  annee: number;
  type_nom: string;
  region_att_nom: string;
  region_def_nom: string;
  vainqueur: string;
  pertes_att: number;
  pertes_def: number;
  commandant_att?: PNJ;
  commandant_def?: PNJ;
}

// ===========================================================================
// DONJONS
// ===========================================================================

export interface Donjon {
  id: string;
  theme: string;
  type_nom: string;
  icon: string;
  difficulte: string;
  nb_salles: number;
  position: [number, number];
  salles: SalleDonjon[];
}

export interface SalleDonjon {
  id: number;
  type: string;
  nom: string;
  monstres: string[];
  pieges: string[];
  tresor?: { or: number; objets: string[]; artefact?: string };
  pnj?: PNJ;
}

// ===========================================================================
// ÉVÉNEMENTS MJ
// ===========================================================================

export interface EvenementMJ {
  id: string;
  type: string;
  categorie: string;
  intensite: string;
  icon: string;
  description: string;
  narration: string;
  annee: number;
  region_id: number;
  region_nom: string;
  pnj_impliques: PNJ[];
}

// ===========================================================================
// JOBS
// ===========================================================================

export interface JobStatus {
  status: 'running' | 'done' | 'error';
  stage: string;
  pct: number;
  world: string | null;
}
