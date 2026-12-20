#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Génération des cartes hexagonales multi-échelles (Monde, Continent, Royaume, Duché, Tactique).
CORRECTIF v1.11 : ajout de generer_royaumes() pour l'échelle intermédiaire (25 km/hex).
CORRECTIF v1.12 : paramètre nombre_royaumes dans generer_continent() pour filtrer.
CORRECTIF v1.13 : récupération des VRAIS biomes depuis monde["grid"],
                  et dessin explicite de la couronne 👑 sur l'hex capitale.
CORRECTIF v1.14 : capitale=False à l'échelle Continent (un royaume ≠ une case).
CORRECTIF v1.15 : détection SIMPLIFIÉE et ROBUSTE de la capitale :
                  - Teste les DEUX ordres (y,x) ET (x,y) pour chaque capitale
                  - Garde celle qui vérifie realm[y][x] == rid
                  - Fallback par distance au centre du royaume (garantit 1 hex doré)
CORRECTIF v1.16 : ALIGNEMENT géométrie hexagonale ↔ tuiles tactiques dans Duché :
                  - Décalage de colonne (col_off) sur les lignes impaires
                  - Stockage de cap_xy (coordonnées exactes de la capitale)
CORRECTIF v2.0 : MULTI-CONTINENTS + DUCHÉS NOMMÉS
                  - _carte_hex_royaume() : fonction générique (Royaume OU Duché)
                  - generer_duches_par_royaume() : duchés nommés (1 hex = 1 duché)
                  - generer_monde() : vue géopolitique (continents juxtaposés + capitales)
                  - Générateurs de noms pour continents et duchés
CORRECTIF v2.1 : generer_monde() agrège les VRAIS hexmaps des continents
                  (1 hex = 1 royaume) dans des blocs juxtaposés, dessinés dans le PNG
                  ET exportés dans le JSON (champ continents[].hex) pour un rendu SVG
                  cliquable côté frontend.
CORRECTIF v2.2 :
                  * BORNE d'échelle dans generer_monde() : plafond scale=1.2 et
                    r_world ∈ [12, 40] pour éviter l'explosion du rayon quand un
                    continent ne contient qu'un seul hexagone.
                  * ROYAUME_PREFIXES / ROYAUME_SUFFIXES : générateurs de noms de
                    royaumes uniques, utilisés par service.py pour déduplicater.
CORRECTIF v2.3 : IMBRICATION FRACTALE DES HEXMAPS
                  * generer_tactique() : NOUVEAU - 1 hex = 1 tuile (25 m)
                  * _carte_hex_royaume() : paramètre `inclure_niveau_inferieur`
                    pour dessiner les hex du niveau inférieur en fond
                  * generer_duches_par_royaume() : inclut les hex tactiques
                  * generer_royaumes() : inclut les hex duchés
                  * generer_continent() : inclut les hex royaumes
                  * _dessiner_hex_enfant() : helper pour dessiner un hex en petit
                    à l'intérieur d'un hex parent
CORRECTIF v2.5 : UNIFORMISATION TACTIQUE EN HEXAGONES
                  * generer_tactique() dessine des HEXAGONES (pas des carrés)
                  * Cohérence visuelle parfaite : hex dans hex à tous les niveaux
                  * Effet fractal maintenu de Continent → Tactique
                  * L'abstraction hexagonale s'applique uniformément de 100 km à 25 m
