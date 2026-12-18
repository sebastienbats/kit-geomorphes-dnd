#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Génération des cartes hexagonales multi-échelles (Continent, Royaume, Duché).
CORRECTIF v1.11 : ajout de generer_royaumes() pour l'échelle intermédiaire (25 km/hex).
CORRECTIF v1.12 : paramètre nombre_royaumes dans generer_continent() pour filtrer
                  les royaumes affichés (évite les 6 royaumes canoniques).
CORRECTIF v1.13 : récupération des VRAIS biomes depuis monde["grid"],
                  et dessin explicite de la couronne 👑 sur l'hex capitale.
CORRECTIF v1.14 : capitale=False à l'échelle Continent (un royaume ≠ une case).
CORRECTIF v1.15 : détection SIMPLIFIÉE et ROBUSTE de la capitale :
                  - Teste les DEUX ordres (y,x) ET (x,y) pour chaque capitale
                  - Garde celle qui vérifie realm[y][x] == rid
                  - Fallback par distance au centre du royaume (garantit 1 hex doré)
                  - Log de débogage pour tracer la capitale trouvée
CORRECTIF v1.16 : ALIGNEMENT géométrie hexagonale ↔ tuiles tactiques dans Duché :
                  - Décalage de colonne (col_off) sur les lignes impaires
                  - Stockage de cap_xy (coordonnées exactes de la capitale)
                  - Le frontend peut ainsi centrer la vue tactique sur la tuile capitale
