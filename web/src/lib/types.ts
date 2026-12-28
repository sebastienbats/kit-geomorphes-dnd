// Types pour l'API REST — synchronisés avec server/app.py v2.18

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

export interface FicheHeraldique {
  nom: string;
  titre: { titre_complet: string };
  devise: string;
  blason: { description: string };
}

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

export interface Meteo {
  condition: string;
  icon: string;
  intensite: string;
  saison: string;
  mois: string;
  description_base: string;
  impacts: { voyage: number; moral: number; recolte: number };
}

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

export interface JobStatus {
  status: 'running' | 'done' | 'error';
  stage: string;
  pct: number;
  world: string | null;
}

export type NavigationLevel = 'continent' | 'royaume' | 'duche' | 'tactique';

export type PanelTab = 'pnj' | 'chronicle' | 'quests' | 'weather' | 'battles' | 'dungeons' | 'mj';
