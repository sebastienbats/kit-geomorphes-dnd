#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
RENCONTRES DYNAMIQUES HEXAGONALES (v1.0)
Adaptation de rencontres_dyn.py pour grille hexagonale.
"""
import random
import hex_utils as HU

# Tables de rencontres par biome
TABLES_HEX = {
    "PL": ["bandits", "marchands", "paysans", "loups", "sangliers"],
    "FO": ["elfes", "bandits", "loups", "ours", "fées", "araignées géantes"],
    "DE": ["nomades", "scorpions", "serpents", "djinns", "ruines"],
    "MO": ["nains", "trolls", "aigles géants", "chèvres sauvages", "ermites"],
    "MA": ["crocodiles", "sorcières", "fantômes", "insectes géants"],
    "EA": ["pirates", "sirènes", "requins", "tortues géantes", "épaves"],
    "TU": ["yeti", "loups blancs", "esprits de glace", "renards arctiques"],
    "JU": ["singes", "serpents", "insectes", "chamans", "ruines anciennes"],
    "UD": ["drows", "illithids", "champignons vivants", "vers pourpres"],
    "DN": ["squelettes", "zombies", "pièges", "trésors", "gardes"],
    "VI": ["gardes", "marchands", "voleurs", "nobles", "prêtres"],
    "CD": ["gardes", "marchands", "assassins", "esclaves", "djinn"],
}

def precompute_hex(grid_hex, pol):
    """
    Précalcule les données pour les tables de rencontres hexagonales.
    grid_hex : grille hexagonale
    pol : politique hexagonale
    
    Retourne : dict avec données précalculées
    """
    h = len(grid_hex)
    w = len(grid_hex[0]) if h > 0 else 0
    
    # Map des biomes par région
    biome_by_region = {}
    for y in range(h):
        for x in range(w):
            rid = pol["realm"][y][x]
            if rid == -1:
                continue
            tile = grid_hex[y][x][0]
            fam = tile["fam"]
            if rid not in biome_by_region:
                biome_by_region[rid] = {}
            biome_by_region[rid][fam] = biome_by_region[rid].get(fam, 0) + 1
    
    # Biome dominant par région
    dominant_biome = {}
    for rid, biomes in biome_by_region.items():
        dominant_biome[rid] = max(biomes, key=biomes.get)
    
    return {
        "biome_by_region": biome_by_region,
        "dominant_biome": dominant_biome,
    }

def tables_regionales_dyn_hex(grid_hex, P):
    """
    Génère les tables de rencontres régionales pour grille hexagonale.
    P : résultat de precompute_hex()
    
    Retourne : (tables, fam_sit)
    - tables : dict {region_id: [(prob, rencontre), ...]}
    - fam_sit : dict {famille: [rencontres]}
    """
    tables = {}
    fam_sit = {}
    
    for rid, biome in P["dominant_biome"].items():
        rencontres = TABLES_HEX.get(biome, ["aventuriers"])
        tables[rid] = [(1.0 / len(rencontres), r) for r in rencontres]
        
        for r in rencontres:
            if biome not in fam_sit:
                fam_sit[biome] = []
            fam_sit[biome].append(r)
    
    return tables, fam_sit

def table_locale_hex(grid_hex, P, x, y):
    """
    Retourne la table de rencontres pour la tuile hex (x, y).
    """
    h = len(grid_hex)
    w = len(grid_hex[0]) if h > 0 else 0
    
    if not (0 <= x < w and 0 <= y < h):
        return None
    
    tile = grid_hex[y][x][0]
    fam = tile["fam"]
    
    rencontres = TABLES_HEX.get(fam, ["aventuriers"])
    return [(1.0 / len(rencontres), r) for r in rencontres]

def voyage_hex(grid_hex, P, tables, dep, arr, rng):
    """
    Calcule un voyage entre deux points hexagonaux.
    dep, arr : (x, y)
    Retourne : (chemin, journal)
    """
    h = len(grid_hex)
    w = len(grid_hex[0]) if h > 0 else 0
    
    # Pathfinding A*
    chemin = HU.hex_pathfind(dep, arr, w, h)
    if chemin is None:
        return [], []
    
    # Générer le journal d'événements
    journal = []
    for i, (x, y) in enumerate(chemin):
        tile = grid_hex[y][x][0]
        fam = tile["fam"]
        
        # 20% de chance de rencontre par hex
        if rng.random() < 0.20:
            rencontres = TABLES_HEX.get(fam, [])
            if rencontres:
                rencontre = rng.choice(rencontres)
                journal.append({
                    "etape": i,
                    "position": (x, y),
                    "biome": fam,
                    "rencontre": rencontre,
                })
    
    return chemin, journal
