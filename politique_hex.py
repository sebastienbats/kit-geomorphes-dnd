#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
POLITIQUE HEXAGONALE HIÉRARCHIQUE (v1.4)
========================================
Voronoï avec contraintes parentales pour cohérence fractale.

Règle d'or : les frontières de niveau N+1 ne traversent JAMAIS
les frontières de niveau N.

Architecture :
  - calcul_politique_hex_contraint() : Voronoï hiérarchique
  - bords_politique_hex() : extraction des frontières et péages
  - overlay_politique_hex() : rendu visuel sur image hex
  - verifier_coherence_fractale() : audit des contraintes parentales
  - noms_royaumes_hex() : génération de noms via heraldique
  - export_politique_json() / import_politique_json() : sérialisation

Chaîne d'échelles :
  Continent (20×14, 25 km/hex) → Royaume (10×7, 5 km/hex)
  → Duché (10×10, 1 km/hex) → Tactique (20×20, 25 m/hex)

Chaque niveau hérite des contraintes du niveau supérieur via `parent_realm`.

CORRECTIFS :
  v1.2 :
    * FIX dépaquetage de `seeds` (tuples à 3 éléments x, y, rid)
      dans la boucle de contrainte parentale et la construction des régions.
  v1.3 :
    * FIX boucle infinie quand num_regions > w*h
    * Garde en début de fonction : num_regions limité à w*h
    * Protection dans la boucle fallback avec max_attempts
    * Log clair quand la limitation s'applique
  v1.4 (NOUVEAU) :
    * Distribution PROPORTIONNELLE des régions enfants selon la taille
      de chaque région parente (au lieu du round-robin égalitaire).
    * Un grand royaume reçoit naturellement plus de duchés qu'un petit.
    * Minimum garanti par parent (au moins 1 enfant).
    * Ajustement des arrondis pour atteindre EXACTEMENT num_regions.
    * Log détaillé de la distribution finale.
