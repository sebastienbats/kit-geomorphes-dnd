#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""KIT GÉOMORPHES D&D — MODULE HEXAGONAL (Phase 4A-Préparation v2.9.30)
Génération hexagonale avancée avec :
  - Phase 1 : Catalogue hexagonal flat-top + timeout (v2.5-v2.6)
  - Phase 2 : Carte de biomes préallable Whittaker + élévation (v2.7-v2.8)
  - Phase 3 : Post-processing (rivières, routes, features) (v2.9)
  - v2.9.5 : CONTINUITÉ GARANTIE par peinture d'arêtes (paint_path).
  - v2.9.6 : Routes n'empruntent plus la mer (skip_fams).
  - v2.9.7 : Remplacement de tuiles + features intelligentes.
  - v2.9.8 : Terrain de traversée (:v->EA) + rotations dans replace.
  - v2.9.9 : GÉNÉRATION DYNAMIQUE TRAV_INDEX (toutes orientations).
  - v2.9.10 : IDs lisibles + priorité catalogue statique.
  - v2.9.11 : CATALOGUE ENRICHI (patterns 1/60/120/180 -> IDs H2xx).
  - v2.9.12 : LOG DÉTAILLÉ des fallbacks (diagnostic).
  - v2.9.13 : CARREFOURS 3 VOIES (patterns 5/6/7/8) -> fallback 0.
  - v2.9.14 : AMÉLIORATIONS VISUELLES & DIVERSITÉ (gap, WATER_BLUE, quotas).
  - v2.9.15 : PARAMÈTRES AVANCÉS (Astropulse) + IMAGES + LACS.
  - v2.9.16 : Normalisation élévation + VARIANTS_BY_FAM + timeout adaptatif.
  - v2.9.17 : BACKTRACKING ITÉRATIF (pile explicite) + add_rivers fallback plateau.
  - v2.9.18 : Mode fast (>1000 cases) + timeout adaptatif + log de progression.
  - v2.9.19 : Tactique fixée à 20×20 + quotas proportionnés.
  - v2.9.20 : Tactique paramètres réalistes + biome_dominant optionnel.
  - v2.9.21 : COHÉRENCE CLIMATIQUE (temp_range) + RIVIÈRES GARANTIES (BFS).
  - v2.9.22 : HÉRITAGE AUTOMATIQUE du biome dominant depuis l'échelle parente.
  - v2.9.23 : RIVIÈRES 100% GARANTIES (sources collines + max_len=300).
  - v2.9.24 : BFS SANS CONTRAINTE D'ÉVITEMENT => rivières 2/2 garanties.
  - v2.9.25 : RÉCONCILIATION BIOME ↔ ÉLÉVATION
  - v2.9.26 : HÉRITAGE TOPOGRAPHIQUE NIVEAU 2 (mix 85/15)
  - v2.9.27 : DOUBLE RÉCONCILIATION
  - v2.9.28 : OCÉAN CÔTIER (Option C) + LISERÉ FRACTAL
  - v2.9.29 : FIX FALLOFF APRÈS NORMALISATION
  - v2.9.30 (NOUVEAU) : FIX _border_distance POUR GRILLE IMPAIRE
    * max_dist = (min(w,h) - 1) / 2.0 au lieu de min(w,h) / 2.0
    * Le centre exact d'une grille impaire (ex: 11x11) a maintenant distance = 1.0
    * Les tests de distance aux bords passent à 100%

CORRECTIFS v2.9.30 :
  * _border_distance() : max_dist = (min(w,h) - 1) / 2.0
  * Centre exact grille impaire (5,5) dans 11x11 → distance = 1.0 ✅
  * Centre grille paire (5,5) dans 10x10 → distance = 0.889 (au lieu de 0.8)
