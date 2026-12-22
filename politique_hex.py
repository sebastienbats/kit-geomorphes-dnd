#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
POLITIQUE HEXAGONALE HIÉRARCHIQUE (v1.0)
Voronoï avec contraintes parentales pour cohérence fractale.

Règle d'or : les frontières de niveau N+1 ne traversent JAMAIS
les frontières de niveau N.
"""
import random
import hex_utils as HU

ROYAUME_COLORS = [
    (231, 76, 60), (46, 204, 113), (52, 152, 219), (241, 196, 15),
    (155, 89, 182), (230, 126, 34), (26, 188, 156), (192, 57, 43),
    (39, 174, 96), (41, 128, 185), (243, 156, 18), (142, 68, 173),
]

def calcul_politique_hex_contraint(grid_hex, seed, num_regions, parent_realm=None):
    """
    Calcule une politique Voronoï avec contrainte parentale optionnelle.
    
    grid_hex : grille hexagonale
    seed : seed pour reproductibilité
    num_regions : nombre de régions à créer
    parent_realm : grille 2D du niveau parent (optionnel)
                   Si fourni, chaque nouvelle capitale doit être dans une 
                   région parente qui a au moins 1 case, et les frontières
                   enfants ne traversent pas les frontières parentes.
    
    Retourne : {
        "realm": grille 2D de region_id,
        "caps": liste de (x, y) des capitales,
        "regions": liste de dicts {id, nom, couleur, capital, parent_id}
    }
    """
    h = len(grid_hex)
    w = len(grid_hex[0]) if h > 0 else 0
    rng = random.Random(seed)
    
    # 1. Identifier les régions parentes valides
    parent_ids = set()
    if parent_realm is not None:
        for row in parent_realm:
            for v in row:
                if v != -1:
                    parent_ids.add(v)
        parent_ids = sorted(parent_ids)
    else:
        parent_ids = [0]  # Pas de parent = 1 seule "super-région"
    
    # 2. Répartir les nouvelles régions entre les parents
    # Chaque parent reçoit au moins 1 enfant, le reste est distribué
    regions_par_parent = {pid: 0 for pid in parent_ids}
    for i in range(num_regions):
        pid = parent_ids[i % len(parent_ids)]
        regions_par_parent[pid] += 1
    
    # 3. Placer les capitales (contraintes par région parente)
    caps = []
    caps_by_parent = {pid: [] for pid in parent_ids}
    
    for pid, count in regions_par_parent.items():
        # Collecter les cases valides dans cette région parente
        valid_cells = []
        for y in range(h):
            for x in range(w):
                if parent_realm is not None and parent_realm[y][x] != pid:
                    continue
                tile = grid_hex[y][x][0]
                # Éviter eau et montagnes pour les capitales
                if tile["fam"] not in ("EA", "MO"):
                    valid_cells.append((x, y))
        
        # Choisir `count` capitales dans cette région parente
        attempts = 0
        while len(caps_by_parent[pid]) < count and attempts < 1000:
            if not valid_cells:
                # Fallback : prendre n'importe quelle case
                x = rng.randint(0, w - 1)
                y = rng.randint(0, h - 1)
            else:
                idx = rng.randint(0, len(valid_cells) - 1)
                x, y = valid_cells[idx]
            
            if (x, y) not in caps:
                caps.append((x, y))
                caps_by_parent[pid].append((x, y))
            attempts += 1
    
    # 4. Voronoï avec contrainte : chaque cellule enfant appartient à la 
    #    même région parente que sa capitale
    seeds = []
    region_id = 0
    parent_of_region = {}
    for pid, caps_list in caps_by_parent.items():
        for cap in caps_list:
            seeds.append((cap[0], cap[1], region_id))
            parent_of_region[region_id] = pid
            region_id += 1
    
    # Voronoï classique
    realm = HU.hex_voronoi(seeds, w, h)
    
    # 5. Appliquer la contrainte parentale : si une cellule enfant a été 
    #    assignée à une région dont la capitale est dans un parent différent,
    #    on la re-assigne à la région la plus proche du BON parent
    if parent_realm is not None:
        for y in range(h):
            for x in range(w):
                assigned_region = realm[y][x]
                if assigned_region == -1:
                    continue
                actual_parent = parent_realm[y][x]
                expected_parent = parent_of_region.get(assigned_region)
                if actual_parent != expected_parent:
                    # Trouver la région enfant la plus proche dont le parent match
                    best_region = assigned_region
                    best_dist = float('inf')
                    for rid, cap in seeds:
                        if parent_of_region[rid] == actual_parent:
                            dist = HU.hex_distance(x, y, cap[0], cap[1])
                            if dist < best_dist:
                                best_dist = dist
                                best_region = rid
                    realm[y][x] = best_region
    
    # 6. Construire la liste des régions
    regions = []
    for i, (cap) in enumerate(seeds):
        regions.append({
            "id": i,
            "capital": cap,
            "parent_id": parent_of_region.get(i),
            "couleur": ROYAUME_COLORS[i % len(ROYAUME_COLORS)],
            "nom": f"Région {i + 1}",
        })
    
    return {
        "realm": realm,
        "caps": caps,
        "regions": regions,
        "parent_realm": parent_realm,
    }


def bords_politique_hex(realm, w, h):
    """Calcule les frontières entre régions (inchangé)."""
    borders = HU.get_borders(realm, w, h)
    bords = [(p1, p2) for p1, p2, _ in borders]
    peages = []
    for (x1, y1), (x2, y2), _ in borders:
        r1 = realm[y1][x1]
        r2 = realm[y2][x2]
        if r1 != r2 and r1 != -1 and r2 != -1:
            peages.append({
                "pair": ((x1, y1), (x2, y2)),
                "regions": (r1, r2),
            })
    return bords, peages


def overlay_politique_hex(img, pol, bords, cell=72, margin=12):
    """Dessine les frontières et capitales sur une image hex."""
    from PIL import ImageDraw
    d = ImageDraw.Draw(img)
    realm = pol["realm"]
    h = len(realm)
    w = len(realm[0]) if h > 0 else 0
    
    # Frontières
    for (x1, y1), (x2, y2) in bords:
        cx1, cy1 = HU.hex_center(x1, y1, cell, margin)
        cx2, cy2 = HU.hex_center(x2, y2, cell, margin)
        d.line([(cx1, cy1), (cx2, cy2)], fill=(40, 40, 40), width=3)
    
    # Capitales
    for x, y in pol["caps"]:
        cx, cy = HU.hex_center(x, y, cell, margin)
        d.ellipse([cx - 8, cy - 8, cx + 8, cy + 8], 
                  fill=(255, 215, 0), outline=(0, 0, 0), width=2)
    
    return img
