#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""KIT GÉOMORPHES D&D — MODULE HEXAGONAL (Phase 1)
Catalogue de tuiles hexagonales (ID, famille, codes 6 arêtes, source planche),
standard de connexion hexagonal (6 directions : N/NE/SE/S/SW/NW),
génération backtracking+MRV sur grille hexagonale,
rendus schématique/images hexagonaux.

Ce module COEXISTE avec generateur_geomorphes.py (carré) pendant la transition.
"""
import random, argparse, os, sys

# ---------------------------------------------------------------------------
# CORRECTIF Phase 1 : Système hexagonal complet
# ---------------------------------------------------------------------------

# Directions hexagonales (offset coordinates, pointy-top)
# N, NE, SE, S, SW, NW
DIRECTIONS_HEX = ["N", "NE", "SE", "S", "SW", "NW"]

# Terrains (identiques au système carré)
TERRAINS = {
    "PL": "plaine", "FO": "forêt", "DE": "désert", "MO": "montagne",
    "MA": "marais", "EA": "eau", "TU": "toundra/neige", "JU": "jungle",
    "UD": "underdark", "DN": "donjon", "VI": "village/ville", "CD": "cité désertique"
}

# Traversées (identiques)
TRAVERSEES = {
    None: "—", "r": "route", "c": "chemin/piste", "v": "rivière/chenal",
    "p": "passerelle", "u": "col/tunnel", "k": "couloir"
}

# Matrice de raccord hexagonale (6 directions)
# Chaque terrain liste les terrains compatibles sur ses 6 arêtes
MATRICE_HEX = {t: set() for t in TERRAINS}

def _allow_hex(a, *bs):
    """Déclare que le terrain `a` est compatible avec les terrains `bs`."""
    for b in bs:
        MATRICE_HEX[a].add(b)
        MATRICE_HEX[b].add(a)

# Compatibilités (adaptées pour 6 voisins)
_allow_hex("PL", "PL", "FO", "DE", "MA", "TU", "JU", "VI", "EA", "MO", "CD")
_allow_hex("FO", "FO", "JU", "MO", "TU", "VI")
_allow_hex("DE", "DE", "MO", "EA", "CD")
_allow_hex("MO", "MO", "TU", "EA", "UD")
_allow_hex("MA", "MA", "EA", "FO")
_allow_hex("EA", "EA", "TU", "VI", "CD")
_allow_hex("TU", "TU")
_allow_hex("JU", "JU", "EA", "MA")
_allow_hex("UD", "UD")
_allow_hex("DN", "DN", "UD")
_allow_hex("VI", "VI")
_allow_hex("CD", "CD")

def parse_edge_hex(s):
    """Parse une arête hexagonale : 'PL:r' -> ('PL', 'r')"""
    if ":" in s:
        t, x = s.split(":")
        return (t, x)
    return (s, None)

def compat_hex(e1, e2):
    """
    Deux arêtes hexagonales sont compatibles si :
    1. Traversées égales (une route continue une route)
    2. Paire de terrains autorisée par la matrice hexagonale
    """
    return e1[1] == e2[1] and e2[0] in MATRICE_HEX[e1[0]]

def rot_edges_hex(edges, k):
    """
    Rotation horaire k*60° sur 6 arêtes :
    (N, NE, SE, S, SW, NW) -> (NW, N, NE, SE, S, SW)
    """
    for _ in range(k % 6):
        N, NE, SE, S, SW, NW = edges
        edges = (NW, N, NE, SE, S, SW)
    return edges

# ---------------------------------------------------------------------------
# Catalogue de tuiles hexagonales (exemple : 6 arêtes)
# ---------------------------------------------------------------------------
def T_hex(tid, nom, fam, src, desc, N, NE, SE, S, SW, NW):
    """Crée une tuile hexagonale avec 6 arêtes."""
    return {
        "id": tid, "nom": nom, "fam": fam, "src": src, "desc": desc,
        "edges": tuple(parse_edge_hex(s) for s in (N, NE, SE, S, SW, NW))
    }

# Exemple de catalogue hexagonal (à enrichir)
CATALOGUE_HEX = [
    # Plaines
    T_hex("H001", "plaine_hex", "PL", (1, 0, 0), "prairie herbeuse (hex)",
          "PL", "PL", "PL", "PL", "PL", "PL"),
    T_hex("H002", "foret_hex", "FO", (1, 0, 1), "bois feuillu (hex)",
          "FO", "FO", "FO", "FO", "FO", "FO"),
    T_hex("H003", "lac_hex", "PL", (1, 0, 2), "lac central (hex)",
          "PL", "EA", "EA", "PL", "EA", "EA"),
    # Montagnes
    T_hex("H004", "montagne_hex", "MO", (1, 0, 3), "pics rocheux (hex)",
          "MO", "MO", "MO", "MO", "MO", "MO"),
    # Eau
    T_hex("H005", "mer_hex", "EA", (1, 0, 4), "mer ouverte (hex)",
          "EA", "EA", "EA", "EA", "EA", "EA"),
    # Routes
    T_hex("H101", "route_hex", "PL", (2, 0, 0), "route N-S (hex)",
          "PL:r", "PL", "PL", "PL:r", "PL", "PL"),
    T_hex("H102", "carrefour_hex", "PL", (2, 0, 1), "carrefour 6 voies (hex)",
          "PL:r", "PL:r", "PL:r", "PL:r", "PL:r", "PL:r"),
    # Rivières
    T_hex("H103", "riviere_hex", "PL", (2, 0, 2), "rivière N-S (hex)",
          "EA:v", "PL", "PL", "EA:v", "PL", "PL"),
    # Villages
    T_hex("H201", "village_hex", "VI", (8, 0, 0), "village central (hex)",
          "VI:c", "VI", "VI", "VI:c", "VI", "VI"),
    # Donjons
    T_hex("H301", "donjon_hex", "DN", (3, 0, 0), "salle hexagonale (hex)",
          "DN:k", "DN", "DN", "DN:k", "DN", "DN"),
]

# ---------------------------------------------------------------------------
# Génération hexagonale — backtracking + MRV sur grille hexagonale
# ---------------------------------------------------------------------------

# Offset coordinates (pointy-top) :
# - Lignes paires (y%2==0) : x normal
# - Lignes impaires (y%2==1) : x décalé de +0.5
# Voisins d'une cellule (x, y) :
# - y%2==0 : (x-1,y-1), (x,y-1), (x+1,y), (x,y+1), (x-1,y+1), (x-1,y)
# - y%2==1 : (x,y-1), (x+1,y-1), (x+1,y), (x+1,y+1), (x,y+1), (x-1,y)

def get_neighbors_hex(x, y, w, h):
    """Retourne les 6 voisins d'une cellule hexagonale (x, y) dans une grille w×h."""
    if y % 2 == 0:
        neighbors = [
            (x - 1, y - 1), (x, y - 1),
            (x + 1, y), (x, y + 1),
            (x - 1, y + 1), (x - 1, y)
        ]
    else:
        neighbors = [
            (x, y - 1), (x + 1, y - 1),
            (x + 1, y), (x + 1, y + 1),
            (x, y + 1), (x - 1, y)
        ]
    return [(nx, ny) for nx, ny in neighbors if 0 <= nx < w and 0 <= ny < h]

