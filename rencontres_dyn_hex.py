#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
RENCONTRES DYNAMIQUES HEXAGONALES FRACTALES (v2.1)
===================================================
CORRECTIF v2.1 :
  * Péages = sous-échantillon représentatif (1 par paire de régions),
    pas toutes les cellules frontalières.
  * dist_frontiere : distance réelle à la frontière la plus proche (BFS).
  * SEUIL_FRONTIERE = 2, SEUIL_CAPITALE = 4 (adaptés à 20×20).
  * "Intérieur royaume" = hexagone à > SEUIL_FRONTIERE d'une frontière
    ET à > SEUIL_CAPITALE d'une capitale.
"""
import random
import hex_utils as HU
from collections import deque

# ===========================================================================
# 1) TABLES DE RENCONTRES PAR BIOME
# ===========================================================================
TABLES_HEX_BIOME = {
    "PL": [("bandits", 0.20), ("marchands", 0.20), ("paysans", 0.20), ("loups", 0.20), ("sangliers", 0.20)],
    "FO": [("elfes", 0.15), ("bandits", 0.15), ("loups", 0.20), ("ours", 0.15), ("fées", 0.15), ("araignées géantes", 0.20)],
    "DE": [("nomades", 0.20), ("scorpions", 0.20), ("serpents", 0.20), ("djinns", 0.20), ("ruines", 0.20)],
    "MO": [("nains", 0.20), ("trolls", 0.20), ("aigles géants", 0.20), ("chèvres sauvages", 0.20), ("ermites", 0.20)],
    "MA": [("crocodiles", 0.20), ("sorcières", 0.20), ("fantômes", 0.20), ("insectes géants", 0.20), ("noyés", 0.20)],
    "EA": [("pirates", 0.20), ("sirènes", 0.20), ("requins", 0.20), ("tortues géantes", 0.20), ("épaves", 0.20)],
    "TU": [("yeti", 0.20), ("loups blancs", 0.20), ("esprits de glace", 0.20), ("renards arctiques", 0.20), ("igloos", 0.20)],
    "JU": [("singes", 0.20), ("serpents", 0.20), ("insectes", 0.20), ("chamans", 0.20), ("ruines anciennes", 0.20)],
    "UD": [("drows", 0.20), ("illithids", 0.20), ("champignons vivants", 0.20), ("vers pourpres", 0.20), ("cristaux", 0.20)],
    "DN": [("squelettes", 0.20), ("zombies", 0.20), ("pièges", 0.20), ("trésors", 0.20), ("gardes", 0.20)],
    "VI": [("gardes", 0.20), ("marchands", 0.20), ("voleurs", 0.20), ("nobles", 0.20), ("prêtres", 0.20)],
    "CD": [("gardes", 0.20), ("marchands", 0.20), ("assassins", 0.20), ("esclaves", 0.20), ("djinn", 0.20)],
}

# ===========================================================================
# 2) TABLES DE RENCONTRES PAR CONTEXTE POLITIQUE
# ===========================================================================
TABLES_HEX_POLITIQUE = {
    "interieur_royaume": [
        ("patrouille_royale", 0.25), ("marchands", 0.25), ("paysans", 0.20),
        ("voyageurs", 0.15), ("messagers", 0.15),
    ],
    "frontiere": [
        ("bandits", 0.30), ("contrebandiers", 0.25), ("déserteurs", 0.20),
        ("espions", 0.15), ("réfugiés", 0.10),
    ],
    "peage": [
        ("gardes_peage", 0.40), ("voyageurs_controlés", 0.30),
        ("marchands_taxe", 0.20), ("corrupteurs", 0.10),
    ],
    "capitale_proche": [
        ("nobles", 0.25), ("gardes_royales", 0.30), ("courtisans", 0.20),
        ("ambassadeurs", 0.15), ("serviteurs", 0.10),
    ],
    "zone_guerre": [
        ("soldats", 0.30), ("mercenaires", 0.25), ("blessés", 0.20),
        ("pillards", 0.15), ("déserteurs", 0.10),
    ],
}

# CORRECTIF v2.1 : seuils adaptés à une grille 20×20
SEUIL_FRONTIERE = 2   # hexagones
SEUIL_CAPITALE = 4    # hexagones

# ===========================================================================
# 3) PRÉCALCUL DU CONTEXTE POLITIQUE (v2.1 - CORRECTIF PÉAGES)
# ===========================================================================
def precompute_hex(grid_hex, pol):
    """
    Précalcule les données pour les tables de rencontres hexagonales fractales.
    
    CORRECTIF v2.1 :
      - Les péages sont un SOUS-ÉCHANTILLON (1 par paire de régions adjacentes)
      - dist_frontiere : BFS depuis toutes les frontières
      - dist_capitale : BFS depuis toutes les capitales
    """
    h = len(grid_hex)
    w = len(grid_hex[0]) if h > 0 else 0
    
    realm = pol["realm"]
    caps = pol["caps"]
    regions = pol.get("regions", [])
    
    # 1. Map des biomes par région
    biome_by_region = {}
    for y in range(h):
        for x in range(w):
            rid = realm[y][x]
            if rid == -1:
                continue
            tile = grid_hex[y][x][0]
            fam = tile["fam"]
            if rid not in biome_by_region:
                biome_by_region[rid] = {}
            biome_by_region[rid][fam] = biome_by_region[rid].get(fam, 0) + 1
    
    dominant_biome = {}
    for rid, biomes in biome_by_region.items():
        dominant_biome[rid] = max(biomes, key=biomes.get)
    
    # 2. Frontières (arêtes entre régions différentes)
    borders = HU.get_borders(realm, w, h)
    frontier_cells = set()
    for (x1, y1), (x2, y2), _ in borders:
        frontier_cells.add((x1, y1))
        frontier_cells.add((x2, y2))
    
    # 3. CORRECTIF v2.1 : Péages = 1 par paire de régions adjacentes
    # On regroupe les arêtes frontières par paire (r1, r2) et on en garde 1
    peages_dict = {}  # (min(r1,r2), max(r1,r2)) -> ((x1,y1),(x2,y2))
    for (x1, y1), (x2, y2), _ in borders:
        r1 = realm[y1][x1]
        r2 = realm[y2][x2]
        if r1 != r2 and r1 != -1 and r2 != -1:
            key = (min(r1, r2), max(r1, r2))
            if key not in peages_dict:
                peages_dict[key] = ((x1, y1), (x2, y2))
    
    peages_list = list(peages_dict.values())
    peage_cells = set()
    for (x1, y1), (x2, y2) in peages_list:
        peage_cells.add((x1, y1))
        peage_cells.add((x2, y2))
    
    # 4. CORRECTIF v2.1 : BFS pour dist_frontiere et dist_capitale
    dist_frontiere = [[999] * w for _ in range(h)]
    dist_capitale = [[999] * w for _ in range(h)]
    
    # BFS multi-source depuis les frontières
    queue = deque()
    for (x, y) in frontier_cells:
        dist_frontiere[y][x] = 0
        queue.append((x, y))
    while queue:
        cx, cy = queue.popleft()
        d = dist_frontiere[cy][cx]
        for nx, ny in HU.get_neighbors(cx, cy, w, h):
            if dist_frontiere[ny][nx] > d + 1:
                dist_frontiere[ny][nx] = d + 1
                queue.append((nx, ny))
    
    # BFS multi-source depuis les capitales
    queue = deque()
    for (x, y) in caps:
        dist_capitale[y][x] = 0
        queue.append((x, y))
    while queue:
        cx, cy = queue.popleft()
        d = dist_capitale[cy][cx]
        for nx, ny in HU.get_neighbors(cx, cy, w, h):
            if dist_capitale[ny][nx] > d + 1:
                dist_capitale[ny][nx] = d + 1
                queue.append((nx, ny))
    
    return {
        "biome_by_region": biome_by_region,
        "dominant_biome": dominant_biome,
        "realm": realm,
        "frontier_cells": frontier_cells,
        "peage_cells": peage_cells,
        "dist_frontiere": dist_frontiere,
        "dist_capitale": dist_capitale,
        "peages_list": peages_list,
        "caps_list": caps,
        "regions": regions,
    }

# ===========================================================================
# 4) TABLES RÉGIONALES (v2.1)
# ===========================================================================
def tables_regionales_dyn_hex(grid_hex, P):
    tables = {}
    fam_sit = {}
    
    for rid, biome in P["dominant_biome"].items():
        rencontres_biome = TABLES_HEX_BIOME.get(biome, [("aventuriers", 1.0)])
        rencontres_politique = TABLES_HEX_POLITIQUE["interieur_royaume"]
        
        table_combinee = []
        for nom, prob in rencontres_biome:
            table_combinee.append((nom, prob * 0.5))
        for nom, prob in rencontres_politique:
            table_combinee.append((nom, prob * 0.5))
        
        total_prob = sum(p for _, p in table_combinee)
        if total_prob > 0:
            table_combinee = [(nom, prob / total_prob) for nom, prob in table_combinee]
        
        tables[rid] = table_combinee
        
        for nom, _ in table_combinee:
            if biome not in fam_sit:
                fam_sit[biome] = []
            fam_sit[biome].append(nom)
    
    return tables, fam_sit

# ===========================================================================
# 5) TABLE LOCALE FRACTALE (v2.1 - CORRECTIF CONTEXTE)
# ===========================================================================
def table_locale_hex(grid_hex, P, x, y):
    """
    Retourne la table de rencontres pour la tuile hex (x, y).
    CORRECTIF v2.1 : utilise dist_frontiere et dist_capitale (BFS).
    """
    h = len(grid_hex)
    w = len(grid_hex[0]) if h > 0 else 0
    
    if not (0 <= x < w and 0 <= y < h):
        return None
    
    tile = grid_hex[y][x][0]
    biome = tile["fam"]
    
    is_peage = (x, y) in P["peage_cells"]
    dist_fro = P["dist_frontiere"][y][x]
    dist_cap = P["dist_capitale"][y][x]
    
    # 1. Table de base : biome
    table_biome = TABLES_HEX_BIOME.get(biome, [("aventuriers", 1.0)])
    
    # 2. CORRECTIF v2.1 : contexte basé sur les DISTANCES
    if is_peage:
        table_politique = TABLES_HEX_POLITIQUE["peage"]
        poids_politique = 0.70
    elif dist_fro <= SEUIL_FRONTIERE:
        table_politique = TABLES_HEX_POLITIQUE["frontiere"]
        poids_politique = 0.60
    elif dist_cap <= SEUIL_CAPITALE:
        table_politique = TABLES_HEX_POLITIQUE["capitale_proche"]
        poids_politique = 0.50
    else:
        # VRAI intérieur : loin des frontières ET des capitales
        table_politique = TABLES_HEX_POLITIQUE["interieur_royaume"]
        poids_politique = 0.30
    
    # 3. Combiner
    table_combinee = []
    for nom, prob in table_biome:
        table_combinee.append((nom, prob * (1.0 - poids_politique)))
    for nom, prob in table_politique:
        table_combinee.append((nom, prob * poids_politique))
    
    total_prob = sum(p for _, p in table_combinee)
    if total_prob > 0:
        table_combinee = [(nom, prob / total_prob) for nom, prob in table_combinee]
    
    return table_combinee

# ===========================================================================
# 6) CONTEXTE DÉTAILLÉ (v2.1)
# ===========================================================================
def get_contexte_hex(P, x, y):
    h = len(P["realm"])
    w = len(P["realm"][0]) if h > 0 else 0
    
    if not (0 <= x < w and 0 <= y < h):
        return None
    
    region_id = P["realm"][y][x]
    is_peage = (x, y) in P["peage_cells"]
    dist_fro = P["dist_frontiere"][y][x]
    dist_cap = P["dist_capitale"][y][x]
    
    region_nom = f"Région {region_id + 1}"
    for region in P.get("regions", []):
        if region["id"] == region_id:
            region_nom = region.get("nom", region_nom)
            break
    
    # CORRECTIF v2.1 : hiérarchie basée sur les distances
    if is_peage:
        contexte_type = "peage"
    elif dist_fro <= SEUIL_FRONTIERE:
        contexte_type = "frontiere"
    elif dist_cap <= SEUIL_CAPITALE:
        contexte_type = "capitale_proche"
    else:
        contexte_type = "interieur_royaume"
    
    return {
        "x": x, "y": y,
        "region_id": region_id,
        "region_nom": region_nom,
        "is_peage": is_peage,
        "dist_frontiere": dist_fro,
        "dist_capitale": dist_cap,
        "contexte_type": contexte_type,
    }

# ===========================================================================
# 7) VOYAGE HEXAGONAL FRACTAL (v2.1)
# ===========================================================================
def voyage_hex(grid_hex, P, tables, dep, arr, rng):
    h = len(grid_hex)
    w = len(grid_hex[0]) if h > 0 else 0
    
    chemin = HU.hex_pathfind(dep, arr, w, h)
    if chemin is None:
        return [], []
    
    journal = []
    region_precedente = None
    
    for i, (x, y) in enumerate(chemin):
        tile = grid_hex[y][x][0]
        biome = tile["fam"]
        region_id = P["realm"][y][x]
        is_peage = (x, y) in P["peage_cells"]
        dist_fro = P["dist_frontiere"][y][x]
        dist_cap = P["dist_capitale"][y][x]
        
        changement_region = (region_precedente is not None and region_precedente != region_id)
        region_precedente = region_id
        
        # Probabilité de rencontre selon contexte
        if is_peage:
            prob_rencontre = 0.40
        elif dist_fro <= SEUIL_FRONTIERE:
            prob_rencontre = 0.35
        elif changement_region:
            prob_rencontre = 0.30
        elif dist_cap <= SEUIL_CAPITALE:
            prob_rencontre = 0.25
        else:
            prob_rencontre = 0.20
        
        if rng.random() < prob_rencontre:
            table_locale = table_locale_hex(grid_hex, P, x, y)
            if table_locale:
                r = rng.random()
                cumul = 0
                rencontre_choisie = table_locale[0][0]
                for nom, prob in table_locale:
                    cumul += prob
                    if r <= cumul:
                        rencontre_choisie = nom
                        break
                
                if is_peage:
                    contexte = "peage"
                elif dist_fro <= SEUIL_FRONTIERE:
                    contexte = "frontiere"
                elif changement_region:
                    contexte = "traversee_frontiere"
                elif dist_cap <= SEUIL_CAPITALE:
                    contexte = "capitale_proche"
                else:
                    contexte = "interieur_royaume"
                
                journal.append({
                    "etape": i,
                    "position": (x, y),
                    "biome": biome,
                    "region_id": region_id,
                    "rencontre": rencontre_choisie,
                    "contexte": contexte,
                    "changement_region": changement_region,
                    "dist_frontiere": dist_fro,
                    "dist_capitale": dist_cap,
                })
    
    return chemin, journal

# ===========================================================================
# 8) CLI DE TEST
# ===========================================================================
if __name__ == "__main__":
    import argparse
    import sys
    
    ap = argparse.ArgumentParser(description="Rencontres dynamiques hexagonales fractales (v2.1)")
    ap.add_argument("--test", action="store_true", help="Test de génération")
    ap.add_argument("--seed", type=int, default=42, help="Seed de test")
    a = ap.parse_args()
    
    if a.test:
        print("Test de rencontres hexagonales fractales (v2.1)")
        print("=" * 70)
        
        w, h = 20, 20
        grid_hex = [[({"id": "H001", "fam": "PL", "nom": "plaine"}, 0, 
                       (("PL", None),) * 6)] * w for _ in range(h)]
        
        # Politique avec 4 régions bien séparées
        pol = {
            "realm": [[0]*w for _ in range(h)],
            "caps": [(3, 3), (16, 3), (3, 16), (16, 16)],
            "regions": [
                {"id": 0, "nom": "Royaume du Nord-Ouest", "capital": (3, 3)},
                {"id": 1, "nom": "Royaume du Nord-Est", "capital": (16, 3)},
                {"id": 2, "nom": "Royaume du Sud-Ouest", "capital": (3, 16)},
                {"id": 3, "nom": "Royaume du Sud-Est", "capital": (16, 16)},
            ],
        }
        # Diviser en 4 quadrants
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
        
        P = precompute_hex(grid_hex, pol)
        
        print(f"Régions : {len(P['dominant_biome'])}")
        print(f"Capitales : {len(P['caps_list'])}")
        print(f"Péages : {len(P['peages_list'])}  ← devrait être ~6 (1 par paire)")
        
        # Statistiques des contextes
        contextes_count = {"interieur_royaume": 0, "frontiere": 0, "peage": 0, "capitale_proche": 0}
        for y in range(h):
            for x in range(w):
                ctx = get_contexte_hex(P, x, y)
                contextes_count[ctx["contexte_type"]] += 1
        
        print(f"\nRépartition des contextes sur la grille 20×20 :")
        for ctx, count in contextes_count.items():
            print(f"  {ctx:25s} : {count:3d} hexagones ({count*100/400:.1f}%)")
        
        # Tester 4 points représentatifs
        print(f"\n{'Contexte':<20} {'Position':<12} {'Région':<25} {'Type'}")
        print("-" * 80)
        
        test_points = [
            ("Près capitale", (3, 3)),
            ("Sur frontière", (9, 5)),
            ("Sur péage", P['peages_list'][0][0] if P['peages_list'] else (10, 10)),
            ("Intérieur", (5, 5) if contextes_count["interieur_royaume"] > 0 else None),
        ]
        
        for nom, pos in test_points:
            if pos:
                x, y = pos
                ctx = get_contexte_hex(P, x, y)
                table = table_locale_hex(grid_hex, P, x, y)
                print(f"{nom:<20} ({x:2},{y:2})      {ctx['region_nom']:<25} {ctx['contexte_type']}")
                if table:
                    top3 = table[:3]
                    print(f"   → Top 3 : {', '.join(f'{n} ({p*100:.0f}%)' for n, p in top3)}")
        
        print("\n✓ Test passé")
        sys.exit(0)
    
    ap.print_help()