"""
import random, argparse, os, sys, math, time
from collections import Counter, defaultdict, deque
from pathlib import Path

try:
    sys.setrecursionlimit(10000)
except Exception:
    pass

# ---------------------------------------------------------------------------
# Configuration avancée (paramètres Astropulse)
# ---------------------------------------------------------------------------
class HexMapConfig:
    def __init__(self):
        self.sea_level = 0.30
        self.continental_scale = 6.0
        self.continental_octaves = 4
        self.mountain_level = 0.62
        self.peaks_strength = 0.15
        self.ridge_strength = 0.10
        self.hill_level = 0.50
        self.temp_scale = 8.0
        self.temp_octaves = 3
        self.humid_scale = 8.0
        self.humid_octaves = 4
        self.hot_temp = 0.60
        self.cold_temp = 0.25
        self.snow_temp = 0.15
        self.temp_range = (0.0, 1.0)
        self.forest_threshold = 0.50
        self.jungle_threshold = 0.70
        self.desert_threshold = 0.20
        self.swamp_threshold = 0.80
        self.wheat_threshold = 0.40
        self.dunes_threshold = 0.15
        self.river_count = 5
        self.river_max_len = 300
        self.lake_strength = 0.05
        self.lake_min_coast_dist = 3
        self.use_images = False
        self.tile_dir = None
        self.cell_size = 72
        self.gap = 0
        self.seed = 42
        self.w = 20
        self.h = 14
        self.num_features = 40
        self.num_routes = 5
        # NOUVEAU v2.9.28 : Océan côtier
        self.ocean_border_strength = 0.0      # Continent : 0.45, Enfants : 0.0
        self.coastal_fringe_strength = 0.0    # Enfants : 0.15, Tactique : 0.12
        self.coastal_noise_seed_offset = 999  # Seed du bruit côtier

# ---------------------------------------------------------------------------
# RÉCONCILIATION BIOME ↔ ÉLÉVATION (v2.9.25 + v2.9.27)
# ---------------------------------------------------------------------------
BIOME_ELEV_RANGE = {
    "EA": (0.00, 0.12),
    "MA": (0.10, 0.28),
    "DE": (0.15, 0.30),
    "PL": (0.22, 0.42),
    "VI": (0.22, 0.42),
    "CD": (0.22, 0.42),
    "FO": (0.32, 0.58),
    "JU": (0.28, 0.48),
    "TU": (0.55, 0.82),
    "MO": (0.62, 1.00),
    "DN": (0.50, 0.90),
    "UD": (0.45, 0.85),
}

def _reconcile_elevation_with_biome(biome_map, elev_map):
    """
    Recalcule elev_map pour qu'elle soit cohérente avec biome_map.
    Préserve la variation locale (bruit) mais la recale dans la plage
    d'altitude du biome :  new = lo + elev * (hi - lo)
    """
    h = len(biome_map)
    w = len(biome_map[0]) if h > 0 else 0
    is_np = hasattr(elev_map, "tolist")
    data = elev_map.tolist() if is_np else [list(r) for r in elev_map]
    for y in range(h):
        for x in range(w):
            fam = biome_map[y][x]
            lo, hi = BIOME_ELEV_RANGE.get(fam, (0.30, 0.60))
            e = data[y][x]
            data[y][x] = round(lo + e * (hi - lo), 4)
    if is_np:
        try:
            import numpy as np
            return np.array(data)
        except Exception:
            pass
    return data

def _reconcile_elevation_with_grid(grid, elev_map):
    """
    NOUVEAU v2.9.27 : Réconciliation sur la grille FINALE.
    Extrait le biome réel de chaque tuile (après generer_hex + replace)
    et recale l'élévation en conséquence.
    Garantit la cohérence même si les biomes ont changé pendant la génération.
    """
    h = len(grid)
    w = len(grid[0]) if h > 0 else 0
    is_np = hasattr(elev_map, "tolist")
    data = elev_map.tolist() if is_np else [list(r) for r in elev_map]
    for y in range(h):
        for x in range(w):
            tile = grid[y][x]
            if not isinstance(tile, (list, tuple)) or len(tile) < 1:
                continue
            fam = tile[0].get("fam", "PL") if isinstance(tile[0], dict) else "PL"
            lo, hi = BIOME_ELEV_RANGE.get(fam, (0.30, 0.60))
            e = data[y][x]
            data[y][x] = round(lo + e * (hi - lo), 4)
    if is_np:
        try:
            import numpy as np
            return np.array(data)
        except Exception:
            pass
    return data

# ---------------------------------------------------------------------------
# HÉRITAGE TOPOGRAPHIQUE NIVEAU 2 (v2.9.26)
# ---------------------------------------------------------------------------

def _upsample_elev(src, dst_w, dst_h):
    """
    Upsample bilinéaire d'une elev_map src → taille (dst_w, dst_h).
    Préserve la topographie parente tout en adaptant à la résolution enfant.
    """
    src_h = len(src)
    src_w = len(src[0])
    dst = [[0.0] * dst_w for _ in range(dst_h)]
    for y in range(dst_h):
        for x in range(dst_w):
            sx = x * (src_w - 1) / max(1, dst_w - 1)
            sy = y * (src_h - 1) / max(1, dst_h - 1)
            x0, y0 = int(sx), int(sy)
            x1 = min(x0 + 1, src_w - 1)
            y1 = min(y0 + 1, src_h - 1)
            fx, fy = sx - x0, sy - y0
            v00 = src[y0][x0]
            v10 = src[y0][x1]
            v01 = src[y1][x0]
            v11 = src[y1][x1]
            dst[y][x] = (v00 * (1-fx) * (1-fy) +
                         v10 * fx * (1-fy) +
                         v01 * (1-fx) * fy +
                         v11 * fx * fy)
    return dst

def compute_biome_from_elev(elev_map, config):
    """
    Calcule un biome_map à partir d'une elev_map existante
    (sans recalculer le bruit d'élévation).
    Utilise Whittaker avec température/humidité simulées.
    """
    h = len(elev_map)
    w = len(elev_map[0])
    biome_map = [[None] * w for _ in range(h)]
    for y in range(h):
        for x in range(w):
            e = elev_map[y][x]
            if e < config.sea_level:
                biome_map[y][x] = "EA"
                continue
            # Température simulée : gradient latitudinal (plus chaud au centre)
            t = 0.5 + 0.3 * math.sin(math.pi * y / max(1, h-1))
            # Humidité simulée : plus humide près de l'eau (altitude basse)
            hu = 0.5 + 0.2 * (1 - abs(e - 0.5) * 2)
            biome_map[y][x] = _whittaker_advanced(t, hu, e, config)
    return biome_map

def _choose_roi(grid, realm=None, region_id=None):
    """
    Choisit une ROI (x, y) dans la grille.
    Si region_id est fourni, centre sur cette région.
    Sinon, centre géographique.
    """
    h = len(grid)
    w = len(grid[0])
    if region_id is not None and realm is not None:
        sx, sy, n = 0, 0, 0
        for y in range(h):
            for x in range(w):
                if realm[y][x] == region_id:
                    sx += x; sy += y; n += 1
        if n > 0:
            return sx // n, sy // n
    return w // 2, h // 2

# ---------------------------------------------------------------------------
# OCÉAN CÔTIER (v2.9.28 + FIX v2.9.29 + FIX v2.9.30)
# ---------------------------------------------------------------------------

def _border_distance(x, y, w, h):
    """
    Distance normalisée [0,1] au bord le plus proche.
    0 = sur le bord, 1 = au centre géométrique exact (grille impaire).
    
    FIX v2.9.30 : utilise (min(w,h) - 1) / 2.0 comme max_dist
    pour que le centre exact d'une grille impaire ait distance = 1.0.
    
    Exemples :
      - Grille 11x11, centre (5,5) : dist=5, max_dist=5.0 → 1.0 ✅
      - Grille 10x10, centre (5,5) : dist=4, max_dist=4.5 → 0.889
      - Grille 10x10, bord (0,5) : dist=0, max_dist=4.5 → 0.0 ✅
    """
    max_dist = (min(w, h) - 1) / 2.0
    dist = min(x, y, w - 1 - x, h - 1 - y)
    return dist / max_dist if max_dist > 0 else 0.0

def _coastal_falloff(x, y, w, h, strength, seed, scale=3.0):
    """
    Option C : falloff côtier avec bruit de distance.
    Retourne un facteur [0, 0.6] à soustraire de l'élévation.
    - strength=0 → pas d'effet
    - strength=0.4 → côtes naturelles découpées
    - strength=0.6 → île bien délimitée
    """
    if strength <= 0:
        return 0.0
    dist_norm = _border_distance(x, y, w, h)
    # Bruit côtier : variations de ±20% de la distance effective
    noise = fbm(x, y, seed, scale=scale, octaves=2) * 0.20
    effective_dist = max(0.0, dist_norm + noise)
    falloff = max(0.0, 1.0 - effective_dist / max(0.01, strength))
    return falloff * 0.60  # abaisse jusqu'à -0.6 près des bords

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
# Bruit de valeur + carte de biomes AVANCÉE (normalisation + temp_range)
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

def _normalize_grid(raw):
    h = len(raw); w = len(raw[0])
    mn = min(raw[y][x] for y in range(h) for x in range(w))
    mx = max(raw[y][x] for y in range(h) for x in range(w))
    rng = (mx - mn) or 1.0
    return [[(raw[y][x] - mn) / rng for x in range(w)] for y in range(h)]

def _remap_grid(raw, lo, hi):
    if (lo, hi) == (0.0, 1.0):
        return raw
    return [[lo + t * (hi - lo) for t in row] for row in raw]

def _whittaker_advanced(t, h, elev, config):
    if elev > config.mountain_level:
        return "MO"
    if t < config.cold_temp:
        return "TU" if h < 0.55 else "FO"
    if t < config.hot_temp:
        if h < config.desert_threshold: return "DE"
        if h < config.wheat_threshold: return "PL"
        if h < config.forest_threshold: return "FO"
        if h < config.swamp_threshold: return "MA"
        return "FO"
    if h < config.dunes_threshold: return "DE"
    if h < config.desert_threshold: return "CD"
    if h < config.wheat_threshold: return "PL"
    if h < config.jungle_threshold: return "JU"
    return "MA"

def make_biome_map_advanced(w, h, config):
    raw_elev = [[0.0] * w for _ in range(h)]
    raw_temp = [[0.0] * w for _ in range(h)]
    raw_hum = [[0.0] * w for _ in range(h)]

    for y in range(h):
        for x in range(w):
            continental = fbm(x, y, config.seed + 101,
                              scale=config.continental_scale,
                              octaves=config.continental_octaves)
            mountains = fbm(x, y, config.seed + 102, scale=2.0, octaves=2) * config.peaks_strength
            ridges = fbm(x, y, config.seed + 103, scale=3.0, octaves=2) * config.ridge_strength
            hills = fbm(x, y, config.seed + 104, scale=4.0, octaves=2) * 0.05
            raw_elev[y][x] = continental + mountains + ridges + hills

            raw_temp[y][x] = (y / max(1, h - 1)) * 0.70 + 0.30 * fbm(
                x, y, config.seed + 202, scale=config.temp_scale, octaves=config.temp_octaves)
            raw_hum[y][x] = fbm(x, y, config.seed + 303,
                                scale=config.humid_scale, octaves=config.humid_octaves)

    # Normalisation D'ABORD (pour préserver la distribution globale)
    elev_map = _normalize_grid(raw_elev)
    temp_map = _normalize_grid(raw_temp)
    humid_map = _normalize_grid(raw_hum)

    # NOUVEAU v2.9.28 + FIX v2.9.29 : Océan côtier (Option C) + Liseré fractal
    # Appliqué APRÈS _normalize_grid pour que le falloff affecte UNIQUEMENT
    # les bords sans être redistribué par la normalisation.
    # max(0.0, ...) garantit que l'élévation ne devient jamais négative.
    ocean_strength = getattr(config, 'ocean_border_strength', 0.0)
    coastal_fringe = getattr(config, 'coastal_fringe_strength', 0.0)
    noise_seed = config.seed + getattr(config, 'coastal_noise_seed_offset', 999)

    # Priorité : ocean_border_strength > coastal_fringe_strength
    effective_strength = max(ocean_strength, coastal_fringe)

    if effective_strength > 0:
        print(f"[biome] Application falloff côtier (strength={effective_strength:.2f})")
        for y in range(h):
            for x in range(w):
                falloff = _coastal_falloff(x, y, w, h, effective_strength, noise_seed)
                elev_map[y][x] = max(0.0, elev_map[y][x] - falloff)

    temp_map = _remap_grid(temp_map, config.temp_range[0], config.temp_range[1])

    target = [[None] * w for _ in range(h)]
    for y in range(h):
        for x in range(w):
            elev = elev_map[y][x]
            if elev < config.sea_level:
                target[y][x] = "EA"
                continue
            t = temp_map[y][x]
            hu = humid_map[y][x]
            if elev > 0.85:
                hu = min(1.0, hu + 0.10)
            target[y][x] = _whittaker_advanced(t, hu, elev, config)
    return target, elev_map, temp_map, humid_map

def make_biome_map(w, h, seed, sea_level=0.30, scale=6.0):
    config = HexMapConfig()
    config.seed = seed
    config.sea_level = sea_level
    config.continental_scale = scale
    target, elev_map, _, _ = make_biome_map_advanced(w, h, config)
    return target, elev_map

# ---------------------------------------------------------------------------
# Calcul du biome dominant (v2.9.22)
# ---------------------------------------------------------------------------
def calculer_biome_dominant(grid, exclure=None):
    if exclure is None:
        exclure = {"EA"}
    counts = Counter()
    for row in grid:
        for cell in row:
            if cell is None:
                continue
            t = cell[0]
            fam = t["fam"]
            if fam not in exclure:
                counts[fam] += 1
    if not counts:
        return None
    return counts.most_common(1)[0][0]

# ---------------------------------------------------------------------------
# Lacs
# ---------------------------------------------------------------------------
def generate_lakes(grid, elev_map, config):
    h = len(grid); w = len(grid[0])
    rng = random.Random(config.seed + 4000)
    depressions = []
    for y in range(h):
        for x in range(w):
            if config.sea_level < elev_map[y][x] < config.sea_level + config.lake_strength:
                coast_dist = min(x, w - x, y, h - y)
                if coast_dist >= config.lake_min_coast_dist and grid[y][x][0]["fam"] != "EA":
                    depressions.append((x, y, elev_map[y][x]))
    if not depressions:
        print("[lakes] aucune dépression trouvée")
        return 0
    depressions.sort(key=lambda d: d[2])
    num_lakes = max(1, len(depressions) // 10)
    lake_tiles = [t for t in CATALOGUE_HEX
                  if t["fam"] == "EA" and not has_traversal(t["edges"]) and not t.get("auto", False)]
    lakes_placed = 0
    for x, y, elev in depressions[:num_lakes * 3]:
        if lakes_placed >= num_lakes:
            break
        if rng.random() < 0.3 and lake_tiles:
            chosen = rng.choice(lake_tiles)
            grid[y][x] = (chosen, 0, chosen["edges"])
            lakes_placed += 1
    print(f"[lakes] {lakes_placed} lacs ajoutés")
    return lakes_placed

# ---------------------------------------------------------------------------
# Tuiles images
# ---------------------------------------------------------------------------
class TileImageLoader:
    def __init__(self, tile_dir):
        self.tile_dir = Path(tile_dir)
        self.cache = {}
        if not self.tile_dir.exists():
            print(f"[TileImageLoader] Dossier {tile_dir} introuvable, fallback couleurs")
            return
        for img_path in self.tile_dir.glob("*.png"):
            self.cache[img_path.stem] = img_path
        print(f"[TileImageLoader] {len(self.cache)} images chargées depuis {tile_dir}")
    def get_image(self, tile_id, cell_size):
        if tile_id not in self.cache:
            return None
        try:
            from PIL import Image
            img = Image.open(self.cache[tile_id]).convert("RGBA")
            return img.resize((cell_size, cell_size), Image.LANCZOS)
        except Exception as e:
            print(f"[TileImageLoader] Erreur {self.cache[tile_id]}: {e}")
            return None

# ---------------------------------------------------------------------------
# Catalogue hexagonal MANUEL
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
# Variantes d'orientation (H2xx)
# ---------------------------------------------------------------------------
_ORIENT_PATTERNS = {
    1: (0,), 2: (0, 1), 3: (0, 2), 4: (0, 3),
    5: (0, 1, 2), 6: (0, 1, 3), 7: (0, 2, 4), 8: (0, 1, 4),
}
_ORIENT_LABELS = {
    1: "extrémité", 2: "courbe60", 3: "courbe120", 4: "droite180",
    5: "arc3", 6: "T3", 7: "Y3", 8: "Z3",
}

def build_catalog_traversal_variants():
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
                variants.append(T_hex(
                    tid, f"{fam}_{trav}_{_ORIENT_LABELS[orient]}", fam, (0, 0, 0),
                    f"variante {_ORIENT_LABELS[orient]} ({trav})", *edges, auto=True))
    return variants

CATALOGUE_HEX.extend(build_catalog_traversal_variants())

CATALOGUE_BY_FAM = defaultdict(list)
for _t in CATALOGUE_HEX:
    CATALOGUE_BY_FAM[_t["fam"]].append(_t)

# ---------------------------------------------------------------------------
# Filet TRAV_INDEX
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
                idx[(fam, frozenset((i, trav) for i in pat))] = tile
    return idx

TRAV_INDEX = build_traversal_tiles()

# ---------------------------------------------------------------------------
# Topologie hexagonale FLAT-TOP "odd-q"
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

# ---------------------------------------------------------------------------
# Génération hexagonale — backtracking + MRV (bt itératif)
# ---------------------------------------------------------------------------
def generer_hex(w, h, seed=None, rotations=True, familles=None,
                max_retries=MAX_RETRIES_HEX, timeout=TIMEOUT_SEC,
                biome_map=None, fast=False):
    pool = [t for t in CATALOGUE_HEX
            if not t.get("auto", False) and (not familles or t["fam"] in familles)]
    if not pool:
        raise SystemExit("Aucune tuile hexagonale dans les familles choisies.")

    if biome_map is not None:
        pool = [t for t in pool if not has_traversal(t["edges"])]

    variants = [(t, k, rot_edges_hex(t["edges"], k)) for t in pool
                for k in ([0, 1, 2, 3, 4, 5] if rotations else [0])]

    if biome_map is not None:
        allowed_fams = {f for row in biome_map for f in row if f}
        variants = [v for v in variants if v[0]["fam"] in allowed_fams]
        if not variants:
            raise SystemExit("Aucune tuile compatible avec la carte de biomes.")
        var_by_fam = defaultdict(list)
        for v in variants:
            var_by_fam[v[0]["fam"]].append(v)
    else:
        var_by_fam = None

    eff_timeout = max(timeout, (w * h) // 5)

    if fast or (w * h) > 1000:
        print(f"[generer_hex] Mode rapide activé ({w}×{h} = {w*h} cases)")
        return _generer_hex_fast(w, h, seed, biome_map, var_by_fam, variants, eff_timeout)

    base_seed = seed if seed is not None else random.randrange(10 ** 6)
    last_err = None

    for attempt in range(max_retries):
        cur_seed = base_seed + attempt * 10007
        rng = random.Random(cur_seed)
        grid = [[None] * w for _ in range(h)]
        libres = [(x, y) for y in range(h) for x in range(w)]
        start_time = time.time()
        last_progress = 0

        def candidats(x, y):
            target = biome_map[y][x] if biome_map is not None else None
            cand_list = var_by_fam.get(target, []) if target is not None else variants
            out = []
            for v in cand_list:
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
            nonlocal last_progress
            stack = []
            total = w * h
            while True:
                if time.time() - start_time > eff_timeout:
                    raise TimeoutHex(f"timeout après {eff_timeout}s")
                progress = int(100 * (total - len(libres)) / total)
                if progress >= last_progress + 10:
                    last_progress = progress
                    print(f"[generer_hex] Progression: {progress}% ({total - len(libres)}/{total})")
                if not libres:
                    return True
                meil = None; mc = None
                for i, (x, y) in enumerate(libres):
                    c = candidats(x, y)
                    if not c:
                        mc = None; meil = i; break
                    if mc is None or len(c) < len(mc):
                        meil, mc = i, c
                    if len(mc) == 1:
                        break
                if mc is None:
                    while stack:
                        meil_p, xy_p, mc_p, idx_p = stack.pop()
                        xp, yp = xy_p
                        grid[yp][xp] = None
                        libres.insert(meil_p, xy_p)
                        nxt = idx_p + 1
                        if nxt < len(mc_p):
                            grid[yp][xp] = mc_p[nxt]
                            stack.append((meil_p, xy_p, mc_p, nxt))
                            break
                    else:
                        return False
                    continue
                x, y = libres.pop(meil)
                grid[y][x] = mc[0]
                stack.append((meil, (x, y), mc, 0))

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
# Mode rapide (glouton sans backtracking)
# ---------------------------------------------------------------------------
def _generer_hex_fast(w, h, seed, biome_map, var_by_fam, variants, timeout):
    base_seed = seed if seed is not None else random.randrange(10 ** 6)
    rng = random.Random(base_seed)
    grid = [[None] * w for _ in range(h)]
    start_time = time.time()
    order = []
    cx, cy = w // 2, h // 2
    visited = set()
    dx, dy = 1, 0
    segment_length = 1
    segment_passed = 0
    for _ in range(w * h):
        if 0 <= cx < w and 0 <= cy < h:
            order.append((cx, cy))
            visited.add((cx, cy))
        cx += dx; cy += dy; segment_passed += 1
        if segment_passed == segment_length:
            segment_passed = 0
            dx, dy = -dy, dx
            if dx == 1 or dx == -1:
                segment_length += 1
    for y in range(h):
        for x in range(w):
            if (x, y) not in visited:
                order.append((x, y))
    unfilled = 0
    for x, y in order:
        if time.time() - start_time > timeout:
            raise TimeoutHex(f"timeout après {timeout}s")
        target = biome_map[y][x] if biome_map is not None else None
        cand_list = var_by_fam.get(target, []) if target is not None else variants
        best_v = None; best_score = -1
        for v in cand_list:
            e = v[2]; valid = True
            for nx, ny in get_neighbors_hex(x, y, w, h):
                if grid[ny][nx] is not None:
                    edge_idx = get_edge_index(x, y, nx, ny)
                    opp_idx = get_opposite_edge(edge_idx)
                    neighbor_edge = grid[ny][nx][2][opp_idx]
                    if not compat_hex(e[edge_idx], neighbor_edge):
                        valid = False; break
            if not valid:
                continue
            score = 0
            for nx, ny in get_neighbors_hex(x, y, w, h):
                if grid[ny][nx] is None:
                    neighbor_target = biome_map[ny][nx] if biome_map is not None else None
                    neighbor_cands = var_by_fam.get(neighbor_target, []) if neighbor_target is not None else variants
                    for nv in neighbor_cands:
                        ne = nv[2]
                        edge_idx = get_edge_index(nx, ny, x, y)
                        opp_idx = get_opposite_edge(edge_idx)
                        if compat_hex(ne[edge_idx], e[opp_idx]):
                            score += 1
            if score > best_score:
                best_score = score; best_v = v
        if best_v is not None:
            grid[y][x] = best_v
        else:
            if cand_list:
                grid[y][x] = rng.choice(cand_list)
            else:
                unfilled += 1
    elapsed = time.time() - start_time
    print(f"[generer_hex_fast] OK {w}×{h} seed={base_seed} temps={elapsed:.1f}s "
          f"biome={'oui' if biome_map else 'non'} cases_non_remplies={unfilled}")
    if unfilled > 0:
        print(f"[WARNING] {unfilled} cases n'ont pas pu être remplies correctement")
    return grid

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
# CORRECTIF v2.9.24 : BFS SANS contrainte d'évitement
# ---------------------------------------------------------------------------
def _find_nearest_water(grid, start, w, h):
    """
    BFS depuis start vers la première case EA, SANS contrainte d'évitement.
    La grille hexagonale étant connexe, ce BFS trouve TOUJOURS un chemin.
    Retourne le chemin complet (incluant start et la case EA).
    """
    q = deque([start])
    prev = {start: None}
    while q:
        x, y = q.popleft()
        if grid[y][x][0]["fam"] == "EA":
            path = []
            cur = (x, y)
            while cur is not None:
                path.append(cur)
                cur = prev[cur]
            return list(reversed(path))
        for nx, ny in get_neighbors_hex(x, y, w, h):
            if (nx, ny) in prev:
                continue
            prev[(nx, ny)] = (x, y)
            q.append((nx, ny))
    return None

# ---------------------------------------------------------------------------
# CORRECTIF v2.9.23/24 : add_rivers avec sources collines + BFS sans avoid
# ---------------------------------------------------------------------------
def add_rivers(grid, elev_map, seed, num_rivers=5, mountain_level=0.62, max_len=300):
    h = len(grid); w = len(grid[0])
    rng = random.Random(seed + 1000)

    mo_sources = []
    hill_sources = []
    hill_biomes = {"FO", "PL", "MA", "DE", "JU", "TU"}

    for y in range(h):
        for x in range(w):
            elev = elev_map[y][x]
            fam = grid[y][x][0]["fam"]
            if elev > mountain_level and fam == "MO":
                mo_sources.append((x, y, elev))
            elif elev > 0.60 and fam in hill_biomes:
                hill_sources.append((x, y, elev))

    if len(mo_sources) >= num_rivers * 2:
        sources = mo_sources
        print(f"[rivers] {len(sources)} sources montagne trouvées")
    else:
        sources = mo_sources + hill_sources
        print(f"[rivers] Seulement {len(mo_sources)} sources MO, "
              f"ajout de {len(hill_sources)} collines => {len(sources)} sources totales")

    if not sources:
        print("[rivers] aucune source trouvée")
        return

    sources.sort(key=lambda s: s[2], reverse=True)
    rng.shuffle(sources[:num_rivers * 3])

    rivers_completed = 0
    total_painted = 0

    for sx, sy, _ in sources[:num_rivers]:
        path = [(sx, sy)]
        cx, cy = sx, sy
        visited = {(sx, sy)}
        reached_sea = False
        stagnation = 0

        for _step in range(max_len):
            cur_elev = elev_map[cy][cx]
            best_neighbor = None
            best_elev = cur_elev
            for nx, ny in get_neighbors_hex(cx, cy, w, h):
                if (nx, ny) in visited:
                    continue
                e = elev_map[ny][nx]
                if e < best_elev + 0.05:
                    if best_neighbor is None or e < elev_map[best_neighbor[1]][best_neighbor[0]]:
                        best_neighbor = (nx, ny); best_elev = e
            if best_neighbor is None and stagnation < 10:
                for nx, ny in get_neighbors_hex(cx, cy, w, h):
                    if (nx, ny) in visited:
                        continue
                    e = elev_map[ny][nx]
                    if e < cur_elev + 0.15:
                        if best_neighbor is None or e < elev_map[best_neighbor[1]][best_neighbor[0]]:
                            best_neighbor = (nx, ny); best_elev = e
                if best_neighbor is not None:
                    stagnation += 1
                else:
                    stagnation = 0
            else:
                stagnation = 0

            if best_neighbor is None:
                break
            nx, ny = best_neighbor
            path.append((nx, ny)); visited.add((nx, ny))
            if grid[ny][nx][0]["fam"] == "EA":
                reached_sea = True; break
            cx, cy = nx, ny

        if not reached_sea:
            water_path = _find_nearest_water(grid, (cx, cy), w, h)
            if water_path and len(water_path) > 1:
                for cell in water_path[1:]:
                    path.append(cell)
                reached_sea = True
                print(f"[rivers]   -> prolongement BFS : {len(water_path)-1} cases vers l'eau")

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
            dx = ex - cx; dy = ey - cy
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
# Remplacement + log détaillé des fallbacks
# ---------------------------------------------------------------------------
def _classify_orientation(edge_indices):
    n = len(edge_indices)
    if n == 1:
        return "extrémité (1 voie)"
    elif n == 2:
        diff = (edge_indices[1] - edge_indices[0]) % 6
        if diff == 1 or diff == 5: return "adjacente (60°)"
        elif diff == 2 or diff == 4: return "skip-one (120°)"
        elif diff == 3: return "opposée (180°)"
    elif n == 3:
        return "carrefour (3 voies)"
    else:
        return f"complexe ({n} voies)"

def replace_tiles_with_traversals(grid, elev_map, seed):
    h = len(grid); w = len(grid[0])
    design = 0; variant = 0; fallback = 0; fallback_details = []
    for y in range(h):
        for x in range(w):
            t, k, e = grid[y][x]
            fam = t["fam"]
            pattern = frozenset((i, trav) for i, (_terr, trav) in enumerate(e) if trav)
            if not pattern:
                continue
            travs = {trav for (_i, trav) in pattern}
            if len(travs) != 1:
                continue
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
            tile = TRAV_INDEX.get((fam, pattern))
            if tile is not None:
                grid[y][x] = (tile, 0, tile["edges"])
                fallback += 1
                edge_indices = sorted([i for i, trav in pattern])
                fallback_details.append({
                    "pos": (x, y), "fam": fam, "trav": list(travs)[0],
                    "edge_indices": edge_indices, "nb_edges": len(edge_indices),
                    "orient": _classify_orientation(edge_indices), "tile_id": tile["id"]})
    print(f"[replace] {design + variant + fallback} tuiles "
          f"(designées: {design}, variantes: {variant}, fallback: {fallback})")
    if fallback_details:
        print(f"[replace] DÉTAILS DES {len(fallback_details)} FALLBACKS :")
        for fb in fallback_details:
            print(f"  - Position ({fb['pos'][0]},{fb['pos'][1]}) : "
                  f"biome={fb['fam']}, trav={fb['trav']}, arêtes={fb['edge_indices']}, "
                  f"orientation={fb['orient']}, tile={fb['tile_id']}")
    else:
        print(f"[replace] Aucun fallback — catalogue couvre 100% des patterns")

# ---------------------------------------------------------------------------
# Features intelligentes avec QUOTAS
# ---------------------------------------------------------------------------
_FEATURE_FAM = {"village": "VI", "donjon": "DN", "cite": "CD",
                "marais": "MA", "underdark": "UD"}
_FEATURE_QUOTA = {"village": 0.35, "underdark": 0.20, "donjon": 0.15,
                  "cite": 0.15, "marais": 0.15}

def _feature_ok(ftype, fam, elev, is_river):
    if ftype == "village": return fam in ("PL", "FO")
    if ftype == "donjon": return fam in ("MO", "FO", "TU")
    if ftype == "cite": return fam in ("DE", "CD")
    if ftype == "marais": return fam in ("PL", "FO", "MA") and elev < 0.45
    if ftype == "underdark": return fam == "MO"
    return False

def add_smart_features(grid, elev_map, seed, num_features=40):
    h = len(grid); w = len(grid[0])
    rng = random.Random(seed + 5000)
    river_cells = set()
    for y in range(h):
        for x in range(w):
            t, k, e = grid[y][x]
            if any(trav == "v" for (_, trav) in e):
                river_cells.add((x, y))
    counts = {k: max(1, int(round(num_features * v))) for k, v in _FEATURE_QUOTA.items()}
    total_placed = 0
    for ftype, n in counts.items():
        feature_fam = _FEATURE_FAM[ftype]
        feature_tiles = [t for t in CATALOGUE_HEX
                         if t["fam"] == feature_fam and not t.get("auto", False)]
        if not feature_tiles:
            continue
        placed = 0; attempts = 0
        while placed < n and attempts < n * 60:
            attempts += 1
            x = rng.randint(0, w - 1); y = rng.randint(0, h - 1)
            fam = grid[y][x][0]["fam"]
            if fam == "EA":
                continue
            if ftype == "village" and (x, y) not in river_cells and rng.random() < 0.5:
                continue
            if not _feature_ok(ftype, fam, elev_map[y][x], (x, y) in river_cells):
                if ftype in ("underdark", "cite") and fam not in ("EA",):
                    pass
                else:
                    continue
            compatible = [t for t in feature_tiles
                         if all(compat_hex(t["edges"][get_edge_index(x, y, nx, ny)],
                                          grid[ny][nx][2][get_opposite_edge(get_edge_index(x, y, nx, ny))])
                                for nx, ny in get_neighbors_hex(x, y, w, h)
                                if grid[ny][nx] is not None)]
            if compatible:
                chosen = rng.choice(compatible)
                grid[y][x] = (chosen, 0, chosen["edges"])
                placed += 1
        total_placed += placed
    print(f"[features] {total_placed} features intelligentes ajoutées "
          f"(villages≤{counts['village']}, underdark≤{counts['underdark']}, "
          f"donjons≤{counts['donjon']}, cités≤{counts['cite']}, marais≤{counts['marais']})")

# ---------------------------------------------------------------------------
# Rendus hexagonaux (Pillow) — FLAT-TOP
# ---------------------------------------------------------------------------
try:
    from PIL import Image, ImageDraw
except ImportError:
    Image = None

MARGE_HEX = 12
WATER_BLUE = (111, 168, 220)
FAM_COLORS = {
    "PL": (168, 208, 141), "FO": (88, 140, 88), "DE": (232, 201, 127),
    "MO": (176, 160, 144), "MA": (122, 146, 110), "EA": WATER_BLUE,
    "TU": (235, 244, 248), "JU": (72, 150, 102), "UD": (95, 95, 110),
    "DN": (141, 141, 157), "VI": (217, 179, 141), "CD": (224, 185, 138)
}
CROSS_COL = {
    "r": (122, 74, 31), "c": (170, 120, 70), "v": WATER_BLUE,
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

def _draw_traversals(d, grid, r, apothem, w, h):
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

def _draw_labels(d, grid, r, w, h):
    for y in range(h):
        for x in range(w):
            t, k, e = grid[y][x]
            cx, cy = _center_hex(x, y, r)
            d.text((cx - 12, cy - 8), t["id"], fill=(30, 30, 30))
            if k:
                d.text((cx - 8, cy + 6), f"r{k}", fill=(30, 30, 30))

def rendu_schema_hex(grid, cell=72, gap=0):
    h = len(grid); w = len(grid[0])
    r = cell // 2
    rd = max(1, r - gap)
    apothem = rd * math.sqrt(3) / 2
    img_w = int(MARGE_HEX * 2 + r * (1.5 * w + 0.5))
    img_h = int(MARGE_HEX * 2 + math.sqrt(3) * r * (h + 0.5))
    img = Image.new("RGB", (img_w, img_h), (250, 247, 238))
    d = ImageDraw.Draw(img)
    for y in range(h):
        for x in range(w):
            t, k, e = grid[y][x]
            cx, cy = _center_hex(x, y, r)
            pts = [hex_corner(cx, cy, rd, i) for i in range(6)]
            d.polygon(pts, fill=FAM_COLORS[t["fam"]], outline=(60, 60, 60))
    _draw_traversals(d, grid, r, apothem, w, h)
    _draw_labels(d, grid, r, w, h)
    return img

def rendu_schema_hex_advanced(grid, config, tile_loader=None):
    h = len(grid); w = len(grid[0])
    r = config.cell_size // 2
    rd = max(1, r - config.gap)
    apothem = rd * math.sqrt(3) / 2
    img_w = int(MARGE_HEX * 2 + r * (1.5 * w + 0.5))
    img_h = int(MARGE_HEX * 2 + math.sqrt(3) * r * (h + 0.5))
    img = Image.new("RGB", (img_w, img_h), (250, 247, 238))
    d = ImageDraw.Draw(img)
    for y in range(h):
        for x in range(w):
            t, k, e = grid[y][x]
            cx, cy = _center_hex(x, y, r)
            tile_img = tile_loader.get_image(t["id"], config.cell_size) if tile_loader else None
            if tile_img:
                img.paste(tile_img, (int(cx - r), int(cy - r)), tile_img)
                pts = [hex_corner(cx, cy, rd, i) for i in range(6)]
                d.polygon(pts, outline=(60, 60, 60), width=1)
            else:
                pts = [hex_corner(cx, cy, rd, i) for i in range(6)]
                d.polygon(pts, fill=FAM_COLORS[t["fam"]], outline=(60, 60, 60))
    _draw_traversals(d, grid, r, apothem, w, h)
    _draw_labels(d, grid, r, w, h)
    return img

def count_biomes(grid):
    c = Counter(grid[y][x][0]["fam"] for y in range(len(grid)) for x in range(len(grid[0])))
    return dict(c.most_common())

def count_unique_tiles(grid):
    c = Counter(grid[y][x][0]["id"] for y in range(len(grid)) for x in range(len(grid[0])))
    return dict(c.most_common())

# ---------------------------------------------------------------------------
# CORRECTIF v2.9.30 : Tactique avec océan côtier + liseré fractal + double réconciliation
# ---------------------------------------------------------------------------
def generer_tactique_hex(w=20, h=20, seed=42, sea_level=0.20, scale=8.0,
                         num_rivers=2, num_routes=2, num_features=10,
                         mountain_level=0.75, biome_dominant='auto',
                         temp_range=(0.30, 0.60), river_max_len=300,
                         grid_parent=None,
                         parent_elev=None, parent_roi=None,
                         coastal_fringe_strength=0.12):
    """
    Génère une carte tactique hexagonale (1 hex = 25 m).
    Par défaut 20×20 = 500 m × 500 m.

    NOUVEAU v2.9.30 : FIX _border_distance POUR GRILLE IMPAIRE
      - max_dist = (min(w,h) - 1) / 2.0
      - Centre exact grille impaire (5,5) dans 11x11 → distance = 1.0

    NOUVEAU v2.9.29 : FIX FALLOFF APRÈS NORMALISATION
      - Le falloff côtier est appliqué APRÈS _normalize_grid() dans make_biome_map_advanced
      - Le centre du continent n'est plus affecté par le falloff côtier

    NOUVEAU v2.9.28 : OCÉAN CÔTIER + LISERÉ FRACTAL
      - coastal_fringe_strength : liseré côtier pour le tactique (défaut 0.12)
      - Appliqué via config.coastal_fringe_strength dans make_biome_map_advanced

    NOUVEAU v2.9.27 : DOUBLE RÉCONCILIATION
      - Première réconciliation : sur biome_map (Whittaker) AVANT generer_hex
      - Seconde réconciliation : sur la grille FINALE APRÈS replace_tiles_with_traversals
      - Garantit la cohérence biome/altitude à 100% dans tous les cas

    NOUVEAU v2.9.26 : HÉRITAGE TOPOGRAPHIQUE NIVEAU 2
      - parent_elev : elev_map du parent (pour héritage topographique)
      - parent_roi : (x, y) de la ROI dans le parent
      - Mix 85/15 : 85% héritage parent + 15% bruit détail
      - Cohérence topographique entre niveaux fractals

    CORRECTIF v2.9.25 :
      - Réconciliation biome ↔ élévation APRÈS l'application du biome dominant
        et AVANT generer_hex/add_rivers
      - Les rivières tactiques coulent maintenant sur une topographie cohérente

    CORRECTIF v2.9.24 :
      - _find_nearest_water sans contrainte d'évitement => rivières 2/2 garanties
      - Log du prolongement BFS

    CORRECTIF v2.9.23 :
      - river_max_len=300 (au lieu de 200) : laisse plus de temps au BFS
      - add_rivers utilise sources collines si < num_rivers*2 sources MO

    CORRECTIF v2.9.22 :
      - biome_dominant='auto' (défaut) + grid_parent => héritage automatique
      - calculer_biome_dominant(grid_parent, exclure={'EA'})
      - biome_dominant='PL'/'FO'/etc. : force ce biome (rétrocompatible)
      - biome_dominant=None : Whittaker libre

    Retourne (grid, elev_map, biome_map).
    """
    print(f"[tactique] Génération {w}×{h} hex (seed={seed}, "
          f"sea={sea_level}, scale={scale}, mountain={mountain_level}, "
          f"temp_range={temp_range}, biome_dominant={biome_dominant}, "
          f"coastal_fringe={coastal_fringe_strength})")

    config = HexMapConfig()
    config.seed = seed
    config.w = w
    config.h = h
    config.sea_level = sea_level
    config.continental_scale = scale
    config.mountain_level = mountain_level
    config.temp_range = temp_range
    config.coastal_fringe_strength = coastal_fringe_strength  # NOUVEAU v2.9.28

    biome_map, elev_map, _, _ = make_biome_map_advanced(w, h, config)

    # NOUVEAU v2.9.26 : Héritage topographique si parent_elev fourni
    if parent_elev is not None and parent_roi is not None:
        print(f"[tactique] Héritage topographique depuis parent (ROI={parent_roi})")
        # Upscale de l'élévation parent
        elev_base = _upsample_elev(parent_elev, w, h)
        # Mix 85/15 : 85% héritage parent + 15% bruit détail
        elev_map = [
            [0.85 * elev_base[y][x] + 0.15 * elev_map[y][x]
             for x in range(w)]
            for y in range(h)
        ]
        # Recalcul du biome_map sur l'élévation héritée
        biome_map = compute_biome_from_elev(elev_map, config)
        print(f"[tactique] Élévation mixée 85/15 (parent/détail)")

    # Héritage automatique du biome dominant
    if biome_dominant == 'auto':
        if grid_parent is not None:
            biome_dominant = calculer_biome_dominant(grid_parent, exclure={'EA'})
            print(f"[tactique] Biome dominant hérité du parent : {biome_dominant}")
        else:
            print(f"[tactique] WARNING : biome_dominant='auto' mais grid_parent=None "
                  f"=> Whittaker libre")
            biome_dominant = None

    # Application du biome dominant (si défini)
    if biome_dominant is not None:
        print(f"[tactique] Application du biome dominant : {biome_dominant}")
        incompatible = {"TU", "JU", "CD"} if biome_dominant in ("PL", "FO", "MA", "DE", "MO") else set()
        for y in range(h):
            for x in range(w):
                cur = biome_map[y][x]
                if cur is None or cur == "EA":
                    continue
                if cur in incompatible:
                    biome_map[y][x] = biome_dominant
                    continue
                r = random.Random(seed + y * w + x).random()
                if r < 0.55:
                    biome_map[y][x] = biome_dominant

    # Première réconciliation : sur biome_map (Whittaker)
    elev_map = _reconcile_elevation_with_biome(biome_map, elev_map)
    print(f"[tactique] Élévation réconciliée avec les biomes (1/2)")

    # Génération de la grille
    grid = generer_hex(w, h, seed=seed, biome_map=biome_map)

    if num_rivers > 0:
        add_rivers(grid, elev_map, seed, num_rivers=num_rivers,
                   mountain_level=mountain_level, max_len=river_max_len)
    if num_routes > 0:
        add_routes(grid, seed, num_routes=num_routes)
    if num_features > 0:
        add_smart_features(grid, elev_map, seed, num_features=num_features)
    replace_tiles_with_traversals(grid, elev_map, seed)

    # NOUVEAU v2.9.27 : Seconde réconciliation sur la grille FINALE
    elev_map = _reconcile_elevation_with_grid(grid, elev_map)
    print(f"[tactique] Élévation réconciliée avec la grille finale (2/2)")

    print(f"[tactique] OK : {w}×{h} hex, {count_biomes(grid)}")
    return grid, elev_map, biome_map

def serialiser_grid_hex(grid):
    return [[[t["id"], k, [(terr, trav) for terr, trav in e]]
             for t, k, e in row] for row in grid]

def deserialiser_grid_hex(data):
    CATALOGUE_HEX_DICT = {t["id"]: t for t in CATALOGUE_HEX}
    return [[(CATALOGUE_HEX_DICT[tid], k, tuple((terr, trav) for terr, trav in e))
             for tid, k, e in row] for row in data]

# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------
if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="Générateur hexagonal avancé (v2.9.30)")
    ap.add_argument("--w", type=int, default=20)
    ap.add_argument("--h", type=int, default=14)
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--cell", type=int, default=72)
    ap.add_argument("--gap", type=int, default=0)
    ap.add_argument("--out", default="carte_hex.png")
    ap.add_argument("--timeout", type=int, default=30)
    ap.add_argument("--sea-level", type=float, default=0.30)
    ap.add_argument("--continental-scale", type=float, default=6.0)
    ap.add_argument("--continental-octaves", type=int, default=4)
    ap.add_argument("--mountain-level", type=float, default=0.62)
    ap.add_argument("--peaks-strength", type=float, default=0.15)
    ap.add_argument("--ridge-strength", type=float, default=0.10)
    ap.add_argument("--temp-scale", type=float, default=8.0)
    ap.add_argument("--temp-octaves", type=int, default=3)
    ap.add_argument("--humid-scale", type=float, default=8.0)
    ap.add_argument("--humid-octaves", type=int, default=4)
    ap.add_argument("--hot-temp", type=float, default=0.60)
    ap.add_argument("--cold-temp", type=float, default=0.25)
    ap.add_argument("--temp-range", type=float, nargs=2, default=(0.0, 1.0),
                    help="bande de température [min,max] (ex: 0.30 0.60 = tempéré)")
    ap.add_argument("--river-count", type=int, default=5)
    ap.add_argument("--river-max-len", type=int, default=300)
    ap.add_argument("--lake-strength", type=float, default=0.05)
    ap.add_argument("--lake-min-coast-dist", type=int, default=3)
    ap.add_argument("--use-images", action="store_true")
    ap.add_argument("--tile-dir", default=None)
    ap.add_argument("--no-rivers", action="store_true")
    ap.add_argument("--no-routes", action="store_true")
    ap.add_argument("--no-features", action="store_true")
    ap.add_argument("--no-replace", action="store_true")
    ap.add_argument("--no-lakes", action="store_true")
    ap.add_argument("--num-features", type=int, default=40)
    ap.add_argument("--num-routes", type=int, default=5)
    ap.add_argument("--ocean-border-strength", type=float, default=0.0,
                    help="Force de l'océan autour du continent (0.0-1.0, défaut 0.0)")
    ap.add_argument("--coastal-fringe-strength", type=float, default=0.0,
                    help="Liseré côtier pour niveaux enfants (0.0-0.3, défaut 0.0)")
    a = ap.parse_args()

    if Image is None:
        sys.exit("Pillow requis : pip install pillow")

    config = HexMapConfig()
    config.seed = a.seed if a.seed is not None else random.randrange(10 ** 6)
    config.w = a.w; config.h = a.h; config.cell_size = a.cell; config.gap = a.gap
    config.sea_level = a.sea_level
    config.continental_scale = a.continental_scale
    config.continental_octaves = a.continental_octaves
    config.mountain_level = a.mountain_level
    config.peaks_strength = a.peaks_strength
    config.ridge_strength = a.ridge_strength
    config.temp_scale = a.temp_scale; config.temp_octaves = a.temp_octaves
    config.humid_scale = a.humid_scale; config.humid_octaves = a.humid_octaves
    config.hot_temp = a.hot_temp; config.cold_temp = a.cold_temp
    config.temp_range = tuple(a.temp_range)
    config.river_count = a.river_count; config.river_max_len = a.river_max_len
    config.lake_strength = a.lake_strength
    config.lake_min_coast_dist = a.lake_min_coast_dist
    config.use_images = a.use_images; config.tile_dir = a.tile_dir
    config.num_features = a.num_features; config.num_routes = a.num_routes
    config.ocean_border_strength = a.ocean_border_strength
    config.coastal_fringe_strength = a.coastal_fringe_strength

    print(f"[config] sea_level={config.sea_level}, mountain_level={config.mountain_level}")
    print(f"[config] temp_scale={config.temp_scale}, humid_scale={config.humid_scale}")
    print(f"[config] hot_temp={config.hot_temp}, cold_temp={config.cold_temp}")
    print(f"[config] temp_range={config.temp_range}")
    print(f"[config] ocean_border_strength={config.ocean_border_strength}")
    print(f"[config] coastal_fringe_strength={config.coastal_fringe_strength}")

    biome_map, elev_map, temp_map, humid_map = make_biome_map_advanced(config.w, config.h, config)
    grid = generer_hex(config.w, config.h, seed=config.seed, biome_map=biome_map,
                       timeout=a.timeout)

    if not a.no_rivers:
        add_rivers(grid, elev_map, config.seed, num_rivers=config.river_count,
                   mountain_level=config.mountain_level, max_len=config.river_max_len)
    if not a.no_lakes:
        generate_lakes(grid, elev_map, config)
    if not a.no_routes:
        add_routes(grid, config.seed, num_routes=config.num_routes)
    if not a.no_features:
        add_smart_features(grid, elev_map, config.seed, num_features=config.num_features)
    if not a.no_replace:
        replace_tiles_with_traversals(grid, elev_map, config.seed)

    tile_loader = None
    if config.use_images and config.tile_dir:
        tile_loader = TileImageLoader(config.tile_dir)

    img = (rendu_schema_hex_advanced(grid, config, tile_loader) if tile_loader
           else rendu_schema_hex(grid, cell=config.cell_size, gap=config.gap))
    img.save(a.out)

    print(f"seed={config.seed}  PNG={a.out}  ({len(grid[0])}×{len(grid)} hex, gap={config.gap})")
    print(f"[biome] distribution = {count_biomes(grid)}")
    print(f"[tiles] {len(count_unique_tiles(grid))} tuiles uniques utilisées "
          f"(catalogue total: {len(CATALOGUE_HEX)})")
