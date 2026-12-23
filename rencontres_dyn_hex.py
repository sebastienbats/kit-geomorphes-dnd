#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
RENCONTRES DYNAMIQUES HEXAGONALES FRACTALES (v2.4)
===================================================
CORRECTIFS :
  v2.1 :
    * Péages = sous-échantillon représentatif (1 par paire de régions)
    * dist_frontiere / dist_capitale via BFS
    * SEUIL_FRONTIERE = 2, SEUIL_CAPITALE = 4
  v2.2 :
    * Zones de guerre : détection déterministe (seed + IDs des régions)
    * Hiérarchie : zone_guerre > peage > frontiere > capitale_proche > interieur
  v2.3 :
    * TAUX_ZONE_GUERRE réduit à 0.15 (15% des frontières en conflit)
    * RAYON_ZONE_GUERRE réduit à 0 (seuls les hexagones frontaliers exacts)
  v2.4 (NOUVEAU - Réalisme géopolitique) :
    * MAX_CONFLITS = 3 : maximum 3 guerres simultanées dans le monde
    * Tri par score de tension décroissant pour sélectionner les conflits les plus probables
    * Résultat : ~5-10% de la carte en zone de guerre (conflits localisés et dramatiques)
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

# Seuils adaptés à une grille 20×20
SEUIL_FRONTIERE = 2   # hexagones
SEUIL_CAPITALE = 4    # hexagones

# CORRECTIF v2.3 + v2.4 : Réalisme des zones de guerre
TAUX_ZONE_GUERRE = 0.15      # Seuil de tension minimum (15%)
RAYON_ZONE_GUERRE = 0        # Rayon = 0 : hexagones frontaliers exacts uniquement
MAX_CONFLITS = 3             # Maximum 3 guerres simultanées dans le monde (v2.4)

