#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
KIT EXTENSIONS HEXAGONAL (v1.1)
Adaptation de kit_extensions.py pour grille hexagonale.

Fonctions adaptées :
  - calcul_politique_hex() : Voronoï hexagonal
  - bords_politique_hex() : frontières entre royaumes
  - overlay_politique_hex() : dessin sur image hex

CORRECTIFS v1.1 :
  * Gestion grille vide : retourne None au lieu de lever une exception
  * Limite num_royaumes au nombre de cases disponibles (w*h)
  * Remplace la boucle infinie par une liste 'available' avec pop()
  * Log d'avertissement quand num_royaumes est réduit
"""
import random
from PIL import Image, ImageDraw
import hex_utils as HU

# Couleurs pour royaumes (20 couleurs distinctes)
ROYAUME_COLORS = [
    (231, 76, 60), (46, 204, 113), (52, 152, 219), (241, 196, 15),
    (155, 89, 182), (230, 126, 34), (26, 188, 156), (192, 57, 43),
    (39, 174, 96), (41, 128, 185), (243, 156, 18), (142, 68, 173),
    (211, 84, 0), (22, 160, 133), (189, 195, 199), (44, 62, 80),
    (127, 140, 141), (236, 240, 241), (149, 165, 166), (185, 195, 203),
]

def calcul_politique_hex(grid_hex, seed, num_royaumes):
    """
    Calcule la politique (frontières de royaumes) sur grille hexagonale.
    grid_hex : grille hexagonale (liste de listes de (tile, k, edges))
    seed : seed pour reproductibilité
    num_royaumes : nombre de royaumes à générer
    
    Retourne : {
        "realm": grille 2D de region_id,
        "caps": liste de (x, y) des capitales,
        "royaumes": liste de dicts {id, nom, couleur, capital}
    } ou None si la grille est vide.
    """
    h = len(grid_hex)
    w = len(grid_hex[0]) if h > 0 else 0
    
    # FIX v1.1 : Gestion grille vide
    if h == 0 or w == 0:
        print("[calcul_politique_hex] ⚠️  Grille vide, retourne None")
        return None
    
    rng = random.Random(seed)
    
    # FIX v1.1 : Limiter num_royaumes au nombre de cases disponibles
    max_royaumes = w * h
    if num_royaumes > max_royaumes:
        print(f"[calcul_politique_hex] ⚠️  num_royaumes={num_royaumes} > {max_royaumes} cases, "
              f"limité à {max_royaumes}")
        num_royaumes = max_royaumes
    
    # Choisir num_royaumes capitales aléatoires
    caps = []
    attempts = 0
    while len(caps) < num_royaumes and attempts < 1000:
        x = rng.randint(0, w - 1)
        y = rng.randint(0, h - 1)
        tile = grid_hex[y][x][0]
        # Éviter l'eau et les montagnes pour les capitales
        if tile["fam"] not in ("EA", "MO") and (x, y) not in caps:
            caps.append((x, y))
        attempts += 1
    
    # FIX v1.1 : Compléter aléatoirement SANS boucle infinie
    # Construire la liste des cases disponibles
    available = [(x, y) for y in range(h) for x in range(w) if (x, y) not in caps]
    while len(caps) < num_royaumes and available:
        idx = rng.randint(0, len(available) - 1)
        caps.append(available.pop(idx))
    
    # Voronoï hexagonal
    seeds = [(x, y, i) for i, (x, y) in enumerate(caps)]
    realm = HU.hex_voronoi(seeds, w, h)
    
    # Générer les royaumes
    royaumes = []
    for i, (x, y) in enumerate(caps):
        royaumes.append({
            "id": i,
            "capital": (x, y),
            "couleur": ROYAUME_COLORS[i % len(ROYAUME_COLORS)],
            "nom": f"Royaume {i + 1}",  # Sera remplacé par heraldique
        })
    
    return {
        "realm": realm,
        "caps": caps,
        "royaumes": royaumes,
    }

def bords_politique_hex(grid_hex, pol):
    """
    Calcule les frontières et péages entre royaumes.
    pol : résultat de calcul_politique_hex()
    
    Retourne : (bords, peages)
    - bords : liste de ((x1,y1), (x2,y2))
    - peages : liste de {"pair": ((x1,y1),(x2,y2)), "royaumes": (r1, r2)}
    """
    realm = pol["realm"]
    h = len(realm)
    w = len(realm[0]) if h > 0 else 0
    
    borders = HU.get_borders(realm, w, h)
    
    # Convertir en format compatible
    bords = [(p1, p2) for p1, p2, _ in borders]
    
    peages = []
    for (x1, y1), (x2, y2), _ in borders:
        r1 = realm[y1][x1]
        r2 = realm[y2][x2]
        if r1 != r2 and r1 != -1 and r2 != -1:
            peages.append({
                "pair": ((x1, y1), (x2, y2)),
                "royaumes": (r1, r2),
            })
    
    return bords, peages

def overlay_politique_hex(img, grid_hex, pol, bords, peages, cell=72, margin=12):
    """
    Dessine les frontières politiques sur une image hexagonale.
    """
    d = ImageDraw.Draw(img)
    realm = pol["realm"]
    h = len(realm)
    w = len(realm[0]) if h > 0 else 0
    
    # Dessiner les frontières
    for (x1, y1), (x2, y2) in bords:
        cx1, cy1 = HU.hex_center(x1, y1, cell, margin)
        cx2, cy2 = HU.hex_center(x2, y2, cell, margin)
        d.line([(cx1, cy1), (cx2, cy2)], fill=(40, 40, 40), width=3)
    
    # Dessiner les capitales
    for x, y in pol["caps"]:
        cx, cy = HU.hex_center(x, y, cell, margin)
        d.ellipse([cx - 8, cy - 8, cx + 8, cy + 8], fill=(255, 215, 0), outline=(0, 0, 0), width=2)
    
    return img