def get_edge_index(x, y, nx, ny):
    """
    Retourne l'index de l'arête (0-5) entre (x,y) et son voisin (nx,ny).
    Ordre : N=0, NE=1, SE=2, S=3, SW=4, NW=5
    """
    dx, dy = nx - x, ny - y
    if y % 2 == 0:
        # Ligne paire
        if dy == -1 and dx == -1: return 0  # N (NW en offset)
        if dy == -1 and dx == 0: return 1   # NE
        if dy == 0 and dx == 1: return 2    # E (SE en offset)
        if dy == 1 and dx == 0: return 3    # S
        if dy == 1 and dx == -1: return 4   # SW
        if dy == 0 and dx == -1: return 5   # W (NW en offset)
    else:
        # Ligne impaire
        if dy == -1 and dx == 0: return 0   # N
        if dy == -1 and dx == 1: return 1   # NE
        if dy == 0 and dx == 1: return 2    # E
        if dy == 1 and dx == 1: return 3    # SE
        if dy == 1 and dx == 0: return 4    # S
        if dy == 0 and dx == -1: return 5   # W

def get_opposite_edge(edge_idx):
    """Retourne l'index de l'arête opposée (0↔3, 1↔4, 2↔5)."""
    return (edge_idx + 3) % 6

class BacktrackLimitHex(Exception):
    """Levée quand le backtracking hexagonal dépasse MAX_ITER."""
    pass

