// ===========================================================================
// Types pour l'API REST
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
  heraldique: HeraldiqueStats;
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
  levels: {
    continent: { w: number; h: number; scale: string };
    royaume: { w: number; h: number; scale: string };
    duche: { w: number; h: number; scale: string };
    tactique: { w: number; h: number; scale: string };
  };
}

// ===========================================================================
// Types hexagonaux
// ===========================================================================

export interface HexTile {
  id: string;
  nom: string;
  fam: 'PL' | 'FO' | 'MO' | 'DE' | 'MA' | 'EA' | 'JU' | 'TU' | 'VI' | 'CD' | 'DN' | 'UD';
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
// Types PNJ
// ===========================================================================

export interface PNJ {
  id: string;
  nom: string;
  race: string;
  role: string;
  humeur: string;
  dialogue_intro: string;
  titre_complet?: string;
}

export interface PNJDonneur extends PNJ {
  titre_donneur: string;
  dialogue_quete: string;
}

// ===========================================================================
// Types Quêtes
// ===========================================================================

export interface Quete {
  id: string;
  titre: string;
  description: string;
  type_contexte: string;
  difficulte: 'facile' | 'moyenne' | 'élevée' | 'légendaire';
  statut: 'active' | 'completee' | 'echouee';
  region_id: number;
  pnj_donneur?: PNJDonneur;
}

// ===========================================================================
// Types Héraldique
// ===========================================================================

export interface FicheHeraldique {
  nom: string;
  titre: {
    titre_complet: string;
    territoire: string;
    nom_clean: string;
  };
  devise: string;
  blason: {
    description: string;
    couleurs: string[];
    figures: string[];
  };
}

export interface HeraldiqueStats {
  continent: string;
  royaumes_count: number;
  duches_count: number;
  baronnies_count: number;
}

// ===========================================================================
// Types Dynamique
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
  nb_neutres: number;
}

export interface Region {
  id: number;
  nom: string;
  population: number;
  moral: number;
  richesse: number;
  tension: number;
  evenements: Evenement[];
}

export interface Evenement {
  annee: number;
  region_id: number;
  region_nom: string;
  contexte: string;
  nom: string;
  narration: string;
  texte_narratif: string;
}

// ===========================================================================
// Types Météo
// ===========================================================================

export interface Meteo {
  condition: string;
  icon: string;
  intensite: string;
  saison: string;
  mois: string;
  description_base: string;
  impacts: {
    voyage: number;
    moral: number;
    recolte: number;
  };
}

// ===========================================================================
// Types Combats
// ===========================================================================

export interface Bataille {
  id: string;
  annee: number;
  type_bataille: string;
  type_nom: string;
  region_att_id: number;
  region_att_nom: string;
  region_def_id: number;
  region_def_nom: string;
  vainqueur: 'attaquant' | 'defenseur' | 'nul';
  pertes_att: number;
  pertes_def: number;
  commandant_att?: PNJ;
  commandant_def?: PNJ;
}

// ===========================================================================
// Types Donjons
// ===========================================================================

export interface Donjon {
  id: string;
  theme: string;
  type: string;
  type_nom: string;
  difficulte: string;
  nb_salles: number;
  position: [number, number];
  biome: string;
  salles: SalleDonjon[];
}

export interface SalleDonjon {
  id: number;
  type: string;
  nom: string;
  connexions: number[];
  monstres: string[];
  pieges: string[];
  tresor?: {
    or: number;
    objets: string[];
    artefact?: string;
  };
  pnj?: PNJ;
}

// ===========================================================================
// Types Événements MJ
// ===========================================================================

export interface EvenementMJ {
  id: string;
  type: string;
  categorie: 'crise' | 'opportunite' | 'mystere' | 'social' | 'naturel' | 'magique';
  intensite: 'mineure' | 'moyenne' | 'majeure';
  icon: string;
  description: string;
  narration: string;
  annee: number;
  region_id: number;
  region_nom: string;
  consequences: {
    tension?: number;
    moral?: number;
    population?: number;
    richesse?: number;
  };
  pnj_impliques: PNJ[];
  quetes_generees: string[];
}

// ===========================================================================
// Types Navigation
// ===========================================================================

export type NavigationLevel = 'monde' | 'continent' | 'royaume' | 'duche' | 'tactique' | 'interieur';

export interface NavigationState {
  level: NavigationLevel;
  worldId: string | null;
  continentId: number | null;
  regionId: number | null;
  position: HexPosition | null;
}
