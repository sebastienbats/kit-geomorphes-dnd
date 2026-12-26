#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
MÉTÉO DYNAMIQUE HEXAGONALE (v1.0)
==================================
Simule une météo cohérente basée sur le biome, la saison et la géographie.

CARACTÉRISTIQUES :
  * Granularité : par groupe d'hexagones (cohérence régionale)
  * Fréquence : changement mensuel
  * Événements rares : tempêtes, blizzards, éclipses (1-2/an)
  * Impact gameplay : léger (-10% vitesse voyage en pluie, etc.)
  * Narration détaillée : descriptions immersives
  * Intégration : monde dynamique (dynamique_hex.py)

ARCHITECTURE :
  - SAISONS : cycle saisonnier (4 saisons × 3 mois)
  - CONDITIONS_METEO : catalogue des conditions possibles
  - TABLES_CORRESPONDANCE : biome × saison → conditions probables
  - generer_meteo_groupe() : météo cohérente sur groupe d'hexagones
  - get_meteo_actuelle() : météo à une position (x, y)
  - get_prevision_meteo() : prévisions sur N mois
  - appliquer_impacts_meteo() : modifier le monde dynamique
  - generer_description_meteo() : narration détaillée
  - sauvegarder_meteo() / charger_meteo() : persistance JSON