MAX_ITER_HEX = 200_000
MAX_RETRIES_HEX = 8

def generer_hex(w, h, seed=None, rotations=True, familles=None,
                max_retries=MAX_RETRIES_HEX, max_iter=MAX_ITER_HEX):
    """
    Génère une grille hexagonale w×h (backtracking + MRV) avec 6 arêtes par tuile.
    
    Retourne la grille (list[list[(tuile, k, edges)]]).
    """
    pool = [t for t in CATALOGUE_HEX if not familles or t["fam"] in familles]
    if not pool:
        raise SystemExit("Aucune tuile hexagonale dans les familles choisies.")
    
    variants = [(t, k, rot_edges_hex(t["edges"], k)) for t in pool
                for k in ([0, 1, 2, 3, 4, 5] if rotations else [0])]
    
    base_seed = seed if seed is not None else random.randrange(10 ** 6)
    last_err = None
    
    for attempt in range(max_retries):
        cur_seed = base_seed + attempt * 10007
        rng = random.Random(cur_seed)
        grid = [[None] * w for _ in range(h)]
        libres = [(x, y) for y in range(h) for x in range(w)]
        counter = [0]
        
        def candidats(x, y):
            out = []
            for v in variants:
                e = v[2]  # 6 arêtes
                valid = True
                for nx, ny in get_neighbors_hex(x, y, w, h):
                    if grid[ny][nx] is not None:
                        edge_idx = get_edge_index(x, y, nx, ny)
                        opp_idx = get_opposite_edge(edge_idx)
                        neighbor_edge = grid[ny][nx][2][opp_idx]
                        if not compat_hex(e[edge_idx], neighbor_edge):
                            valid = False
                            break
                if valid:
                    out.append(v)
            return out
        
        def bt():
            counter[0] += 1
            if counter[0] > max_iter:
                raise BacktrackLimitHex(f"dépassé {max_iter} itérations")
            if not libres:
                return True
            meil = None; mc = None
            for i, (x, y) in enumerate(libres):
                c = candidats(x, y)
                if not c:
                    return False
                if mc is None or len(c) < len(mc):
                    meil, mc = i, c
                if len(mc) == 1:
                    break
            x, y = libres.pop(meil)
            for ch in rng.sample(mc, len(mc)):
                grid[y][x] = ch
                if bt():
                    return True
                grid[y][x] = None
            libres.insert(meil, (x, y))
            return False
        
        try:
            if bt():
                print(f"[generer_hex] OK {w}×{h} seed={cur_seed} itérations={counter[0]}")
                return grid
            last_err = f"impasse après {counter[0]} itérations (seed={cur_seed})"
            print(f"[generer_hex] {last_err} — seed dérivé")
        except BacktrackLimitHex as e:
            last_err = str(e)
            print(f"[generer_hex] {e} (seed={cur_seed}) — seed dérivé")
        except RecursionError:
            last_err = "récursion trop profonde"
            print(f"[generer_hex] {last_err} (seed={cur_seed}) — seed dérivé")
    
    raise RuntimeError(
        f"generer_hex({w},{h}) impossible après {max_retries} tentatives. "
        f"Dernier problème : {last_err}."
    )

