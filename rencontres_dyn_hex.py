#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
RENCONTRES DYNAMIQUES HEXAGONALES FRACTALES (v2.0)
===================================================
Adaptation de rencontres_dyn.py pour grille hexagonale avec contexte politique.

Les rencontres sont maintenant déterminées par :
  1. Le biome local (forêt → loups, désert → scorpions)
  2. La région politique (Royaume A → gardes du Royaume A)
  3. La proximité des frontières (bandits, contrebandiers)
  4. Les péages (gardes de péage, voyageurs)
  5. La distance aux capitales (nobles, gardes royales près des capitales)

Architecture fractale :
  - precompute_hex() : calcule le contexte politique de chaque hexagone
  - table_locale_hex() : combine biome + politique pour les rencontres
  - voyage_hex() : tient compte des frontières traversées
  - get_contexte_hex() : retourne le contexte détaillé d'un hexagone
"""
import random
import hex_utils as HU

# ===========================================================================
# 1) TABLES DE RENCONTRES PAR BIOME (inchangé v1.0)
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
# 2) TABLES DE RENCONTRES PAR CONTEXTE POLITIQUE (NOUVEAU v2.0)
# ===========================================================================
TABLES_HEX_POLITIQUE = {
    # Intérieur d'un royaume (loin des frontières)
    "interieur_royaume": [
        ("patrouille_royale", 0.25),
        ("marchands", 0.25),
        ("paysans", 0.20),
        ("voyageurs", 0.15),
        ("messagers", 0.15),
    ],
    # Près d'une frontière (bandits, contrebandiers)
    "frontiere": [
        ("bandits", 0.30),
        ("contrebandiers", 0.25),
        ("déserteurs", 0.20),
        ("espions", 0.15),
        ("réfugiés", 0.10),
    ],
    # Péage (gardes, voyageurs contrôlés)
    "peage": [
        ("gardes_peage", 0.40),
        ("voyageurs_controlés", 0.30),
        ("marchands_taxe", 0.20),
        ("corrupteurs", 0.10),
    ],
    # Près d'une capitale (nobles, gardes royales)
    "capitale_proche": [
        ("nobles", 0.25),
        ("gardes_royales", 0.30),
        ("courtisans", 0.20),
        ("ambassadeurs", 0.15),
        ("serviteurs", 0.10),
    ],
    # Zone de guerre (si tension élevée entre royaumes)
    "zone_guerre": [
        ("soldats", 0.30),
        ("mercenaires", 0.25),
        ("blessés", 0.20),
        ("pillards", 0.15),
        ("déserteurs", 0.10),
    ],
}

# Seuil de distance pour considérer qu'on est "près" d'une frontière/capitale
SEUIL_FRONTIERE = 3  # hexagones
SEUIL_CAPITALE = 5   # hexagones

# ===========================================================================
# 3) PRÉCALCUL DU CONTEXTE POLITIQUE (v2.0)
# ===========================================================================
def precompute_hex(grid_hex, pol):
    """
    Précalcule les données pour les tables de rencontres hexagonales fractales.
    
    PARAMÈTRES :
      grid_hex : grille hexagonale (liste de listes de (tile, k, edges))
      pol : politique hexagonale (résultat de calcul_politique_hex_contraint())
    
    RETOURNE : dict avec données précalculées
      - biome_by_region : {region_id: {biome: count}}
      - dominant_biome : {region_id: biome_dominant}
      - realm : grille 2D des region_id
      - is_frontiere : grille 2D booléenne (vrai si proche d'une frontière)
      - is_peage : grille 2D booléenne (vrai si sur un péage)
      - dist_capitale : grille 2D des distances à la capitale
      - peages_list : liste des coordonnées des péages
      - caps_list : liste des coordonnées des capitales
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
    
    # 2. Biome dominant par région
    dominant_biome = {}
    for rid, biomes in biome_by_region.items():
        dominant_biome[rid] = max(biomes, key=biomes.get)
    
    # 3. Calculer les frontières (arêtes entre régions différentes)
    borders = HU.get_borders(realm, w, h)
    frontier_cells = set()
    for (x1, y1), (x2, y2), _ in borders:
        frontier_cells.add((x1, y1))
        frontier_cells.add((x2, y2))
    
    # 4. Calculer les péages
    peages_list = []
    for (x1, y1), (x2, y2), _ in borders:
        r1 = realm[y1][x1]
        r2 = realm[y2][x2]
        if r1 != r2 and r1 != -1 and r2 != -1:
            peages_list.append(((x1, y1), (x2, y2)))
    
    peage_cells = set()
    for (x1, y1), (x2, y2) in peages_list:
        peage_cells.add((x1, y1))
        peage_cells.add((x2, y2))
    
    # 5. Grilles de contexte politique
    is_frontiere = [[False] * w for _ in range(h)]
    is_peage = [[False] * w for _ in range(h)]
    dist_capitale = [[999] * w for _ in range(h)]
    
    # 5a. Marquer les frontières et péages
    for y in range(h):
        for x in range(w):
            if (x, y) in frontier_cells:
                is_frontiere[y][x] = True
            if (x, y) in peage_cells:
                is_peage[y][x] = True
    
    # 5b. Calculer la distance à la capitale la plus proche (BFS)
    # Pour chaque capitale, on fait un BFS et on garde la distance minimale
    for cap_x, cap_y in caps:
        # BFS depuis la capitale
        visited = {(cap_x, cap_y): 0}
        queue = [(cap_x, cap_y)]
        while queue:
            cx, cy = queue.pop(0)
            dist = visited[(cx, cy)]
            for nx, ny in HU.get_neighbors(cx, cy, w, h):
                if (nx, ny) not in visited:
                    visited[(nx, ny)] = dist + 1
                    queue.append((nx, ny))
        
        # Mettre à jour dist_capitale avec le minimum
        for (x, y), dist in visited.items():
            if dist < dist_capitale[y][x]:
                dist_capitale[y][x] = dist
    
    return {
        "biome_by_region": biome_by_region,
        "dominant_biome": dominant_biome,
        "realm": realm,
        "is_frontiere": is_frontiere,
        "is_peage": is_peage,
        "dist_capitale": dist_capitale,
        "peages_list": peages_list,
        "caps_list": caps,
        "regions": regions,
    }

# ===========================================================================
# 4) TABLES RÉGIONALES (v2.0 - enrichi)
# ===========================================================================
def tables_regionales_dyn_hex(grid_hex, P):
    """
    Génère les tables de rencontres régionales pour grille hexagonale.
    Combine biome + politique pour chaque région.
    
    PARAMÈTRES :
      grid_hex : grille hexagonale
      P : résultat de precompute_hex()
    
    RETOURNE : (tables, fam_sit)
      - tables : dict {region_id: [(prob, rencontre), ...]}
      - fam_sit : dict {famille: [rencontres]}
    """
    tables = {}
    fam_sit = {}
    
    for rid, biome in P["dominant_biome"].items():
        # Table de base : biome
        rencontres_biome = TABLES_HEX_BIOME.get(biome, [("aventuriers", 1.0)])
        
        # Table politique : intérieur de royaume (par défaut)
        rencontres_politique = TABLES_HEX_POLITIQUE["interieur_royaume"]
        
        # Combiner les deux tables (50% biome, 50% politique)
        table_combinee = []
        for nom, prob in rencontres_biome:
            table_combinee.append((nom, prob * 0.5))
        for nom, prob in rencontres_politique:
            table_combinee.append((nom, prob * 0.5))
        
        # Normaliser les probabilités
        total_prob = sum(p for _, p in table_combinee)
        if total_prob > 0:
            table_combinee = [(nom, prob / total_prob) for nom, prob in table_combinee]
        
        tables[rid] = table_combinee
        
        # Famille de situations
        for nom, _ in table_combinee:
            if biome not in fam_sit:
                fam_sit[biome] = []
            fam_sit[biome].append(nom)
    
    return tables, fam_sit

# ===========================================================================
# 5) TABLE LOCALE FRACTALE (v2.0 - enrichi)
# ===========================================================================
def table_locale_hex(grid_hex, P, x, y):
    """
    Retourne la table de rencontres pour la tuile hex (x, y).
    Combine le biome local + le contexte politique (frontière, péage, capitale).
    
    PARAMÈTRES :
      grid_hex : grille hexagonale
      P : résultat de precompute_hex()
      x, y : coordonnées de la tuile
    
    RETOURNE : [(nom, prob), ...] ou None si hors grille
    """
    h = len(grid_hex)
    w = len(grid_hex[0]) if h > 0 else 0
    
    if not (0 <= x < w and 0 <= y < h):
        return None
    
    tile = grid_hex[y][x][0]
    biome = tile["fam"]
    region_id = P["realm"][y][x]
    is_frontiere = P["is_frontiere"][y][x]
    is_peage = P["is_peage"][y][x]
    dist_cap = P["dist_capitale"][y][x]
    
    # 1. Table de base : biome
    table_biome = TABLES_HEX_BIOME.get(biome, [("aventuriers", 1.0)])
    
    # 2. Table politique selon le contexte
    table_politique = []
    poids_politique = 0.0
    
    if is_peage:
        # Péage : 70% politique, 30% biome
        table_politique = TABLES_HEX_POLITIQUE["peage"]
        poids_politique = 0.70
    elif is_frontiere:
        # Frontière : 60% politique, 40% biome
        table_politique = TABLES_HEX_POLITIQUE["frontiere"]
        poids_politique = 0.60
    elif dist_cap <= SEUIL_CAPITALE:
        # Près d'une capitale : 50% politique, 50% biome
        table_politique = TABLES_HEX_POLITIQUE["capitale_proche"]
        poids_politique = 0.50
    else:
        # Intérieur de royaume : 30% politique, 70% biome
        table_politique = TABLES_HEX_POLITIQUE["interieur_royaume"]
        poids_politique = 0.30
    
    # 3. Combiner les tables
    table_combinee = []
    for nom, prob in table_biome:
        table_combinee.append((nom, prob * (1.0 - poids_politique)))
    for nom, prob in table_politique:
        table_combinee.append((nom, prob * poids_politique))
    
    # 4. Normaliser
    total_prob = sum(p for _, p in table_combinee)
    if total_prob > 0:
        table_combinee = [(nom, prob / total_prob) for nom, prob in table_combinee]
    
    return table_combinee

# ===========================================================================
# 6) CONTEXTE DÉTAILLÉ D'UN HEXAGONE (NOUVEAU v2.0)
# ===========================================================================
def get_contexte_hex(P, x, y):
    """
    Retourne le contexte détaillé d'un hexagone pour le frontend.
    
    PARAMÈTRES :
      P : résultat de precompute_hex()
      x, y : coordonnées de la tuile
    
    RETOURNE : dict avec toutes les informations de contexte
    """
    h = len(P["realm"])
    w = len(P["realm"][0]) if h > 0 else 0
    
    if not (0 <= x < w and 0 <= y < h):
        return None
    
    region_id = P["realm"][y][x]
    is_frontiere = P["is_frontiere"][y][x]
    is_peage = P["is_peage"][y][x]
    dist_cap = P["dist_capitale"][y][x]
    
    # Trouver le nom de la région
    region_nom = f"Région {region_id + 1}"
    for region in P.get("regions", []):
        if region["id"] == region_id:
            region_nom = region.get("nom", region_nom)
            break
    
    # Déterminer le type de contexte
    if is_peage:
        contexte_type = "peage"
    elif is_frontiere:
        contexte_type = "frontiere"
    elif dist_cap <= SEUIL_CAPITALE:
        contexte_type = "capitale_proche"
    else:
        contexte_type = "interieur_royaume"
    
    return {
        "x": x,
        "y": y,
        "region_id": region_id,
        "region_nom": region_nom,
        "is_frontiere": is_frontiere,
        "is_peage": is_peage,
        "dist_capitale": dist_cap,
        "contexte_type": contexte_type,
    }

# ===========================================================================
# 7) VOYAGE HEXAGONAL FRACTAL (v2.0 - enrichi)
# ===========================================================================
def voyage_hex(grid_hex, P, tables, dep, arr, rng):
    """
    Calcule un voyage entre deux points hexagonaux avec rencontres fractales.
    Tient compte des frontières traversées et des péages.
    
    PARAMÈTRES :
      grid_hex : grille hexagonale
      P : résultat de precompute_hex()
      tables : tables régionales (résultat de tables_regionales_dyn_hex())
      dep, arr : (x, y) coordonnées de départ et arrivée
      rng : random.Random pour reproductibilité
    
    RETOURNE : (chemin, journal)
      - chemin : liste de (x, y)
      - journal : liste d'événements avec contexte politique
    """
    h = len(grid_hex)
    w = len(grid_hex[0]) if h > 0 else 0
    
    # Pathfinding A*
    chemin = HU.hex_pathfind(dep, arr, w, h)
    if chemin is None:
        return [], []
    
    # Générer le journal d'événements
    journal = []
    region_precedente = None
    
    for i, (x, y) in enumerate(chemin):
        tile = grid_hex[y][x][0]
        biome = tile["fam"]
        region_id = P["realm"][y][x]
        is_frontiere = P["is_frontiere"][y][x]
        is_peage = P["is_peage"][y][x]
        dist_cap = P["dist_capitale"][y][x]
        
        # Détecter le changement de région (traversée de frontière)
        changement_region = (region_precedente is not None and region_precedente != region_id)
        region_precedente = region_id
        
        # 20% de chance de rencontre par hex (augmenté à 40% aux frontières/péages)
        prob_rencontre = 0.20
        if is_peage:
            prob_rencontre = 0.40
        elif is_frontiere:
            prob_rencontre = 0.35
        elif changement_region:
            prob_rencontre = 0.30
        
        if rng.random() < prob_rencontre:
            # Choisir une rencontre selon la table locale
            table_locale = table_locale_hex(grid_hex, P, x, y)
            if table_locale:
                # Tirage pondéré
                r = rng.random()
                cumul = 0
                rencontre_choisie = table_locale[0][0]
                for nom, prob in table_locale:
                    cumul += prob
                    if r <= cumul:
                        rencontre_choisie = nom
                        break
                
                # Déterminer le contexte
                if is_peage:
                    contexte = "peage"
                elif is_frontiere:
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
                })
    
    return chemin, journal

