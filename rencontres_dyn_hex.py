#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
RENCONTRES DYNAMIQUES HEXAGONALES FRACTALES (v2.2)
===================================================
CORRECTIFS :
  v2.1 :
    * Péages = sous-échantillon représentatif (1 par paire de régions)
    * dist_frontiere / dist_capitale via BFS
    * SEUIL_FRONTIERE = 2, SEUIL_CAPITALE = 4
  v2.2 (NOUVEAU) :
    * Zones de guerre : ~25% des frontières sont désignées comme "lignes de front"
      de manière déterministe (basée sur seed + IDs des régions).
    * Hiérarchie : zone_guerre > peage > frontiere > capitale_proche > interieur
    * Les hexagones en zone de guerre ont des rencontres spécifiques (soldats,
      mercenaires, pillards) et une probabilité de rencontre plus élevée (50%).
    * Le paramètre `seed` est ajouté à precompute_hex() pour reproductibilité.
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
    # NOUVEAU v2.2 : zone de guerre (lignes de front actives)
    "zone_guerre": [
        ("soldats", 0.30), ("mercenaires", 0.25), ("blessés", 0.20),
        ("pillards", 0.15), ("déserteurs", 0.10),
    ],
}

# Seuils adaptés à une grille 20×20
SEUIL_FRONTIERE = 2   # hexagones
SEUIL_CAPITALE = 4    # hexagones

# Taux de frontières devenant des zones de guerre (25%)
TAUX_ZONE_GUERRE = 0.25

# Rayon d'influence d'une zone de guerre autour de la frontière (1 hex)
RAYON_ZONE_GUERRE = 1