"""
import random
import json
from pathlib import Path

import hex_utils as HU

# ===========================================================================
# 1) PALETTE DE COULEURS POUR ROYAUMES (20 couleurs distinctes)
# ===========================================================================
ROYAUME_COLORS = [
    (231, 76, 60),   # Rouge vif
    (46, 204, 113),  # Vert émeraude
    (52, 152, 219),  # Bleu ciel
    (241, 196, 15),  # Jaune doré
    (155, 89, 182),  # Violet
    (230, 126, 34),  # Orange
    (26, 188, 156),  # Turquoise
    (192, 57, 43),   # Rouge sombre
    (39, 174, 96),   # Vert forêt
    (41, 128, 185),  # Bleu profond
    (243, 156, 18),  # Orange doré
    (142, 68, 173),  # Violet sombre
    (211, 84, 0),    # Orange brûlé
    (22, 160, 133),  # Vert d'eau
    (189, 195, 199), # Gris clair
    (44, 62, 80),    # Bleu nuit
    (127, 140, 141), # Gris moyen
    (236, 240, 241), # Gris très clair
    (149, 165, 166), # Gris bleuté
    (185, 195, 203), # Gris perle
]

# ===========================================================================
# 2) CALCUL DE POLITIQUE HIÉRARCHIQUE
# ===========================================================================
def calcul_politique_hex_contraint(grid_hex, seed, num_regions, parent_realm=None,
                                    nommer_regions=True, heraldique_module=None):
    """
    Calcule une politique Voronoï avec contrainte parentale optionnelle.
    
    FIX v1.3 : limite num_regions au nombre de cases disponibles (w*h)
    pour éviter les boucles infinies quand la grille est petite.
    
    NOUVEAU v1.4 : distribution proportionnelle des régions enfants
    selon la taille réelle de chaque région parente.
    
    PARAMÈTRES :
      grid_hex : grille hexagonale (liste de listes de (tile, k, edges))
      seed : seed pour reproductibilité
      num_regions : nombre de régions à créer (sera limité à w*h)
      parent_realm : grille 2D du niveau parent (optionnel)
                     Si fourni, chaque nouvelle capitale doit être dans une 
                     région parente valide, et les frontières enfants ne 
                     traversent pas les frontières parentes.
      nommer_regions : si True, génère des noms via heraldique
      heraldique_module : module heraldique pour la génération de noms
    
    RETOURNE :
      {
        "realm": grille 2D de region_id (ou -1 si non attribué),
        "caps": liste de (x, y) des capitales,
        "regions": liste de dicts {id, nom, couleur, capital, parent_id},
        "parent_realm": le realm parent fourni (ou None),
        "stats": {
          "total_cells": int,
          "attributed_cells": int,
          "unattributed_cells": int,
          "regions_count": int,
        }
      }
    """
    h = len(grid_hex)
    w = len(grid_hex[0]) if h > 0 else 0
    
    # ===========================================================================
    # FIX v1.3 : limiter num_regions au nombre de cases disponibles
    # ===========================================================================
    max_regions = w * h
    if num_regions > max_regions:
        print(f"[politique_hex] ⚠️  num_regions={num_regions} > {max_regions} cases ({w}x{h}), "
              f"limité à {max_regions}")
        num_regions = max_regions
    
    if num_regions <= 0:
        num_regions = 1
    
    rng = random.Random(seed)
    
    # ===================================================================
    # 1. Identifier les régions parentes valides
    # ===================================================================
    parent_ids = set()
    if parent_realm is not None:
        for row in parent_realm:
            for v in row:
                if v != -1:
                    parent_ids.add(v)
        parent_ids = sorted(parent_ids)
    else:
        parent_ids = [0]  # Pas de parent = 1 seule "super-région"
    
    if not parent_ids:
        parent_ids = [0]
    
    # ===================================================================
    # 2. Répartir les nouvelles régions entre les parents
    # NOUVEAU v1.4 : Distribution PROPORTIONNELLE à la taille de chaque parent
    # (au lieu du round-robin égalitaire des versions précédentes)
    # ===================================================================
    
    # A. Calculer la surface (nombre de cases) de chaque région parente
    parent_sizes = {pid: 0 for pid in parent_ids}
    for y in range(h):
        for x in range(w):
            pid = parent_realm[y][x] if parent_realm is not None else 0
            if pid in parent_sizes:
                parent_sizes[pid] += 1

    total_cells = sum(parent_sizes.values())
    regions_par_parent = {}
    
    # B. Minimum garanti : chaque parent a au moins 1 enfant
    # (ou 2 si le nombre de régions le permet largement)
    min_per_parent = max(1, num_regions // (len(parent_ids) * 2))
    
    # C. Calcul de la part proportionnelle
    for pid in parent_ids:
        if total_cells > 0:
            share = int((parent_sizes[pid] / total_cells) * num_regions)
            # On garantit le minimum, même pour les petites régions
            regions_par_parent[pid] = max(min_per_parent, share)
        else:
            regions_par_parent[pid] = min_per_parent

    # D. Ajustement des arrondis pour atteindre EXACTEMENT num_regions
    current_total = sum(regions_par_parent.values())
    diff = num_regions - current_total
    
    # On trie les parents du plus grand au plus petit pour absorber les différences
    sorted_pids = sorted(parent_ids, key=lambda p: parent_sizes[p], reverse=True)
    idx = 0
    safety_counter = 0
    max_safety = num_regions * 3  # Sécurité contre boucle infinie
    
    while diff != 0 and safety_counter < max_safety:
        pid = sorted_pids[idx % len(sorted_pids)]
        if diff > 0:
            regions_par_parent[pid] += 1
            diff -= 1
        else:
            # On ne retire que si le parent a plus que le minimum vital
            if regions_par_parent[pid] > 1:
                regions_par_parent[pid] -= 1
                diff += 1
        idx += 1
        safety_counter += 1
    
    print(f"[politique_hex] Distribution proportionnelle : {regions_par_parent}")
    print(f"[politique_hex]   Tailles parents : {parent_sizes}")
    print(f"[politique_hex]   Total demandé : {num_regions}, total alloué : {sum(regions_par_parent.values())}")
    
    # ===================================================================
    # 3. Placer les capitales (contraintes par région parente)
    # ===================================================================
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
        max_attempts = 1000
        while len(caps_by_parent[pid]) < count and attempts < max_attempts:
            if not valid_cells:
                # Fallback : prendre n'importe quelle case non-EA
                x = rng.randint(0, w - 1)
                y = rng.randint(0, h - 1)
                tile = grid_hex[y][x][0]
                if tile["fam"] == "EA":
                    attempts += 1
                    continue
            else:
                idx = rng.randint(0, len(valid_cells) - 1)
                x, y = valid_cells[idx]
            
            if (x, y) not in caps:
                caps.append((x, y))
                caps_by_parent[pid].append((x, y))
            attempts += 1
        
        # FIX v1.3 : Si pas assez de capitales trouvées, compléter avec des cases aléatoires
        # MAIS avec une protection contre la boucle infinie
        fallback_attempts = 0
        max_fallback_attempts = max_regions * 2  # 2x le nombre de cases max
        while len(caps_by_parent[pid]) < count and fallback_attempts < max_fallback_attempts:
            x = rng.randint(0, w - 1)
            y = rng.randint(0, h - 1)
            if (x, y) not in caps:
                caps.append((x, y))
                caps_by_parent[pid].append((x, y))
            fallback_attempts += 1
        
        # Log si on n'a pas réussi à placer toutes les capitales
        if len(caps_by_parent[pid]) < count:
            print(f"[politique_hex] ⚠️  Parent {pid} : seulement "
                  f"{len(caps_by_parent[pid])}/{count} capitales placées "
                  f"(grille {w}x{h} = {max_regions} cases)")
    
    # ===================================================================
    # 4. Voronoï avec contrainte : chaque cellule enfant appartient à la 
    #    même région parente que sa capitale
    #    seeds contient des tuples (x, y, region_id) pour hex_voronoi
    # ===================================================================
    seeds = []
    region_id = 0
    parent_of_region = {}
    for pid, caps_list in caps_by_parent.items():
        for cap in caps_list:
            seeds.append((cap[0], cap[1], region_id))
            parent_of_region[region_id] = pid
            region_id += 1
    
    # Voronoï classique (BFS multi-source)
    realm = HU.hex_voronoi(seeds, w, h)
    
    # ===================================================================
    # 5. Appliquer la contrainte parentale
    # Si une cellule enfant a été assignée à une région dont la capitale
    # est dans un parent différent, on la re-assigne à la région la plus
    # proche du BON parent.
    # CORRECTIF v1.2 : dépaquetage correct de seeds (x, y, rid)
    # ===================================================================
    if parent_realm is not None:
        corrections = 0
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
                    # CORRECTIF v1.2 : seeds est une liste de (x_seed, y_seed, rid)
                    for x_seed, y_seed, rid in seeds:
                        if parent_of_region[rid] == actual_parent:
                            dist = HU.hex_distance(x, y, x_seed, y_seed)
                            if dist < best_dist:
                                best_dist = dist
                                best_region = rid
                    realm[y][x] = best_region
                    corrections += 1
    else:
        corrections = 0
    
    # ===================================================================
    # 6. Construire la liste des régions avec noms et couleurs
    # CORRECTIF v1.2 : dépaquetage correct de seeds
    # ===================================================================
    regions = []
    for x_seed, y_seed, rid in seeds:
        region = {
            "id": rid,
            "capital": (x_seed, y_seed),
            "parent_id": parent_of_region.get(rid),
            "couleur": ROYAUME_COLORS[rid % len(ROYAUME_COLORS)],
            "nom": f"Région {rid + 1}",
        }
        regions.append(region)
    
    # Nommer les régions via heraldique si demandé
    if nommer_regions and heraldique_module is not None:
        try:
            rng_nom = random.Random(seed + 7777)
            noms_pris = set()
            for region in regions:
                attempts = 0
                while attempts < 100:
                    nom = heraldique_module.gen_name(
                        rng_nom,
                        getattr(heraldique_module, 'ROYAUME_PREFIXES', []),
                        getattr(heraldique_module, 'ROYAUME_SUFFIXES', [])
                    )
                    if nom not in noms_pris:
                        region["nom"] = nom
                        noms_pris.add(nom)
                        break
                    attempts += 1
        except Exception as e:
            print(f"[politique_hex] WARNING : échec génération noms : {e}")
    
    # ===================================================================
    # 7. Statistiques
    # ===================================================================
    total_cells = w * h
    attributed_cells = sum(1 for row in realm for v in row if v != -1)
    unattributed_cells = total_cells - attributed_cells
    
    stats = {
        "total_cells": total_cells,
        "attributed_cells": attributed_cells,
        "unattributed_cells": unattributed_cells,
        "regions_count": len(regions),
        "corrections_parentales": corrections if parent_realm is not None else 0,
        "parent_ids": parent_ids,
        "parent_sizes": parent_sizes,  # NOUVEAU v1.4 : tailles des parents
        "regions_par_parent": regions_par_parent,  # NOUVEAU v1.4 : distribution
    }
    
    return {
        "realm": realm,
        "caps": caps,
        "regions": regions,
        "parent_realm": parent_realm,
        "stats": stats,
    }


# ===========================================================================
# 3) FRONTIÈRES ET PÉAGES
# ===========================================================================
def bords_politique_hex(realm, w, h):
    """
    Calcule les frontières entre régions.
    
    PARAMÈTRES :
      realm : grille 2D de region_id
      w, h : dimensions de la grille
    
    RETOURNE :
      (bords, peages)
      - bords : liste de ((x1,y1), (x2,y2))
      - peages : liste de {"pair": ((x1,y1),(x2,y2)), "regions": (r1, r2)}
    """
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


# ===========================================================================
# 4) OVERLAY VISUEL
# ===========================================================================
def overlay_politique_hex(img, pol, bords, cell=72, margin=12,
                          draw_caps=True, draw_borders=True,
                          border_color=(40, 40, 40), border_width=3,
                          cap_color=(255, 215, 0), cap_radius=8):
    """
    Dessine les frontières et capitales sur une image hexagonale.
    
    PARAMÈTRES :
      img : image PIL à modifier (en place)
      pol : résultat de calcul_politique_hex_contraint()
      bords : liste de ((x1,y1), (x2,y2))
      cell : taille de cellule en pixels
      margin : marge en pixels
      draw_caps : dessiner les capitales
      draw_borders : dessiner les frontières
      border_color : couleur des frontières (RGB)
      border_width : largeur des frontières
      cap_color : couleur des capitales (RGB)
      cap_radius : rayon des capitales
    """
    from PIL import ImageDraw
    d = ImageDraw.Draw(img)
    realm = pol["realm"]
    h = len(realm)
    w = len(realm[0]) if h > 0 else 0
    
    # Frontières
    if draw_borders:
        for (x1, y1), (x2, y2) in bords:
            cx1, cy1 = HU.hex_center(x1, y1, cell, margin)
            cx2, cy2 = HU.hex_center(x2, y2, cell, margin)
            d.line([(cx1, cy1), (cx2, cy2)], fill=border_color, width=border_width)
    
    # Capitales
    if draw_caps:
        for x, y in pol["caps"]:
            cx, cy = HU.hex_center(x, y, cell, margin)
            d.ellipse([cx - cap_radius, cy - cap_radius,
                       cx + cap_radius, cy + cap_radius],
                      fill=cap_color, outline=(0, 0, 0), width=2)
    
    return img


# ===========================================================================
# 5) VALIDATION DE COHÉRENCE FRACTALE
# ===========================================================================
def verifier_coherence_fractale(pol_enfant, pol_parent):
    """
    Vérifie que les frontières de l'enfant ne traversent pas celles du parent.
    
    PARAMÈTRES :
      pol_enfant : politique du niveau enfant
      pol_parent : politique du niveau parent (ou realm parent directement)
    
    RETOURNE :
      {
        "ok": bool,
        "violations": int,
        "details": liste de messages d'erreur,
        "coverage": float (0.0 à 1.0),
      }
    """
    realm_enfant = pol_enfant["realm"]
    realm_parent = pol_parent["realm"] if isinstance(pol_parent, dict) else pol_parent
    
    h_e = len(realm_enfant)
    w_e = len(realm_enfant[0]) if h_e > 0 else 0
    h_p = len(realm_parent)
    w_p = len(realm_parent[0]) if h_p > 0 else 0
    
    violations = 0
    details = []
    total_cells = w_e * h_e
    covered_cells = 0
    
    # Upsample du parent vers l'enfant
    parent_upsampled = _upsample_realm(realm_parent, w_p, h_p, w_e, h_e)
    
    # Vérifier chaque cellule enfant
    for y in range(h_e):
        for x in range(w_e):
            region_enfant = realm_enfant[y][x]
            region_parent = parent_upsampled[y][x]
            
            if region_enfant == -1:
                continue
            
            covered_cells += 1
            
            # Trouver le parent_id de la région enfant
            parent_id_enfant = None
            for region in pol_enfant.get("regions", []):
                if region["id"] == region_enfant:
                    parent_id_enfant = region.get("parent_id")
                    break
            
            # Si pas de parent_id explicite, utiliser la correspondance géographique
            if parent_id_enfant is None:
                parent_id_enfant = region_parent
            
            if parent_id_enfant != region_parent and region_parent != -1:
                violations += 1
                if len(details) < 10:  # Limiter les détails
                    details.append(
                        f"Cellule ({x},{y}) : région enfant {region_enfant} "
                        f"(parent attendu: {parent_id_enfant}) "
                        f"mais parent réel: {region_parent}"
                    )
    
    coverage = covered_cells / total_cells if total_cells > 0 else 0.0
    ok = violations == 0
    
    return {
        "ok": ok,
        "violations": violations,
        "details": details[:10],
        "coverage": coverage,
        "total_cells": total_cells,
        "covered_cells": covered_cells,
    }


# ===========================================================================
# 6) UPSAMPLING / DOWNSAMPLING DE REALM
# ===========================================================================
def _upsample_realm(parent_realm, pw, ph, cw, ch):
    """
    Projette un realm parent (pw×ph) vers une grille enfant (cw×ch).
    Utilise le nearest-neighbor avec coordonnées normalisées.
    """
    if parent_realm is None:
        return None
    child_realm = [[-1] * cw for _ in range(ch)]
    for y in range(ch):
        for x in range(cw):
            px = int(x * pw / cw)
            py = int(y * ph / ch)
            px = min(px, pw - 1)
            py = min(py, ph - 1)
            child_realm[y][x] = parent_realm[py][px]
    return child_realm


def _downsample_realm(child_realm, cw, ch, pw, ph):
    """
    Projette un realm enfant (cw×ch) vers une grille parent (pw×ph).
    Utilise le vote majoritaire.
    """
    if child_realm is None:
        return None
    parent_realm = [[-1] * pw for _ in range(ph)]
    for py in range(ph):
        for px in range(pw):
            # Collecter les cellules enfants correspondantes
            votes = {}
            x_start = int(px * cw / pw)
            x_end = int((px + 1) * cw / pw)
            y_start = int(py * ch / ph)
            y_end = int((py + 1) * ch / ph)
            
            for y in range(y_start, y_end):
                for x in range(x_start, x_end):
                    v = child_realm[y][x]
                    if v != -1:
                        votes[v] = votes.get(v, 0) + 1
            
            if votes:
                parent_realm[py][px] = max(votes, key=votes.get)
    
    return parent_realm


# ===========================================================================
# 7) SÉRIALISATION / DÉSÉRIALISATION
# ===========================================================================
def export_politique_json(pol, bords, peages, path):
    """
    Sérialise une politique hexagonale dans un fichier JSON.
    """
    data = {
        "realm": pol["realm"],
        "caps": pol["caps"],
        "regions": pol["regions"],
        "stats": pol.get("stats", {}),
        "bords": [list(b) for b in bords],
        "peages": [
            {
                "pair": [list(p[0]), list(p[1])],
                "regions": list(p["regions"]),
            }
            for p in peages
        ],
    }
    
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    json.dump(data, open(path, "w"), indent=2)
    return path


def import_politique_json(path):
    """
    Charge une politique hexagonale depuis un fichier JSON.
    Retourne (pol, bords, peages) ou (None, [], []) si erreur.
    """
    path = Path(path)
    if not path.exists():
        return None, [], []
    
    try:
        data = json.load(open(path))
        pol = {
            "realm": data.get("realm"),
            "caps": [tuple(c) for c in data.get("caps", [])],
            "regions": data.get("regions", []),
            "stats": data.get("stats", {}),
        }
        bords = [tuple(b) for b in data.get("bords", [])]
        peages = data.get("peages", [])
        return pol, bords, peages
    except Exception as ex:
        print(f"[politique_hex] WARNING : chargement {path} échoué : {ex}")
        return None, [], []


# ===========================================================================
# 8) NOMS DE ROYAUMES (helper)
# ===========================================================================
def noms_royaumes_hex(pol, heraldique_module=None, seed=42):
    """
    Génère ou met à jour les noms des régions d'une politique.
    """
    if heraldique_module is None:
        # Fallback : noms numérotés
        for i, region in enumerate(pol["regions"]):
            if "nom" not in region or region["nom"].startswith("Région"):
                region["nom"] = f"Région {i + 1}"
        return pol
    
    rng = random.Random(seed)
    noms_pris = set()
    prefixes = getattr(heraldique_module, 'ROYAUME_PREFIXES', [])
    suffixes = getattr(heraldique_module, 'ROYAUME_SUFFIXES', [])
    
    for region in pol["regions"]:
        attempts = 0
        while attempts < 100:
            nom = heraldique_module.gen_name(rng, prefixes, suffixes)
            if nom not in noms_pris:
                region["nom"] = nom
                noms_pris.add(nom)
                break
            attempts += 1
    
    return pol


# ===========================================================================
# 9) AUDIT ET STATISTIQUES
# ===========================================================================
def audit_politique(pol, grid_hex=None):
    """
    Retourne des statistiques détaillées sur une politique.
    """
    realm = pol["realm"]
    h = len(realm)
    w = len(realm[0]) if h > 0 else 0
    
    # Compter les cellules par région
    cells_par_region = {}
    for y in range(h):
        for x in range(w):
            v = realm[y][x]
            if v != -1:
                cells_par_region[v] = cells_par_region.get(v, 0) + 1
    
    # Statistiques par région
    regions_stats = []
    for region in pol.get("regions", []):
        rid = region["id"]
        cells = cells_par_region.get(rid, 0)
        coverage = cells / (w * h) if (w * h) > 0 else 0.0
        regions_stats.append({
            "id": rid,
            "nom": region.get("nom", f"Région {rid + 1}"),
            "capital": region.get("capital"),
            "parent_id": region.get("parent_id"),
            "cells": cells,
            "coverage": coverage,
        })
    
    # Statistiques globales
    total_cells = w * h
    attributed = sum(cells_par_region.values())
    unattributed = total_cells - attributed
    
    return {
        "dimensions": (w, h),
        "total_cells": total_cells,
        "attributed_cells": attributed,
        "unattributed_cells": unattributed,
        "coverage": attributed / total_cells if total_cells > 0 else 0.0,
        "regions_count": len(pol.get("regions", [])),
        "caps_count": len(pol.get("caps", [])),
        "regions_stats": regions_stats,
        "stats": pol.get("stats", {}),
    }


# ===========================================================================
# 10) CLI DE TEST
# ===========================================================================
if __name__ == "__main__":
    import argparse
    import sys
    
    ap = argparse.ArgumentParser(description="Politique hexagonale hiérarchique (v1.4)")
    ap.add_argument("--audit", action="store_true", help="Audit du module")
    ap.add_argument("--test", action="store_true", help="Test de génération")
    ap.add_argument("--seed", type=int, default=42, help="Seed de test")
    ap.add_argument("--regions", type=int, default=4, help="Nombre de régions")
    a = ap.parse_args()
    
    if a.audit:
        print("=" * 70)
        print("AUDIT politique_hex.py")
        print("=" * 70)
        print(f"✓ Module importé avec succès")
        print(f"✓ {len(ROYAUME_COLORS)} couleurs de royaumes définies")
        print(f"✓ Fonctions disponibles :")
        print(f"  - calcul_politique_hex_contraint()")
        print(f"  - bords_politique_hex()")
        print(f"  - overlay_politique_hex()")
        print(f"  - verifier_coherence_fractale()")
        print(f"  - export_politique_json() / import_politique_json()")
        print(f"  - noms_royaumes_hex()")
        print(f"  - audit_politique()")
        print("=" * 70)
        sys.exit(0)
    
    if a.test:
        # Test minimal sans grille réelle (simulation)
        print(f"Test de politique hexagonale (seed={a.seed}, regions={a.regions})")
        
        # Créer une grille factice 10x10
        w, h = 10, 10
        grid_hex = [[({"id": "H001", "fam": "PL", "nom": "plaine"}, 0, 
                       (("PL", None),) * 6)] * w for _ in range(h)]
        
        # Politique sans parent
        pol = calcul_politique_hex_contraint(grid_hex, a.seed, a.regions)
        bords, peages = bords_politique_hex(pol["realm"], w, h)
        
        print(f"  Régions : {len(pol['regions'])}")
        print(f"  Capitales : {len(pol['caps'])}")
        print(f"  Frontières : {len(bords)}")
        print(f"  Péages : {len(peages)}")
        print(f"  Coverage : {pol['stats']['attributed_cells']}/{pol['stats']['total_cells']}")
        
        # Audit
        stats = audit_politique(pol, grid_hex)
        print(f"\nAudit :")
        for rs in stats["regions_stats"]:
            print(f"  Région {rs['id']} ({rs['nom']}) : {rs['cells']} cellules ({rs['coverage']*100:.1f}%)")
        
        print("\n✓ Test passé")
        sys.exit(0)
    
    ap.print_help()
