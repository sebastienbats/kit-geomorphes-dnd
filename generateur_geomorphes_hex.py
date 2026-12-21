#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""KIT GÉOMORPHES D&D — MODULE HEXAGONAL (Phase 3 v2.9.12)
Génération hexagonale complète avec :
  - Phase 1 : Catalogue hexagonal flat-top + timeout (v2.5-v2.6)
  - Phase 2 : Carte de biomes préallable Whittaker + élévation (v2.7-v2.8)
  - Phase 3 : Post-processing (rivières, routes, features) (v2.9)
  - v2.9.5 : CONTINUITÉ GARANTIE par peinture d'arêtes (paint_path).
  - v2.9.6 : Routes n'empruntent plus la mer (skip_fams).
  - v2.9.7 : Remplacement de tuiles + features intelligentes.
  - v2.9.8 : Terrain de traversée (:v->EA) + rotations dans replace.
  - v2.9.9 : GÉNÉRATION DYNAMIQUE TRAV_INDEX (toutes orientations).
  - v2.9.10 : IDs lisibles + priorité catalogue statique.
  - v2.9.11 : CATALOGUE ENRICHI (Option A). On ajoute au catalogue statique les
    variantes d'orientation manquantes (1 arête, 60°, 120°, 180°) pour chaque
    (biome, traversée), sous des IDs H2xx cohérents avec H*. replace matche
    alors quasi tout dans le catalogue (IDs H*), le fallback T* (TRAV_INDEX)
    devient un simple filet (~0 usage). La génération de base reste "paysage
    nu" (aucune traversée) ; les traversées sont ajoutées par la Phase 3.
  - v2.9.12 : LOG DÉTAILLÉ des fallbacks TRAV_INDEX pour diagnostic.
    Identifie exactement quels patterns (position, biome, traversée, arêtes,
    orientation) ne sont pas couverts par le catalogue enrichi.

CORRECTIFS v2.9.12 :
  * _classify_orientation() : classifie un pattern d'arêtes (extrémité,
    adjacente 60°, skip-one 120°, opposée 180°, carrefour 3 voies, complexe).
  * replace_tiles_with_traversals() : log détaillé de chaque fallback avec
    position (x,y), biome, traversée, indices d'arêtes, orientation.
"""
import random, argparse, os, sys, math, time
from collections import Counter, defaultdict

# ---------------------------------------------------------------------------
# Système hexagonal complet (Phases 1-2, inchangé)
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

# Codes courts pour IDs lisibles (v2.9.10/2.9.11)
BIOME_CODES = {"PL": "P", "FO": "F", "DE": "D", "MO": "M", "MA": "S", "EA": "W",
               "TU": "T", "JU": "J", "UD": "U", "DN": "N", "VI": "V", "CD": "C"}
TRAV_CODES = {"r": "R", "c": "C", "v": "V", "p": "P", "u": "U", "k": "K"}

MATRICE_HEX = {t: set() for t in TERRAINS}

def _allow_hex(a, *bs):
    for b in bs:
        MATRICE_HEX[a].add(b)
        MATRICE_HEX[b].add(a)

SURFACE = ["PL", "FO", "DE", "MO", "MA", "EA", "TU", "JU", "VI", "CD"]
for _a in SURFACE:
    for _b in SURFACE:
        MATRICE_HEX[_a].add(_b)

for _anchor in ["MO", "EA", "PL", "VI", "CD"]:
    MATRICE_HEX[_anchor].add("UD"); MATRICE_HEX["UD"].add(_anchor)
    MATRICE_HEX[_anchor].add("DN"); MATRICE_HEX["DN"].add(_anchor)
MATRICE_HEX["UD"].add("DN"); MATRICE_HEX["DN"].add("UD")
MATRICE_HEX["UD"].add("UD"); MATRICE_HEX["DN"].add("DN")

FAMILY_WEIGHT = {
    "PL": 1.20, "FO": 1.10, "EA": 1.00, "MO": 0.80, "DE": 0.60,
    "MA": 0.55, "TU": 0.55, "JU": 0.55, "VI": 0.45, "CD": 0.35,
    "UD": 0.10, "DN": 0.12,
}

def parse_edge_hex(s):
    if ":" in s:
        t, x = s.split(":")
        return (t, x)
    return (s, None)

def compat_hex(e1, e2):
    terr1, trav1 = e1
    terr2, trav2 = e2
    if terr2 not in MATRICE_HEX[terr1]:
        return False
    if trav1 is not None and trav2 is not None:
        return trav1 == trav2
    return True

def rot_edges_hex(edges, k):
    for _ in range(k % 6):
        N, NE, SE, S, SW, NW = edges
        edges = (NW, N, NE, SE, S, SW)
    return edges

def has_traversal(edges):
    return any(trav for (_terr, trav) in edges)

def _trav_terrain(trav, local_terr):
    """Terrain d'une arête selon sa traversée (v2.9.8)."""
    if trav == "v":
        return "EA"
    if trav == "p":
        return "MA"
    if trav == "k":
        return "DN"
    if trav == "r":
        return "PL"
    return local_terr

