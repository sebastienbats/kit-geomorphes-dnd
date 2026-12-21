#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""KIT GÉOMORPHES D&D — MODULE HEXAGONAL (Phase 1, v2.6)
Catalogue complet de tuiles hexagonales (6 arêtes : N/NE/SE/S/SW/NW),
matrice de raccord hexagonale, génération backtracking+MRV avec timeout,
rendus schématique/images hexagonaux.

CORRECTIF v2.5 : timeout temporel (30s par tentative) au lieu de compteur d'itérations.
CORRECTIF v2.6 : HARMONISATION FLAT-TOP complète.
  Le catalogue nomme les arêtes N/NE/SE/S/SW/NW (voisins d'un hex FLAT-TOP),
  mais hex_corner dessinait du POINTY-TOP (sommet en haut) => les bords dessinés
  ne correspondaient pas aux directions de voisins => raccords de routes/rivières
  cassés. Correction : tout passe en FLAT-TOP cohérent (sommets à 60*i,
  espacement colonnes 1.5*r, décalage vertical sur colonnes impaires,
  table d'offsets de voisins flat-top "odd-q", angles de milieux de bords
  EDGE_ANGLE, rendu segment centre->milieu-de-bord avec vérification du voisin).
"""
import random, argparse, os, sys, math, time

# ---------------------------------------------------------------------------
# Système hexagonal complet
# ---------------------------------------------------------------------------

DIRECTIONS_HEX = ["N", "NE", "SE", "S", "SW", "NW"]

TERRAINS = {
    "PL": "plaine", "FO": "forêt", "DE": "désert", "MO": "montagne",
    "MA": "marais", "EA": "eau", "TU": "toundra/neige", "JU": "jungle",
    "UD": "underdark", "DN": "donjon", "VI": "village/ville", "CD": "cité désertique"
}

TRAVERSEES = {
    None: "—", "r": "route", "c": "chemin/piste", "v": "rivière/chenal",
    "p": "passerelle", "u": "col/tunnel", "k": "couloir"
}

MATRICE_HEX = {t: set() for t in TERRAINS}

def _allow_hex(a, *bs):
    for b in bs:
        MATRICE_HEX[a].add(b)
        MATRICE_HEX[b].add(a)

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
    if ":" in s:
        t, x = s.split(":")
        return (t, x)
    return (s, None)

def compat_hex(e1, e2):
    return e1[1] == e2[1] and e2[0] in MATRICE_HEX[e1[0]]

def rot_edges_hex(edges, k):
    for _ in range(k % 6):
        N, NE, SE, S, SW, NW = edges
        edges = (NW, N, NE, SE, S, SW)
    return edges

# ---------------------------------------------------------------------------
# Catalogue hexagonal (70+ tuiles)
# ---------------------------------------------------------------------------
def T_hex(tid, nom, fam, src, desc, N, NE, SE, S, SW, NW):
    return {
        "id": tid, "nom": nom, "fam": fam, "src": src, "desc": desc,
        "edges": tuple(parse_edge_hex(s) for s in (N, NE, SE, S, SW, NW))
    }

CATALOGUE_HEX = [
    # PLAINES
    T_hex("H001", "plaine_uniforme", "PL", (1, 0, 0), "prairie herbeuse uniforme",
          "PL", "PL", "PL", "PL", "PL", "PL"),
    T_hex("H002", "plaine_route_NS", "PL", (1, 0, 1), "route N-S traversant",
          "PL:r", "PL", "PL", "PL:r", "PL", "PL"),
    T_hex("H003", "plaine_route_NE_SW", "PL", (1, 0, 2), "route NE-SW",
          "PL", "PL:r", "PL", "PL", "PL:r", "PL"),
    T_hex("H004", "plaine_carrefour", "PL", (1, 0, 3), "carrefour 3 routes",
          "PL:r", "PL:r", "PL", "PL:r", "PL", "PL"),
    T_hex("H005", "plaine_riviere_NS", "PL", (1, 0, 4), "rivière N-S",
          "EA:v", "PL", "PL", "EA:v", "PL", "PL"),
    T_hex("H006", "plaine_riviere_courbe", "PL", (1, 0, 5), "rivière coudée NE-S",
          "PL", "EA:v", "EA:v", "PL", "PL", "PL"),
    T_hex("H007", "plaine_chemin", "PL", (1, 1, 0), "chemin de terre N-S",
          "PL:c", "PL", "PL", "PL:c", "PL", "PL"),
    T_hex("H008", "plaine_pont", "PL", (1, 1, 1), "pont sur rivière",
          "EA:v", "PL:r", "PL", "EA:v", "PL:r", "PL"),

    # FORÊTS
    T_hex("H011", "foret_dense", "FO", (1, 1, 2), "forêt dense uniforme",
          "FO", "FO", "FO", "FO", "FO", "FO"),
    T_hex("H012", "foret_clairiere", "FO", (1, 1, 3), "clairière centrale",
          "FO", "PL", "FO", "FO", "PL", "FO"),
    T_hex("H013", "foret_chemin", "FO", (1, 1, 4), "chemin forestier N-S",
          "FO:c", "FO", "FO", "FO:c", "FO", "FO"),
    T_hex("H014", "foret_riviere", "FO", (1, 1, 5), "rivière en forêt",
          "EA:v", "FO", "FO", "EA:v", "FO", "FO"),
    T_hex("H015", "foret_ruines", "FO", (1, 2, 0), "ruines anciennes",
          "FO", "FO", "DN", "FO", "FO", "FO"),

    # DÉSERT
    T_hex("H021", "desert_dunes", "DE", (1, 2, 1), "dunes de sable",
          "DE", "DE", "DE", "DE", "DE", "DE"),
    T_hex("H022", "desert_oasis", "DE", (1, 2, 2), "oasis avec palmiers",
          "DE", "EA", "DE", "DE", "EA", "DE"),
    T_hex("H023", "desert_caravane", "DE", (1, 2, 3), "piste caravanière N-S",
          "DE:c", "DE", "DE", "DE:c", "DE", "DE"),
    T_hex("H024", "desert_ruines", "DE", (1, 2, 4), "ruines ensablées",
          "DE", "DE", "CD", "DE", "DE", "DE"),

    # MONTAGNES
    T_hex("H031", "montagne_pic", "MO", (1, 2, 5), "pic rocheux",
          "MO", "MO", "MO", "MO", "MO", "MO"),
    T_hex("H032", "montagne_col", "MO", (1, 3, 0), "col de montagne N-S",
          "MO:u", "MO", "MO", "MO:u", "MO", "MO"),
    T_hex("H033", "montagne_crete", "MO", (1, 3, 1), "chemin de crête",
          "MO:c", "MO", "MO", "MO:c", "MO", "MO"),
    T_hex("H034", "montagne_tunnel", "MO", (1, 3, 2), "tunnel N-S",
          "MO:u", "MO", "MO", "MO:u", "MO", "MO"),
    T_hex("H035", "montagne_cascade", "MO", (1, 3, 3), "cascade N-S",
          "EA:v", "MO", "MO", "EA:v", "MO", "MO"),
    T_hex("H036", "montagne_lac", "MO", (1, 3, 4), "lac de montagne",
          "MO", "EA", "MO", "MO", "EA", "MO"),

    # MARAIS
    T_hex("H041", "marais_uniforme", "MA", (1, 3, 5), "marais à roseaux",
          "MA", "MA", "MA", "MA", "MA", "MA"),
    T_hex("H042", "marais_chenal", "MA", (1, 4, 0), "chenal N-S",
          "MA:v", "MA", "MA", "MA:v", "MA", "MA"),
    T_hex("H043", "marais_passerelle", "MA", (1, 4, 1), "passerelle de bois",
          "MA:p", "MA", "MA", "MA:p", "MA", "MA"),
    T_hex("H044", "marais_cabane", "MA", (1, 4, 2), "cabane sur pilotis",
          "MA", "MA", "MA", "MA", "MA", "MA"),

    # EAU
    T_hex("H051", "mer_ouverte", "EA", (1, 4, 3), "mer ouverte",
          "EA", "EA", "EA", "EA", "EA", "EA"),
    T_hex("H052", "cote_plage", "EA", (1, 4, 4), "plage diagonale",
          "EA", "EA", "PL", "EA", "PL", "PL"),
    T_hex("H053", "cote_falaise", "EA", (1, 4, 5), "falaise sur mer",
          "MO", "EA", "EA", "MO", "EA", "EA"),
    T_hex("H054", "ile", "EA", (1, 5, 0), "île avec palmier",
          "EA", "EA", "EA", "EA", "EA", "EA"),
    T_hex("H055", "port", "EA", (1, 5, 1), "port avec ponton",
          "EA", "EA", "PL", "EA", "PL", "EA"),
    T_hex("H056", "recif", "EA", (1, 5, 2), "récif corallien",
          "EA", "EA", "EA", "EA", "EA", "EA"),

    # TOUNDRA/NEIGE
    T_hex("H061", "neige_champ", "TU", (1, 5, 3), "champ de neige",
          "TU", "TU", "TU", "TU", "TU", "TU"),
    T_hex("H062", "neige_sapins", "TU", (1, 5, 4), "sapins enneigés",
          "TU", "TU", "TU", "TU", "TU", "TU"),
    T_hex("H063", "neige_piste", "TU", (1, 5, 5), "piste à traces N-S",
          "TU:c", "TU", "TU", "TU:c", "TU", "TU"),
    T_hex("H064", "neige_igloo", "TU", (1, 6, 0), "camp d'igloos",
          "TU", "TU", "TU", "TU", "TU", "TU"),
    T_hex("H065", "neige_grotte", "TU", (1, 6, 1), "grotte de glace",
          "TU", "TU", "TU", "TU", "TU", "TU"),

    # JUNGLE
    T_hex("H071", "jungle_canopee", "JU", (1, 6, 2), "canopée dense",
          "JU", "JU", "JU", "JU", "JU", "JU"),
    T_hex("H072", "jungle_riviere", "JU", (1, 6, 3), "rivière de jungle",
          "EA:v", "JU", "JU", "EA:v", "JU", "JU"),
    T_hex("H073", "jungle_piste", "JU", (1, 6, 4), "piste aux contreforts",
          "JU:c", "JU", "JU", "JU:c", "JU", "JU"),
    T_hex("H074", "jungle_pyramide", "JU", (1, 6, 5), "pyramide-temple",
          "JU", "JU", "JU", "JU", "JU", "JU"),
    T_hex("H075", "jungle_mangrove", "JU", (1, 7, 0), "mangrove sur eau",
          "JU", "EA", "EA", "JU", "EA", "EA"),
    T_hex("H076", "jungle_pont_singe", "JU", (1, 7, 1), "pont de singe N-S",
          "JU:c", "JU", "JU", "JU:c", "JU", "JU"),

    # UNDERDARK
    T_hex("H081", "underdark_caverne", "UD", (1, 7, 2), "caverne sombre",
          "UD", "UD", "UD", "UD", "UD", "UD"),
    T_hex("H082", "underdark_champignons", "UD", (1, 7, 3), "champignons lumineux",
          "UD", "UD", "UD", "UD", "UD", "UD"),
    T_hex("H083", "underdark_cristaux", "UD", (1, 7, 4), "cristaux brillants",
          "UD", "UD", "UD", "UD", "UD", "UD"),
    T_hex("H084", "underdark_magma", "UD", (1, 7, 5), "lac de magma",
          "UD", "UD", "UD", "UD", "UD", "UD"),

    # DONJONS
    T_hex("H091", "donjon_couloir_NS", "DN", (1, 8, 0), "couloir N-S",
          "DN:k", "DN", "DN", "DN:k", "DN", "DN"),
    T_hex("H092", "donjon_couloir_courbe", "DN", (1, 8, 1), "couloir coudé",
          "DN:k", "DN:k", "DN", "DN", "DN", "DN"),
    T_hex("H093", "donjon_porte", "DN", (1, 8, 2), "porte fermée N-S",
          "DN:k", "DN", "DN", "DN:k", "DN", "DN"),
    T_hex("H094", "donjon_salle", "DN", (1, 8, 3), "salle à portes N-S",
          "DN:k", "DN", "DN", "DN:k", "DN", "DN"),
    T_hex("H095", "donjon_escalier", "DN", (1, 8, 4), "escalier descendant",
          "DN:k", "DN", "DN", "DN:k", "DN", "DN"),
    T_hex("H096", "donjon_crypte", "DN", (1, 8, 5), "crypte au sarcophage",
          "DN:k", "DN", "DN", "DN:k", "DN", "DN"),
    T_hex("H097", "donjon_riviere_sout", "DN", (1, 9, 0), "rivière souterraine",
          "DN:v", "DN", "DN", "DN:v", "DN", "DN"),

    # VILLAGES/VILLES
    T_hex("H101", "village_ruelle", "VI", (1, 9, 1), "ruelle entre chaumières",
          "VI:c", "VI", "VI", "VI:c", "VI", "VI"),
    T_hex("H102", "village_voie_courbe", "VI", (1, 9, 2), "voie courbe",
          "VI:c", "VI:c", "VI", "VI", "VI", "VI"),
    T_hex("H103", "village_carrefour", "VI", (1, 9, 3), "carrefour au puits",
          "VI:c", "VI:c", "VI:c", "VI:c", "VI", "VI"),
    T_hex("H104", "village_marche", "VI", (1, 9, 4), "place de marché",
          "VI:c", "VI:c", "VI:c", "VI:c", "VI:c", "VI:c"),
    T_hex("H105", "village_chapelle", "VI", (1, 9, 5), "chapelle",
          "VI:c", "VI", "VI", "VI:c", "VI", "VI"),
    T_hex("H106", "village_paturage", "VI", (1, 10, 0), "pâturage à moutons",
          "VI", "VI", "VI", "VI", "VI", "VI"),
    T_hex("H107", "village_palissade", "VI", (1, 10, 1), "palissade + portail",
          "VI:c", "VI", "VI", "VI:c", "VI", "VI"),
    T_hex("H108", "village_moulin", "VI", (1, 10, 2), "moulin sur ruisseau",
          "VI:c", "EA:v", "VI", "VI:c", "EA:v", "VI"),
    T_hex("H109", "ville_rue_pavee", "VI", (1, 10, 3), "rue pavée N-S",
          "VI:r", "VI", "VI", "VI:r", "VI", "VI"),
    T_hex("H110", "ville_carrefour", "VI", (1, 10, 4), "carrefour pavé",
          "VI:r", "VI:r", "VI:r", "VI:r", "VI", "VI"),
    T_hex("H111", "ville_canal", "VI", (1, 10, 5), "canal + pont",
          "VI:r", "EA:v", "VI", "VI:r", "EA:v", "VI"),
    T_hex("H112", "ville_porte", "VI", (1, 11, 0), "porte de rempart",
          "VI:r", "VI", "VI", "VI:r", "VI", "VI"),

    # CITÉS DÉSERTIQUES
    T_hex("H121", "cite_kasbah", "CD", (1, 11, 1), "kasbah crénelée",
          "CD", "CD", "CD", "CD", "CD", "CD"),
    T_hex("H122", "cite_bazar", "CD", (1, 11, 2), "bazar aux auvents",
          "CD:c", "CD:c", "CD:c", "CD:c", "CD", "CD"),
    T_hex("H123", "cite_porte", "CD", (1, 11, 3), "porte monumentale",
          "CD:c", "CD", "CD", "CD:c", "CD", "CD"),
    T_hex("H124", "cite_caravanserail", "CD", (1, 11, 4), "caravansérail",
          "CD:c", "CD", "CD", "CD:c", "CD", "CD"),
    T_hex("H125", "cite_ruelles", "CD", (1, 11, 5), "ruelles ocre N-S",
          "CD:c", "CD", "CD", "CD:c", "CD", "CD"),
    T_hex("H126", "cite_fontaine", "CD", (1, 12, 0), "place à fontaine",
          "CD:c", "CD:c", "CD:c", "CD:c", "CD:c", "CD:c"),
    T_hex("H127", "cite_rigoles", "CD", (1, 12, 1), "rigoles d'irrigation",
          "CD:c", "EA:v", "CD", "CD:c", "EA:v", "CD"),
]

# ---------------------------------------------------------------------------
# Topologie hexagonale FLAT-TOP "odd-q" (v2.6)
# ---------------------------------------------------------------------------
# Indices d'arêtes : 0=N, 1=NE, 2=SE, 3=S, 4=SW, 5=NW
# Pour un hex FLAT-TOP, ces 6 directions sont les vrais voisins.
# Table des offsets (dx,dy) du voisin selon la parité de la COLONNE x (odd-q).
EDGE_OFFSETS = {
    0: [(0, -1), (1, -1), (1, 0), (0, 1), (-1, 0), (-1, -1)],   # x pair
    1: [(0, -1), (1, 0), (1, 1), (0, 1), (-1, 1), (-1, 0)],     # x impair
}
# Angle (degrés) du MILIEU du bord correspondant à chaque arête (flat-top).
# N=270, NE=330, SE=30, S=90, SW=150, NW=210.
EDGE_ANGLE_DEG = [270, 330, 30, 90, 150, 210]

def get_neighbors_hex(x, y, w, h):
    """Retourne les 6 voisins d'une cellule (x,y) en flat-top odd-q, filtrés par les bornes."""
    offsets = EDGE_OFFSETS[x % 2]
    out = []
    for dx, dy in offsets:
        nx, ny = x + dx, y + dy
        if 0 <= nx < w and 0 <= ny < h:
            out.append((nx, ny))
    return out

def get_neighbor_cell(x, y, edge_idx, w, h):
    """Retourne (nx,ny) du voisin dans la direction edge_idx, ou None si hors grille."""
    dx, dy = EDGE_OFFSETS[x % 2][edge_idx]
    nx, ny = x + dx, y + dy
    if 0 <= nx < w and 0 <= ny < h:
        return (nx, ny)
    return None

def get_edge_index(x, y, nx, ny):
    """Retourne l'index d'arête (0-5) reliant (x,y) à son voisin (nx,ny), ou -1."""
    dx, dy = nx - x, ny - y
    offsets = EDGE_OFFSETS[x % 2]
    for i, (ox, oy) in enumerate(offsets):
        if ox == dx and oy == dy:
            return i
    return -1

def get_opposite_edge(edge_idx):
    return (edge_idx + 3) % 6

class TimeoutHex(Exception):
    pass

MAX_RETRIES_HEX = 8
TIMEOUT_SEC = 30  # 30 secondes par tentative

def generer_hex(w, h, seed=None, rotations=True, familles=None,
                max_retries=MAX_RETRIES_HEX, timeout=TIMEOUT_SEC):
    """
    Génère une grille hexagonale w×h avec timeout temporel.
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
        start_time = time.time()

        def candidats(x, y):
            out = []
            for v in variants:
                e = v[2]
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
            if time.time() - start_time > timeout:
                raise TimeoutHex(f"timeout après {timeout}s")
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
                elapsed = time.time() - start_time
                print(f"[generer_hex] OK {w}×{h} seed={cur_seed} temps={elapsed:.1f}s")
                return grid
            last_err = f"impasse (seed={cur_seed})"
            print(f"[generer_hex] {last_err} — seed dérivé")
        except TimeoutHex as e:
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
# Rendus hexagonaux (Pillow) — FLAT-TOP avec raccords vérifiés (v2.6)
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
    """Sommets d'un hexagone FLAT-TOP (angle = 60*i)."""
    angle_rad = math.pi / 180 * (60 * i)
    return (cx + r * math.cos(angle_rad), cy + r * math.sin(angle_rad))

def _center_hex(x, y, r):
    """Centre d'un hexagone flat-top odd-q."""
    cx = MARGE_HEX + r + x * 1.5 * r
    cy = MARGE_HEX + (math.sqrt(3) * r) / 2 + y * math.sqrt(3) * r + (math.sqrt(3) * r / 2 if x % 2 else 0)
    return cx, cy

def rendu_schema_hex(grid, cell=72):
    """
    Rendu schématique FLAT-TOP avec raccords vérifiés :
    chaque traversée est dessinée du centre au MILIEU du bord correspondant,
    uniquement si le voisin existe et présente la même traversée sur l'arête
    opposée (=> routes/rivières continues, aucune fuite hors carte).
    """
    h = len(grid)
    w = len(grid[0])
    r = cell // 2
    apothem = r * math.sqrt(3) / 2  # distance centre -> milieu du bord

    img_w = int(MARGE_HEX * 2 + r * (1.5 * w + 0.5))
    img_h = int(MARGE_HEX * 2 + math.sqrt(3) * r * (h + 0.5))
    img = Image.new("RGB", (img_w, img_h), (250, 247, 238))
    d = ImageDraw.Draw(img)

    # 1) Fond : tous les hexagones
    for y in range(h):
        for x in range(w):
            t, k, e = grid[y][x]
            cx, cy = _center_hex(x, y, r)
            pts = [hex_corner(cx, cy, r - 2, i) for i in range(6)]
            d.polygon(pts, fill=FAM_COLORS[t["fam"]], outline=(60, 60, 60))

    # 2) Traversées avec vérification des raccords
    for y in range(h):
        for x in range(w):
            t, k, e = grid[y][x]
            cx, cy = _center_hex(x, y, r)
            for edge_idx, (terr, trav) in enumerate(e):
                if not trav:
                    continue
                # voisin dans cette direction
                nb = get_neighbor_cell(x, y, edge_idx, w, h)
                if nb is None:
                    continue  # bord de carte : on ne dessine pas la sortie
                nx, ny = nb
                opp_idx = get_opposite_edge(edge_idx)
                nterr, ntrav = grid[ny][nx][2][opp_idx]
                if ntrav != trav:
                    continue  # raccord incompatible : on ne dessine pas
                # segment centre -> milieu du bord (les deux voisins se rejoignent)
                ang = math.pi / 180 * EDGE_ANGLE_DEG[edge_idx]
                bx = cx + apothem * math.cos(ang)
                by = cy + apothem * math.sin(ang)
                d.line([(cx, cy), (bx, by)], fill=CROSS_COL[trav], width=CROSS_WID[trav])

    # 3) Labels
    for y in range(h):
        for x in range(w):
            t, k, e = grid[y][x]
            cx, cy = _center_hex(x, y, r)
            d.text((cx - 12, cy - 8), t["id"], fill=(30, 30, 30))
            if k:
                d.text((cx - 8, cy + 6), f"r{k}", fill=(30, 30, 30))

    return img

# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------
if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="Générateur hexagonal (Phase 1, flat-top cohérent)")
    ap.add_argument("--w", type=int, default=8)
    ap.add_argument("--h", type=int, default=6)
    ap.add_argument("--seed", type=int, default=None)
    ap.add_argument("--cell", type=int, default=72)
    ap.add_argument("--out", default="carte_hex.png")
    ap.add_argument("--familles", default=None, help="ex : PL,FO,DE,MO,MA,EA,TU,JU,UD,DN,VI,CD")
    ap.add_argument("--timeout", type=int, default=30, help="timeout en secondes par tentative")
    a = ap.parse_args()

    if Image is None:
        sys.exit("Pillow requis : pip install pillow")

    seed = a.seed if a.seed is not None else random.randrange(10 ** 6)
    fam = a.familles.split(",") if a.familles else None
    grid = generer_hex(a.w, a.h, seed=seed, familles=fam, timeout=a.timeout)
    img = rendu_schema_hex(grid, cell=a.cell)
    img.save(a.out)
    print(f"seed={seed}  PNG={a.out}  ({len(grid[0])}×{len(grid)} hex)")
