#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Génération des cartes hexagonales multi-échelles (Continent, Royaume, Duché)."""
import math, random, json
from pathlib import Path
from PIL import Image, ImageDraw

# Couleurs par biome
BIOME_COLORS = {
    "PL": (180, 220, 140), "FO": (80, 140, 80), "DE": (220, 200, 140),
    "MO": (160, 160, 160), "MA": (100, 140, 100), "EA": (100, 160, 220),
    "TU": (220, 240, 240), "JU": (40, 120, 60), "UD": (100, 60, 140)
}

def hex_corner(cx, cy, r, i):
    angle_deg = 60 * i - 30
    angle_rad = math.pi / 180 * angle_deg
    return (cx + r * math.cos(angle_rad), cy + r * math.sin(angle_rad))

def draw_hex(draw, cx, cy, r, fill, outline=(40, 40, 40), width=1):
    pts = [hex_corner(cx, cy, r, i) for i in range(6)]
    draw.polygon(pts, fill=fill, outline=outline, width=width)

def draw_label(draw, cx, cy, text, fill=(255, 255, 255)):
    # Simplifié : on dessine juste un petit point blanc pour marquer le centre
    draw.ellipse([cx-2, cy-2, cx+2, cy+2], fill=fill)

# ---------------------------------------------------------------------------
# Échelle DUCHÉ (1 hex = 2x2 tuiles tactiques)
# ---------------------------------------------------------------------------
def generer_duche(grid, pol, out_png, out_json):
    h_tact, w_tact = len(grid), len(grid[0])
    h_hex, w_hex = h_tact // 2, w_tact // 2
    r = 40 # rayon de l'hexagone
    dx = math.sqrt(3) * r
    dy = 1.5 * r
    
    img = Image.new("RGB", (int(w_hex * dx + dx/2 + 40), int(h_hex * dy + dy/2 + 40)), (240, 230, 205))
    d = ImageDraw.Draw(img)
    data = {"echelle": "duche", "hex": {}}
    
    caps = pol.get("caps", [])
    
    for j in range(h_hex):
        for i in range(w_hex):
            # Coordonnées du centre de l'hexagone
            cx = 20 + dx/2 + i * dx + (dx/2 if j%2 else 0)
            cy = 20 + r + j * dy
            
            # Déterminer le biome dominant des 4 tuiles tactiques sous-jacentes
            biomes = []
            tuiles = []
            for dy_t in range(2):
                for dx_t in range(2):
                    ty, tx = j*2 + dy_t, i*2 + dx_t
                    if ty < h_tact and tx < w_tact:
                        fam = grid[ty][tx][0]["fam"]
                        biomes.append(fam)
                        tuiles.append([tx, ty])
            
            # Biome le plus fréquent
            biome = max(set(biomes), key=biomes.count) if biomes else "PL"
            couleur = BIOME_COLORS.get(biome, (200, 200, 200))
            
            # Vérifier si une capitale est dans ce bloc
            est_capitale = False
            for k, (cy_cap, cx_cap) in enumerate(caps):
                if i*2 <= cx_cap < (i+1)*2 and j*2 <= cy_cap < (j+1)*2:
                    est_capitale = True
                    couleur = (255, 215, 0) # Or pour les capitales
                    break
            
            draw_hex(d, cx, cy, r-2, fill=couleur)
            hex_id = f"hex_{i}_{j}"
            data["hex"][hex_id] = {
                "biome": biome, "tuiles": tuiles, "capitale": est_capitale,
                "cx": cx, "cy": cy
            }
            
    img.save(out_png)
    with open(out_json, "w") as f: json.dump(data, f)
    print(f"[hexmaps] Duché généré : {out_png} ({w_hex}x{h_hex} hex)")

# ---------------------------------------------------------------------------
# Échelle CONTINENT (1 hex = 1 Royaume / 4x4 tuiles tactiques)
# ---------------------------------------------------------------------------
def generer_continent(monde, fiches, out_png, out_json):
    # Pour le continent, on utilise une grille abstraite basée sur les royaumes
    n_royaumes = len(fiches)
    r = 60
    dx = math.sqrt(3) * r
    dy = 1.5 * r
    
    # Disposition en grille simple pour l'exemple
    cols = math.ceil(math.sqrt(n_royaumes))
    rows = math.ceil(n_royaumes / cols)
    
    img = Image.new("RGB", (int(cols * dx + dx/2 + 60), int(rows * dy + dy/2 + 60)), (30, 40, 60)) # Fond océan
    d = ImageDraw.Draw(img)
    data = {"echelle": "continent", "hex": {}}
    
    rng = random.Random(monde.get("seed", 42))
    
    for idx, fiche in enumerate(fiches):
        i = idx % cols
        j = idx // cols
        cx = 30 + dx/2 + i * dx + (dx/2 if j%2 else 0)
        cy = 30 + r + j * dy
        
        # Couleur aléatoire basée sur le champ héraldique
        champ = fiche.get("champ", "azur")
        couleur = BIOME_COLORS.get("PL", (100, 100, 100)) # Fallback
        if champ in BIOME_COLORS: couleur = BIOME_COLORS[champ]
        else: couleur = (rng.randint(50,200), rng.randint(50,200), rng.randint(50,200))
        
        draw_hex(d, cx, cy, r-2, fill=couleur, outline=(255,255,255), width=2)
        
        hex_id = f"royaume_{idx}"
        data["hex"][hex_id] = {
            "nom": fiche.get("nom", "Inconnu"),
            "capitale": fiche.get("capitale", ""),
            "cx": cx, "cy": cy, "idx": idx
        }
        
    img.save(out_png)
    with open(out_json, "w") as f: json.dump(data, f)
    print(f"[hexmaps] Continent généré : {out_png} ({n_royaumes} royaumes)")