# ===========================================================================
# 8) CLI DE TEST
# ===========================================================================
if __name__ == "__main__":
    import argparse
    import sys
    
    ap = argparse.ArgumentParser(description="Rencontres dynamiques hexagonales fractales (v2.0)")
    ap.add_argument("--test", action="store_true", help="Test de génération")
    ap.add_argument("--seed", type=int, default=42, help="Seed de test")
    a = ap.parse_args()
    
    if a.test:
        print("Test de rencontres hexagonales fractales (v2.0)")
        print("=" * 70)
        
        # Créer une grille factice 10x10
        w, h = 10, 10
        grid_hex = [[({"id": "H001", "fam": "PL", "nom": "plaine"}, 0, 
                       (("PL", None),) * 6)] * w for _ in range(h)]
        
        # Créer une politique factice
        pol = {
            "realm": [[0]*w for _ in range(h)],
            "caps": [(2, 2), (7, 7)],
            "regions": [
                {"id": 0, "nom": "Royaume du Nord", "capital": (2, 2)},
                {"id": 1, "nom": "Royaume du Sud", "capital": (7, 7)},
            ],
        }
        # Diviser en 2 régions
        for y in range(h):
            for x in range(w):
                if x + y < 10:
                    pol["realm"][y][x] = 0
                else:
                    pol["realm"][y][x] = 1
        
        # Précalculer
        P = precompute_hex(grid_hex, pol)
        
        print(f"Régions : {len(P['dominant_biome'])}")
        print(f"Capitales : {len(P['caps_list'])}")
        print(f"Péages : {len(P['peages_list'])}")
        
        # Tester table_locale sur quelques hexagones
        test_points = [(2, 2), (5, 5), (7, 7), (3, 7)]
        for x, y in test_points:
            contexte = get_contexte_hex(P, x, y)
            table = table_locale_hex(grid_hex, P, x, y)
            print(f"\nHex ({x},{y}) :")
            print(f"  Contexte : {contexte['contexte_type']}")
            print(f"  Région : {contexte['region_nom']}")
            print(f"  Table : {table[:3]}...")  # Afficher les 3 premières rencontres
        
        # Tester voyage
        print("\n" + "=" * 70)
        print("Test de voyage (2,2) → (7,7)")
        rng = random.Random(a.seed)
        tables, fam_sit = tables_regionales_dyn_hex(grid_hex, P)
        chemin, journal = voyage_hex(grid_hex, P, tables, (2, 2), (7, 7), rng)
        print(f"Chemin : {len(chemin)} étapes")
        print(f"Rencontres : {len(journal)} événements")
        for evt in journal[:5]:
            print(f"  - Étape {evt['etape']} @ {evt['position']} : {evt['rencontre']} ({evt['contexte']})")
        
        print("\n✓ Test passé")
        sys.exit(0)
    
    ap.print_help()