# ===========================================================================
# 3) PRÉCALCUL DU CONTEXTE POLITIQUE (v2.2 - avec zones de guerre)
# ===========================================================================
def precompute_hex(grid_hex, pol, seed=42):
    """
    Précalcule les données pour les tables de rencontres hexagonales fractales.
    
    PARAMÈTRES :
      grid_hex : grille hexagonale
      pol : politique hexagonale (résultat de calcul_politique_hex_contraint())
      seed : seed pour reproductibilité (NOUVEAU v2.2)
    
    CORRECTIFS :
      v2.1 : péages sous-échantillonnés, BFS pour distances
      v2.2 : détection déterministe des zones de guerre
    
    RETOURNE : dict avec données précalculées
      - war_zone_cells : set de (x, y) en zone de guerre
      - war_frontiers : liste des paires de régions en conflit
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
    
    # 3. Péages = 1 par paire de régions adjacentes
    peages_dict = {}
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
    
    # ===================================================================
    # NOUVEAU v2.2 : Détection des Zones de Guerre
    # ===================================================================
    # On détermine quelles paires de régions sont en "guerre" de manière
    # déterministe (basée sur seed + IDs des régions).
    war_frontiers = set()  # paires (min(r1,r2), max(r1,r2)) en conflit
    war_zone_cells = set()  # hexagones dans les zones de guerre
    
    # Parcourir toutes les paires de régions adjacentes
    for (r1, r2) in peages_dict.keys():
        # RNG déterministe : chaque paire a son propre seed dérivé
        rng_tension = random.Random(seed + r1 * 7919 + r2 * 104729)
        
        # 25% des frontières deviennent des zones de guerre
        if rng_tension.random() < TAUX_ZONE_GUERRE:
            war_frontiers.add((r1, r2))
    
    # Marquer les hexagones autour des frontières en guerre
    for (x, y) in frontier_cells:
        r = realm[y][x]
        if r == -1:
            continue
        # Vérifier si cet hexagone est adjacent à une frontière en guerre
        for nx, ny in HU.get_neighbors(x, y, w, h):
            nr = realm[ny][nx]
            if nr == -1:
                continue
            # Si les deux régions sont en guerre
            pair = (min(r, nr), max(r, nr))
            if pair in war_frontiers:
                # Marquer tous les hexagones dans le rayon d'influence
                for dx in range(-RAYON_ZONE_GUERRE, RAYON_ZONE_GUERRE + 1):
                    for dy in range(-RAYON_ZONE_GUERRE, RAYON_ZONE_GUERRE + 1):
                        wx, wy = x + dx, y + dy
                        if 0 <= wx < w and 0 <= wy < h:
                            wr = realm[wy][wx]
                            if wr in (r, nr):
                                war_zone_cells.add((wx, wy))
                break  # Pas besoin de vérifier les autres voisins
    
    # 4. BFS pour dist_frontiere et dist_capitale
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
        "war_zone_cells": war_zone_cells,       # NOUVEAU v2.2
        "war_frontiers": war_frontiers,          # NOUVEAU v2.2
        "dist_frontiere": dist_frontiere,
        "dist_capitale": dist_capitale,
        "peages_list": peages_list,
        "caps_list": caps,
        "regions": regions,
        "seed": seed,
    }

# ===========================================================================
# 4) TABLES RÉGIONALES (v2.2 - avec zone de guerre)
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
# 5) TABLE LOCALE FRACTALE (v2.2 - avec zone de guerre prioritaire)
# ===========================================================================
def table_locale_hex(grid_hex, P, x, y):
    """
    Retourne la table de rencontres pour la tuile hex (x, y).
    CORRECTIF v2.2 : zone de guerre prioritaire sur tous les autres contextes.
    """
    h = len(grid_hex)
    w = len(grid_hex[0]) if h > 0 else 0
    
    if not (0 <= x < w and 0 <= y < h):
        return None
    
    tile = grid_hex[y][x][0]
    biome = tile["fam"]
    
    is_peage = (x, y) in P.get("peage_cells", set())
    is_war_zone = (x, y) in P.get("war_zone_cells", set())
    dist_fro = P["dist_frontiere"][y][x]
    dist_cap = P["dist_capitale"][y][x]
    
    # 1. Table de base : biome
    table_biome = TABLES_HEX_BIOME.get(biome, [("aventuriers", 1.0)])
    
    # 2. CORRECTIF v2.2 : hiérarchie avec zone de guerre en priorité
    if is_war_zone:
        # Zone de guerre : 80% politique, 20% biome (très dangereux)
        table_politique = TABLES_HEX_POLITIQUE["zone_guerre"]
        poids_politique = 0.80
    elif is_peage:
        table_politique = TABLES_HEX_POLITIQUE["peage"]
        poids_politique = 0.70
    elif dist_fro <= SEUIL_FRONTIERE:
        table_politique = TABLES_HEX_POLITIQUE["frontiere"]
        poids_politique = 0.60
    elif dist_cap <= SEUIL_CAPITALE:
        table_politique = TABLES_HEX_POLITIQUE["capitale_proche"]
        poids_politique = 0.50
    else:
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
# 6) CONTEXTE DÉTAILLÉ (v2.2 - avec zone de guerre)
# ===========================================================================
def get_contexte_hex(P, x, y):
    """
    Retourne le contexte détaillé d'un hexagone.
    CORRECTIF v2.2 : zone de guerre prioritaire.
    """
    h = len(P["realm"])
    w = len(P["realm"][0]) if h > 0 else 0
    
    if not (0 <= x < w and 0 <= y < h):
        return None
    
    region_id = P["realm"][y][x]
    is_peage = (x, y) in P.get("peage_cells", set())
    is_war_zone = (x, y) in P.get("war_zone_cells", set())
    dist_fro = P["dist_frontiere"][y][x]
    dist_cap = P["dist_capitale"][y][x]
    
    region_nom = f"Région {region_id + 1}"
    for region in P.get("regions", []):
        if region["id"] == region_id:
            region_nom = region.get("nom", region_nom)
            break
    
    # CORRECTIF v2.2 : hiérarchie avec zone de guerre en priorité
    if is_war_zone:
        contexte_type = "zone_guerre"
    elif is_peage:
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
        "is_war_zone": is_war_zone,
        "is_peage": is_peage,
        "dist_frontiere": dist_fro,
        "dist_capitale": dist_cap,
        "contexte_type": contexte_type,
    }

# ===========================================================================
# 7) VOYAGE HEXAGONAL FRACTAL (v2.2 - avec zones de guerre)
# ===========================================================================
def voyage_hex(grid_hex, P, tables, dep, arr, rng):
    """
    Calcule un voyage entre deux points hexagonaux avec rencontres fractales.
    CORRECTIF v2.2 : probabilité de rencontre augmentée en zone de guerre (50%).
    """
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
        is_peage = (x, y) in P.get("peage_cells", set())
        is_war_zone = (x, y) in P.get("war_zone_cells", set())
        dist_fro = P["dist_frontiere"][y][x]
        dist_cap = P["dist_capitale"][y][x]
        
        changement_region = (region_precedente is not None and region_precedente != region_id)
        region_precedente = region_id
        
        # CORRECTIF v2.2 : probabilité de rencontre selon contexte
        if is_war_zone:
            prob_rencontre = 0.50  # Très dangereux
        elif is_peage:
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
                
                # CORRECTIF v2.2 : contexte avec zone de guerre
                if is_war_zone:
                    contexte = "zone_guerre"
                elif is_peage:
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
# 8) FONCTIONS UTILITAIRES (NOUVEAU v2.2)
# ===========================================================================
def get_war_zones_stats(P):
    """
    Retourne des statistiques sur les zones de guerre.
    
    RETOURNE : dict avec :
      - total_war_cells : nombre d'hexagones en zone de guerre
      - war_frontiers : liste des paires de régions en conflit
      - pourcentage : % de la grille en zone de guerre
    """
    h = len(P["realm"])
    w = len(P["realm"][0]) if h > 0 else 0
    total = w * h
    war_cells = P.get("war_zone_cells", set())
    
    return {
        "total_war_cells": len(war_cells),
        "war_frontiers": list(P.get("war_frontiers", set())),
        "pourcentage": len(war_cells) * 100.0 / total if total > 0 else 0.0,
    }

def get_regions_en_guerre(P):
    """
    Retourne la liste des paires de régions en guerre.
    Format : [(r1_id, r2_id, r1_nom, r2_nom), ...]
    """
    war_frontiers = P.get("war_frontiers", set())
    regions = {r["id"]: r.get("nom", f"Région {r['id']+1}") for r in P.get("regions", [])}
    
    resultats = []
    for (r1, r2) in war_frontiers:
        nom1 = regions.get(r1, f"Région {r1+1}")
        nom2 = regions.get(r2, f"Région {r2+1}")
        resultats.append((r1, r2, nom1, nom2))
    
    return resultats

# ===========================================================================
# 9) CLI DE TEST
# ===========================================================================
if __name__ == "__main__":
    import argparse
    import sys
    
    ap = argparse.ArgumentParser(description="Rencontres dynamiques hexagonales fractales (v2.2)")
    ap.add_argument("--test", action="store_true", help="Test de génération")
    ap.add_argument("--seed", type=int, default=42, help="Seed de test")
    a = ap.parse_args()
    
    if a.test:
        print("Test de rencontres hexagonales fractales (v2.2)")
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
        
        # NOUVEAU v2.2 : passer le seed à precompute_hex
        P = precompute_hex(grid_hex, pol, seed=a.seed)
        
        print(f"Régions : {len(P['dominant_biome'])}")
        print(f"Capitales : {len(P['caps_list'])}")
        print(f"Péages : {len(P['peages_list'])}")
        
        # NOUVEAU v2.2 : statistiques zones de guerre
        war_stats = get_war_zones_stats(P)
        print(f"Zones de guerre : {war_stats['total_war_cells']} hexagones ({war_stats['pourcentage']:.1f}%)")
        
        regions_guerre = get_regions_en_guerre(P)
        print(f"Régions en conflit : {len(regions_guerre)} paire(s)")
        for r1, r2, n1, n2 in regions_guerre:
            print(f"   ⚔️  {n1} ↔ {n2}")
        
        # Statistiques des contextes
        contextes_count = {
            "interieur_royaume": 0, "frontiere": 0, "peage": 0,
            "capitale_proche": 0, "zone_guerre": 0
        }
        for y in range(h):
            for x in range(w):
                ctx = get_contexte_hex(P, x, y)
                contextes_count[ctx["contexte_type"]] += 1
        
        print(f"\nRépartition des contextes sur la grille {w}×{h} :")
        for ctx, count in contextes_count.items():
            print(f"  {ctx:25s} : {count:3d} hexagones ({count*100/400:.1f}%)")
        
        # Tester 4 points représentatifs
        print(f"\n{'Contexte':<20} {'Position':<12} {'Région':<25} {'Type'}")
        print("-" * 80)
        
        test_points = [
            ("Près capitale", (3, 3)),
            ("Sur frontière", (9, 5)),
            ("Sur péage", P['peages_list'][0][0] if P['peages_list'] else (10, 10)),
        ]
        
        # Chercher un hexagone en zone de guerre
        war_hex = None
        for (wx, wy) in P.get("war_zone_cells", set()):
            war_hex = (wx, wy)
            break
        if war_hex:
            test_points.append(("Zone de guerre", war_hex))
        
        # Chercher un intérieur
        int_hex = None
        for y in range(h):
            for x in range(w):
                ctx = get_contexte_hex(P, x, y)
                if ctx["contexte_type"] == "interieur_royaume":
                    int_hex = (x, y)
                    break
            if int_hex:
                break
        if int_hex:
            test_points.append(("Intérieur", int_hex))
        
        for nom, pos in test_points:
            if pos:
                x, y = pos
                ctx = get_contexte_hex(P, x, y)
                table = table_locale_hex(grid_hex, P, x, y)
                print(f"{nom:<20} ({x:2},{y:2})      {ctx['region_nom']:<25} {ctx['contexte_type']}")
                if table:
                    top3 = table[:3]
                    print(f"   → Top 3 : {', '.join(f'{n} ({p*100:.0f}%)' for n, p in top3)}")
        
        # Test de voyage
        print("\n" + "=" * 70)
        print("Test de voyage (3,3) → (16,16)")
        rng = random.Random(a.seed + 777)
        tables, fam_sit = tables_regionales_dyn_hex(grid_hex, P)
        chemin, journal = voyage_hex(grid_hex, P, tables, (3, 3), (16, 16), rng)
        print(f"Chemin : {len(chemin)} étapes")
        print(f"Rencontres : {len(journal)} événements")
        
        if journal:
            contextes_voyage = {}
            for evt in journal:
                ctx = evt['contexte']
                contextes_voyage[ctx] = contextes_voyage.get(ctx, 0) + 1
            print(f"Contextes rencontrés : {contextes_voyage}")
        
        print("\n✓ Test passé")
        sys.exit(0)
    
    ap.print_help()