# ---------------------------------------------------------------------------
# Bruit de valeur + carte de biomes (Phase 2, inchangé)
# ---------------------------------------------------------------------------
def _hash2(ix, iy, seed):
    n = (ix * 374761393 + iy * 668265263 + seed * 1442695040888963407) & 0xffffffffffffffff
    n = ((n ^ (n >> 13)) * 1274126177) & 0xffffffffffffffff
    n = n ^ (n >> 16)
    return (n & 0xffffffff) / 0xffffffff

def value_noise(x, y, seed, scale=8.0):
    if scale <= 0:
        return _hash2(int(x), int(y), seed)
    x0 = math.floor(x / scale); y0 = math.floor(y / scale)
    fx = x / scale - x0; fy = y / scale - y0
    sx = fx * fx * (3 - 2 * fx)
    sy = fy * fy * (3 - 2 * fy)
    n00 = _hash2(x0, y0, seed);     n10 = _hash2(x0 + 1, y0, seed)
    n01 = _hash2(x0, y0 + 1, seed); n11 = _hash2(x0 + 1, y0 + 1, seed)
    nx0 = n00 * (1 - sx) + n10 * sx
    nx1 = n01 * (1 - sx) + n11 * sx
    return nx0 * (1 - sy) + nx1 * sy

def fbm(x, y, seed, scale=8.0, octaves=3):
    v = 0.0; amp = 1.0; tot = 0.0; s = scale
    for _ in range(octaves):
        v += amp * value_noise(x, y, seed, s)
        tot += amp; amp *= 0.5; s /= 2.0
    return v / tot if tot else 0.0

def _whittaker(t, h, elev):
    if elev > 0.60:
        return "MO"
    if t < 0.30:
        return "TU" if h < 0.50 else "FO"
    if t < 0.62:
        if h < 0.25: return "DE"
        if h < 0.50: return "PL"
        if h < 0.80: return "FO"
        return "MA"
    if h < 0.20: return "CD"
    if h < 0.45: return "DE"
    if h < 0.72: return "PL"
    if h < 0.88: return "JU"
    return "MA"

def make_biome_map(w, h, seed, sea_level=0.30, scale=6.0):
    target = [[None] * w for _ in range(h)]
    elev_map = [[0.0] * w for _ in range(h)]
    for y in range(h):
        for x in range(w):
            elev = fbm(x, y, seed + 101, scale=scale, octaves=4)
            elev_map[y][x] = elev
            if elev < sea_level:
                target[y][x] = "EA"
                continue
            t = (y / max(1, h - 1)) * 0.65 + 0.35 * fbm(x, y, seed + 202, scale=scale * 1.5, octaves=3)
            h_hum = fbm(x, y, seed + 303, scale=scale, octaves=4)
            if elev > 0.70:
                h_hum = min(1.0, h_hum + 0.15)
            target[y][x] = _whittaker(t, h_hum, elev)
    return target, elev_map

# ---------------------------------------------------------------------------
# Catalogue hexagonal MANUEL (70+ tuiles designées, inchangé)
# ---------------------------------------------------------------------------
def T_hex(tid, nom, fam, src, desc, N, NE, SE, S, SW, NW, auto=False):
    return {
        "id": tid, "nom": nom, "fam": fam, "src": src, "desc": desc, "auto": auto,
        "edges": tuple(parse_edge_hex(s) for s in (N, NE, SE, S, SW, NW))
    }