# ---------------------------------------------------------------------------
# Rendus hexagonaux (Pillow)
# ---------------------------------------------------------------------------
try:
    from PIL import Image, ImageDraw
except ImportError:
    Image = None

MARGE_HEX = 12
FAM_COLORS = {
    "PL": (168, 208, 141), "FO": (88, 140, 88), "DE": (232, 201, 127),
    "MO": (176, 160, 144), "MA": (122, 146, 110), "EA": (111, 168, 220),
    "TU": (235, 244, 248), "JU": (72, 150, 102), "UD": (95, 95, 110),
    "DN": (141, 141, 157), "VI": (217, 179, 141), "CD": (224, 185, 138)
}
CROSS_COL = {
    "r": (122, 74, 31), "c": (170, 120, 70), "v": (63, 127, 191),
    "p": (107, 74, 47), "u": (120, 120, 120), "k": (90, 90, 90)
}
CROSS_WID = {"r": 7, "c": 4, "v": 6, "p": 5, "u": 6, "k": 6}

def hex_corner(cx, cy, r, i):
    """Retourne le i-ème sommet d'un hexagone pointy-top."""
    angle_deg = 60 * i - 30
    angle_rad = math.pi / 180 * angle_deg
    return (cx + r * math.cos(angle_rad), cy + r * math.sin(angle_rad))

def rendu_schema_hex(grid, cell=72):
    """Rendu schématique d'une grille hexagonale."""
    import math
    h = len(grid)
    w = len(grid[0])
    r = cell // 2
    dx = math.sqrt(3) * r
    dy = 1.5 * r
    
    img_w = int(w * dx + dx / 2 + 2 * MARGE_HEX)
    img_h = int(h * dy + dy / 2 + 2 * MARGE_HEX)
    img = Image.new("RGB", (img_w, img_h), (250, 247, 238))
    d = ImageDraw.Draw(img)
    
    for y in range(h):
        for x in range(w):
            t, k, e = grid[y][x]
            cx = MARGE_HEX + dx / 2 + x * dx + (dx / 2 if y % 2 else 0)
            cy = MARGE_HEX + r + y * dy
            
            # Dessiner l'hexagone
            pts = [hex_corner(cx, cy, r - 2, i) for i in range(6)]
            d.polygon(pts, fill=FAM_COLORS[t["fam"]], outline=(60, 60, 60))
            
            # Dessiner les traversées
            for i, (terr, trav) in enumerate(e):
                if trav:
                    angle = math.pi / 180 * (60 * i - 30)
                    ex = cx + (r - 5) * math.cos(angle)
                    ey = cy + (r - 5) * math.sin(angle)
                    d.line([(cx, cy), (ex, ey)], fill=CROSS_COL[trav], width=CROSS_WID[trav])
            
            # Label
            d.text((cx - 10, cy - 8), t["id"], fill=(30, 30, 30))
            if k:
                d.text((cx - 8, cy + 5), f"r{k}", fill=(30, 30, 30))
    
    return img

# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------
if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="Générateur hexagonal (Phase 1)")
    ap.add_argument("--w", type=int, default=8)
    ap.add_argument("--h", type=int, default=6)
    ap.add_argument("--seed", type=int, default=None)
    ap.add_argument("--cell", type=int, default=72)
    ap.add_argument("--out", default="carte_hex.png")
    a = ap.parse_args()
    
    if Image is None:
        sys.exit("Pillow requis : pip install pillow")
    
    seed = a.seed if a.seed is not None else random.randrange(10 ** 6)
    grid = generer_hex(a.w, a.h, seed=seed)
    img = rendu_schema_hex(grid, cell=a.cell)
    img.save(a.out)
    print(f"seed={seed}  PNG={a.out}")