"""
import math, random, json
from pathlib import Path
from collections import Counter
from PIL import Image, ImageDraw, ImageFont

# Couleurs par biome (étendu avec VI, CD, DN)
BIOME_COLORS = {
    "PL": (180, 220, 140), "FO": (80, 140, 80), "DE": (220, 200, 140),
    "MO": (160, 160, 160), "MA": (100, 140, 100), "EA": (100, 160, 220),
    "TU": (220, 240, 240), "JU": (40, 120, 60), "UD": (100, 60, 140),
    "VI": (200, 180, 140), "CD": (180, 150, 110), "DN": (120, 120, 120),
}

# Couleurs de fond par champ héraldique (pour les cartes Royaume)
CHAMP_BG = {
    "or": (240, 220, 160), "argent": (230, 230, 235),
    "azur": (180, 200, 230), "gueules": (230, 180, 180),
    "sinople": (180, 220, 180), "sable": (200, 200, 200),
    "pourpre": (210, 180, 220),
}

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
    # Pass 1 : recherche exacte via realm[y][x] == rid
    for cap in toutes_caps:
        if not isinstance(cap, (list, tuple)) or len(cap) < 2:
            continue
        a, b = int(cap[0]), int(cap[1])
        
        # Test interprétation (y, x) = (a, b)
        if 0 <= a < h_tact and 0 <= b < w_tact:
            if realm[a][b] == rid:
                return (a, b)
        
        # Test interprétation (y, x) = (b, a)
        if 0 <= b < h_tact and 0 <= a < w_tact:
            if realm[b][a] == rid:
                return (b, a)
    
    # Pass 2 : fallback par distance au centre du royaume
    if toutes_caps:
        centre_y = (y0 + y1) / 2.0
        centre_x = (x0 + x1) / 2.0
        best, best_dist = None, float('inf')
        for cap in toutes_caps:
            if not isinstance(cap, (list, tuple)) or len(cap) < 2:
                continue
            a, b = int(cap[0]), int(cap[1])
            # On teste les deux interprétations et on garde la plus proche
            for cy_test, cx_test in [(a, b), (b, a)]:
                if 0 <= cy_test < h_tact and 0 <= cx_test < w_tact:
                    dist = (cy_test - centre_y) ** 2 + (cx_test - centre_x) ** 2
                    if dist < best_dist:
                        best_dist = dist
                        best = (cy_test, cx_test)
        return best
    
    return None

# ---------------------------------------------------------------------------
# Échelle DUCHÉ (1 hex = 2x2 tuiles tactiques ≈ 5 km)
# CORRECTIF v1.16 : alignement géométrie hexagonale ↔ tuiles + cap_xy
# ---------------------------------------------------------------------------
def generer_duche(grid, pol, out_png, out_json):
    """
    Génère la carte Duché globale (tous les royaumes).
    
    CORRECTIF v1.16 :
    - Décalage de colonne (col_off) sur les lignes impaires pour aligner
      les hexagones visuels avec les tuiles tactiques qu'ils recouvrent.
    - Détection de la capitale avec mémorisation de ses coordonnées exactes
      dans cap_xy, pour que le frontend centre la vue tactique dessus.
    """
    h_tact, w_tact = len(grid), len(grid[0])
    h_hex, w_hex = h_tact // 2, w_tact // 2
    r = 40  # rayon de l'hexagone
    dx = math.sqrt(3) * r
    dy = 1.5 * r

    img = Image.new("RGB", (int(w_hex * dx + dx/2 + 40), int(h_hex * dy + dy/2 + 40)), (240, 230, 205))
    d = ImageDraw.Draw(img)
    data = {"echelle": "duche", "hex": {}}

    caps = pol.get("caps", [])

    for j in range(h_hex):
        for i in range(w_hex):
            # CORRECTIF v1.16 : décalage de colonne pour les lignes impaires
            # Cela aligne l'hex visuel (décalé) avec les tuiles qu'il recouvre
            col_off = 1 if (j % 2) else 0
            tx0 = i * 2 + col_off
            ty0 = j * 2

            # Coordonnées du centre de l'hexagone
            cx = 20 + dx/2 + i * dx + (dx/2 if j % 2 else 0)
            cy = 20 + r + j * dy

            # Déterminer le biome dominant des 4 tuiles tactiques sous-jacentes
            biomes = []
            tuiles = []
            for dy_t in range(2):
                for dx_t in range(2):
                    ty, tx = ty0 + dy_t, tx0 + dx_t
                    if 0 <= ty < h_tact and 0 <= tx < w_tact:
                        fam = grid[ty][tx][0]["fam"]
                        biomes.append(fam)
                        tuiles.append([tx, ty])

            # Biome le plus fréquent
            biome = max(set(biomes), key=biomes.count) if biomes else "PL"
            couleur = BIOME_COLORS.get(biome, (200, 200, 200))

            # CORRECTIF v1.16 : détecter la capitale ET mémoriser ses coordonnées exactes
            cap_xy = None
            for (cy_cap, cx_cap) in caps:
                # caps est en (y, x) -> on compare avec t[1]==cy et t[0]==cx
                if any(t[0] == cx_cap and t[1] == cy_cap for t in tuiles):
                    cap_xy = [cx_cap, cy_cap]
                    couleur = (255, 215, 0)  # Or pour les capitales
                    break

            draw_hex(d, cx, cy, r-2, fill=couleur)
            hex_id = f"hex_{i}_{j}"
            data["hex"][hex_id] = {
                "biome": biome,
                "tuiles": tuiles,
                "capitale": cap_xy is not None,
                "cap_xy": cap_xy,  # CORRECTIF v1.16 : coordonnées exactes de la capitale
                "cx": cx, "cy": cy
            }

    img.save(out_png)
    with open(out_json, "w") as f:
        json.dump(data, f)
    print(f"[hexmaps] Duché généré : {out_png} ({w_hex}x{h_hex} hex)")

# ---------------------------------------------------------------------------
# Échelle ROYAUME (1 hex = 4x4 tuiles tactiques ≈ 25 km)
# CORRECTIF v1.15 : détection capitale robuste (test des deux ordres)
# ---------------------------------------------------------------------------
def generer_royaumes(monde, fiches, out_dir):
    """
    Génère une carte hex par royaume.

    monde["realm"] = grille 2D d'IDs de royaumes (0, 1, 2...)
    monde["caps"]  = [(y,x) ou (x,y), ...] coordonnées des capitales
                     (ordre INCERTAIN -> testé par _trouver_capitale_royaume)
    monde["grid"]  = (optionnel) grille tactique pour récupérer les vrais biomes
    fiches         = [{"nom", "titre", "capitale", "champ", ...}, ...]
    out_dir        = dossier où sauvegarder les fichiers (ex: b/"royaumes")
    """
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    realm = monde.get("realm", [])
    if not realm:
        print("[hexmaps royaumes] realm vide, génération ignorée")
        return []

    h_tact = len(realm)
    w_tact = len(realm[0]) if h_tact else 0
    grid = monde.get("grid", [])  # CORRECTIF v1.13 : grille pour les vrais biomes

    # Regrouper les tuiles par royaume
    royaumes_cells = {}  # id_realm -> [(y,x), ...]
    for y in range(h_tact):
        for x in range(w_tact):
            rid = realm[y][x]
            if rid is None or rid < 0:
                continue
            royaumes_cells.setdefault(rid, []).append((y, x))

    # Récupérer TOUTES les capitales du monde
    toutes_caps = monde.get("caps", [])

    # Pour chaque royaume, générer sa carte hex
    results = []
    for rid, cells in royaumes_cells.items():
        if not cells:
            continue

        # Bounding box du royaume dans la grille tactique
        ys = [c[0] for c in cells]
        xs = [c[1] for c in cells]
        y0, y1 = min(ys), max(ys)
        x0, x1 = min(xs), max(xs)

        # Taille du royaume en tuiles
        rh, rw = y1 - y0 + 1, x1 - x0 + 1

        # 1 hex = 4x4 tuiles tactiques
        h_hex = max(1, (rh + 3) // 4)
        w_hex = max(1, (rw + 3) // 4)

        r = 50  # rayon hex
        dx = math.sqrt(3) * r
        dy = 1.5 * r
        padding = 60
        img_w = int(w_hex * dx + dx/2 + padding * 2)
        img_h = int(h_hex * dy + dy/2 + padding * 2 + 40)  # +40 pour le titre

        # Couleur de fond basée sur le champ héraldique du royaume
        fiche = fiches[rid] if rid < len(fiches) else {}
        champ = fiche.get("champ", "azur")
        bg = CHAMP_BG.get(champ, (220, 220, 210))
        img = Image.new("RGB", (img_w, img_h), bg)
        d = ImageDraw.Draw(img)

        # Titre
        titre = f"{fiche.get('titre', 'Royaume')} {fiche.get('nom', f'#{rid}')}"
        font_titre = get_font(22)
        bbox = d.textbbox((0, 0), titre, font=font_titre)
        tw = bbox[2] - bbox[0]
        d.text(((img_w - tw) // 2, 10), titre, fill=(40, 30, 20), font=font_titre)

        # Légende échelle
        font_legende = get_font(14)
        d.text((10, img_h - 20), "1 hex ≈ 25 km", fill=(100, 80, 60), font=font_legende)

        # ===================================================================
        # CORRECTIF v1.15 : Détection ROBUSTE de la capitale du royaume
        # ===================================================================
        capitale_du_royaume = _trouver_capitale_royaume(
            toutes_caps, realm, rid, h_tact, w_tact, y0, y1, x0, x1
        )
        print(f"[hexmaps royaume {rid}] capitale (y,x) = {capitale_du_royaume}")

        data_hex = {}
        for j in range(h_hex):
            for i in range(w_hex):
                cx_px = padding + dx/2 + i * dx + (dx/2 if j % 2 else 0)
                cy_px = padding + r + 35 + j * dy  # +35 pour laisser place au titre

                # Tuiles tactiques couvertes par cet hex + VRAIS biomes
                tuiles = []
                biomes = []
                for dy_t in range(4):
                    for dx_t in range(4):
                        ty = y0 + j*4 + dy_t
                        tx = x0 + i*4 + dx_t
                        if y0 <= ty <= y1 and x0 <= tx <= x1:
                            tuiles.append([tx, ty])  # ordre [x, y]
                            # CORRECTIF v1.13 : lire le vrai biome depuis la grille
                            if grid and ty < len(grid) and tx < len(grid[0]):
                                fam = grid[ty][tx][0]["fam"]
                                biomes.append(fam)
                            else:
                                # Fallback : déduire le biome depuis realm si grille absente
                                biomes.append("PL")

                if not tuiles:
                    continue

                # Biome dominant (le plus fréquent parmi les 4x4 tuiles)
                biome = Counter(biomes).most_common(1)[0][0] if biomes else "PL"
                couleur = BIOME_COLORS.get(biome, (200, 200, 200))

                # Capitale ?
                est_capitale = False
                if capitale_du_royaume is not None:
                    cy_cap, cx_cap = capitale_du_royaume
                    # tuiles est en [x, y] -> on compare t[0]==cx et t[1]==cy
                    est_capitale = any(
                        t[0] == cx_cap and t[1] == cy_cap for t in tuiles
                    )
                if est_capitale:
                    couleur = (255, 215, 0)  # Or

                # Dessiner l'hexagone
                draw_hex(d, cx_px, cy_px, r-2, fill=couleur, outline=(60, 50, 40), width=2)

                # Numéro de l'hex (i,j)
                font_hex = get_font(12)
                label = f"{i},{j}"
                bbox_label = d.textbbox((0, 0), label, font=font_hex)
                lw = bbox_label[2] - bbox_label[0]
                lh = bbox_label[3] - bbox_label[1]
                d.text((cx_px - lw/2, cy_px - lh/2), label, fill=(40, 30, 20), font=font_hex)

                # CORRECTIF v1.13 : couronne 👑 sur l'hex capitale
                if est_capitale:
                    font_couronne = get_font(18)
                    d.text((cx_px - 10, cy_px - r + 8), "👑", fill=(40, 20, 0), font=font_couronne)

                hex_id = f"R{rid}_hex_{i}_{j}"
                data_hex[hex_id] = {
                    "biome": biome,
                    "tuiles": tuiles,
                    "capitale": est_capitale,
                    "cx": cx_px, "cy": cy_px,
                    "royaume_id": rid,
                }

        # Sauvegarder
        out_png = out_dir / f"royaume_{rid}.png"
        out_json = out_dir / f"royaume_{rid}.json"
        img.save(out_png)
        with open(out_json, "w") as f:
            json.dump({
                "echelle": "royaume",
                "royaume_id": rid,
                "titre": titre,
                "hex": data_hex,
            }, f)
        results.append({
            "id": rid,
            "png": f"royaume_{rid}.png",
            "json": f"royaume_{rid}.json",
            "titre": titre,
            "champ": champ,
            "capitale": capitale_du_royaume,  # CORRECTIF v1.13 : info utile
        })

    # Index global
    with open(out_dir / "royaumes_index.json", "w") as f:
        json.dump(results, f)

    print(f"[hexmaps] {len(results)} royaumes générés dans {out_dir}")
    return results

# ---------------------------------------------------------------------------
# Échelle CONTINENT (1 hex = 1 Royaume ≈ 100 km)
# CORRECTIF v1.12 : paramètre nombre_royaumes pour filtrer
# CORRECTIF v1.14 : capitale=False (un royaume n'est pas une case)
# ---------------------------------------------------------------------------
def generer_continent(monde, fiches, out_png, out_json, nombre_royaumes=None):
    """
    Génère la carte continent avec 1 hex par royaume.

    nombre_royaumes : limite le nombre de royaumes affichés (par défaut : tous).
                      Utile pour n'afficher que les N royaumes demandés par l'utilisateur
                      au lieu des 6 royaumes canoniques de H.CANON.
    """
    # CORRECTIF v1.12 : limiter aux N premiers royaumes si spécifié
    if nombre_royaumes is not None:
        fiches = fiches[:nombre_royaumes]

    n_royaumes = len(fiches)
    r = 60
    dx = math.sqrt(3) * r
    dy = 1.5 * r

    # Disposition en grille simple
    cols = math.ceil(math.sqrt(n_royaumes)) if n_royaumes else 1
    rows = math.ceil(n_royaumes / cols) if cols else 0

    img = Image.new("RGB", (int(cols * dx + dx/2 + 60), int(rows * dy + dy/2 + 60)), (30, 40, 60))  # Fond océan
    d = ImageDraw.Draw(img)
    data = {"echelle": "continent", "hex": {}}

    rng = random.Random(monde.get("seed", 42))

    for idx, fiche in enumerate(fiches):
        i = idx % cols
        j = idx // cols
        cx = 30 + dx/2 + i * dx + (dx/2 if j % 2 else 0)
        cy = 30 + r + j * dy

        # Couleur basée sur le champ héraldique
        champ = fiche.get("champ", "azur")
        couleur = BIOME_COLORS.get("PL", (100, 100, 100))  # Fallback
        if champ in BIOME_COLORS:
            couleur = BIOME_COLORS[champ]
        else:
            couleur = (rng.randint(50, 200), rng.randint(50, 200), rng.randint(50, 200))

        draw_hex(d, cx, cy, r-2, fill=couleur, outline=(255, 255, 255), width=2)

        hex_id = f"royaume_{idx}"
        data["hex"][hex_id] = {
            "nom": fiche.get("nom", "Inconnu"),
            "capitale": False,  # CORRECTIF v1.14 : un royaume n'est pas une case
            "cx": cx, "cy": cy, "idx": idx
        }

    img.save(out_png)
    with open(out_json, "w") as f:
        json.dump(data, f)
    print(f"[hexmaps] Continent généré : {out_png} ({n_royaumes} royaumes)")