CATALOGUE_HEX = [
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
    T_hex("H021", "desert_dunes", "DE", (1, 2, 1), "dunes de sable",
          "DE", "DE", "DE", "DE", "DE", "DE"),
    T_hex("H022", "desert_oasis", "DE", (1, 2, 2), "oasis avec palmiers",
          "DE", "EA", "DE", "DE", "EA", "DE"),
    T_hex("H023", "desert_caravane", "DE", (1, 2, 3), "piste caravanière N-S",
          "DE:c", "DE", "DE", "DE:c", "DE", "DE"),
    T_hex("H024", "desert_ruines", "DE", (1, 2, 4), "ruines ensablées",
          "DE", "DE", "CD", "DE", "DE", "DE"),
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
    T_hex("H041", "marais_uniforme", "MA", (1, 3, 5), "marais à roseaux",
          "MA", "MA", "MA", "MA", "MA", "MA"),
    T_hex("H042", "marais_chenal", "MA", (1, 4, 0), "chenal N-S",
          "MA:v", "MA", "MA", "MA:v", "MA", "MA"),
    T_hex("H043", "marais_passerelle", "MA", (1, 4, 1), "passerelle de bois",
          "MA:p", "MA", "MA", "MA:p", "MA", "MA"),
    T_hex("H044", "marais_cabane", "MA", (1, 4, 2), "cabane sur pilotis",
          "MA", "MA", "MA", "MA", "MA", "MA"),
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
    T_hex("H081", "underdark_caverne", "UD", (1, 7, 2), "caverne sombre",
          "UD", "UD", "UD", "UD", "UD", "UD"),
    T_hex("H082", "underdark_champignons", "UD", (1, 7, 3), "champignons lumineux",
          "UD", "UD", "UD", "UD", "UD", "UD"),
    T_hex("H083", "underdark_cristaux", "UD", (1, 7, 4), "cristaux brillants",
          "UD", "UD", "UD", "UD", "UD", "UD"),
    T_hex("H084", "underdark_magma", "UD", (1, 7, 5), "lac de magma",
          "UD", "UD", "UD", "UD", "UD", "UD"),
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
# CORRECTIF v2.9.11 : variantes d'orientation ajoutées AU CATALOGUE (IDs H2xx)
# ---------------------------------------------------------------------------
# Patterns de base (indices d'arêtes). La rotation de chaque pattern couvre
# toutes les orientations équivalentes (paint_path teste les 6 rotations).
_ORIENT_PATTERNS = {
    1: (0,),        # extrémité : 1 arête
    2: (0, 1),      # courbe adjacente : 60°
    3: (0, 2),      # courbe skip-one : 120° (ABSENT du catalogue manuel)
    4: (0, 3),      # traversée droite : 180°
}

def build_catalog_traversal_variants():
    """
    Génère, pour chaque (fam, trav), les 4 tuiles de base (patterns 1/60/120/180)
    avec IDs H2{code_biome}{code_trav}{orient}. Marquées auto=True (exclues de la
    génération de base, disponibles pour replace).
    """
    variants = []
    travs = ["r", "c", "v", "p", "u", "k"]
    for fam in TERRAINS:
        for trav in travs:
            for orient, pat in _ORIENT_PATTERNS.items():
                edges = []
                for i in range(6):
                    if i in pat:
                        edges.append(f"{_trav_terrain(trav, fam)}:{trav}")
                    else:
                        edges.append(fam)
                tid = f"H2{BIOME_CODES[fam]}{TRAV_CODES[trav]}{orient}"
                label = {1: "extrémité", 2: "courbe60", 3: "courbe120", 4: "droite180"}[orient]
                variants.append(T_hex(
                    tid, f"{fam}_{trav}_{label}", fam, (0, 0, 0),
                    f"variante {label} ({trav})",
                    *edges, auto=True))
    return variants

# On enrichit le catalogue statique avec les variantes d'orientation.
CATALOGUE_HEX.extend(build_catalog_traversal_variants())

# Index par famille pour un replace rapide.
CATALOGUE_BY_FAM = defaultdict(list)
for _t in CATALOGUE_HEX:
    CATALOGUE_BY_FAM[_t["fam"]].append(_t)

# ---------------------------------------------------------------------------
# Filet TRAV_INDEX (v2.9.9) — quasi inutile depuis v2.9.11, gardé en secours.
# ---------------------------------------------------------------------------
def _all_patterns():
    pats = []
    for i in range(6):
        pats.append((i,))
    for i in range(6):
        for j in range(i + 1, 6):
            pats.append((i, j))
    for i in range(6):
        for j in range(i + 1, 6):
            for k in range(j + 1, 6):
                pats.append((i, j, k))
    return pats

def build_traversal_tiles():
    idx = {}
    biomes = list(TERRAINS.keys())
    travs = ["r", "c", "v", "p", "u", "k"]
    patterns = _all_patterns()
    for fam in biomes:
        for trav in travs:
            for pat_idx, pat in enumerate(patterns):
                edges = []
                for i in range(6):
                    if i in pat:
                        edges.append(f"{_trav_terrain(trav, fam)}:{trav}")
                    else:
                        edges.append(fam)
                tid = f"T{BIOME_CODES[fam]}{TRAV_CODES[trav]}{pat_idx:02d}"
                tile = T_hex(tid, f"{fam}_{trav}_pat{pat_idx}", fam,
                             (0, 0, 0), "auto-traversal", *edges, auto=True)
                key = (fam, frozenset((i, trav) for i in pat))
                idx[key] = tile
    return idx

TRAV_INDEX = build_traversal_tiles()

# ---------------------------------------------------------------------------
# Topologie hexagonale FLAT-TOP "odd-q" (inchangé)
# ---------------------------------------------------------------------------
EDGE_OFFSETS = {
    0: [(0, -1), (1, -1), (1, 0), (0, 1), (-1, 0), (-1, -1)],
    1: [(0, -1), (1, 0), (1, 1), (0, 1), (-1, 1), (-1, 0)],
}
EDGE_ANGLE_DEG = [270, 330, 30, 90, 150, 210]

def get_neighbors_hex(x, y, w, h):
    offsets = EDGE_OFFSETS[x % 2]
    out = []
    for dx, dy in offsets:
        nx, ny = x + dx, y + dy
        if 0 <= nx < w and 0 <= ny < h:
            out.append((nx, ny))
    return out

def get_neighbor_cell(x, y, edge_idx, w, h):
    dx, dy = EDGE_OFFSETS[x % 2][edge_idx]
    nx, ny = x + dx, y + dy
    if 0 <= nx < w and 0 <= ny < h:
        return (nx, ny)
    return None

def get_edge_index(x, y, nx, ny):
    dx, dy = nx - x, ny - y
    for i, (ox, oy) in enumerate(EDGE_OFFSETS[x % 2]):
        if ox == dx and oy == dy:
            return i
    return -1

def get_opposite_edge(edge_idx):
    return (edge_idx + 3) % 6

class TimeoutHex(Exception):
    pass

MAX_RETRIES_HEX = 8
TIMEOUT_SEC = 30

def _weighted_sample_order(rng, mc):
    pool = list(mc)
    weights = [FAMILY_WEIGHT.get(v[0]["fam"], 1.0) for v in pool]
    order = []
    while pool:
        i = rng.choices(range(len(pool)), weights=weights, k=1)[0]
        order.append(pool.pop(i))
        weights.pop(i)
    return order

def generer_hex(w, h, seed=None, rotations=True, familles=None,
                max_retries=MAX_RETRIES_HEX, timeout=TIMEOUT_SEC,
                biome_map=None):
    # CORRECTIF v2.9.11 : la génération de base n'utilise JAMAIS les tuiles
    # auto (variantes H2xx / T*). Elles sont réservées au replace.
    pool = [t for t in CATALOGUE_HEX
            if not t.get("auto", False) and (not familles or t["fam"] in familles)]
    if not pool:
        raise SystemExit("Aucune tuile hexagonale dans les familles choisies.")

    # Quand une carte de biomes est fournie, on veut un "paysage nu" : on exclut
    # toute tuile portant une traversée (les traversées viennent de la Phase 3).
    if biome_map is not None:
        pool = [t for t in pool if not has_traversal(t["edges"])]

    variants = [(t, k, rot_edges_hex(t["edges"], k)) for t in pool
                for k in ([0, 1, 2, 3, 4, 5] if rotations else [0])]

    if biome_map is not None:
        allowed_fams = {f for row in biome_map for f in row if f}
        variants = [v for v in variants if v[0]["fam"] in allowed_fams]
        if not variants:
            raise SystemExit("Aucune tuile compatible avec la carte de biomes.")

    base_seed = seed if seed is not None else random.randrange(10 ** 6)
    last_err = None

    for attempt in range(max_retries):
        cur_seed = base_seed + attempt * 10007
        rng = random.Random(cur_seed)
        grid = [[None] * w for _ in range(h)]
        libres = [(x, y) for y in range(h) for x in range(w)]
        start_time = time.time()

        def candidats(x, y):
            target = biome_map[y][x] if biome_map is not None else None
            out = []
            for v in variants:
                t = v[0]
                if target is not None:
                    if t["fam"] != target:
                        continue
                    if has_traversal(v[2]):
                        continue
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
            for ch in _weighted_sample_order(rng, mc):
                grid[y][x] = ch
                if bt():
                    return True
                grid[y][x] = None
            libres.insert(meil, (x, y))
            return False

        try:
            if bt():
                elapsed = time.time() - start_time
                print(f"[generer_hex] OK {w}×{h} seed={cur_seed} temps={elapsed:.1f}s "
                      f"biome={'oui' if biome_map else 'non'}")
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
# Peinture d'arêtes (continuité garantie)
# ---------------------------------------------------------------------------
def _set_edge_trav(grid, x, y, edge_idx, trav):
    t, k, e = grid[y][x]
    terr, _ = e[edge_idx]
    new_terr = _trav_terrain(trav, terr)
    new_e = list(e)
    new_e[edge_idx] = (new_terr, trav)
    grid[y][x] = (t, k, tuple(new_e))

def paint_path(grid, path, trav, w, h, protect=None, skip_fams=None):
    skip_fams = skip_fams or set()
    painted = 0
    n = len(path)
    for i, (x, y) in enumerate(path):
        fam = grid[y][x][0]["fam"]
        if fam in skip_fams:
            continue
        edges_to_set = []
        if i > 0:
            px, py = path[i - 1]
            e = get_edge_index(x, y, px, py)
            if e >= 0:
                edges_to_set.append(e)
        if i < n - 1:
            nx, ny = path[i + 1]
            e = get_edge_index(x, y, nx, ny)
            if e >= 0:
                edges_to_set.append(e)
        for e in edges_to_set:
            t, k, ed = grid[y][x]
            terr, cur = ed[e]
            if protect and cur in protect:
                continue
            if cur == trav:
                continue
            _set_edge_trav(grid, x, y, e, trav)
            painted += 1
    return painted

# ---------------------------------------------------------------------------
# Phase 3 — rivières, routes, features
# ---------------------------------------------------------------------------
def add_rivers(grid, elev_map, seed, num_rivers=5):
    h = len(grid); w = len(grid[0])
    rng = random.Random(seed + 1000)

    sources = []
    for y in range(h):
        for x in range(w):
            if elev_map[y][x] > 0.60 and grid[y][x][0]["fam"] == "MO":
                sources.append((x, y, elev_map[y][x]))

    if not sources:
        print("[rivers] aucune source trouvée")
        return

    print(f"[rivers] {len(sources)} sources trouvées")
    sources.sort(key=lambda s: s[2], reverse=True)
    rng.shuffle(sources[:num_rivers * 3])

    rivers_completed = 0
    total_painted = 0

    for sx, sy, _ in sources[:num_rivers]:
        path = [(sx, sy)]
        cx, cy = sx, sy
        visited = {(sx, sy)}
        reached_sea = False

        for _step in range(150):
            best_neighbor = None
            best_elev = elev_map[cy][cx]
            for nx, ny in get_neighbors_hex(cx, cy, w, h):
                if (nx, ny) in visited:
                    continue
                if elev_map[ny][nx] < best_elev + 0.05:
                    if best_neighbor is None:
                        best_neighbor = (nx, ny)
                        best_elev = elev_map[ny][nx]
                    else:
                        bn_x, bn_y = best_neighbor
                        if elev_map[ny][nx] < elev_map[bn_y][bn_x]:
                            best_neighbor = (nx, ny)
                            best_elev = elev_map[ny][nx]
            if best_neighbor is None:
                break
            nx, ny = best_neighbor
            path.append((nx, ny))
            visited.add((nx, ny))
            if grid[ny][nx][0]["fam"] == "EA":
                reached_sea = True
                break
            cx, cy = nx, ny

        if reached_sea:
            rivers_completed += 1
        if len(path) >= 2:
            total_painted += paint_path(grid, path, "v", w, h)

    print(f"[rivers] {rivers_completed}/{num_rivers} rivières complètes, "
          f"{total_painted} arêtes peintes")

def add_routes(grid, seed, num_routes=5):
    h = len(grid); w = len(grid[0])
    rng = random.Random(seed + 2000)

    pois = []
    for y in range(h):
        for x in range(w):
            fam = grid[y][x][0]["fam"]
            if fam in ["VI", "CD", "PL", "FO"] and rng.random() < 0.15:
                pois.append((x, y))

    if len(pois) < 2:
        print("[routes] pas assez de points d'intérêt")
        return

    rng.shuffle(pois)
    total_painted = 0

    for i in range(min(num_routes, len(pois) - 1)):
        cx, cy = pois[i]
        ex, ey = pois[i + 1]
        path = []
        steps = max(abs(ex - cx), abs(ey - cy)) * 2
        for _step in range(steps + 1):
            path.append((cx, cy))
            if cx == ex and cy == ey:
                break
            dx = ex - cx
            dy = ey - cy
            if abs(dx) > abs(dy):
                cx += 1 if dx > 0 else -1
            else:
                cy += 1 if dy > 0 else -1
            if rng.random() < 0.3:
                neighbors = get_neighbors_hex(cx, cy, w, h)
                if neighbors:
                    cx, cy = rng.choice(neighbors)
            if not (0 <= cx < w and 0 <= cy < h):
                break

        if len(path) >= 2:
            total_painted += paint_path(grid, path, "c", w, h,
                                        protect={"v"}, skip_fams={"EA"})

    print(f"[routes] {total_painted} arêtes peintes")

def add_features(grid, seed, num_features=10):
    h = len(grid); w = len(grid[0])
    rng = random.Random(seed + 3000)
    feature_fams = ["UD", "DN", "VI", "CD"]
    features_placed = 0
    for _ in range(num_features):
        for _ in range(100):
            x = rng.randint(0, w - 1)
            y = rng.randint(0, h - 1)
            if grid[y][x][0]["fam"] not in ["EA", "MO"]:
                break
        feature_fam = rng.choice(feature_fams)
        feature_tiles = [t for t in CATALOGUE_HEX
                         if t["fam"] == feature_fam and not t.get("auto", False)]
        if not feature_tiles:
            continue
        compatible = [t for t in feature_tiles
                     if all(compat_hex(t["edges"][get_edge_index(x, y, nx, ny)],
                                      grid[ny][nx][2][get_opposite_edge(get_edge_index(x, y, nx, ny))])
                            for nx, ny in get_neighbors_hex(x, y, w, h)
                            if grid[ny][nx] is not None)]
        if compatible:
            chosen = rng.choice(compatible)
            grid[y][x] = (chosen, 0, chosen["edges"])
            features_placed += 1
    print(f"[features] {features_placed} features ajoutées")

# ---------------------------------------------------------------------------
# CORRECTIF v2.9.12 : helper de classification + log détaillé des fallbacks
# ---------------------------------------------------------------------------
def _classify_orientation(edge_indices):
    """
    Classifie l'orientation d'un pattern d'arêtes :
    - 1 arête : "extrémité"
    - 2 arêtes : "adjacente" (60°), "skip-one" (120°), "opposée" (180°)
    - 3 arêtes : "carrefour"
    - 4+ arêtes : "complexe"
    """
    n = len(edge_indices)
    if n == 1:
        return "extrémité (1 voie)"
    elif n == 2:
        diff = (edge_indices[1] - edge_indices[0]) % 6
        if diff == 1 or diff == 5:
            return "adjacente (60°)"
        elif diff == 2 or diff == 4:
            return "skip-one (120°)"
        elif diff == 3:
            return "opposée (180°)"
    elif n == 3:
        return "carrefour (3 voies)"
    else:
        return f"complexe ({n} voies)"

def replace_tiles_with_traversals(grid, elev_map, seed):
    """
    Pour chaque case portant des traversées (1 trav homogène) :
    1. Match dans CATALOGUE_HEX (designées H0xx/H1xx + variantes H2xx) via les
       6 rotations -> IDs H* lisibles.
    2. Filet : TRAV_INDEX (T*) si rien ne matche.
    3. LOG DÉTAILLÉ des fallbacks pour diagnostic (v2.9.12).
    """
    h = len(grid); w = len(grid[0])
    design = 0
    variant = 0
    fallback = 0
    fallback_details = []

    for y in range(h):
        for x in range(w):
            t, k, e = grid[y][x]
            fam = t["fam"]

            pattern = frozenset((i, trav) for i, (_terr, trav) in enumerate(e) if trav)
            if not pattern:
                continue

            travs = {trav for (_i, trav) in pattern}
            if len(travs) != 1:
                continue  # cellule mixte (ex: pont v+c) : on laisse peinte

            found = False
            for tile in CATALOGUE_BY_FAM.get(fam, ()):
                for rot in range(6):
                    r = rot_edges_hex(tile["edges"], rot)
                    if all(r[i][1] == e[i][1] for i in range(6)):
                        grid[y][x] = (tile, rot, tuple(r))
                        if tile["id"].startswith("H2"):
                            variant += 1
                        else:
                            design += 1
                        found = True
                        break
                if found:
                    break
            if found:
                continue

            # FALLBACK : log détaillé (v2.9.12)
            tile = TRAV_INDEX.get((fam, pattern))
            if tile is not None:
                grid[y][x] = (tile, 0, tile["edges"])
                fallback += 1
                # Extraire les indices d'arêtes du pattern
                edge_indices = sorted([i for i, trav in pattern])
                fallback_details.append({
                    "pos": (x, y),
                    "fam": fam,
                    "trav": list(travs)[0],
                    "edge_indices": edge_indices,
                    "nb_edges": len(edge_indices),
                    "orient": _classify_orientation(edge_indices),
                    "tile_id": tile["id"]
                })

    print(f"[replace] {design + variant + fallback} tuiles "
          f"(designées: {design}, variantes: {variant}, fallback: {fallback})")

    # CORRECTIF v2.9.12 : log détaillé des fallbacks
    if fallback_details:
        print(f"[replace] DÉTAILS DES {len(fallback_details)} FALLBACKS :")
        for fb in fallback_details:
            print(f"  - Position ({fb['pos'][0]},{fb['pos'][1]}) : "
                  f"biome={fb['fam']}, trav={fb['trav']}, "
                  f"arêtes={fb['edge_indices']}, "
                  f"orientation={fb['orient']}, "
                  f"tile={fb['tile_id']}")
    else:
        print(f"[replace] Aucun fallback — catalogue couvre 100% des patterns")

def add_smart_features(grid, elev_map, seed, num_features=30):
    h = len(grid); w = len(grid[0])
    rng = random.Random(seed + 5000)

    river_cells = set()
    for y in range(h):
        for x in range(w):
            t, k, e = grid[y][x]
            if any(trav == "v" for (_, trav) in e):
                river_cells.add((x, y))

    features_placed = 0
    for _ in range(num_features):
        feature_type = rng.choice(["village", "donjon", "cite", "marais", "underdark"])
        for _ in range(200):
            x = rng.randint(0, w - 1)
            y = rng.randint(0, h - 1)
            t, k, e = grid[y][x]
            fam = t["fam"]
            if feature_type == "village" and fam in ["PL", "FO"] and (x, y) in river_cells:
                break
            elif feature_type == "donjon" and fam in ["MO", "FO"] and elev_map[y][x] > 0.50:
                break
            elif feature_type == "cite" and fam == "DE":
                break
            elif feature_type == "marais" and fam in ["PL", "FO"] and elev_map[y][x] < 0.40:
                break
            elif feature_type == "underdark" and fam == "MO" and elev_map[y][x] > 0.65:
                break
        else:
            continue

        feature_fam = {"village": "VI", "donjon": "DN", "cite": "CD",
                       "marais": "MA", "underdark": "UD"}[feature_type]
        feature_tiles = [t for t in CATALOGUE_HEX
                         if t["fam"] == feature_fam and not t.get("auto", False)]
        if not feature_tiles:
            continue
        compatible = [t for t in feature_tiles
                     if all(compat_hex(t["edges"][get_edge_index(x, y, nx, ny)],
                                      grid[ny][nx][2][get_opposite_edge(get_edge_index(x, y, nx, ny))])
                            for nx, ny in get_neighbors_hex(x, y, w, h)
                            if grid[ny][nx] is not None)]
        if compatible:
            chosen = rng.choice(compatible)
            grid[y][x] = (chosen, 0, chosen["edges"])
            features_placed += 1

    print(f"[features] {features_placed} features intelligentes ajoutées")

# ---------------------------------------------------------------------------
# Rendus hexagonaux (Pillow) — FLAT-TOP avec raccords vérifiés (inchangé)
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
    angle_rad = math.pi / 180 * (60 * i)
    return (cx + r * math.cos(angle_rad), cy + r * math.sin(angle_rad))

def _center_hex(x, y, r):
    cx = MARGE_HEX + r + x * 1.5 * r
    cy = MARGE_HEX + (math.sqrt(3) * r) / 2 + y * math.sqrt(3) * r + (math.sqrt(3) * r / 2 if x % 2 else 0)
    return cx, cy

def rendu_schema_hex(grid, cell=72):
    h = len(grid); w = len(grid[0])
    r = cell // 2
    apothem = r * math.sqrt(3) / 2

    img_w = int(MARGE_HEX * 2 + r * (1.5 * w + 0.5))
    img_h = int(MARGE_HEX * 2 + math.sqrt(3) * r * (h + 0.5))
    img = Image.new("RGB", (img_w, img_h), (250, 247, 238))
    d = ImageDraw.Draw(img)

    for y in range(h):
        for x in range(w):
            t, k, e = grid[y][x]
            cx, cy = _center_hex(x, y, r)
            pts = [hex_corner(cx, cy, r - 2, i) for i in range(6)]
            d.polygon(pts, fill=FAM_COLORS[t["fam"]], outline=(60, 60, 60))

    for y in range(h):
        for x in range(w):
            t, k, e = grid[y][x]
            cx, cy = _center_hex(x, y, r)
            for edge_idx, (terr, trav) in enumerate(e):
                if not trav:
                    continue
                nb = get_neighbor_cell(x, y, edge_idx, w, h)
                if nb is None:
                    continue
                nx, ny = nb
                opp_idx = get_opposite_edge(edge_idx)
                nterr, ntrav = grid[ny][nx][2][opp_idx]
                if ntrav != trav:
                    continue
                ang = math.pi / 180 * EDGE_ANGLE_DEG[edge_idx]
                bx = cx + apothem * math.cos(ang)
                by = cy + apothem * math.sin(ang)
                d.line([(cx, cy), (bx, by)], fill=CROSS_COL[trav], width=CROSS_WID[trav])

    for y in range(h):
        for x in range(w):
            t, k, e = grid[y][x]
            cx, cy = _center_hex(x, y, r)
            d.text((cx - 12, cy - 8), t["id"], fill=(30, 30, 30))
            if k:
                d.text((cx - 8, cy + 6), f"r{k}", fill=(30, 30, 30))

    return img

def count_biomes(grid):
    c = Counter(grid[y][x][0]["fam"] for y in range(len(grid)) for x in range(len(grid[0])))
    return dict(c.most_common())

def count_unique_tiles(grid):
    c = Counter(grid[y][x][0]["id"] for y in range(len(grid)) for x in range(len(grid[0])))
    return dict(c.most_common())

# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------
if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="Générateur hexagonal (Phase 3 v2.9.12 : log fallbacks)")
    ap.add_argument("--w", type=int, default=8)
    ap.add_argument("--h", type=int, default=6)
    ap.add_argument("--seed", type=int, default=None)
    ap.add_argument("--cell", type=int, default=72)
    ap.add_argument("--out", default="carte_hex.png")
    ap.add_argument("--familles", default=None, help="ex : PL,FO,DE,MO,MA,EA,TU,JU,CD")
    ap.add_argument("--timeout", type=int, default=30, help="timeout en secondes par tentative")
    ap.add_argument("--no-biome", action="store_true", help="désactive la carte de biomes")
    ap.add_argument("--sea", type=float, default=0.30, help="niveau de mer (0-1)")
    ap.add_argument("--scale", type=float, default=6.0, help="échelle du bruit")
    ap.add_argument("--no-rivers", action="store_true", help="désactive les rivières")
    ap.add_argument("--no-routes", action="store_true", help="désactive les routes")
    ap.add_argument("--no-features", action="store_true", help="désactive les features")
    ap.add_argument("--no-replace", action="store_true", help="désactive le remplacement de tuiles")
    ap.add_argument("--num-rivers", type=int, default=5, help="nombre de rivières")
    ap.add_argument("--num-routes", type=int, default=5, help="nombre de routes")
    ap.add_argument("--num-features", type=int, default=30, help="nombre de features intelligentes")
    a = ap.parse_args()

    if Image is None:
        sys.exit("Pillow requis : pip install pillow")

    seed = a.seed if a.seed is not None else random.randrange(10 ** 6)
    fam = a.familles.split(",") if a.familles else None

    biome_map = None
    elev_map = None
    if not a.no_biome:
        biome_map, elev_map = make_biome_map(a.w, a.h, seed, sea_level=a.sea, scale=a.scale)
        print(f"[biome] carte générée (sea={a.sea}, scale={a.scale})")

    grid = generer_hex(a.w, a.h, seed=seed, familles=fam,
                       timeout=a.timeout, biome_map=biome_map)

    if not a.no_rivers and elev_map is not None:
        add_rivers(grid, elev_map, seed, num_rivers=a.num_rivers)

    if not a.no_routes:
        add_routes(grid, seed, num_routes=a.num_routes)

    if not a.no_replace and elev_map is not None:
        replace_tiles_with_traversals(grid, elev_map, seed)

    if not a.no_features and elev_map is not None:
        add_smart_features(grid, elev_map, seed, num_features=a.num_features)
    elif not a.no_features:
        add_features(grid, seed, num_features=a.num_features)

    img = rendu_schema_hex(grid, cell=a.cell)
    img.save(a.out)
    print(f"seed={seed}  PNG={a.out}  ({len(grid[0])}×{len(grid)} hex)")
    print(f"[biome] distribution = {count_biomes(grid)}")
    print(f"[tiles] {len(count_unique_tiles(grid))} tuiles uniques utilisées "
          f"(catalogue total: {len(CATALOGUE_HEX)})")