"""
import random
import json
import math
from pathlib import Path
from collections import defaultdict

# ===========================================================================
# 1) CONSTANTES : SAISONS, CONDITIONS, BIOMES
# ===========================================================================
SAISONS = ["printemps", "été", "automne", "hiver"]

MOIS_PAR_SAISON = {
    "printemps": ["mars", "avril", "mai"],
    "été": ["juin", "juillet", "août"],
    "automne": ["septembre", "octobre", "novembre"],
    "hiver": ["décembre", "janvier", "février"],
}

CONDITIONS_METEO = {
    # Conditions normales
    "ensoleille": {
        "icon": "☀️",
        "intensite": "normale",
        "description_base": "Un soleil radieux illumine la région",
        "impacts": {"voyage": 1.0, "moral": +0.02, "recolte": 1.1},
    },
    "nuageux": {
        "icon": "☁️",
        "intensite": "normale",
        "description_base": "Des nuages gris couvrent le ciel",
        "impacts": {"voyage": 1.0, "moral": 0.0, "recolte": 1.0},
    },
    "couvert": {
        "icon": "🌥️",
        "intensite": "normale",
        "description_base": "Un ciel lourd et menaçant pèse sur la région",
        "impacts": {"voyage": 0.95, "moral": -0.01, "recolte": 0.95},
    },
    # Précipitations
    "pluie_legere": {
        "icon": "🌦️",
        "intensite": "legere",
        "description_base": "Une pluie fine tombe sur les terres",
        "impacts": {"voyage": 0.90, "moral": -0.02, "recolte": 1.05},
    },
    "pluie": {
        "icon": "🌧️",
        "intensite": "normale",
        "description_base": "La pluie bat les campagnes sans répit",
        "impacts": {"voyage": 0.80, "moral": -0.03, "recolte": 1.10},
    },
    "averse": {
        "icon": "⛈️",
        "intensite": "forte",
        "description_base": "Une averse torrentielle s'abat sur la région",
        "impacts": {"voyage": 0.60, "moral": -0.05, "recolte": 1.15},
    },
    # Neige et froid
    "neige_legere": {
        "icon": "🌨️",
        "intensite": "legere",
        "description_base": "De légers flocons tourbillonnent dans l'air",
        "impacts": {"voyage": 0.85, "moral": -0.02, "recolte": 0.80},
    },
    "neige": {
        "icon": "❄️",
        "intensite": "normale",
        "description_base": "La neige recouvre les chemins d'un manteau blanc",
        "impacts": {"voyage": 0.70, "moral": -0.04, "recolte": 0.60},
    },
    "blizzard": {
        "icon": "🌬️",
        "intensite": "extreme",
        "description_base": "Un blizzard furieux balaye la région",
        "impacts": {"voyage": 0.30, "moral": -0.10, "recolte": 0.20},
    },
    # Phénomènes spéciaux
    "brouillard": {
        "icon": "🌫️",
        "intensite": "normale",
        "description_base": "Un brouillard épais enveloppe les terres",
        "impacts": {"voyage": 0.70, "moral": -0.03, "recolte": 1.0},
    },
    "vent_fort": {
        "icon": "💨",
        "intensite": "forte",
        "description_base": "Un vent violent souffle sans discontinuer",
        "impacts": {"voyage": 0.75, "moral": -0.03, "recolte": 0.90},
    },
    "tempete": {
        "icon": "⚡",
        "intensite": "extreme",
        "description_base": "Une tempête déchaînée s'abat sur la région",
        "impacts": {"voyage": 0.40, "moral": -0.08, "recolte": 0.70},
    },
    "canicule": {
        "icon": "🔥",
        "intensite": "extreme",
        "description_base": "Une chaleur écrasante accable la région",
        "impacts": {"voyage": 0.70, "moral": -0.06, "recolte": 0.60},
    },
    # Conditions désertiques
    "secheresse": {
        "icon": "🏜️",
        "intensite": "forte",
        "description_base": "Une sécheresse implacable dessèche les terres",
        "impacts": {"voyage": 0.85, "moral": -0.05, "recolte": 0.40},
    },
    # Conditions marécageuses
    "brume_marais": {
        "icon": "🌁",
        "intensite": "normale",
        "description_base": "Une brume malsaine s'élève des marais",
        "impacts": {"voyage": 0.75, "moral": -0.04, "recolte": 0.95},
    },
}

# Événements météorologiques rares (1-2 par an)
EVENEMENTS_RARES = {
    "eclipse_solaire": {
        "icon": "🌑",
        "probabilite": 0.005,  # 0.5% par mois
        "duree_mois": 1,
        "description": "Une éclipse solaire plonge le monde dans les ténèbres",
        "impacts": {"voyage": 0.50, "moral": -0.15, "recolte": 0.80},
        "narration": [
            "Le soleil s'est obscurci en plein jour, et les oiseaux se sont tus.",
            "Une éclipse terrifiante a frappé la région, semant la panique parmi le peuple.",
            "Les anciens racontent que le ciel s'est voilé, signe des dieux en colère.",
        ],
    },
    "pluie_de_meteores": {
        "icon": "☄️",
        "probabilite": 0.003,
        "duree_mois": 1,
        "description": "Une pluie de météores illumine le ciel nocturne",
        "impacts": {"voyage": 0.90, "moral": +0.05, "recolte": 1.0},
        "narration": [
            "Des étoiles filantes ont traversé le ciel, offrant un spectacle magique.",
            "Une pluie de météores a illuminé la nuit, émerveillant les voyageurs.",
            "Les bardes chantent encore la nuit où le ciel s'est embrasé d'étoiles.",
        ],
    },
    "aurores_boreales": {
        "icon": "🌌",
        "probabilite": 0.01,
        "duree_mois": 1,
        "description": "Des aurores boréales dansent dans le ciel",
        "impacts": {"voyage": 1.0, "moral": +0.08, "recolte": 1.0},
        "narration": [
            "Des voiles de lumière verte et violette ont dansé au-dessus des terres.",
            "Les aurores boréales ont illuminé la nuit d'un spectacle féerique.",
            "Les paysans ont vu des rideaux de lumière colorée traverser le ciel.",
        ],
    },
    "tempete_magique": {
        "icon": "✨",
        "probabilite": 0.002,
        "duree_mois": 1,
        "description": "Une tempête magique déferle sur la région",
        "impacts": {"voyage": 0.50, "moral": -0.10, "recolte": 0.70},
        "narration": [
            "Des éclairs arcadiques ont déchiré le ciel, accompagnés de murmures étranges.",
            "Une tempête magique a frappé la région, laissant des traces mystérieuses.",
            "Les mages parlent encore de cette nuit où la réalité semblait se déchirer.",
        ],
    },
    "hiver_eternel_amorce": {
        "icon": "🥶",
        "probabilite": 0.001,
        "duree_mois": 3,
        "description": "Un froid anormal s'installe, annonçant un hiver rigoureux",
        "impacts": {"voyage": 0.60, "moral": -0.12, "recolte": 0.50},
        "narration": [
            "Un froid glacial s'est abattu sur la région, bien avant l'heure.",
            "Les anciens craignent un hiver éternel, tant le froid est précoce.",
            "La neige est tombée en plein été, signe de temps troublés.",
        ],
    },
}

# ===========================================================================
# 2) TABLES DE CORRESPONDANCE : biome × saison → conditions probables
# ===========================================================================
# Format : {biome: {saison: [(condition, poids), ...]}}
TABLES_CORRESPONDANCE = {
    "PL": {  # Plaines
        "printemps": [("ensoleille", 40), ("nuageux", 25), ("pluie_legere", 20), ("pluie", 15)],
        "été": [("ensoleille", 50), ("nuageux", 20), ("canicule", 10), ("averse", 10), ("vent_fort", 10)],
        "automne": [("nuageux", 30), ("pluie", 25), ("pluie_legere", 20), ("brouillard", 15), ("vent_fort", 10)],
        "hiver": [("neige_legere", 30), ("nuageux", 30), ("neige", 20), ("couvert", 15), ("blizzard", 5)],
    },
    "FO": {  # Forêts
        "printemps": [("ensoleille", 30), ("nuageux", 30), ("pluie_legere", 25), ("brouillard", 15)],
        "été": [("ensoleille", 35), ("nuageux", 25), ("averse", 20), ("brouillard", 15), ("vent_fort", 5)],
        "automne": [("brouillard", 30), ("pluie", 25), ("nuageux", 25), ("pluie_legere", 15), ("vent_fort", 5)],
        "hiver": [("neige_legere", 30), ("neige", 25), ("brouillard", 20), ("nuageux", 20), ("blizzard", 5)],
    },
    "MO": {  # Montagnes
        "printemps": [("nuageux", 30), ("vent_fort", 25), ("pluie_legere", 20), ("neige_legere", 15), ("brouillard", 10)],
        "été": [("ensoleille", 30), ("vent_fort", 25), ("nuageux", 20), ("averse", 15), ("tempete", 10)],
        "automne": [("vent_fort", 30), ("nuageux", 25), ("brouillard", 20), ("neige_legere", 15), ("pluie", 10)],
        "hiver": [("neige", 35), ("blizzard", 25), ("neige_legere", 20), ("vent_fort", 15), ("nuageux", 5)],
    },
    "DE": {  # Déserts
        "printemps": [("ensoleille", 60), ("vent_fort", 20), ("nuageux", 15), ("secheresse", 5)],
        "été": [("canicule", 50), ("ensoleille", 30), ("secheresse", 15), ("vent_fort", 5)],
        "automne": [("ensoleille", 50), ("vent_fort", 25), ("nuageux", 15), ("averse", 10)],
        "hiver": [("ensoleille", 40), ("nuageux", 30), ("vent_fort", 20), ("pluie_legere", 10)],
    },
    "MA": {  # Marais
        "printemps": [("brouillard", 30), ("pluie_legere", 25), ("nuageux", 25), ("brume_marais", 20)],
        "été": [("brume_marais", 30), ("nuageux", 25), ("averse", 20), ("brouillard", 15), ("ensoleille", 10)],
        "automne": [("brume_marais", 35), ("brouillard", 25), ("pluie", 20), ("nuageux", 15), ("pluie_legere", 5)],
        "hiver": [("brouillard", 35), ("nuageux", 30), ("pluie_legere", 20), ("brume_marais", 10), ("neige_legere", 5)],
    },
    "EA": {  # Océan/Eau
        "printemps": [("nuageux", 30), ("vent_fort", 25), ("pluie_legere", 20), ("ensoleille", 15), ("brouillard", 10)],
        "été": [("ensoleille", 30), ("nuageux", 25), ("vent_fort", 20), ("tempete", 15), ("averse", 10)],
        "automne": [("vent_fort", 30), ("tempete", 25), ("nuageux", 20), ("pluie", 15), ("brouillard", 10)],
        "hiver": [("vent_fort", 30), ("nuageux", 25), ("tempete", 20), ("pluie", 15), ("brouillard", 10)],
    },
    "JU": {  # Jungle
        "printemps": [("averse", 35), ("ensoleille", 25), ("nuageux", 20), ("brouillard", 15), ("tempete", 5)],
        "été": [("averse", 40), ("tempete", 20), ("ensoleille", 15), ("nuageux", 15), ("canicule", 10)],
        "automne": [("pluie", 30), ("averse", 25), ("nuageux", 20), ("brouillard", 15), ("ensoleille", 10)],
        "hiver": [("pluie_legere", 30), ("nuageux", 25), ("ensoleille", 20), ("averse", 15), ("brouillard", 10)],
    },
    "TU": {  # Toundra
        "printemps": [("neige_legere", 35), ("nuageux", 25), ("vent_fort", 20), ("neige", 15), ("brouillard", 5)],
        "été": [("nuageux", 30), ("vent_fort", 25), ("pluie_legere", 20), ("ensoleille", 15), ("brouillard", 10)],
        "automne": [("neige_legere", 30), ("vent_fort", 25), ("neige", 20), ("nuageux", 15), ("blizzard", 10)],
        "hiver": [("blizzard", 35), ("neige", 30), ("vent_fort", 20), ("neige_legere", 10), ("nuageux", 5)],
    },
    "VI": {  # Villages (comportement comme plaines)
        "printemps": [("ensoleille", 40), ("nuageux", 25), ("pluie_legere", 20), ("pluie", 15)],
        "été": [("ensoleille", 50), ("nuageux", 20), ("canicule", 10), ("averse", 10), ("vent_fort", 10)],
        "automne": [("nuageux", 30), ("pluie", 25), ("pluie_legere", 20), ("brouillard", 15), ("vent_fort", 10)],
        "hiver": [("neige_legere", 30), ("nuageux", 30), ("neige", 20), ("couvert", 15), ("blizzard", 5)],
    },
    "CD": {  # Cités (comportement comme plaines)
        "printemps": [("ensoleille", 40), ("nuageux", 25), ("pluie_legere", 20), ("pluie", 15)],
        "été": [("ensoleille", 50), ("nuageux", 20), ("canicule", 10), ("averse", 10), ("vent_fort", 10)],
        "automne": [("nuageux", 30), ("pluie", 25), ("pluie_legere", 20), ("brouillard", 15), ("vent_fort", 10)],
        "hiver": [("neige_legere", 30), ("nuageux", 30), ("neige", 20), ("couvert", 15), ("blizzard", 5)],
    },
    "DN": {  # Donjons (intérieur : peu de météo)
        "printemps": [("couvert", 50), ("brouillard", 30), ("nuageux", 20)],
        "été": [("couvert", 50), ("brouillard", 30), ("nuageux", 20)],
        "automne": [("couvert", 50), ("brouillard", 30), ("nuageux", 20)],
        "hiver": [("couvert", 50), ("brouillard", 30), ("nuageux", 20)],
    },
    "UD": {  # Underdark (pas de météo)
        "printemps": [("couvert", 100)],
        "été": [("couvert", 100)],
        "automne": [("couvert", 100)],
        "hiver": [("couvert", 100)],
    },
}

# ===========================================================================
# 3) GÉNÉRATEUR DE MÉTÉO PAR GROUPE D'HEXAGONES
# ===========================================================================
def _get_saison(mois_ecoule):
    """Retourne la saison actuelle en fonction du nombre de mois écoulés."""
    saison_idx = (mois_ecoule // 3) % 4
    return SAISONS[saison_idx]

def _get_mois_dans_saison(mois_ecoule):
    """Retourne le mois dans la saison (0, 1, 2)."""
    return mois_ecoule % 3

def _get_nom_mois(mois_ecoule):
    """Retourne le nom du mois actuel."""
    saison = _get_saison(mois_ecoule)
    idx_mois = _get_mois_dans_saison(mois_ecoule)
    return MOIS_PAR_SAISON[saison][idx_mois]

def _choisir_condition_ponderee(table_conditions, rng):
    """Choisit une condition selon les poids de la table."""
    total = sum(poids for _, poids in table_conditions)
    roll = rng.randint(0, total - 1)
    cumul = 0
    for condition, poids in table_conditions:
        cumul += poids
        if roll < cumul:
            return condition
    return table_conditions[-1][0]

def _simple_noise_2d(x, y, seed):
    """
    Bruit pseudo-aléatoire simple pour cohérence régionale.
    Retourne une valeur entre 0 et 1.
    """
    # Fonction de hachage simple
    n = (x * 374761393 + y * 668265263 + seed * 1274126177) & 0xffffffff
    n = (n ^ (n >> 13)) * 1274126177
    n = n & 0xffffffff
    return (n & 0xffff) / 65536.0

def _get_groupe_id(x, y, taille_groupe=3):
    """
    Retourne l'ID du groupe d'hexagones pour une position donnée.
    Les hexagones voisins appartiennent au même groupe.
    """
    gx = x // taille_groupe
    gy = y // taille_groupe
    return (gx, gy)

def generer_meteo_groupe(groupe_id, biome_dominant, mois_ecoule, seed_meteo,
                         altitude_moyenne=0.5, prox_eau=0.0):
    """
    Génère la météo pour un groupe d'hexagones.
    
    PARAMÈTRES :
      groupe_id : tuple (gx, gy) identifiant le groupe
      biome_dominant : code biome (PL, FO, MO, etc.)
      mois_ecoule : nombre de mois depuis le début du monde
      seed_meteo : seed de base pour reproductibilité
      altitude_moyenne : altitude moyenne du groupe (0.0 à 1.0)
      prox_eau : proximité de l'eau (0.0 à 1.0)
    
    RETOURNE : dict avec condition, intensite, duree, impacts, etc.
    """
    saison = _get_saison(mois_ecoule)
    nom_mois = _get_nom_mois(mois_ecoule)
    
    # Seed spécifique au groupe + mois pour cohérence temporelle
    rng = random.Random(seed_meteo + groupe_id[0] * 10000 + groupe_id[1] * 100 + mois_ecoule)
    
    # Récupérer la table de correspondance
    table_biome = TABLES_CORRESPONDANCE.get(biome_dominant, TABLES_CORRESPONDANCE["PL"])
    table_saison = table_biome.get(saison, table_biome["printemps"])
    
    # Choisir la condition de base
    condition = _choisir_condition_ponderee(table_saison, rng)
    
    # Modificateurs géographiques
    # Altitude élevée → plus de vent, neige, froid
    if altitude_moyenne > 0.7:
        modificateurs = ["vent_fort", "neige_legere", "brouillard"]
        if rng.random() < 0.3:
            condition = rng.choice(modificateurs)
    
    # Proximité de l'eau → plus de pluie, brouillard
    if prox_eau > 0.6:
        modificateurs = ["pluie_legere", "brouillard", "vent_fort"]
        if rng.random() < 0.25:
            condition = rng.choice(modificateurs)
    
    # Vérifier les événements rares
    evenement_rare = None
    for nom_evt, evt_data in EVENEMENTS_RARES.items():
        if rng.random() < evt_data["probabilite"]:
            evenement_rare = {
                "type": nom_evt,
                "icon": evt_data["icon"],
                "description": evt_data["description"],
                "narration": rng.choice(evt_data["narration"]),
                "duree_mois": evt_data["duree_mois"],
                "impacts": evt_data["impacts"],
            }
            break
    
    # Construire le résultat
    cond_data = CONDITIONS_METEO.get(condition, CONDITIONS_METEO["nuageux"])
    
    result = {
        "groupe_id": list(groupe_id),
        "condition": condition,
        "icon": cond_data["icon"],
        "intensite": cond_data["intensite"],
        "saison": saison,
        "mois": nom_mois,
        "mois_ecoule": mois_ecoule,
        "biome": biome_dominant,
        "description_base": cond_data["description_base"],
        "impacts": cond_data["impacts"],
        "evenement_rare": evenement_rare,
        "duree_mois": 1,  # La météo change chaque mois
    }
    
    # Si événement rare, il prend le pas sur la météo normale
    if evenement_rare:
        result["condition"] = evenement_rare["type"]
        result["icon"] = evenement_rare["icon"]
        result["intensite"] = "extreme"
        result["description_base"] = evenement_rare["description"]
        result["impacts"] = evenement_rare["impacts"]
        result["duree_mois"] = evenement_rare["duree_mois"]
    
    return result

# ===========================================================================
# 4) GÉNÉRATEUR DE MÉTÉO POUR TOUTE UNE RÉGION
# ===========================================================================
def generer_meteo_region(region_id, grid_tactique, pol_tactique, mois_ecoule,
                         seed_meteo, taille_groupe=3):
    """
    Génère la météo pour tous les groupes d'une région.
    
    RETOURNE : dict {groupe_id: meteo_data}
    """
    realm = pol_tactique.get("realm", [])
    if not realm:
        return {}
    
    h = len(realm)
    w = len(realm[0]) if h > 0 else 0
    
    # Trouver tous les hexagones de la région
    hex_region = []
    for y in range(h):
        for x in range(w):
            if realm[y][x] == region_id:
                hex_region.append((x, y))
    
    if not hex_region:
        return {}
    
    # Grouper par groupe d'hexagones
    groupes = defaultdict(list)
    for x, y in hex_region:
        gid = _get_groupe_id(x, y, taille_groupe)
        groupes[gid].append((x, y))
    
    # Générer la météo pour chaque groupe
    meteo_region = {}
    for gid, hex_list in groupes.items():
        # Calculer le biome dominant du groupe
        biomes = {}
        for x, y in hex_list:
            if 0 <= y < len(grid_tactique) and 0 <= x < len(grid_tactique[0]):
                tile = grid_tactique[y][x][0]
                fam = tile.get("fam", "PL")
                biomes[fam] = biomes.get(fam, 0) + 1
        
        biome_dominant = max(biomes, key=biomes.get) if biomes else "PL"
        
        # Estimer altitude et proximité eau (simplifié)
        altitude_moyenne = 0.5 if biome_dominant in ("MO", "DN") else 0.3
        prox_eau = 0.5 if biome_dominant in ("EA", "MA") else 0.2
        
        meteo = generer_meteo_groupe(
            gid, biome_dominant, mois_ecoule, seed_meteo,
            altitude_moyenne, prox_eau
        )
        meteo["hexagones"] = [[x, y] for x, y in hex_list]
        meteo_region[gid] = meteo
    
    return meteo_region

# ===========================================================================
# 5) API PUBLIQUE : MÉTÉO À UNE POSITION
# ===========================================================================
def get_meteo_actuelle(grid_tactique, pol_tactique, x, y, mois_ecoule,
                       seed_meteo, taille_groupe=3):
    """
    Retourne la météo actuelle à une position (x, y).
    
    PARAMÈTRES :
      grid_tactique : grille tactique
      pol_tactique : politique tactique
      x, y : position de l'hexagone
      mois_ecoule : mois actuel depuis le début du monde
      seed_meteo : seed pour reproductibilité
      taille_groupe : taille du groupe d'hexagones (défaut 3)
    
    RETOURNE : dict météo ou None
    """
    if not grid_tactique or not pol_tactique:
        return None
    
    h = len(grid_tactique)
    w = len(grid_tactique[0]) if h > 0 else 0
    
    if not (0 <= x < w and 0 <= y < h):
        return None
    
    # Trouver le biome de l'hexagone
    tile = grid_tactique[y][x][0]
    biome = tile.get("fam", "PL")
    
    # Trouver le groupe
    gid = _get_groupe_id(x, y, taille_groupe)
    
    # Estimer altitude et proximité eau
    altitude = 0.5 if biome in ("MO", "DN") else 0.3
    prox_eau = 0.5 if biome in ("EA", "MA") else 0.2
    
    return generer_meteo_groupe(gid, biome, mois_ecoule, seed_meteo, altitude, prox_eau)

def get_prevision_meteo(grid_tactique, pol_tactique, x, y, mois_ecoule,
                        seed_meteo, nb_mois=3, taille_groupe=3):
    """
    Retourne les prévisions météo pour les N prochains mois.
    """
    previsions = []
    for i in range(nb_mois):
        meteo = get_meteo_actuelle(
            grid_tactique, pol_tactique, x, y,
            mois_ecoule + i, seed_meteo, taille_groupe
        )
        if meteo:
            previsions.append(meteo)
    return previsions

# ===========================================================================
# 6) NARRATION : DESCRIPTIONS DÉTAILILLÉES
# ===========================================================================
def generer_description_meteo(meteo, region_nom=None):
    """
    Génère une description narrative détaillée de la météo.
    """
    if not meteo:
        return "Aucune donnée météorologique disponible."
    
    condition = meteo.get("condition", "nuageux")
    saison = meteo.get("saison", "printemps")
    mois = meteo.get("mois", "")
    biome = meteo.get("biome", "PL")
    intensite = meteo.get("intensite", "normale")
    region = region_nom or "la région"
    
    # Templates de narration par saison
    templates_saison = {
        "printemps": [
            f"En ce mois de {mois}, le printemps {saison.lower()} {region}.",
            f"Les premiers beaux jours du {mois} apportent leur lot de changements {region}.",
            f"Au {mois}, la nature s'éveille {region}.",
        ],
        "été": [
            f"En ce {mois} estival, les chaleurs se font sentir {region}.",
            f"Le mois de {mois} bat son plein {region}.",
            f"En plein {mois}, l'été {saison.lower()} {region}.",
        ],
        "automne": [
            f"En ce {mois}, l'automne installe ses brumes {region}.",
            f"Les feuilles tombent en ce {mois} {region}.",
            f"Au {mois}, les jours raccourcissent {region}.",
        ],
        "hiver": [
            f"En ce {mois} glacial, l'hiver règne {region}.",
            f"Le froid du {mois} s'abat {region}.",
            f"En ce {mois}, les cheminées fument {region}.",
        ],
    }
    
    intro = random.choice(templates_saison.get(saison, templates_saison["printemps"]))
    
    # Description de la condition
    cond_data = CONDITIONS_METEO.get(condition, CONDITIONS_METEO["nuageux"])
    description = cond_data.get("description_base", "Le temps est changeant.")
    
    # Événement rare
    evenement = meteo.get("evenement_rare")
    if evenement:
        description = evenement.get("narration", description)
    
    # Adaptation au biome
    adaptations_biome = {
        "PL": "dans les plaines",
        "FO": "sous les frondaisons",
        "MO": "dans les montagnes",
        "DE": "dans les terres arides",
        "MA": "au-dessus des marécages",
        "EA": "sur les flots",
        "JU": "au cœur de la jungle",
        "TU": "dans les étendues gelées",
        "VI": "aux abords du village",
        "CD": "dans la cité",
        "DN": "dans les profondeurs du donjon",
        "UD": "dans l'obscurité souterraine",
    }
    
    lieu = adaptations_biome.get(biome, "dans la région")
    
    return f"{intro} {description} {lieu}."

# ===========================================================================
# 7) IMPACTS SUR LE MONDE DYNAMIQUE
# ===========================================================================
def appliquer_impacts_meteo(monde_dynamique, meteo_region, mois_ecoule):
    """
    Applique les impacts de la météo sur le monde dynamique.
    
    PARAMÈTRES :
      monde_dynamique : monde issu de dynamique_hex.py
      meteo_region : dict {groupe_id: meteo_data}
      mois_ecoule : mois actuel
    
    MODIFIE : monde_dynamique (moral, richesse, tension des régions)
    """
    if not monde_dynamique or not meteo_region:
        return
    
    # Regrouper les impacts par région
    impacts_par_region = defaultdict(lambda: {"voyage": [], "moral": [], "recolte": []})
    
    realm = monde_dynamique.get("realm", [])
    if not realm:
        return
    
    for gid, meteo in meteo_region.items():
        impacts = meteo.get("impacts", {})
        
        # Appliquer aux hexagones du groupe
        for x, y in meteo.get("hexagones", []):
            if 0 <= y < len(realm) and 0 <= x < len(realm[0]):
                region_id = realm[y][x]
                impacts_par_region[region_id]["voyage"].append(impacts.get("voyage", 1.0))
                impacts_par_region[region_id]["moral"].append(impacts.get("moral", 0.0))
                impacts_par_region[region_id]["recolte"].append(impacts.get("recolte", 1.0))
    
    # Appliquer les impacts moyens à chaque région
    for region_id, impacts in impacts_par_region.items():
        if region_id not in monde_dynamique.get("regions", {}):
            continue
        
        region = monde_dynamique["regions"][region_id]
        
        # Moyenne des impacts
        if impacts["moral"]:
            moral_impact = sum(impacts["moral"]) / len(impacts["moral"])
            region["moral"] = max(0.0, min(1.0, region["moral"] + moral_impact * 0.1))
        
        if impacts["recolte"]:
            recolte_impact = sum(impacts["recolte"]) / len(impacts["recolte"])
            # Impact sur la richesse via les récoltes
            region["richesse"] = max(0, int(region["richesse"] * (1 + (recolte_impact - 1.0) * 0.05)))

# ===========================================================================
# 8) MÉTÉO GLOBALE DU CONTINENT
# ===========================================================================
def generer_meteo_continent(grid_tactique, pol_tactique, mois_ecoule,
                            seed_meteo, taille_groupe=3):
    """
    Génère la météo pour tout le continent.
    
    RETOURNE : dict avec toutes les météos par région et par groupe
    """
    if not grid_tactique or not pol_tactique:
        return {}
    
    realm = pol_tactique.get("realm", [])
    if not realm:
        return {}
    
    h = len(realm)
    w = len(realm[0]) if h > 0 else 0
    
    # Trouver toutes les régions
    regions_ids = set()
    for y in range(h):
        for x in range(w):
            regions_ids.add(realm[y][x])
    
    # Générer la météo pour chaque région
    meteo_continent = {}
    for region_id in regions_ids:
        meteo_region = generer_meteo_region(
            region_id, grid_tactique, pol_tactique,
            mois_ecoule, seed_meteo, taille_groupe
        )
        meteo_continent[region_id] = meteo_region
    
    return meteo_continent

# ===========================================================================
# 9) PERSISTANCE JSON
# ===========================================================================
def sauvegarder_meteo(meteo_continent, path):
    """Sauvegarde la météo du continent en JSON."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    
    # Convertir les tuples en listes pour JSON
    data = {}
    for region_id, meteo_region in meteo_continent.items():
        data[str(region_id)] = {}
        for gid, meteo in meteo_region.items():
            # gid est un tuple, le convertir
            gid_str = f"{gid[0]}_{gid[1]}"
            data[str(region_id)][gid_str] = meteo
    
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
    
    return path