"""
import math, random, json
from pathlib import Path
from collections import Counter
from PIL import Image, ImageDraw, ImageFont

# ---------------------------------------------------------------------------
# Couleurs
# ---------------------------------------------------------------------------
BIOME_COLORS = {
    "PL": (180, 220, 140), "FO": (80, 140, 80), "DE": (220, 200, 140),
    "MO": (160, 160, 160), "MA": (100, 140, 100), "EA": (100, 160, 220),
    "TU": (220, 240, 240), "JU": (40, 120, 60), "UD": (100, 60, 140),
    "VI": (200, 180, 140), "CD": (180, 150, 110), "DN": (120, 120, 120),
}

CHAMP_BG = {
    "or": (240, 220, 160), "argent": (230, 230, 235),
    "azur": (180, 200, 230), "gueules": (230, 180, 180),
    "sinople": (180, 220, 180), "sable": (200, 200, 200),
    "pourpre": (210, 180, 220),
}

# ---------------------------------------------------------------------------
# Générateurs de noms (v2.0)
# ---------------------------------------------------------------------------
CONTINENT_PREFIXES = [
    "Ael", "Vor", "Gon", "Mir", "Wes", "Es", "Tam", "Sky", "Cyr", "Mor",
    "Ham", "High", "Valen", "Els", "Black", "Sum", "Zan", "Kul", "Lor",
    "Khaz", "Aze", "Drae", "Out", "North", "Kali", "East", "Pan", "Broken",
    "Shadow", "Dragon", "Frost", "Sun", "Moon", "Star", "Iron", "Silver"
]
CONTINENT_SUFFIXES = [
    "oria", "thane", "dor", "wood", "eros", "os", "riel", "rim", "diil",
    "wind", "fell", "rock", "weyr", "amar", "Tiras", "aeron", "Modan",
    "th", "nor", "land", "doms", " Isles", "lands", "reach", "heim", "gard"
]

DUCHE_PREFIXES = [
    "Val", "Cend", "Zeph", "Nord", "Brume", "Fer", "Or", "Argent", "Sang",
    "Lune", "Soleil", "Vent", "Mer", "Mont", "Bois", "Pierre", "Roc",
    "Givre", "Flamme", "Aube", "Crépus", "Midi", "Minuit", "Aurore"
]
DUCHE_SUFFIXES = [
    "bois", "lune", "hir", "val", "euse", "ier", "ange", "ure", "is", "ane",
    "iel", "im", "diil", "fall", "rock", "wood", "weyr", "amar", "Tiras",
    "aeron", "Modan", "th", "nor", "land", "doms", "fort", "bourg"
]

ROYAUME_PREFIXES = [
    "Val", "Cend", "Zeph", "Nord", "Brume", "Fer", "Or", "Argent", "Sang",
    "Lune", "Soleil", "Vent", "Mer", "Mont", "Bois", "Pierre", "Roc",
    "Givre", "Flamme", "Aube", "Crépus", "Midi", "Minuit", "Aurore",
    "Ember", "Thorn", "Frost", "Storm", "Raven", "Wolf", "Bear", "Hawk",
    "Iron", "Gold", "Silver", "Copper", "Ash", "Dusk", "Dawn", "Mist",
    "Vael", "Dun", "Grim", "Fael", "Elar", "Oth", "Kar", "Bel", "Syl",
    "Thal", "Mor", "Vor", "Zar", "Kel", "Ald", "Bran", "Cor", "Drav",
    "Eld", "Fen", "Gal", "Hyr", "Ith", "Jor", "Kor", "Lyr", "Myr"
]
ROYAUME_SUFFIXES = [
    "bois", "lune", "hir", "val", "euse", "ier", "ange", "ure", "is", "ane",
    "iel", "im", "diil", "fall", "rock", "wood", "weyr", "amar", "dor",
    "gard", "heim", "mark", "land", "reach", "hold", "keep", "ford", "march",
    "mere", "moor", "hollow", "spire", "crest", "haven", "gate", "watch",
    "thorn", "frost", "ember", "shadow", "light", "storm", "tide", "stone",
    "vale", "ridge", "peak", "grove", "fen", "march", "reach", "hold"
]

def gen_name(rng, prefixes, suffixes):
    """Génère un nom aléatoire à partir d'un préfixe et d'un suffixe."""
    return rng.choice(prefixes) + rng.choice(suffixes)

# ---------------------------------------------------------------------------
# Helpers géométriques
# ---------------------------------------------------------------------------
def hex_corner(cx, cy, r, i):
    angle_deg = 60 * i - 30
    angle_rad = math.pi / 180 * angle_deg
    return (cx + r * math.cos(angle_rad), cy + r * math.sin(angle_rad))

def draw_hex(draw, cx, cy, r, fill, outline=(40, 40, 40), width=1):
    pts = [hex_corner(cx, cy, r, i) for i in range(6)]
    draw.polygon(pts, fill=fill, outline=outline, width=width)

def get_font(size):
    """Tente de charger une police TrueType, sinon retourne la police par défaut."""
    for path in ["DejaVuSans-Bold.ttf", "arialbd.ttf", "Helvetica-Bold.ttf"]:
        try:
            return ImageFont.truetype(path, size)
        except Exception:
            pass
    return ImageFont.load_default()

# ---------------------------------------------------------------------------
# CORRECTIF v2.3 : Helper pour dessiner un hex en petit à l'intérieur d'un hex parent
# ---------------------------------------------------------------------------
def _dessiner_hex_enfant(draw, parent_cx, parent_cy, parent_r,
                         rel_i, rel_j, nb_cols, nb_rows,
                         fill, outline=(100, 100, 100), width=1, label=None):
    """
    Dessine un petit hexagone "enfant" à l'intérieur d'un hexagone "parent".
    
    rel_i, rel_j : position relative de l'enfant dans la grille parent (0..nb_cols-1, 0..nb_rows-1)
    nb_cols, nb_rows : dimensions de la grille d'enfants dans le parent
    
    L'enfant est positionné au centre de sa cellule dans le parent,
    avec un rayon = parent_r * 0.4 / max(nb_cols, nb_rows)
    """
    # Facteur de réduction pour que les enfants tiennent dans le parent
    facteur = 0.35 / max(nb_cols, nb_rows)
    r_enfant = max(4, int(parent_r * facteur))
    
    # Position relative dans le parent (grille pointy-top)
    dx_enfant = math.sqrt(3) * r_enfant
    dy_enfant = 1.5 * r_enfant
    
    # Centre du parent
    # Position de l'enfant : on le place dans une grille régulière à l'intérieur du parent
    # On utilise un système de coordonnées simple : grille régulière centrée
    total_w = nb_cols * dx_enfant
    total_h = nb_rows * dy_enfant + dy_enfant / 2
    
    start_x = parent_cx - total_w / 2 + dx_enfant / 2
    start_y = parent_cy - total_h / 2 + dy_enfant
    
    cx_enfant = start_x + rel_i * dx_enfant + (dx_enfant / 2 if rel_j % 2 else 0)
    cy_enfant = start_y + rel_j * dy_enfant
    
    draw_hex(draw, cx_enfant, cy_enfant, r_enfant - 1, fill=fill, outline=outline, width=width)
    
    if label:
        font_lab = get_font(max(6, r_enfant // 2))
        bb = draw.textbbox((0, 0), label, font=font_lab)
        draw.text((cx_enfant - (bb[2]-bb[0])/2, cy_enfant - (bb[3]-bb[1])/2),
                  label, fill=(30, 30, 30), font=font_lab)

# ---------------------------------------------------------------------------
# CORRECTIF v1.15 : détection robuste de la capitale d'un royaume
# ---------------------------------------------------------------------------
def _trouver_capitale_royaume(toutes_caps, realm, rid, h_tact, w_tact, y0, y1, x0, x1):
    """
    Retourne (y, x) de la capitale du royaume `rid`.

    Stratégie en 2 passes :
    1) Pour chaque capitale, on teste les DEUX interprétations (y,x) et (x,y)
       contre realm[y][x] == rid. On garde la première qui matche.
    2) Fallback : si aucune ne matche, on prend la capitale la plus proche
       du centre du royaume (garantit qu'au moins 1 hex sera doré).
    """
    for cap in toutes_caps:
        if not isinstance(cap, (list, tuple)) or len(cap) < 2:
            continue
        a, b = int(cap[0]), int(cap[1])

        if 0 <= a < h_tact and 0 <= b < w_tact:
            if realm[a][b] == rid:
                return (a, b)

        if 0 <= b < h_tact and 0 <= a < w_tact:
            if realm[b][a] == rid:
                return (b, a)

    if toutes_caps:
        centre_y = (y0 + y1) / 2.0
        centre_x = (x0 + x1) / 2.0
        best, best_dist = None, float('inf')
        for cap in toutes_caps:
            if not isinstance(cap, (list, tuple)) or len(cap) < 2:
                continue
            a, b = int(cap[0]), int(cap[1])
            for cy_test, cx_test in [(a, b), (b, a)]:
                if 0 <= cy_test < h_tact and 0 <= cx_test < w_tact:
                    dist = (cy_test - centre_y) ** 2 + (cx_test - centre_x) ** 2
                    if dist < best_dist:
                        best_dist = dist
                        best = (cy_test, cx_test)
        return best

    return None

# ---------------------------------------------------------------------------
# Helper : regrouper les tuiles par royaume
# ---------------------------------------------------------------------------
def _cells_par_royaume(realm):
    h = len(realm)
    w = len(realm[0]) if h else 0
    cells = {}
    for y in range(h):
        for x in range(w):
            rid = realm[y][x]
            if rid is None or rid < 0:
                continue
            cells.setdefault(rid, []).append((y, x))
    return cells, h, w

# ---------------------------------------------------------------------------
# CORRECTIF v2.0 + v2.3 : Fonction générique pour carte hex localisée
# ---------------------------------------------------------------------------
def _carte_hex_royaume(monde, fiches, rid, cells, taille_bloc, prefix, legende_km,
                       out_dir, r=40, nom_duche=None,
                       inclure_niveau_inferieur=False, niveau_inferieur_json_path=None,
                       nb_enfants_par_hex=4):
    """
    Génère une carte hex LOCALISÉE sur un royaume.

    taille_bloc : 4 pour Royaume (25 km), 2 pour Duché (5 km)
    prefix : "R" pour Royaume, "D" pour Duché
    legende_km : texte de légende (ex: "25", "5")
    nom_duche : si fourni, remplace le titre par défaut (pour les duchés nommés)
    inclure_niveau_inferieur : si True, dessine les hex du niveau inférieur en fond
    niveau_inferieur_json_path : chemin vers le JSON du niveau inférieur (si inclure_niveau_inferieur)
    nb_enfants_par_hex : nombre d'hex enfants par hex parent (4 pour Duché→Tactique, 4 pour Royaume→Duché)
    """
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    realm = monde.get("realm", [])
    grid = monde.get("grid", [])
    h_tact = len(realm)
    w_tact = len(realm[0]) if h_tact else 0
    toutes_caps = monde.get("caps", [])

    ys = [c[0] for c in cells]
    xs = [c[1] for c in cells]
    y0, y1 = min(ys), max(ys)
    x0, x1 = min(xs), max(xs)
    rh, rw = y1 - y0 + 1, x1 - x0 + 1
    h_hex = max(1, (rh + taille_bloc - 1) // taille_bloc)
    w_hex = max(1, (rw + taille_bloc - 1) // taille_bloc)

    dx = math.sqrt(3) * r
    dy = 1.5 * r
    padding = 60
    img_w = int(w_hex * dx + dx / 2 + padding * 2)
    img_h = int(h_hex * dy + dy / 2 + padding * 2 + 40)

    fiche = fiches[rid] if rid < len(fiches) else {}
    champ = fiche.get("champ", "azur")
    img = Image.new("RGB", (img_w, img_h), CHAMP_BG.get(champ, (220, 220, 210)))
    d = ImageDraw.Draw(img)

    if nom_duche:
        titre = nom_duche
    else:
        titre = f"{fiche.get('titre', 'Royaume')} {fiche.get('nom', f'#{rid}')}"
    ft = get_font(22)
    bb = d.textbbox((0, 0), titre, font=ft)
    d.text(((img_w - (bb[2] - bb[0])) // 2, 10), titre, fill=(40, 30, 20), font=ft)
    d.text((10, img_h - 20), f"1 hex ≈ {legende_km} km", fill=(100, 80, 60), font=get_font(14))

    capitale = _trouver_capitale_royaume(toutes_caps, realm, rid, h_tact, w_tact, y0, y1, x0, x1)

    # CORRECTIF v2.3 : charger les données du niveau inférieur si demandé
    niveau_inferieur_data = None
    if inclure_niveau_inferieur and niveau_inferieur_json_path:
        try:
            with open(niveau_inferieur_json_path) as f:
                niveau_inferieur_data = json.load(f)
        except Exception as ex:
            print(f"[hexmaps] Chargement niveau inférieur échoué : {ex}")

    data_hex = {}
    for j in range(h_hex):
        for i in range(w_hex):
            cx_px = padding + dx / 2 + i * dx + (dx / 2 if j % 2 else 0)
            cy_px = padding + r + 35 + j * dy
            tuiles, biomes = [], []
            for dt in range(taille_bloc):
                for dtx in range(taille_bloc):
                    ty = y0 + j * taille_bloc + dt
                    tx = x0 + i * taille_bloc + dtx
                    if y0 <= ty <= y1 and x0 <= tx <= x1:
                        tuiles.append([tx, ty])
                        if grid and ty < len(grid) and tx < len(grid[0]):
                            biomes.append(grid[ty][tx][0]["fam"])
                        else:
                            biomes.append("PL")
            if not tuiles:
                continue
            biome = Counter(biomes).most_common(1)[0][0] if biomes else "PL"
            couleur = BIOME_COLORS.get(biome, (200, 200, 200))
            est_capitale = False
            cap_xy = None
            if capitale:
                cy_c, cx_c = capitale
                if any(t[0] == cx_c and t[1] == cy_c for t in tuiles):
                    est_capitale = True
                    cap_xy = [cx_c, cy_c]
                    couleur = (255, 215, 0)

            # CORRECTIF v2.3 : dessiner les hex du niveau inférieur en fond AVANT l'hex parent
            if inclure_niveau_inferieur and niveau_inferieur_data:
                nb_enfants_cols = 2  # grille 2x2 d'enfants dans chaque parent
                nb_enfants_rows = 2
                for ei in range(nb_enfants_cols):
                    for ej in range(nb_enfants_rows):
                        # Couleur basée sur le biome de la tuile correspondante
                        ty_enfant = y0 + j * taille_bloc + ej * (taille_bloc // 2)
                        tx_enfant = x0 + i * taille_bloc + ei * (taille_bloc // 2)
                        biome_enfant = "PL"
                        if grid and ty_enfant < len(grid) and tx_enfant < len(grid[0]):
                            biome_enfant = grid[ty_enfant][tx_enfant][0]["fam"]
                        couleur_enfant = BIOME_COLORS.get(biome_enfant, (200, 200, 200))
                        _dessiner_hex_enfant(d, cx_px, cy_px, r,
                                            ei, ej, nb_enfants_cols, nb_enfants_rows,
                                            fill=couleur_enfant, outline=(120, 120, 120), width=1)

            draw_hex(d, cx_px, cy_px, r - 2, fill=couleur, outline=(60, 50, 40), width=2)
            lab = f"{i},{j}"
            bl = d.textbbox((0, 0), lab, font=get_font(11))
            d.text((cx_px - (bl[2] - bl[0]) / 2, cy_px - (bl[3] - bl[1]) / 2), lab, fill=(40, 30, 20), font=get_font(11))
            if est_capitale:
                d.text((cx_px - 9, cy_px - r + 6), "👑", fill=(40, 20, 0), font=get_font(16))
            data_hex[f"{prefix}{rid}_hex_{i}_{j}"] = {
                "biome": biome, "tuiles": tuiles, "capitale": est_capitale,
                "cap_xy": cap_xy, "cx": cx_px, "cy": cy_px, "royaume_id": rid,
            }

    echelle = "royaume" if prefix == "R" else "duche"
    out_png = out_dir / f"{echelle}_{rid}.png"
    out_json = out_dir / f"{echelle}_{rid}.json"
    img.save(out_png)
    with open(out_json, "w") as f:
        json.dump({"echelle": echelle, "royaume_id": rid, "titre": titre, "hex": data_hex}, f)
    return {"id": rid, "png": f"{echelle}_{rid}.png", "json": f"{echelle}_{rid}.json",
            "titre": titre, "champ": champ, "capitale": capitale}

# ---------------------------------------------------------------------------
# CORRECTIF v2.3 + v2.5 : Échelle TACTIQUE (1 hex = 1 tuile ≈ 25 m)
# UNIFORMISÉ EN HEXAGONES pour cohérence visuelle parfaite
# ---------------------------------------------------------------------------
def generer_tactique(monde, fiches, out_dir, seed_offset=0):
    """
    Génère une carte tactique par royaume, avec 1 HEX par tuile.
    
    CORRECTIF v2.5 : hexagones au lieu de carrés pour cohérence avec les autres échelles.
    L'abstraction hexagonale s'applique uniformément de 100 km (Continent) à 25 m (Tactique).
    """
    realm = monde.get("realm", [])
    grid = monde.get("grid", [])
    if not realm or not grid:
        print("[hexmaps tactique] realm ou grid vide, génération ignorée")
        return []
    
    cells, h, w = _cells_par_royaume(realm)
    results = []
    rng_tact = random.Random(monde.get("seed", 42) + seed_offset + 7777)
    
    for rid, cs in cells.items():
        if not cs:
            continue
        
        ys = [c[0] for c in cs]
        xs = [c[1] for c in cs]
        y0, y1 = min(ys), max(ys)
        x0, x1 = min(xs), max(xs)
        
        # 1 hex = 1 tuile
        h_hex = y1 - y0 + 1
        w_hex = x1 - x0 + 1
        
        r = 18  # rayon hex pour 1 tuile
        dx = math.sqrt(3) * r
        dy = 1.5 * r
        padding = 30
        img_w = int(w_hex * dx + dx/2 + padding * 2)
        img_h = int(h_hex * dy + dy/2 + padding * 2 + 30)
        
        fiche = fiches[rid] if rid < len(fiches) else {}
        champ = fiche.get("champ", "azur")
        img = Image.new("RGB", (img_w, img_h), CHAMP_BG.get(champ, (220, 220, 210)))
        d = ImageDraw.Draw(img)
        
        titre = f"{fiche.get('titre', 'Royaume')} {fiche.get('nom', f'#{rid}')} — Tactique"
        ft = get_font(18)
        bb = d.textbbox((0, 0), titre, font=ft)
        d.text(((img_w - (bb[2] - bb[0])) // 2, 8), titre, fill=(40, 30, 20), font=ft)
        d.text((10, img_h - 18), "1 hex = 1 tuile (25 m)", fill=(100, 80, 60), font=get_font(12))
        
        data_hex = {}
        for j in range(h_hex):
            for i in range(w_hex):
                ty = y0 + j
                tx = x0 + i
                if ty < len(grid) and tx < len(grid[0]):
                    # Position hexagonale (pointy-top)
                    cx_px = padding + dx/2 + i * dx + (dx/2 if j % 2 else 0)
                    cy_px = padding + r + 25 + j * dy
                    
                    fam = grid[ty][tx][0]["fam"]
                    couleur = BIOME_COLORS.get(fam, (200, 200, 200))
                    
                    # CORRECTIF v2.5 : dessiner un HEXAGONE au lieu d'un carré
                    draw_hex(d, cx_px, cy_px, r - 1, fill=couleur, outline=(80, 80, 80), width=1)
                    
                    # Label : ID de la tuile
                    tile_id = grid[ty][tx][0]["id"]
                    lab = tile_id[:4]
                    font_lab = get_font(8)
                    bl = d.textbbox((0, 0), lab, font=font_lab)
                    d.text((cx_px - (bl[2]-bl[0])/2, cy_px - (bl[3]-bl[1])/2), 
                           lab, fill=(20, 20, 20), font=font_lab)
                    
                    hex_id = f"T{rid}_hex_{i}_{j}"
                    data_hex[hex_id] = {
                        "biome": fam,
                        "tuile_id": tile_id,
                        "tuile_xy": [tx, ty],
                        "cx": cx_px, "cy": cy_px,
                        "royaume_id": rid,
                    }
        
        out_png = out_dir / f"tactique_{rid}.png"
        out_json = out_dir / f"tactique_{rid}.json"
        img.save(out_png)
        with open(out_json, "w") as f:
            json.dump({"echelle": "tactique", "royaume_id": rid, "titre": titre, "hex": data_hex}, f)
        
        results.append({"id": rid, "png": f"tactique_{rid}.png", "json": f"tactique_{rid}.json",
                        "titre": titre, "champ": champ})
    
    with open(Path(out_dir) / "tactiques_index.json", "w") as f:
        json.dump(results, f)
    print(f"[hexmaps] {len(results)} cartes tactiques générées dans {out_dir}")
    return results

# ---------------------------------------------------------------------------
# Échelle DUCHÉ (LEGACY - globale, conservée pour rétrocompatibilité)
# CORRECTIF v1.16 : alignement géométrie hexagonale ↔ tuiles + cap_xy
# ---------------------------------------------------------------------------
def generer_duche(grid, pol, out_png, out_json):
    """
    Génère la carte Duché globale (tous les royaumes). LEGACY.
    Préférer generer_duches_par_royaume() pour la navigation multi-échelles.
    """
    h_tact, w_tact = len(grid), len(grid[0])
    h_hex, w_hex = h_tact // 2, w_tact // 2
    r = 40
    dx = math.sqrt(3) * r
    dy = 1.5 * r

    img = Image.new("RGB", (int(w_hex * dx + dx/2 + 40), int(h_hex * dy + dy/2 + 40)), (240, 230, 205))
    d = ImageDraw.Draw(img)
    data = {"echelle": "duche", "hex": {}}

    caps = pol.get("caps", [])

    for j in range(h_hex):
        for i in range(w_hex):
            col_off = 1 if (j % 2) else 0
            tx0 = i * 2 + col_off
            ty0 = j * 2

            cx = 20 + dx/2 + i * dx + (dx/2 if j % 2 else 0)
            cy = 20 + r + j * dy

            biomes, tuiles = [], []
            for dy_t in range(2):
                for dx_t in range(2):
                    ty, tx = ty0 + dy_t, tx0 + dx_t
                    if 0 <= ty < h_tact and 0 <= tx < w_tact:
                        biomes.append(grid[ty][tx][0]["fam"])
                        tuiles.append([tx, ty])

            biome = max(set(biomes), key=biomes.count) if biomes else "PL"
            couleur = BIOME_COLORS.get(biome, (200, 200, 200))

            cap_xy = None
            for cap in caps:
                if not isinstance(cap, (list, tuple)) or len(cap) < 2:
                    continue
                a, b = int(cap[0]), int(cap[1])
                if any(t[0] == b and t[1] == a for t in tuiles):
                    cap_xy = [b, a]; couleur = (255, 215, 0); break
                if any(t[0] == a and t[1] == b for t in tuiles):
                    cap_xy = [a, b]; couleur = (255, 215, 0); break

            draw_hex(d, cx, cy, r-2, fill=couleur)
            hex_id = f"hex_{i}_{j}"
            data["hex"][hex_id] = {
                "biome": biome, "tuiles": tuiles, "capitale": cap_xy is not None,
                "cap_xy": cap_xy, "cx": cx, "cy": cy
            }

    img.save(out_png)
    with open(out_json, "w") as f:
        json.dump(data, f)
    print(f"[hexmaps] Duché global (legacy) : {out_png} ({w_hex}x{h_hex} hex)")

# ---------------------------------------------------------------------------
# Échelle ROYAUME (1 hex = 4x4 tuiles tactiques ≈ 25 km)
# CORRECTIF v2.3 : inclure les hex duchés en fond
# ---------------------------------------------------------------------------
def generer_royaumes(monde, fiches, out_dir, inclure_duches=False):
    """
    Génère une carte hex par royaume (25 km/hex).
    
    CORRECTIF v2.3 : si inclure_duches=True, dessine les hex duchés en fond
    de chaque hex royaume.
    """
    realm = monde.get("realm", [])
    if not realm:
        print("[hexmaps royaumes] realm vide, génération ignorée")
        return []
    cells, h, w = _cells_par_royaume(realm)
    results = []
    for rid, cs in cells.items():
        if not cs:
            continue
        
        # CORRECTIF v2.3 : chemin vers le JSON duché du royaume
        duche_json_path = None
        if inclure_duches:
            duche_json_path = Path(out_dir) / f"duche_{rid}.json"
        
        results.append(_carte_hex_royaume(
            monde, fiches, rid, cs, 4, "R", 25, out_dir, r=50,
            inclure_niveau_inferieur=inclure_duches,
            niveau_inferieur_json_path=duche_json_path,
            nb_enfants_par_hex=4
        ))
    with open(Path(out_dir) / "royaumes_index.json", "w") as f:
        json.dump(results, f)
    print(f"[hexmaps] {len(results)} royaumes générés dans {out_dir}")
    return results

# ---------------------------------------------------------------------------
# CORRECTIF v2.0 + v2.3 : Échelle DUCHÉ LOCALISÉE avec inclusion tactique
# ---------------------------------------------------------------------------
def generer_duches_par_royaume(monde, fiches, out_dir, seed_offset=0, inclure_tactique=False):
    """
    Génère une carte duché par royaume, avec chaque hex nommé comme un duché distinct.
    
    CORRECTIF v2.3 : si inclure_tactique=True, dessine les hex tactiques en fond
    de chaque hex duché.
    
    seed_offset : décale la graine pour varier les noms entre continents
    """
    realm = monde.get("realm", [])
    if not realm:
        print("[hexmaps duchés] realm vide, génération ignorée")
        return []
    cells, h, w = _cells_par_royaume(realm)
    results = []
    rng_duche = random.Random(monde.get("seed", 42) + seed_offset)
    
    for rid, cs in cells.items():
        if not cs:
            continue
        
        # CORRECTIF v2.3 : chemin vers le JSON tactique du royaume
        tactique_json_path = None
        if inclure_tactique:
            tactique_json_path = Path(out_dir) / f"tactique_{rid}.json"
        
        # Générer la carte de base
        res = _carte_hex_royaume(
            monde, fiches, rid, cs, 2, "D", 5, out_dir, r=30,
            inclure_niveau_inferieur=inclure_tactique,
            niveau_inferieur_json_path=tactique_json_path,
            nb_enfants_par_hex=4
        )
        
        # Renommer les hexes en Duchés nommés
        json_path = Path(out_dir) / f"duche_{rid}.json"
        if json_path.exists():
            with open(json_path) as f:
                data = json.load(f)
            for hex_id, hex_data in data["hex"].items():
                hex_data["nom_duche"] = gen_name(rng_duche, DUCHE_PREFIXES, DUCHE_SUFFIXES)
            with open(json_path, "w") as f:
                json.dump(data, f)
            res["duches_nomes"] = [h["nom_duche"] for h in data["hex"].values()]
        
        results.append(res)
        
    with open(Path(out_dir) / "duches_index.json", "w") as f:
        json.dump(results, f)
    print(f"[hexmaps] {len(results)} duchés générés dans {out_dir}")
    return results

# ---------------------------------------------------------------------------
# CORRECTIF v2.1 + v2.2 : Échelle MONDE (vue géopolitique avec hexmaps agrégés)
# ---------------------------------------------------------------------------
def generer_monde(continents_meta, out_png, out_json):
    """
    Génère une carte géopolitique du monde en agrégeant les VRAIS hexmaps
    des continents (1 hex = 1 royaume) dans des blocs juxtaposés.

    Les hex sont dessinés dans le PNG ET exportés dans le JSON (champ
    continents[].hex) pour un rendu SVG cliquable côté frontend.

    CORRECTIF v2.2 : le facteur d'échelle est plafonné (scale ≤ 1.2) et le
    rayon monde est borné (r_world ∈ [12, 40]).

    continents_meta: [{"cid": 0, "nom": "Aeloria", "caps": [(y,x), ...], "w": 21, "h": 8}, ...]
    """
    if not continents_meta:
        return
    n_cont = len(continents_meta)
    cols = math.ceil(math.sqrt(n_cont))
    rows = math.ceil(n_cont / cols)

    block_w, block_h = 420, 320
    padding = 40
    img_w = cols * block_w + (cols + 1) * padding
    img_h = rows * block_h + (rows + 1) * padding + 50

    img = Image.new("RGB", (img_w, img_h), (10, 15, 30))
    d = ImageDraw.Draw(img)
    d.text((padding, 10), "CARTE GÉOPOLITIQUE DU MONDE", fill=(200, 180, 100), font=get_font(20))

    root = Path(out_json).parent

    data_continents = []
    for idx, c_meta in enumerate(continents_meta):
        cid = c_meta["cid"]
        nom = c_meta["nom"]
        i, j = idx % cols, idx // cols
        bx0 = padding + i * (block_w + padding)
        by0 = padding + 50 + j * (block_h + padding)

        cpath = root / "continents" / str(cid) / "continent.json"
        hexes = {}
        if cpath.exists():
            try:
                with open(cpath) as f:
                    cdata = json.load(f)
                hexes = cdata.get("hex", {})
            except Exception as ex:
                print(f"[hexmaps monde] lecture {cpath} échouée : {ex}")
                hexes = {}

        if hexes:
            cx_vals = [h["cx"] for h in hexes.values()]
            cy_vals = [h["cy"] for h in hexes.values()]
            n_minx, n_maxx = min(cx_vals), max(cx_vals)
            n_miny, n_maxy = min(cy_vals), max(cy_vals)
            n_w = max(1, n_maxx - n_minx)
            n_h = max(1, n_maxy - n_miny)

            scale = min((block_w - 40) / n_w, (block_h - 60) / n_h)
            scale = min(scale, 1.2)

            off_x = bx0 + 20 + ((block_w - 40) - n_w * scale) / 2
            off_y = by0 + 40 + ((block_h - 60) - n_h * scale) / 2
            r_world = max(12, min(40, int(22 * scale)))
        else:
            scale, off_x, off_y, r_world = 1, bx0 + 20, by0 + 40, 22

        world_hex = {}
        for hid, h in hexes.items():
            mx = off_x + (h["cx"] - n_minx) * scale if hexes else h["cx"]
            my = off_y + (h["cy"] - n_miny) * scale if hexes else h["cy"]

            couleur = (120, 150, 120)
            if h.get("nom"):
                hash_nom = sum(ord(c) for c in h["nom"])
                hues = [(200, 80, 80), (80, 128, 200), (80, 200, 120),
                        (200, 160, 80), (144, 80, 200), (200, 80, 144)]
                couleur = hues[hash_nom % len(hues)]

            draw_hex(d, mx, my, r_world - 2, fill=couleur, outline=(220, 220, 220), width=1)
            if h.get("nom"):
                lab = str(h["nom"])[:8]
                font_lab = get_font(max(8, r_world // 3))
                bb = d.textbbox((0, 0), lab, font=font_lab)
                d.text((mx - (bb[2]-bb[0])/2, my - (bb[3]-bb[1])/2),
                       lab, fill=(20, 20, 20), font=font_lab)

            world_hex[hid] = {
                "nom": h.get("nom", ""), "cx": mx, "cy": my,
                "idx": h.get("idx"), "capitale": False,
            }

        d.rectangle([bx0, by0, bx0 + block_w, by0 + block_h], outline=(120, 140, 120), width=2)
        d.text((bx0 + 10, by0 + 8), nom, fill=(220, 220, 220), font=get_font(16))

        data_continents.append({
            "cid": cid, "nom": nom,
            "bbox": [bx0, by0, bx0 + block_w, by0 + block_h],
            "r": r_world,
            "hex": world_hex,
        })

    img.save(out_png)
    with open(out_json, "w") as f:
        json.dump({"echelle": "monde", "continents": data_continents, "n_cont": n_cont}, f)
    print(f"[hexmaps] Monde généré : {out_png} ({n_cont} continents, hexmaps agrégés, échelle bornée)")

# ---------------------------------------------------------------------------
# Échelle CONTINENT (1 hex = 1 Royaume ≈ 100 km)
# CORRECTIF v2.3 : inclure les hex royaumes en fond
# ---------------------------------------------------------------------------
def generer_continent(monde, fiches, out_png, out_json, nombre_royaumes=None, inclure_royaumes=False):
    """
    Génère la carte continent avec 1 hex par royaume.
    
    CORRECTIF v2.3 : si inclure_royaumes=True, dessine les hex royaumes en fond
    de chaque hex continent.
    """
    if nombre_royaumes is not None:
        fiches = fiches[:nombre_royaumes]

    n_royaumes = len(fiches)
    r = 60
    dx = math.sqrt(3) * r
    dy = 1.5 * r
    cols = math.ceil(math.sqrt(n_royaumes)) if n_royaumes else 1
    rows = math.ceil(n_royaumes / cols) if cols else 0

    img = Image.new("RGB", (int(cols * dx + dx/2 + 60), int(rows * dy + dy/2 + 60)), (30, 40, 60))
    d = ImageDraw.Draw(img)
    data = {"echelle": "continent", "hex": {}}
    rng = random.Random(monde.get("seed", 42))

    # Racine pour accéder aux JSON royaumes
    root = Path(out_json).parent

    for idx, fiche in enumerate(fiches):
        i, j = idx % cols, idx // cols
        cx = 30 + dx/2 + i * dx + (dx/2 if j % 2 else 0)
        cy = 30 + r + j * dy

        champ = fiche.get("champ", "azur")
        couleur = BIOME_COLORS.get("PL", (100, 100, 100))
        if champ in BIOME_COLORS:
            couleur = BIOME_COLORS[champ]
        else:
            couleur = (rng.randint(50, 200), rng.randint(50, 200), rng.randint(50, 200))

        # CORRECTIF v2.3 : dessiner les hex royaumes en fond
        if inclure_royaumes:
            royaume_json_path = root / "royaumes" / f"royaume_{idx}.json"
            if royaume_json_path.exists():
                try:
                    with open(royaume_json_path) as f:
                        roy_data = json.load(f)
                    roy_hexes = roy_data.get("hex", {})
                    # Dessiner chaque hex royaume en petit à l'intérieur de l'hex continent
                    # On utilise une grille 2x2 approximative pour positionner les enfants
                    nb_enfants = len(roy_hexes)
                    nb_cols = math.ceil(math.sqrt(nb_enfants))
                    nb_rows = math.ceil(nb_enfants / nb_cols)
                    for ei, (hex_id, hex_data) in enumerate(roy_hexes.items()):
                        rel_i = ei % nb_cols
                        rel_j = ei // nb_cols
                        couleur_enfant = BIOME_COLORS.get(hex_data.get("biome", "PL"), (200, 200, 200))
                        _dessiner_hex_enfant(d, cx, cy, r,
                                            rel_i, rel_j, nb_cols, nb_rows,
                                            fill=couleur_enfant, outline=(150, 150, 150), width=1)
                except Exception as ex:
                    pass  # Silencieux pour ne pas bloquer la génération

        draw_hex(d, cx, cy, r-2, fill=couleur, outline=(255, 255, 255), width=2)

        hex_id = f"royaume_{idx}"
        data["hex"][hex_id] = {
            "nom": fiche.get("nom", "Inconnu"),
            "capitale": False,
            "cx": cx, "cy": cy, "idx": idx
        }

    img.save(out_png)
    with open(out_json, "w") as f:
        json.dump(data, f)
    print(f"[hexmaps] Continent généré : {out_png} ({n_royaumes} royaumes)")