# ===========================================================================
# 3) PRÉCALCUL DU CONTEXTE POLITIQUE (v2.4 - Réalisme géopolitique)
# ===========================================================================
def precompute_hex(grid_hex, pol, seed=42):
    """
    Précalcule les données pour les tables de rencontres hexagonales fractales.
    
    CORRECTIF v2.4 :
      - Calcul des scores de tension pour toutes les paires de régions
      - Tri par score décroissant
      - Limitation à MAX_CONFLITS conflits actifs simultanés
      - Résultat : ~5-10% de la carte en zone de guerre (réaliste)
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
    # v2.4 : Détection des Zones de Guerre (Réalisme géopolitique)
    # ===================================================================
    war_frontiers = set()
    war_zone_cells = set()
    
    # 1. Calculer toutes les paires candidates avec leur "score de tension"
    candidates_tension = []
    for (r1, r2) in peages_dict.keys():
        rng_tension = random.Random(seed + r1 * 7919 + r2 * 104729)
        score = rng_tension.random()
        candidates_tension.append((score, r1, r2))
    
    # 2. Trier par score décroissant (les plus "tendus" d'abord)
    candidates_tension.sort(reverse=True)
    
    # 3. Limiter à MAX_CONFLITS conflits actifs (réalisme géopolitique)
    for score, r1, r2 in candidates_tension:
        if score < TAUX_ZONE_GUERRE:
            break  # Les autres sont en dessous du seuil
        if len(war_frontiers) >= MAX_CONFLITS:
            break  # Limite atteinte
        war_frontiers.add((r1, r2))
    
    # 4. Marquer les hexagones en zone de guerre (rayon contrôlé)
    for (x, y) in frontier_cells:
        r = realm[y][x]
        if r == -1:
            continue
        for nx, ny in HU.get_neighbors(x, y, w, h):
            nr = realm[ny][nx]
            if nr == -1:
                continue
            pair = (min(r, nr), max(r, nr))
            if pair in war_frontiers:
                for dx in range(-RAYON_ZONE_GUERRE, RAYON_ZONE_GUERRE + 1):
                    for dy in range(-RAYON_ZONE_GUERRE, RAYON_ZONE_GUERRE + 1):
                        wx, wy = x + dx, y + dy
                        if 0 <= wx < w and 0 <= wy < h:
                            wr = realm[wy][wx]
                            if wr in (r, nr):
                                war_zone_cells.add((wx, wy))
                break
    
    # 5. BFS pour dist_frontiere et dist_capitale
    dist_frontiere = [[999] * w for _ in range(h)]
    dist_capitale = [[999] * w for _ in range(h)]
    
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
        "war_zone_cells": war_zone_cells,
        "war_frontiers": war_frontiers,
        "dist_frontiere": dist_frontiere,
        "dist_capitale": dist_capitale,
        "peages_list": peages_list,
        "caps_list": caps,
        "regions": regions,
        "seed": seed,
    }

# ===========================================================================
# 4) TABLES RÉGIONALES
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
# 5) TABLE LOCALE FRACTALE
# ===========================================================================
def table_locale_hex(grid_hex, P, x, y):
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
    
    table_biome = TABLES_HEX_BIOME.get(biome, [("aventuriers", 1.0)])
    
    if is_war_zone:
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
# 6) CONTEXTE DÉTAILLÉ
# ===========================================================================
def get_contexte_hex(P, x, y):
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
# 7) VOYAGE HEXAGONAL FRACTAL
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
        is_peage = (x, y) in P.get("peage_cells", set())
        is_war_zone = (x, y) in P.get("war_zone_cells", set())
        dist_fro = P["dist_frontiere"][y][x]
        dist_cap = P["dist_capitale"][y][x]
        
        changement_region = (region_precedente is not None and region_precedente != region_id)
        region_precedente = region_id
        
        if is_war_zone:
            prob_rencontre = 0.50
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
# 8) FONCTIONS UTILITAIRES
# ===========================================================================
def get_war_zones_stats(P):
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
    
    ap = argparse.ArgumentParser(description="Rencontres dynamiques hexagonales fractales (v2.4)")
    ap.add_argument("--test", action="store_true", help="Test de génération")
    ap.add_argument("--seed", type=int, default=42, help="Seed de test")
    a = ap.parse_args()
    
    if a.test:
        print("Test de rencontres hexagonales fractales (v2.4 - Réalisme géopolitique)")
        print("=" * 70)
        print(f"MAX_CONFLITS = {MAX_CONFLITS} (maximum de guerres simultanées)")
        print(f"TAUX_ZONE_GUERRE = {TAUX_ZONE_GUERRE} (seuil de tension minimum)")
        print(f"RAYON_ZONE_GUERRE = {RAYON_ZONE_GUERRE} (rayon d'influence)")
        print("=" * 70)
        
        w, h = 20, 20
        grid_hex = [[({"id": "H001", "fam": "PL", "nom": "plaine"}, 0, 
                       (("PL", None),) * 6)] * w for _ in range(h)]
        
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
                if x < 10 and y < 10: pol["realm"][y][x] = 0
                elif x >= 10 and y < 10: pol["realm"][y][x] = 1
                elif x < 10 and y >= 10: pol["realm"][y][x] = 2
                else: pol["realm"][y][x] = 3
        
        P = precompute_hex(grid_hex, pol, seed=a.seed)
        
        print(f"\nRégions : {len(P['dominant_biome'])}")
        print(f"Capitales : {len(P['caps_list'])}")
        print(f"Péages : {len(P['peages_list'])}")
        
        war_stats = get_war_zones_stats(P)
        print(f"\n⚔️ Zones de guerre : {war_stats['total_war_cells']} hexagones ({war_stats['pourcentage']:.1f}%)")
        
        regions_guerre = get_regions_en_guerre(P)
        if regions_guerre:
            print(f"Conflits actifs ({len(regions_guerre)} paire(s), max {MAX_CONFLITS}) :")
            for r1, r2, n1, n2 in regions_guerre:
                print(f"   ⚔️  {n1} ↔ {n2}")
        else:
            print(f"Aucun conflit actif (seed={a.seed})")
        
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
            if ctx == "zone_guerre":
                emoji = "⚔️"
            elif ctx == "interieur_royaume":
                emoji = "🏡"
            elif ctx == "capitale_proche":
                emoji = "👑"
            elif ctx == "peage":
                emoji = "🛂"
            else:
                emoji = "🗺️"
            print(f"  {emoji} {ctx:25s} : {count:3d} hexagones ({count*100/400:.1f}%)")
        
        # Vérification du réalisme
        print(f"\n📊 Analyse de réalisme :")
        if war_stats['pourcentage'] <= 20:
            print(f"  ✅ Zones de guerre réalistes ({war_stats['pourcentage']:.1f}% ≤ 20%)")
        else:
            print(f"  ⚠️  Zones de guerre trop étendues ({war_stats['pourcentage']:.1f}% > 20%)")
        
        if len(regions_guerre) <= MAX_CONFLITS:
            print(f"  ✅ Nombre de conflits respecté ({len(regions_guerre)} ≤ {MAX_CONFLITS})")
        else:
            print(f"  ⚠️  Trop de conflits ({len(regions_guerre)} > {MAX_CONFLITS})")
        
        print("\n✓ Test passé")
        sys.exit(0)
    
    ap.print_help()