def charger_meteo(path):
    """Charge la météo du continent depuis JSON."""
    path = Path(path)
    if not path.exists():
        return None
    
    with open(path, "r", encoding="utf-8") as f:
        data = json.load(f)
    
    # Reconstruire les structures
    meteo_continent = {}
    for region_id_str, meteo_region in data.items():
        region_id = int(region_id_str)
        meteo_continent[region_id] = {}
        for gid_str, meteo in meteo_region.items():
            gx, gy = map(int, gid_str.split("_"))
            meteo_continent[region_id][(gx, gy)] = meteo
    
    return meteo_continent

# ===========================================================================
# 10) RÉSUMÉ TEXTUEL
# ===========================================================================
def generer_resume_meteo(meteo_continent, monde_dynamique=None):
    """
    Génère un résumé textuel de la météo du continent.
    """
    if not meteo_continent:
        return "Aucune donnée météorologique disponible."
    
    lignes = []
    lignes.append("=" * 70)
    lignes.append("BULLETIN MÉTÉOROLOGIQUE DU CONTINENT")
    lignes.append("=" * 70)
    
    # Trouver la saison et le mois (même pour tout le continent)
    premier_meteo = None
    for region_id, meteo_region in meteo_continent.items():
        for gid, meteo in meteo_region.items():
            premier_meteo = meteo
            break
        if premier_meteo:
            break
    
    if premier_meteo:
        lignes.append(f"Saison : {premier_meteo['saison'].capitalize()}")
        lignes.append(f"Mois : {premier_meteo['mois'].capitalize()}")
        lignes.append("")
    
    # Résumé par région
    for region_id, meteo_region in meteo_continent.items():
        region_nom = f"Région {region_id}"
        if monde_dynamique and region_id in monde_dynamique.get("regions", {}):
            region_nom = monde_dynamique["regions"][region_id].get("nom", region_nom)
        
        lignes.append(f"📍 {region_nom}")
        lignes.append("-" * 70)
        
        # Conditions principales (les plus fréquentes)
        conditions_count = defaultdict(int)
        for gid, meteo in meteo_region.items():
            conditions_count[meteo.get("condition", "nuageux")] += 1
        
        for condition, count in sorted(conditions_count.items(), key=lambda x: -x[1]):
            icon = CONDITIONS_METEO.get(condition, {}).get("icon", "?")
            pct = count * 100 / len(meteo_region) if meteo_region else 0
            lignes.append(f"   {icon} {condition:20s} : {pct:5.1f}% du territoire")
        
        # Événements rares
        evenements_rares = []
        for gid, meteo in meteo_region.items():
            if meteo.get("evenement_rare"):
                evenements_rares.append(meteo["evenement_rare"])
        
        if evenements_rares:
            lignes.append("")
            lignes.append("   ⚠️  Événements rares :")
            for evt in evenements_rares[:2]:
                lignes.append(f"      {evt['icon']} {evt['description']}")
        
        lignes.append("")
    
    return "\n".join(lignes)

# ===========================================================================
# 11) CLI DE TEST
# ===========================================================================
if __name__ == "__main__":
    import argparse
    import sys
    
    ap = argparse.ArgumentParser(description="Météo dynamique hexagonale (v1.0)")
    ap.add_argument("--test", action="store_true", help="Test de génération")
    ap.add_argument("--seed", type=int, default=42, help="Seed de test")
    ap.add_argument("--mois", type=int, default=0, help="Mois à tester (0-11)")
    a = ap.parse_args()
    
    if a.test:
        print("Test de météo dynamique hexagonale (v1.0)")
        print("=" * 70)
        print(f"Seed : {a.seed}")
        print(f"Mois testé : {a.mois} ({_get_nom_mois(a.mois)}, {_get_saison(a.mois)})")
        print("=" * 70)
        
        # Mock d'une grille tactique 20×20
        w, h = 20, 20
        grid_hex = [[({"id": "H001", "fam": "PL", "nom": "plaine"}, 0,
                       (("PL", None),) * 6)] * w for _ in range(h)]
        
        # Ajouter quelques biomes variés
        for y in range(h):
            for x in range(w):
                if x < 5 and y < 5:
                    grid_hex[y][x] = ({"id": "H002", "fam": "FO", "nom": "forêt"}, 0,
                                      (("FO", None),) * 6)
                elif x >= 15 and y < 5:
                    grid_hex[y][x] = ({"id": "H003", "fam": "MO", "nom": "montagne"}, 0,
                                      (("MO", None),) * 6)
                elif x < 5 and y >= 15:
                    grid_hex[y][x] = ({"id": "H004", "fam": "MA", "nom": "marais"}, 0,
                                      (("MA", None),) * 6)
                elif x >= 15 and y >= 15:
                    grid_hex[y][x] = ({"id": "H005", "fam": "DE", "nom": "désert"}, 0,
                                      (("DE", None),) * 6)
        
        # Politique avec 4 régions
        pol = {
            "realm": [[0]*w for _ in range(h)],
            "regions": [
                {"id": 0, "nom": "Cendrelune"},
                {"id": 1, "nom": "Nordchamp"},
                {"id": 2, "nom": "Valbois"},
                {"id": 3, "nom": "Zéphir"},
            ],
        }
        for y in range(h):
            for x in range(w):
                if x < 10 and y < 10:
                    pol["realm"][y][x] = 0
                elif x >= 10 and y < 10:
                    pol["realm"][y][x] = 1
                elif x < 10 and y >= 10:
                    pol["realm"][y][x] = 2
                else:
                    pol["realm"][y][x] = 3
        
        # TEST 1 : Météo à une position spécifique
        print("\n🌦️  TEST 1 : Météo à une position (5, 5)")
        print("-" * 70)
        meteo = get_meteo_actuelle(grid_hex, pol, 5, 5, a.mois, a.seed)
        if meteo:
            print(f"   {meteo['icon']} {meteo['condition']} ({meteo['intensite']})")
            print(f"   Saison : {meteo['saison']} | Mois : {meteo['mois']}")
            print(f"   Biome : {meteo['biome']}")
            print(f"   Description : {meteo['description_base']}")
            print(f"   Impacts : voyage={meteo['impacts']['voyage']:.0%}, "
                  f"moral={meteo['impacts']['moral']:+.2f}, "
                  f"récolte={meteo['impacts']['recolte']:.0%}")
            if meteo.get("evenement_rare"):
                print(f"   ⚠️  Événement rare : {meteo['evenement_rare']['description']}")
        
        # TEST 2 : Prévisions sur 3 mois
        print("\n📅 TEST 2 : Prévisions sur 3 mois")
        print("-" * 70)
        previsions = get_prevision_meteo(grid_hex, pol, 5, 5, a.mois, a.seed, nb_mois=3)
        for p in previsions:
            print(f"   {p['icon']} {p['mois']:12s} : {p['condition']}")
        
        # TEST 3 : Météo d'une région complète
        print("\n🗺️  TEST 3 : Météo de la région 0 (Cendrelune)")
        print("-" * 70)
        meteo_region = generer_meteo_region(0, grid_hex, pol, a.mois, a.seed)
        print(f"   {len(meteo_region)} groupes d'hexagones")
        conditions_count = defaultdict(int)
        for gid, meteo in meteo_region.items():
            conditions_count[meteo["condition"]] += 1
        for cond, count in sorted(conditions_count.items(), key=lambda x: -x[1]):
            icon = CONDITIONS_METEO.get(cond, {}).get("icon", "?")
            print(f"   {icon} {cond:20s} : {count} groupes")
        
        # TEST 4 : Narration détaillée
        print("\n📜 TEST 4 : Narration détaillée")
        print("-" * 70)
        if meteo:
            description = generer_description_meteo(meteo, "Cendrelune")
            print(f"   {description}")
        
        # TEST 5 : Météo du continent complet
        print("\n🌍 TEST 5 : Météo du continent complet")
        print("-" * 70)
        meteo_continent = generer_meteo_continent(grid_hex, pol, a.mois, a.seed)
        print(f"   {len(meteo_continent)} régions couvertes")
        
        # TEST 6 : Sauvegarde/chargement
        print("\n💾 TEST 6 : Sauvegarde et chargement")
        print("-" * 70)
        path_test = Path("/tmp/test_meteo.json")
        sauvegarder_meteo(meteo_continent, path_test)
        print(f"   ✅ Sauvegardé : {path_test} ({path_test.stat().st_size} octets)")
        
        meteo_charge = charger_meteo(path_test)
        if meteo_charge:
            print(f"   ✅ Rechargé : {len(meteo_charge)} régions")
        
        # TEST 7 : Résumé textuel
        print("\n📋 TEST 7 : Résumé textuel")
        print("-" * 70)
        resume = generer_resume_meteo(meteo_continent)
        print(resume[:500] + "..." if len(resume) > 500 else resume)
        
        # TEST 8 : Simulation sur 12 mois
        print("\n📆 TEST 8 : Simulation sur 12 mois (position 5, 5)")
        print("-" * 70)
        for mois in range(12):
            meteo = get_meteo_actuelle(grid_hex, pol, 5, 5, mois, a.seed)
            if meteo:
                print(f"   {meteo['icon']} {meteo['mois']:12s} ({meteo['saison']:9s}) : {meteo['condition']}")
        
        print("\n✓ Test passé")
        sys.exit(0)
    
    ap.print_help()
