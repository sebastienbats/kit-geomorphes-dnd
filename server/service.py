#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Couche service du Kit Géomorphes Web — v2.19.28 (FIX COMBATS : NORMALISATION STR/INT)
===================================================================================

ARCHITECTURE :
  Pipeline hexagonal unique avec 4 niveaux fractals imbriqués (Crops BBox) :
    1. Continent (taille dynamique) : Génération complète FBM + Océan côtier.
    2. Royaume (crop bbox région 0 + pad + taille min 10×7) : SANS bruit de détail.
    3. Duché (crop bbox région 0 du royaume + pad + taille min 10×7) : SANS bruit.
    4. Tactique (crop bbox région 0 du duché + pad + taille min 10×10) : SANS bruit.
    5. Baronnie : Subdivision politique du niveau Tactique.

  NOUVEAU v2.19.28 : FIX COMBATS — NORMALISATION DES CLÉS STR/INT
    * _normalize_regions_keys() : convertit les clés string de monde["regions"] en int
    * _region_exists() : vérifie l'existence d'une région quel que soit le type de clé
    * simuler_bataille() : normalise les IDs, vérifie l'existence, invalide le cache
    * Résout le bug "Région inconnue" causé par json.load() qui produit des clés string

  NOUVEAU v2.19.27 : DENSITÉ DYNAMIQUE PAR TAILLE DE RÉGION
    * Nombre de sous-régions calculé selon la surface réelle (w × h)
    * Densité cible : 1 région enfant pour ~15 cases hexagonales
    * Tactique : densité plus forte (1 pour ~8 cases) pour plus de granularité

  NOUVEAU v2.19.25 : HÉRITAGE PUR (detail_amplitude = 0.0)
    * _add_detail_noise() : retour immédiat si amplitude == 0.0 (skip complet)
    * Cohérence visuelle 100% entre niveaux (mêmes biomes, mêmes reliefs)

  NOUVEAU v2.19.23 : TAILLE MINIMALE DES GRILLES ENFANTS
    * _crop_bbox() étendu avec paramètres min_w et min_h
    * meta.json stocke bbox_originale ET bbox_effective pour traçabilité

  NOUVEAU v2.19.21 : QUICK FIX CROP PAR BOUNDING BOX
    * _region_bbox() : Calcule la bounding box d'une région politique.
    * _generate_hex_level_by_bbox() : Génère un enfant par crop bbox.

  Océan côtier fractal (v2.19.14) :
    * Continent : ocean_border_strength = 0.45 (côtes naturelles découpées)

  Réconciliation double (v2.9.27) :
    * Première réconciliation sur biome_map (Whittaker)
    * Seconde réconciliation sur la grille FINALE

CORRECTIFS :
  v2.19.15 : Fix nb_royaumes explicite dans meta.json
  v2.19.18 : Liens de guerre fusionnés (champs réels du backend)
  v2.19.19 : Capitales (fix backend + marqueurs frontend)
  v2.19.20 : Architecture Crop Fractal complète
  v2.19.21 : Quick Fix Crop par Bounding Box
  v2.19.22 : Fix pad tronqué aux bords du parent
  v2.19.23 : Taille minimale des grilles enfants (10×7 / 10×10)
  v2.19.24 : Fix taille min effective = min(min, parent)
  v2.19.25 : Héritage pur sans bruit de détail (amplitude = 0.0)
  v2.19.27 : Densité dynamique basée sur la taille de la région parente
  v2.19.28 (NOUVEAU) : Fix combats — normalisation str/int des clés regions
"""
import io
import json
import os
import random
import shutil
import sqlite3
import sys
import threading
import time
import uuid
import zipfile
import gzip
import math
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

# ===========================================================================
# GESTION DES CHEMINS D'IMPORT
# ===========================================================================
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

_MODULES_REQUIS = [
    'generateur_geomorphes_hex',
    'interieur_hex',
    'hex_utils',
    'politique_hex',
    'kit_extensions_hex',
    'rencontres_dyn_hex',
    'quetes_hex',
    'heraldique_hex',
    'chronique_hex',
    'dynamique_hex',
    'pnj_hex',
    'pnj_rencontre_hex',
    'meteo_hex',
    'combats_hex',
    'donjons_hex',
    'evenements_hex',
]

for mod in _MODULES_REQUIS:
    try:
        __import__(mod)
    except ImportError as e:
        print(f"[ERREUR] Module requis '{mod}' introuvable : {e}", file=sys.stderr)
        print(f"  ROOT = {ROOT}", file=sys.stderr)
        print(f"  sys.path = {sys.path[:3]}", file=sys.stderr)
        raise

# ===========================================================================
# IMPORTS : Pipeline Hexagonal Fractal
# ===========================================================================
import generateur_geomorphes_hex as GH
from generateur_geomorphes_hex import fbm  # Pour le bruit de détail
import interieur_hex as IH
import hex_utils as HU
import politique_hex as PH
import kit_extensions_hex as KH
import rencontres_dyn_hex as RH
import quetes_hex as QH
import heraldique_hex as HH
import chronique_hex as CH
import dynamique_hex as DH
import pnj_hex as PH_PNJ
import pnj_rencontre_hex as PRH
import meteo_hex as MH
import combats_hex as CB
import donjons_hex as DJ
import evenements_hex as EH

# ===========================================================================
# CONFIGURATION GLOBALE
# ===========================================================================
DATA = ROOT / "data"
WORLD_DIR = DATA / "worlds"
WORLD_DIR.mkdir(parents=True, exist_ok=True)
DB_PATH = DATA / "kit.db"

EX = ThreadPoolExecutor(max_workers=2)
GZIP_THRESHOLD = 5_000
MAX_PARALLEL_CONTINENTS = 4

# ===========================================================================
# 1) BIBLIOTHÈQUE SQLITE
# ===========================================================================
def db():
    c = sqlite3.connect(DB_PATH)
    c.execute("""CREATE TABLE IF NOT EXISTS worlds(
        id TEXT PRIMARY KEY, name TEXT, seed INT, params TEXT, created REAL
    )""")
    c.commit()
    return c

def list_worlds():
    c = db()
    rows = c.execute("SELECT id,name,seed,params,created FROM worlds ORDER BY created DESC").fetchall()
    c.close()
    out = []
    for r in rows:
        try:
            params = json.loads(r[3])
        except Exception:
            params = []
        out.append({"id": r[0], "name": r[1], "seed": r[2], "params": params, "created": r[4]})
    return out

# ===========================================================================
# 2) SYSTÈME DE JOBS
# ===========================================================================
class Job:
    def __init__(self):
        self.status = "running"
        self.stage = "initialisation"
        self.pct = 0
        self.world = None

JOBS = {}

def get_job(jid):
    j = JOBS.get(jid)
    if not j:
        return None
    return {"status": j.status, "stage": j.stage, "pct": j.pct, "world": j.world}

# ===========================================================================
# 3) HELPERS ROBUSTES
# ===========================================================================
_TILE_CACHE = {}
def _find_tile_hex(tid):
    if tid in _TILE_CACHE:
        return _TILE_CACHE[tid]
    for t in GH.CATALOGUE_HEX:
        if t["id"] == tid:
            _TILE_CACHE[tid] = t
            return t
    fallback = {"id": tid, "nom": "inconnu", "fam": "PL", "src": None, "desc": "tuile inconnue",
                "edges": (("PL", None), ("PL", None), ("PL", None), ("PL", None), ("PL", None), ("PL", None))}
    _TILE_CACHE[tid] = fallback
    return fallback

def _dedupliquer_noms_royaumes(fiches, noms_royaumes_pris, cid, rng_nom):
    for f in fiches:
        base_nom = f.get("nom", "")
        tentatives = 0
        while f["nom"] in noms_royaumes_pris and tentatives < 100:
            f["nom"] = HH.generer_nom_royaume(rng_nom.randint(0, 100000), noms_royaumes_pris)
            tentatives += 1
        if f["nom"] in noms_royaumes_pris:
            suffixe = 0
            while f"{f['nom']}-{suffixe}" in noms_royaumes_pris:
                suffixe += 1
            f["nom"] = f"{f['nom']}-{suffixe}"
        if "titre" in f and base_nom and base_nom in f["titre"]:
            f["titre"] = f["titre"].replace(base_nom, f["nom"])
        noms_royaumes_pris.add(f["nom"])
    return fiches

# ===========================================================================
# 3.B) DÉTECTION DES NOMS PAR DÉFAUT (v2.12)
# ===========================================================================
def _est_nom_par_defaut(nom):
    if not nom:
        return True

    nom_lower = nom.lower().strip()
    patterns_par_defaut = [
        "région ", "region ", "zone ", "area ", "secteur ", "sector ",
        "territoire ", "territory ", "lieu ", "place ", "hex ",
        "cellule ", "cell ", "tuile ", "tile ",
    ]

    for pattern in patterns_par_defaut:
        if nom_lower.startswith(pattern):
            reste = nom_lower[len(pattern):].strip()
            if reste.isdigit() or (reste and reste[0].isdigit()):
                return True

    return False

# ===========================================================================
# 3.C) SYMÉTRISATION DES MARQUEURS D'ARÊTES (v2.19.10 : FIX TUPLES + FLAT-TOP)
# ===========================================================================
def _symetrize_markers(grid):
    """
    Duplique les marqueurs d'arêtes sur le côté opposé (FLAT-TOP ODD-Q).
    FIX v2.19.10 : gère les tuples immutables en reconstruisant via list().
    """
    if not grid:
        return
    H = len(grid)
    W = len(grid[0]) if H > 0 else 0

    t_even = [(0, -1), (1, -1), (1, 0), (0, 1), (-1, 0), (-1, -1)]
    t_odd  = [(0, -1), (1, 0), (1, 1), (0, 1), (-1, 1), (-1, 0)]

    count = 0
    for y in range(H):
        for x in range(W):
            cell = grid[y][x]
            if not isinstance(cell, (list, tuple)) or len(cell) < 3:
                continue
            edges = cell[2]
            if not isinstance(edges, (list, tuple)):
                continue

            for i in range(6):
                if i >= len(edges):
                    continue
                edge = edges[i]
                if not isinstance(edge, (list, tuple)) or len(edge) < 2:
                    continue
                marker = edge[1]
                if marker is None:
                    continue

                even = x % 2 == 0
                dx, dy = (t_even if even else t_odd)[i]
                nx, ny = x + dx, y + dy

                if 0 <= nx < W and 0 <= ny < H:
                    ncell = grid[ny][nx]
                    if not isinstance(ncell, (list, tuple)) or len(ncell) < 3:
                        continue
                    nedges = ncell[2]
                    if not isinstance(nedges, (list, tuple)):
                        continue
                    opp = (i + 3) % 6
                    if opp >= len(nedges):
                        continue
                    ne = nedges[opp]
                    if not isinstance(ne, (list, tuple)) or len(ne) < 2:
                        continue
                    if ne[1] is None:
                        new_nedges = list(nedges)
                        new_nedges[opp] = (ne[0], marker)
                        grid[ny][nx] = (ncell[0], ncell[1], tuple(new_nedges))
                        count += 1

    print(f"[symetrize] {count} marqueurs symétrisés (flat-top odd-q)")

# ===========================================================================
# 3.D) RÉCONCILIATION BIOME ↔ ÉLÉVATION (v2.19.11)
# ===========================================================================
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
    Version de réconciliation qui extrait le biome depuis la grille
    (utilisée pour le niveau tactique où biome_map n'est pas retourné).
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

# ===========================================================================
# 3.E) CROP PAR BOUNDING BOX AVEC TAILLE MINIMALE (v2.19.23)
# ===========================================================================
def _region_bbox(realm, region_id):
    """
    Calcule la bounding box (x0, y0, x1, y1) inclusive d'une région politique.
    Retourne None si la région n'existe pas ou est vide.
    """
    if not realm or region_id is None:
        return None
    h = len(realm)
    w = len(realm[0]) if h > 0 else 0
    min_x, min_y, max_x, max_y = w, h, -1, -1
    for y in range(h):
        for x in range(w):
            if realm[y][x] == region_id:
                min_x, max_x = min(min_x, x), max(max_x, x)
                min_y, max_y = min(min_y, y), max(max_y, y)
    if max_x < 0:
        return None
    return (min_x, min_y, max_x, max_y)

def _crop_bbox(parent_biome, parent_elev, bbox, pad=1, min_w=10, min_h=7):
    """
    Crop strict de la bbox (+ padding) depuis le parent, avec taille minimale garantie.
    
    FIX v2.19.23 : Si le crop résultant est plus petit que (min_w, min_h),
    la bbox est étendue dans les directions possibles (en restant dans les
    limites du parent).
    
    RETOURNE : (crop_biome, crop_elev, crop_w, crop_h, bbox_effective)
    """
    p_h = len(parent_biome)
    p_w = len(parent_biome[0]) if p_h > 0 else 0
    
    # 1. Appliquer le pad initial
    x0 = max(0, bbox[0] - pad)
    y0 = max(0, bbox[1] - pad)
    x1 = min(p_w - 1, bbox[2] + pad)
    y1 = min(p_h - 1, bbox[3] + pad)
    
    # 2. Étendre pour atteindre min_w
    current_w = x1 - x0 + 1
    while current_w < min_w:
        extended = False
        if x0 > 0:
            x0 -= 1
            extended = True
        if x1 < p_w - 1:
            x1 += 1
            extended = True
        if not extended:
            break
        current_w = x1 - x0 + 1
    
    # 3. Étendre pour atteindre min_h
    current_h = y1 - y0 + 1
    while current_h < min_h:
        extended = False
        if y0 > 0:
            y0 -= 1
            extended = True
        if y1 < p_h - 1:
            y1 += 1
            extended = True
        if not extended:
            break
        current_h = y1 - y0 + 1
    
    # 4. Extraire le crop
    crop_biome = [list(parent_biome[y][x0:x1+1]) for y in range(y0, y1+1)]
    crop_elev = [list(parent_elev[y][x0:x1+1]) for y in range(y0, y1+1)]
    
    crop_w = x1 - x0 + 1
    crop_h = y1 - y0 + 1
    
    # 5. Bbox effective (après extension)
    bbox_effective = (x0, y0, x1, y1)
    
    return crop_biome, crop_elev, crop_w, crop_h, bbox_effective

def _get_region_center(realm, region_id):
    """
    Calcule le centre de masse (x, y) d'une région politique.
    Fallback sur le centre géographique si région introuvable.
    """
    if not realm or region_id is None:
        h = len(realm) if realm else 10
        w = len(realm[0]) if realm and realm[0] else 10
        return w // 2, h // 2
    
    h = len(realm)
    w = len(realm[0]) if h > 0 else 0
    sx, sy, n = 0, 0, 0
    for y in range(h):
        for x in range(w):
            if realm[y][x] == region_id:
                sx += x
                sy += y
                n += 1
    if n > 0:
        return sx // n, sy // n
    return w // 2, h // 2

# ===========================================================================
# 3.F) BRUIT DE DÉTAIL AVEC OPTIMISATION SKIP (NOUVEAU v2.19.25)
# ===========================================================================
def _add_detail_noise(biome_map, elev_map, seed, amplitude=0.15):
    """
    Ajoute du bruit FBM haute fréquence à l'élévation et recalcule les biomes.
    
    OPTIMISATION v2.19.25 : Si amplitude == 0.0, retour immédiat pour éviter
    les calculs inutiles (le crop reste strictement identique au parent).
    """
    # ✅ OPTIMISATION v2.19.25 : Skip complet si pas de bruit demandé
    if amplitude == 0.0:
        return biome_map, elev_map

    h = len(elev_map)
    w = len(elev_map[0]) if h > 0 else 0
    new_elev = [[0.0] * w for _ in range(h)]
    
    config = GH.HexMapConfig()
    config.seed = seed
    
    for y in range(h):
        for x in range(w):
            noise = fbm(x, y, seed + 5000, scale=2.0, octaves=2) * amplitude
            noise = noise - (amplitude / 2.0)
            val = elev_map[y][x] + noise
            new_elev[y][x] = max(0.0, min(1.0, val))
    
    new_biome = GH.compute_biome_from_elev(new_elev, config)
    return new_biome, new_elev

# ===========================================================================
# 3.G) CALCUL DE DENSITÉ DYNAMIQUE (NOUVEAU v2.19.27)
# ===========================================================================
CELLS_PER_REGION = 15
CELLS_PER_REGION_TACTIQUE = 8
MIN_REGIONS = 2

def _compute_dynamic_region_count(grid_w, grid_h, cells_per_region=CELLS_PER_REGION):
    """
    Calcule le nombre de régions enfants basé sur la surface réelle de la grille.
    """
    total_cells = grid_w * grid_h
    num_regions = max(MIN_REGIONS, total_cells // cells_per_region)
    num_regions = min(num_regions, total_cells - 1)
    return num_regions

# ===========================================================================
# 3.H) NORMALISATION STR/INT POUR COMBATS (NOUVEAU v2.19.28)
# ===========================================================================
def _normalize_regions_keys(monde: dict) -> dict:
    """
    FIX v2.19.28 : Convertit les clés string de monde["regions"] en int.
    
    json.load() produit toujours des clés string, mais le frontend envoie
    des IDs numériques (int). Cette fonction crée une copie shallow avec
    les clés converties en int pour que CB.resoudre_bataille() fonctionne.
    
    La sauvegarde ultérieure re-sérialisera en JSON (clés string),
    donc la persistance reste cohérente.
    """
    if not monde or "regions" not in monde:
        return monde
    
    regions = monde["regions"]
    normalized = {}
    for k, v in regions.items():
        try:
            normalized[int(k)] = v
        except (ValueError, TypeError):
            # Clé non numérique (ex: "capitale") → garder en string
            normalized[k] = v
    
    # Copie shallow pour ne pas muter l'original
    monde_norm = dict(monde)
    monde_norm["regions"] = normalized
    return monde_norm


def _region_exists(monde: dict, region_id) -> bool:
    """
    Vérifie l'existence d'une région, quel que soit le type de clé (str ou int).
    """
    regions = monde.get("regions", {})
    if region_id in regions:
        return True
    if str(region_id) in regions:
        return True
    try:
        if int(region_id) in regions:
            return True
    except (ValueError, TypeError):
        pass
    return False


def _list_available_region_ids(monde: dict):
    """
    Retourne la liste triée des IDs de régions numériques disponibles.
    """
    regions = monde.get("regions", {})
    ids = []
    for k in regions.keys():
        try:
            ids.append(int(k))
        except (ValueError, TypeError):
            pass
    return sorted(ids)

# ===========================================================================
# 4) HÉRITAGE FRACTAL PAR BBOX (v2.19.23)
# ===========================================================================
def _apply_biome_inheritance(biome_map, dominant_biome, seed, strength=0.60):
    if not dominant_biome or dominant_biome == "EA":
        return

    incompatible = set()
    if dominant_biome in ("PL", "FO", "MA", "DE", "MO"):
        incompatible = {"TU", "JU", "CD"}
    elif dominant_biome == "TU":
        incompatible = {"JU", "CD", "DE"}
    elif dominant_biome == "JU":
        incompatible = {"TU", "CD", "DE"}
    elif dominant_biome == "CD":
        incompatible = {"TU", "JU", "FO", "MA"}

    h = len(biome_map)
    w = len(biome_map[0])
    rng = random.Random(seed)

    for y in range(h):
        for x in range(w):
            cur = biome_map[y][x]
            if cur is None or cur == "EA":
                continue
            if cur in incompatible:
                biome_map[y][x] = dominant_biome
            elif cur != dominant_biome and rng.random() < strength:
                biome_map[y][x] = dominant_biome

def _generate_hex_level_by_bbox(parent_grid, parent_biome_map, parent_elev_map,
                                 parent_realm, region_id, seed, level_name, level_params):
    """
    Génère un niveau enfant par CROP de la bbox d'une région parente + bruit de détail.
    
    RETOURNE :
      (grid, elev_map, biome_map, bbox_originale, bbox_effective, crop_w, crop_h)
    """
    print(f"[{level_name}] Génération par crop bbox de la région {region_id}...")

    bbox_originale = _region_bbox(parent_realm, region_id)
    
    if bbox_originale is None:
        print(f"[{level_name}] ⚠️  Région {region_id} introuvable, fallback sur crop centré")
        default_w = level_params.get('default_w', 10)
        default_h = level_params.get('default_h', 7)
        cx, cy = len(parent_realm[0]) // 2, len(parent_realm) // 2
        bbox_originale = (cx - default_w // 2, cy - default_h // 2, 
                         cx + default_w // 2 - 1, cy + default_h // 2 - 1)
    
    min_w = level_params.get('min_w', 10)
    min_h = level_params.get('min_h', 7)
    pad = level_params.get('pad', 1)
    
    biome_map, elev_map, crop_w, crop_h, bbox_effective = _crop_bbox(
        parent_biome_map, parent_elev_map, bbox_originale, 
        pad=pad, min_w=min_w, min_h=min_h
    )
    
    bbox_with_pad_only = (
        max(0, bbox_originale[0] - pad),
        max(0, bbox_originale[1] - pad),
        min(len(parent_biome_map[0]) - 1, bbox_originale[2] + pad),
        min(len(parent_biome_map) - 1, bbox_originale[3] + pad)
    )
    if bbox_effective != bbox_with_pad_only:
        print(f"[{level_name}] ⚠️  Bbox étendue pour taille minimale : "
              f"{bbox_originale} → {bbox_effective} ({crop_w}x{crop_h}, min={min_w}x{min_h})")
    else:
        print(f"[{level_name}] Crop bbox={bbox_originale}, pad={pad}, "
              f"taille={crop_w}x{crop_h} (min={min_w}x{min_h})")
    
    amplitude = level_params.get('detail_amplitude', 0.0)
    print(f"[{level_name}] Ajout bruit de détail (amplitude={amplitude})")
    biome_map, elev_map = _add_detail_noise(biome_map, elev_map, seed, amplitude)
    
    dominant = GH.calculer_biome_dominant(parent_grid, exclure={"EA"})
    if not dominant:
        dominant = "PL"
    print(f"[{level_name}] Biome dominant hérité : {dominant}")
    _apply_biome_inheritance(biome_map, dominant, seed, strength=0.50)
    
    elev_map = _reconcile_elevation_with_biome(biome_map, elev_map)
    print(f"[{level_name}] Élévation réconciliée avec les biomes")
    
    grid = GH.generer_hex(crop_w, crop_h, seed=seed, biome_map=biome_map)
    
    GH.add_rivers(grid, elev_map, seed,
                  num_rivers=level_params.get('river_count', 2),
                  mountain_level=level_params.get('mountain_level', 0.62),
                  max_len=300)
    GH.add_routes(grid, seed, num_routes=level_params.get('route_count', 2))
    _symetrize_markers(grid)
    GH.add_smart_features(grid, elev_map, seed,
                          num_features=level_params.get('feature_count', 5))
    GH.replace_tiles_with_traversals(grid, elev_map, seed)
    
    print(f"[{level_name}] OK. Distribution: {GH.count_biomes(grid)}")
    return grid, elev_map, biome_map, bbox_originale, bbox_effective, crop_w, crop_h

# ===========================================================================
# 4.B) SAUVEGARDE/CHARGEMENT AVEC COMPRESSION GZIP (v2.14)
# ===========================================================================
def _save_json(path, data, compress=True):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)

    json_str = json.dumps(data, indent=2, ensure_ascii=False)

    if compress and len(json_str) > GZIP_THRESHOLD:
        path_gz = path.with_suffix(path.suffix + '.gz')
        with gzip.open(path_gz, 'wt', encoding='utf-8') as f:
            f.write(json_str)
        if path.exists():
            path.unlink()
    else:
        with open(path, "w", encoding="utf-8") as f:
            f.write(json_str)

    return path

def _load_json(path):
    path = Path(path)
    path_gz = path.with_suffix(path.suffix + '.gz')

    if path_gz.exists():
        with gzip.open(path_gz, 'rt', encoding='utf-8') as f:
            return json.load(f)
    elif path.exists():
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    else:
        return None

def _save_grid_hex(path, grid):
    data = GH.serialiser_grid_hex(grid)
    _save_json(path, data, compress=True)

def _load_grid_hex(path):
    data = _load_json(path)
    if data is None:
        return None
    return GH.deserialiser_grid_hex(data)

# ===========================================================================
# 4.C) PERSISTANCE DE L'ÉLÉVATION (v2.19.8)
# ===========================================================================
def _to_elev_payload(elev_map, w, h):
    if elev_map is None:
        return None
    if hasattr(elev_map, "tolist"):
        try:
            rows = elev_map.tolist()
        except Exception:
            return None
    elif isinstance(elev_map, (list, tuple)):
        rows = [list(r) if isinstance(r, (list, tuple)) else r for r in elev_map]
    else:
        return None

    if not rows or not isinstance(rows[0], (list, tuple)):
        return None

    clean = []
    for r in rows:
        cr = []
        for v in r:
            try:
                cr.append(round(float(v), 4))
            except (TypeError, ValueError):
                return None
        clean.append(cr)

    if not clean or not clean[0]:
        return None

    return {
        "w": len(clean[0]) if clean else w,
        "h": len(clean),
        "elev": clean,
    }

def _save_elev(path, elev_map, w, h):
    payload = _to_elev_payload(elev_map, w, h)
    if payload is None:
        return None
    return _save_json(path, payload, compress=True)

# ===========================================================================
# 5) HELPERS POLITIQUE HIÉRARCHIQUE
# ===========================================================================
def _upsample_realm(parent_realm, pw, ph, cw, ch):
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

def _save_politique(path, pol, bords, peages):
    data = {
        "realm": pol["realm"],
        "caps": pol["caps"],
        "regions": pol["regions"],
        "bords": [list(b) for b in bords],
        "peages": [
            {
                "pair": [list(p["pair"][0]), list(p["pair"][1])],
                "regions": list(p["regions"]),
            }
            for p in peages
        ],
    }
    _save_json(path, data, compress=False)

def _load_politique(path):
    path = Path(path)
    data = _load_json(path)
    if data is None:
        return None, [], []
    try:
        pol = {
            "realm": data.get("realm"),
            "caps": [tuple(c) for c in data.get("caps", [])],
            "regions": data.get("regions", []),
        }
        bords = [tuple(b) for b in data.get("bords", [])]
        peages = data.get("peages", [])
        return pol, bords, peages
    except Exception as ex:
        print(f"[WARN] Chargement {path} échoué : {ex}")
        return None, [], []

# ===========================================================================
# 6) HÉRALDIQUE HIÉRARCHIQUE (v2.12)
# ===========================================================================
def _generer_fiches_heraldiques(pol_continent, pol_royaume, pol_duche, pol_tactique,
                                 grid_continent, grid_royaume, grid_duche, grid_tactique,
                                 c_seed, noms_royaumes_pris):
    print(f"[heraldique] Génération des fiches hiérarchiques (seed={c_seed})...")

    fiche_continent = HH.generer_fiche_region(
        niveau="continent",
        nom=None,
        biome_dominant=_biome_dominant_grid(grid_continent),
        contexte="interieur_royaume",
        seed=c_seed,
    )
    noms_royaumes_pris.add(fiche_continent["nom"])

    fiches_royaumes = []
    parent_blason_royaume = fiche_continent["blason"]

    for i, region in enumerate(pol_continent.get("regions", [])):
        rid = region["id"]
        biome = _biome_dominant_region(grid_continent, pol_continent["realm"], rid)
        contexte = _contexte_dominant_region(pol_continent["realm"], rid,
                                              _precompute_contexte(grid_continent, pol_continent, c_seed))

        nom_region = region.get("nom")
        if nom_region and _est_nom_par_defaut(nom_region):
            nom_region = None

        fiche = HH.generer_fiche_region(
            niveau="royaume",
            nom=nom_region,
            biome_dominant=biome,
            contexte=contexte,
            seed=c_seed + 100 + rid * 10,
            parent_blason=parent_blason_royaume,
        )

        if fiche["nom"] in noms_royaumes_pris:
            suffixe = 0
            while f"{fiche['nom']}-{suffixe}" in noms_royaumes_pris:
                suffixe += 1
            fiche["nom"] = f"{fiche['nom']}-{suffixe}"
        noms_royaumes_pris.add(fiche["nom"])

        region["nom"] = fiche["nom"]
        region["titre"] = fiche["titre"]
        region["blason"] = fiche["blason"]
        region["devise"] = fiche["devise"]

        fiches_royaumes.append(fiche)

    fiches_duches = []
    for fiche_royaume in fiches_royaumes:
        regions_duche = [r for r in pol_royaume.get("regions", [])
                        if r.get("parent_id") == fiche_royaume.get("region_id_orig",
                                                                  fiches_royaumes.index(fiche_royaume))]

        for j, region_duche in enumerate(regions_duche):
            rid = region_duche["id"]
            biome = _biome_dominant_region(grid_royaume, pol_royaume["realm"], rid)

            nom_region = region_duche.get("nom")
            if nom_region and _est_nom_par_defaut(nom_region):
                nom_region = None

            fiche = HH.generer_fiche_region(
                niveau="duche",
                nom=nom_region,
                biome_dominant=biome,
                contexte="interieur_royaume",
                seed=c_seed + 2000 + rid * 10,
                parent_nom=fiche_royaume["nom"],
                parent_blason=fiche_royaume["blason"],
            )

            if fiche["nom"] in noms_royaumes_pris:
                suffixe = 0
                while f"{fiche['nom']}-{suffixe}" in noms_royaumes_pris:
                    suffixe += 1
                fiche["nom"] = f"{fiche['nom']}-{suffixe}"
            noms_royaumes_pris.add(fiche["nom"])

            region_duche["nom"] = fiche["nom"]
            region_duche["titre"] = fiche["titre"]
            region_duche["blason"] = fiche["blason"]
            region_duche["devise"] = fiche["devise"]

            fiches_duches.append(fiche)

    fiches_baronnies = []
    nb_baronnies = min(8, len(pol_tactique.get("regions", [])))

    for k in range(nb_baronnies):
        region_tact = pol_tactique["regions"][k] if k < len(pol_tactique["regions"]) else None
        if not region_tact:
            continue

        rid = region_tact["id"]
        biome = _biome_dominant_region(grid_tactique, pol_tactique["realm"], rid)

        parent_duche = fiches_duches[k % len(fiches_duches)] if fiches_duches else None

        nom_region = region_tact.get("nom")
        if nom_region and _est_nom_par_defaut(nom_region):
            nom_region = None

        fiche = HH.generer_fiche_region(
            niveau="baronnie",
            nom=nom_region,
            biome_dominant=biome,
            contexte="interieur_royaume",
            seed=c_seed + 3000 + rid * 10,
            parent_nom=parent_duche["nom"] if parent_duche else None,
            parent_blason=parent_duche["blason"] if parent_duche else None,
        )

        if fiche["nom"] in noms_royaumes_pris:
            suffixe = 0
            while f"{fiche['nom']}-{suffixe}" in noms_royaumes_pris:
                suffixe += 1
            fiche["nom"] = f"{fiche['nom']}-{suffixe}"
        noms_royaumes_pris.add(fiche["nom"])

        region_tact["nom"] = fiche["nom"]
        region_tact["titre"] = fiche["titre"]
        region_tact["blason"] = fiche["blason"]
        region_tact["devise"] = fiche["devise"]

        fiches_baronnies.append(fiche)

    fiches_simples = []
    for fiche in fiches_royaumes:
        fiches_simples.append({
            "nom": fiche["nom"],
            "titre": fiche["titre"]["titre_complet"],
            "devise": fiche["devise"],
            "blason_description": fiche["blason"]["description"],
        })

    print(f"[heraldique] ✅ {len(fiches_royaumes)} royaumes, {len(fiches_duches)} duchés, {len(fiches_baronnies)} baronnies")

    return {
        "continent": fiche_continent,
        "royaumes": fiches_royaumes,
        "duches": fiches_duches,
        "baronnies": fiches_baronnies,
        "fiches_simples": fiches_simples,
    }

def _biome_dominant_grid(grid):
    biomes = {}
    h = len(grid)
    w = len(grid[0]) if h > 0 else 0
    for y in range(h):
        for x in range(w):
            tile = grid[y][x][0]
            fam = tile["fam"]
            biomes[fam] = biomes.get(fam, 0) + 1
    return max(biomes, key=biomes.get) if biomes else "PL"

def _biome_dominant_region(grid, realm, region_id):
    biomes = {}
    h = len(grid)
    w = len(grid[0]) if h > 0 else 0
    for y in range(h):
        for x in range(w):
            if realm[y][x] == region_id:
                tile = grid[y][x][0]
                fam = tile["fam"]
                biomes[fam] = biomes.get(fam, 0) + 1
    return max(biomes, key=biomes.get) if biomes else "PL"

def _precompute_contexte(grid, pol, seed):
    try:
        return RH.precompute_hex(grid, pol, seed=seed)
    except Exception as e:
        print(f"[WARN] _precompute_contexte échoué : {e}")
        return None

def _contexte_dominant_region(realm, region_id, P):
    if P is None:
        return "interieur_royaume"

    contextes = {}
    h = len(realm)
    w = len(realm[0]) if h > 0 else 0

    for y in range(h):
        for x in range(w):
            if realm[y][x] == region_id:
                try:
                    ctx = RH.get_contexte_hex(P, x, y)
                    ctx_type = ctx["contexte_type"]
                    contextes[ctx_type] = contextes.get(ctx_type, 0) + 1
                except Exception:
                    pass

    return max(contextes, key=contextes.get) if contextes else "interieur_royaume"

# ===========================================================================
# 7) CONSTRUCTION D'UN CONTINENT (v2.19.27 : DENSITÉ DYNAMIQUE)
# ===========================================================================
def _build_continent(cb, c_seed, w, h, royaumes, ans, job, cid, nom_continent,
                     noms_royaumes_pris=None, noms_lock=None):
    print(f"[_build_continent cid={cid}] w={w}, h={h}, royaumes={royaumes}")

    job.stage = f"Continent {cid} ({nom_continent}): pipeline crop bbox densité dynamique"
    job.pct = 5

    # ===========================================================================
    # NIVEAU 1 : CONTINENT (Génération complète FBM + Océan côtier)
    # ===========================================================================
    print(f"[continent] Génération complète {w}x{h}...")
    hex_config = {
        "sea_level": 0.30, "continental_scale": 6.0, "mountain_level": 0.62,
        "temp_range": (0.0, 1.0), "river_count": 5, "route_count": 3, "feature_count": 20
    }
    h_config = GH.HexMapConfig()
    h_config.seed = c_seed
    h_config.w = w
    h_config.h = h
    h_config.ocean_border_strength = 0.45
    h_config.coastal_fringe_strength = 0.0
    for k, v in hex_config.items():
        setattr(h_config, k, v)
    
    biome_map_c, elev_map_c, _, _ = GH.make_biome_map_advanced(w, h, h_config)
    elev_map_c = _reconcile_elevation_with_biome(biome_map_c, elev_map_c)
    print(f"[continent] Élévation réconciliée avec les biomes")

    grid_continent = GH.generer_hex(w, h, seed=c_seed, biome_map=biome_map_c)
    GH.add_rivers(grid_continent, elev_map_c, c_seed, num_rivers=5, max_len=300)
    GH.add_routes(grid_continent, c_seed, num_routes=3)
    _symetrize_markers(grid_continent)
    GH.add_smart_features(grid_continent, elev_map_c, c_seed, num_features=20)
    GH.replace_tiles_with_traversals(grid_continent, elev_map_c, c_seed)
    _save_grid_hex(cb / "grid_continent.json", grid_continent)
    _save_elev(cb / "elev_continent.json", elev_map_c, w, h)
    job.pct = 20

    pol_continent = PH.calcul_politique_hex_contraint(
        grid_continent, c_seed, num_regions=royaumes, parent_realm=None
    )
    bords_continent, peages_continent = PH.bords_politique_hex(pol_continent["realm"], w, h)
    _save_politique(cb / "pol_continent.json", pol_continent, bords_continent, peages_continent)
    job.pct = 25

    # ===========================================================================
    # NIVEAU 2 : ROYAUME (Crop bbox région 0 + taille min 10×7, SANS bruit)
    # ===========================================================================
    bbox_royaume = _region_bbox(pol_continent["realm"], 0)
    print(f"[royaume] Bbox région 0 du continent : {bbox_royaume}")
    
    grid_royaume, elev_royaume, biome_map_r, bbox_r_orig, bbox_r_eff, rw, rh = _generate_hex_level_by_bbox(
        grid_continent, biome_map_c, elev_map_c,
        pol_continent["realm"], 0,
        c_seed + 1000, "Royaume",
        {
            "sea_level": 0.25, "mountain_level": 0.65,
            "river_count": 3, "route_count": 2, "feature_count": 10,
            "detail_amplitude": 0.0,
            "pad": 1,
            "min_w": 10, "min_h": 7,
        }
    )
    _save_grid_hex(cb / "grid_royaume.json", grid_royaume)
    _save_elev(cb / "elev_royaume.json", elev_royaume, rw, rh)
    job.pct = 40

    num_duches = _compute_dynamic_region_count(rw, rh, CELLS_PER_REGION)
    print(f"[royaume] Surface {rw}x{rh} = {rw*rh} cases → {num_duches} duchés générés (densité={CELLS_PER_REGION})")

    pol_royaume = PH.calcul_politique_hex_contraint(
        grid_royaume, c_seed + 2000, num_regions=num_duches, parent_realm=None
    )
    bords_royaume, peages_royaume = PH.bords_politique_hex(pol_royaume["realm"], rw, rh)
    _save_politique(cb / "pol_royaume.json", pol_royaume, bords_royaume, peages_royaume)
    job.pct = 50

    # ===========================================================================
    # NIVEAU 3 : DUCHÉ (Crop bbox région 0 du royaume + taille min 10×7, SANS bruit)
    # ===========================================================================
    bbox_duche = _region_bbox(pol_royaume["realm"], 0)
    print(f"[duche] Bbox région 0 du royaume : {bbox_duche}")
    
    grid_duche, elev_duche, biome_map_d, bbox_d_orig, bbox_d_eff, dw, dh = _generate_hex_level_by_bbox(
        grid_royaume, biome_map_r, elev_royaume,
        pol_royaume["realm"], 0,
        c_seed + 3000, "Duché",
        {
            "sea_level": 0.20, "mountain_level": 0.70,
            "river_count": 2, "route_count": 2, "feature_count": 8,
            "detail_amplitude": 0.0,
            "pad": 1,
            "min_w": 10, "min_h": 7,
        }
    )
    _save_grid_hex(cb / "grid_duche.json", grid_duche)
    _save_elev(cb / "elev_duche.json", elev_duche, dw, dh)
    job.pct = 60

    num_tactique = _compute_dynamic_region_count(dw, dh, CELLS_PER_REGION)
    print(f"[duche] Surface {dw}x{dh} = {dw*dh} cases → {num_tactique} régions tactiques générées")

    pol_duche = PH.calcul_politique_hex_contraint(
        grid_duche, c_seed + 4000, num_regions=num_tactique, parent_realm=None
    )
    bords_duche, peages_duche = PH.bords_politique_hex(pol_duche["realm"], dw, dh)
    _save_politique(cb / "pol_duche.json", pol_duche, bords_duche, peages_duche)
    job.pct = 70

    # ===========================================================================
    # NIVEAU 4 : TACTIQUE (Crop bbox région 0 du duché + taille min 10×10, SANS bruit)
    # ===========================================================================
    bbox_tactique = _region_bbox(pol_duche["realm"], 0)
    print(f"[tactique] Bbox région 0 du duché : {bbox_tactique}")
    
    grid_tactique, elev_tactique, biome_map_t, bbox_t_orig, bbox_t_eff, tw, th = _generate_hex_level_by_bbox(
        grid_duche, biome_map_d, elev_duche,
        pol_duche["realm"], 0,
        c_seed + 5000, "Tactique",
        {
            "sea_level": 0.20, "mountain_level": 0.75,
            "river_count": 2, "route_count": 2, "feature_count": 10,
            "detail_amplitude": 0.0,
            "pad": 1,
            "min_w": 10, "min_h": 10,
        }
    )
    
    elev_tactique = _reconcile_elevation_with_grid(grid_tactique, elev_tactique)
    print(f"[tactique] Élévation réconciliée avec la grille finale (2/2)")
    
    _symetrize_markers(grid_tactique)
    _save_grid_hex(cb / "grid_tactique.json", grid_tactique)
    _save_elev(cb / "elev_tactique.json", elev_tactique, tw, th)
    job.pct = 80

    num_baronnies = _compute_dynamic_region_count(tw, th, CELLS_PER_REGION_TACTIQUE)
    print(f"[tactique] Surface {tw}x{th} = {tw*th} cases → {num_baronnies} subdivisions tactiques")

    pol_tactique = PH.calcul_politique_hex_contraint(
        grid_tactique, c_seed + 6000, num_regions=num_baronnies, parent_realm=None
    )
    bords_tactique, peages_tactique = PH.bords_politique_hex(pol_tactique["realm"], tw, th)
    _save_politique(cb / "pol_tactique.json", pol_tactique, bords_tactique, peages_tactique)
    job.pct = 85

    _save_json(cb / "monde_hex.json", {
        "realm": pol_tactique["realm"],
        "caps": pol_tactique["caps"],
        "royaumes": pol_tactique["regions"],
        "bords": [list(b) for b in bords_tactique],
        "peages": [
            {
                "pair": [list(p["pair"][0]), list(p["pair"][1])],
                "royaumes": list(p["regions"]),
            }
            for p in peages_tactique
        ],
    }, compress=False)

    # ===========================================================================
    # PARTIE C : HÉRALDIQUE HIÉRARCHIQUE
    # ===========================================================================
    job.stage = f"Continent {cid}: heraldique hiérarchique"
    job.pct = 87

    if noms_lock is not None:
        with noms_lock:
            local_noms = set(noms_royaumes_pris)
    else:
        if noms_royaumes_pris is None:
            noms_royaumes_pris = set()
        local_noms = noms_royaumes_pris

    fiches_heraldiques = _generer_fiches_heraldiques(
        pol_continent, pol_royaume, pol_duche, pol_tactique,
        grid_continent, grid_royaume, grid_duche, grid_tactique,
        c_seed, local_noms
    )

    if noms_lock is not None:
        with noms_lock:
            noms_royaumes_pris.update(local_noms)

    _save_json(cb / "fiches_heraldique.json", {
        "continent": fiches_heraldiques["continent"],
        "royaumes": fiches_heraldiques["royaumes"],
        "duches": fiches_heraldiques["duches"],
        "baronnies": fiches_heraldiques["baronnies"],
    }, compress=True)

    _save_json(cb / "fiches.json", fiches_heraldiques["fiches_simples"], compress=False)

    nom_continent = fiches_heraldiques["continent"]["nom"]
    job.pct = 88

    # ===========================================================================
    # PARTIE D : RENCONTRES & TABLES RÉGIONALES
    # ===========================================================================
    job.stage = f"Continent {cid}: rencontres hexagonales"
    job.pct = 89

    P = RH.precompute_hex(grid_tactique, pol_tactique, seed=c_seed)
    tables, fam_sit = RH.tables_regionales_dyn_hex(grid_tactique, P)

    _save_json(cb / "tables_hex.json",
               {"tables": tables, "fam_sit": {k: sorted(v) for k, v in fam_sit.items()}},
               compress=True)
    job.pct = 90

    # ===========================================================================
    # PARTIE E : DYNAMIQUE HEXAGONALE
    # ===========================================================================
    job.stage = f"Continent {cid}: monde dynamique"
    job.pct = 91

    monde_dynamique = None
    try:
        monde_dynamique = DH.construire_monde_hex(
            pol_tactique, fiches_heraldiques, seed=c_seed, grid_tactique=grid_tactique
        )
        DH.chronique_hex(
            monde_dynamique, annees=5, seed=c_seed, P=P,
            style_narratif="annales_royales"
        )
        DH.sauvegarder_monde(monde_dynamique, cb / "monde_dynamique.json")

        stats_dyn = DH.get_statistiques_monde(monde_dynamique)
        print(f"[dynamique] Monde dynamique : année {stats_dyn['annee']}, "
              f"moral {stats_dyn['moral_moyen']*100:.0f}%, "
              f"tension {stats_dyn['tension_moyenne']*100:.0f}%, "
              f"{stats_dyn['nb_guerres']} guerres")
    except Exception as e:
        print(f"[WARN] Monde dynamique échoué : {e}")

    job.pct = 92

    # ===========================================================================
    # PARTIE E.5 : MÉTÉO INITIALE (v2.15)
    # ===========================================================================
    job.stage = f"Continent {cid}: météo initiale"
    job.pct = 93

    try:
        meteo_continent = None
        for mois in range(60):
            meteo_continent = MH.generer_meteo_continent(
                grid_tactique, pol_tactique, mois, c_seed + mois
            )

        MH.sauvegarder_meteo(meteo_continent, cb / "meteo.json")
        print(f"[meteo] Météo initiale générée : {len(meteo_continent)} régions")
    except Exception as e:
        print(f"[WARN] Météo initiale échoué : {e}")

    job.pct = 94

    # ===========================================================================
    # PARTIE F : PNJ POLITIQUES - COURS ROYALES
    # ===========================================================================
    job.stage = f"Continent {cid}: cours royales"
    job.pct = 95

    cours_royales = None
    try:
        cours_royales = PH_PNJ.generer_cours_royales_monde(
            fiches_heraldiques, monde_dynamique, seed=c_seed
        )
        PH_PNJ.sauvegarder_cours_royales(cours_royales, cb / "cours_royales.json")
        print(f"[pnj] Cours royales : {cours_royales['meta']['nb_royaumes']} royaumes, "
              f"{cours_royales['meta']['nb_duches']} duchés, "
              f"{cours_royales['meta']['nb_baronnies']} baronnies")
    except Exception as e:
        print(f"[WARN] Cours royales échoué : {e}")

    job.pct = 96

    # ===========================================================================
    # PARTIE G : QUÊTES NARRATIVES AVEC PNJ DONNEURS
    # ===========================================================================
    job.stage = f"Continent {cid}: quêtes narratives (avec PNJ)"
    job.pct = 97

    nombre_quetes = max(10, royaumes * 5)
    quetes = QH.generer_lot_quetes(
        grid_tactique, P,
        nombre=nombre_quetes,
        seed=c_seed + 5000,
        monde_dynamique=monde_dynamique
    )
    QH.sauvegarder_quetes(quetes, cb / "quetes_hex.json")
    print(f"[quetes] Continent {cid} : {len(quetes)} quêtes générées (avec PNJ donneurs)")
    job.pct = 98

    # ===========================================================================
    # PARTIE H : MÉTADONNÉES (v2.19.27 : densité dynamique)
    # ===========================================================================
    nb_royaumes = len(fiches_heraldiques["royaumes"])
    print(f"[meta] nb_royaumes = {nb_royaumes} (générés), {royaumes} (demandés)")

    _save_json(cb / "meta.json", {
        "seed": c_seed, "w": w, "h": h, "royaumes": royaumes, "ans": ans,
        "name": nom_continent, "created": time.time(),
        "nb_royaumes": nb_royaumes,
        "architecture": "crop_bbox_v2.19.27",
        "levels": {
            "continent": {"w": w, "h": h, "scale": "25km"},
            "royaume": {"w": rw, "h": rh, "scale": "5km", 
                        "crop_bbox_originale": list(bbox_r_orig),
                        "crop_bbox_effective": list(bbox_r_eff),
                        "detail_amplitude": 0.0, "min_size": "10x7",
                        "num_duches": num_duches, "density": CELLS_PER_REGION},
            "duche": {"w": dw, "h": dh, "scale": "1km",
                      "crop_bbox_originale": list(bbox_d_orig),
                      "crop_bbox_effective": list(bbox_d_eff),
                      "detail_amplitude": 0.0, "min_size": "10x7",
                      "num_regions_tactiques": num_tactique, "density": CELLS_PER_REGION},
            "tactique": {"w": tw, "h": th, "scale": "25m",
                         "crop_bbox_originale": list(bbox_t_orig),
                         "crop_bbox_effective": list(bbox_t_eff),
                         "detail_amplitude": 0.0, "min_size": "10x10",
                         "num_subdivisions": num_baronnies, "density": CELLS_PER_REGION_TACTIQUE},
        },
        "quetes_count": len(quetes),
        "heraldique": {
            "continent": fiches_heraldiques["continent"]["nom"],
            "royaumes_count": nb_royaumes,
            "duches_count": len(fiches_heraldiques["duches"]),
            "baronnies_count": len(fiches_heraldiques["baronnies"]),
        },
        "dynamique": {
            "annees_simulees": 5,
            "disponible": monde_dynamique is not None,
        },
        "pnj": {
            "cours_royales_generees": cours_royales is not None,
        },
        "elevation": {
            "continent": (cb / "elev_continent.json").exists() or (cb / "elev_continent.json.gz").exists(),
            "royaume": (cb / "elev_royaume.json").exists() or (cb / "elev_royaume.json.gz").exists(),
            "duche": (cb / "elev_duche.json").exists() or (cb / "elev_duche.json.gz").exists(),
            "tactique": (cb / "elev_tactique.json").exists() or (cb / "elev_tactique.json.gz").exists(),
        },
        "crop_fractal": {
            "enabled": True,
            "method": "bbox_with_min_size",
            "continent_bbox": list(bbox_royaume) if bbox_royaume else None,
            "royaume_bbox_originale": list(bbox_r_orig) if bbox_r_orig else None,
            "royaume_bbox_effective": list(bbox_r_eff) if bbox_r_eff else None,
            "duche_bbox_originale": list(bbox_d_orig) if bbox_d_orig else None,
            "duche_bbox_effective": list(bbox_d_eff) if bbox_d_eff else None,
            "description": {
                "continent": "Génération complète FBM + océan côtier",
                "royaume": f"Crop bbox {bbox_r_orig} → {bbox_r_eff} ({rw}x{rh}) — SANS bruit, {num_duches} duchés (densité {CELLS_PER_REGION})",
                "duche": f"Crop bbox {bbox_d_orig} → {bbox_d_eff} ({dw}x{dh}) — SANS bruit, {num_tactique} régions tactiques (densité {CELLS_PER_REGION})",
                "tactique": f"Crop bbox {bbox_t_orig} → {bbox_t_eff} ({tw}x{th}) — SANS bruit, {num_baronnies} subdivisions (densité {CELLS_PER_REGION_TACTIQUE})"
            }
        },
        "coastal_config": {
            "continent_ocean_border_strength": 0.45,
            "description": "Océan côtier uniquement au niveau continent"
        },
    }, compress=False)

    print(f"[hexmaps] Continent {cid} ({w}x{h}) : pipeline crop bbox densité dynamique (v2.19.27)")
    job.pct = 100

    return {
        "cid": cid, "seed": c_seed, "nom": nom_continent,
        "w": w, "h": h, "royaumes": royaumes, "ans": ans,
        "quetes_count": len(quetes),
        "royaume_size": (rw, rh),
        "duche_size": (dw, dh),
        "tactique_size": (tw, th),
        "num_duches": num_duches,
        "num_regions_tactiques": num_tactique,
        "num_subdivisions": num_baronnies,
    }

# ===========================================================================
# 8) CONSTRUCTION D'UN MONDE COMPLET (v2.14 : PARALLÉLISATION FORCÉE)
# ===========================================================================
def _build(wid, seed, continents_sizes, ans, job, name=None, n_continents=None):
    b = WORLD_DIR / wid
    b.mkdir(parents=True, exist_ok=True)
    job.world = wid

    if not continents_sizes:
        continents_sizes = [{"w": 20, "h": 14, "royaumes": 4}]
    if n_continents is None:
        n_continents = len(continents_sizes)
    while len(continents_sizes) < n_continents:
        continents_sizes.append(dict(continents_sizes[-1]))

    rng_noms = random.Random(seed)
    noms_royaumes_pris = set()

    continents_meta = [None] * n_continents
    noms_lock = threading.Lock()

    job.stage = f"Construction de {n_continents} continent(s) en parallèle"
    job.pct = 10

    def build_continent_thread(cid):
        c_seed = seed + cid * 7919
        cb = b / "continents" / str(cid)
        cb.mkdir(parents=True, exist_ok=True)

        cs = continents_sizes[cid]
        c_w = cs.get("w", 20)
        c_h = cs.get("h", 14)
        c_royaumes = cs.get("royaumes", 4)

        thread_job = Job()
        thread_job.world = wid

        try:
            meta_c = _build_continent(
                cb, c_seed, c_w, c_h, c_royaumes, ans,
                thread_job, cid, None,
                noms_royaumes_pris=noms_royaumes_pris,
                noms_lock=noms_lock
            )

            continents_meta[cid] = meta_c

            done_count = sum(1 for m in continents_meta if m is not None)
            job.pct = 10 + int(done_count / n_continents * 80)
            job.stage = f"Continent {done_count}/{n_continents} terminé"

        except Exception as e:
            print(f"[ERREUR] Continent {cid} : {e}")
            import traceback
            traceback.print_exc()

    max_workers = min(n_continents, MAX_PARALLEL_CONTINENTS)

    if n_continents > 1 and max_workers > 1:
        print(f"[parallel] Génération de {n_continents} continent(s) avec {max_workers} worker(s)")

        with ThreadPoolExecutor(max_workers=max_workers) as executor:
            futures = [executor.submit(build_continent_thread, cid)
                       for cid in range(n_continents)]
            for future in futures:
                future.result()
    else:
        for cid in range(n_continents):
            build_continent_thread(cid)

    job.stage = "Finalisation"
    job.pct = 95

    continents_meta_valid = [m for m in continents_meta if m is not None]

    _save_json(b / "meta.json", {
        "name": name or f"Monde {seed}",
        "seed": seed,
        "n_continents": n_continents,
        "continents": continents_meta_valid,
        "created": time.time()
    }, compress=False)

    job.status = "done"
    job.pct = 100
    job.stage = "terminé"

    c = db()
    c.execute("INSERT OR REPLACE INTO worlds VALUES(?,?,?,?,?)",
              (wid, name or f"Monde {seed}", seed,
               json.dumps(continents_sizes + [ans, n_continents]), time.time()))
    c.commit()
    c.close()
    return wid

def submit_build(seed, continents_sizes, ans, name=None, n_continents=None):
    if isinstance(continents_sizes, (int, float)):
        raise TypeError("submit_build() attend continents_sizes (liste de dicts).")
    wid = uuid.uuid4().hex[:10]
    job = Job()
    jid = uuid.uuid4().hex[:8]
    JOBS[jid] = job

    def run():
        try:
            _build(wid, seed, continents_sizes, ans, job, name, n_continents)
        except Exception as e:
            job.status = "error"
            job.stage = str(e)[:500]
            import traceback
            traceback.print_exc()

    EX.submit(run)
    return wid, jid, seed

# ===========================================================================
# 9) JOBS DE RÉGÉNÉRATION
# ===========================================================================
def submit_atlas(wid):
    job = Job()
    jid = uuid.uuid4().hex[:8]
    JOBS[jid] = job

    def run():
        try:
            W = load_world(wid)
            if not W:
                job.status = "error"
                job.stage = "monde introuvable"
                return
            job.stage = "atlas PDF hex"
            job.pct = 50
            job.status = "done"
            job.pct = 100
            job.stage = "atlas hex généré"
        except Exception as e:
            job.status = "error"
            job.stage = str(e)[:500]

    EX.submit(run)
    return jid

def submit_foundry(wid):
    job = Job()
    jid = uuid.uuid4().hex[:8]
    JOBS[jid] = job

    def run():
        try:
            W = load_world(wid)
            if not W:
                job.status = "error"
                job.stage = "monde introuvable"
                return
            job.stage = "module Foundry hex"
            job.pct = 50
            job.status = "done"
            job.pct = 100
            job.stage = "foundry hex généré"
        except Exception as e:
            job.status = "error"
            job.stage = str(e)[:500]

    EX.submit(run)
    return jid

# ===========================================================================
# 10) CHARGEMENT D'UN MONDE (v2.15 : LAZY LOADING + MÉTÉO)
# ===========================================================================
WORLD_CACHE = {}

def load_world(wid, cid=0, lazy=True):
    cache_key = f"{wid}_{cid}_{lazy}"
    if cache_key in WORLD_CACHE:
        cached = WORLD_CACHE[cache_key]
        meta_path = cached["bundle"] / "meta.json"
        if meta_path.exists():
            return cached
        else:
            del WORLD_CACHE[cache_key]

    b = WORLD_DIR / wid
    if cid > 0:
        cb = b / "continents" / str(cid)
    else:
        cb = b / "continents" / "0"

    if not (cb / "meta.json").exists():
        if not (cb / "meta.json.gz").exists():
            return None

    meta = _load_json(cb / "meta.json")
    if meta is None:
        return None

    grid_continent = grid_royaume = grid_duche = grid_tactique = None

    for level_name, var_name in [("grid_continent", "grid_continent"),
                                  ("grid_royaume", "grid_royaume"),
                                  ("grid_duche", "grid_duche"),
                                  ("grid_tactique", "grid_tactique")]:
        grid = _load_grid_hex(cb / f"{level_name}.json")
        if grid is not None:
            if var_name == "grid_continent":
                grid_continent = grid
            elif var_name == "grid_royaume":
                grid_royaume = grid
            elif var_name == "grid_duche":
                grid_duche = grid
            elif var_name == "grid_tactique":
                grid_tactique = grid

    pol_continent, bords_continent, peages_continent = _load_politique(cb / "pol_continent.json")
    pol_royaume, bords_royaume, peages_royaume = _load_politique(cb / "pol_royaume.json")
    pol_duche, bords_duche, peages_duche = _load_politique(cb / "pol_duche.json")
    pol_tactique, bords_tactique, peages_tactique = _load_politique(cb / "pol_tactique.json")

    pol = None
    bords, peages, royaumes = [], [], []
    monde_hex_data = _load_json(cb / "monde_hex.json")
    if monde_hex_data is not None and pol_tactique is None:
        try:
            pol = {
                "realm": monde_hex_data.get("realm"),
                "caps": [tuple(c) for c in monde_hex_data.get("caps", [])],
                "royaumes": monde_hex_data.get("royaumes", []),
            }
            bords = [tuple(b) for b in monde_hex_data.get("bords", [])]
            peages = monde_hex_data.get("peages", [])
            royaumes = monde_hex_data.get("royaumes", [])
        except Exception as ex:
            print(f"[WARN] Chargement monde_hex.json échoué : {ex}")
    elif pol_tactique is not None:
        pol = pol_tactique
        bords = bords_tactique
        peages = peages_tactique
        royaumes = pol_tactique.get("regions", [])

    tables = {}
    fam_sit = {}
    P = None
    tables_data = _load_json(cb / "tables_hex.json")
    if tables_data is not None:
        try:
            tables = tables_data.get("tables", {})
            fam_sit = tables_data.get("fam_sit", {})
            if grid_tactique and pol_tactique:
                P = RH.precompute_hex(grid_tactique, pol_tactique, seed=meta.get("seed", 42))
        except Exception as ex:
            print(f"[WARN] Chargement tables_hex.json échoué : {ex}")

    fiches = []
    fiches_data = _load_json(cb / "fiches.json")
    if fiches_data is not None:
        fiches = fiches_data if isinstance(fiches_data, list) else []

    fiches_heraldique = {}
    fh_data = _load_json(cb / "fiches_heraldique.json")
    if fh_data is not None:
        fiches_heraldique = fh_data if isinstance(fh_data, dict) else {}

    quetes = []
    quetes_path = cb / "quetes_hex.json"
    if quetes_path.exists():
        try:
            quetes = QH.charger_quetes(quetes_path)
        except Exception as ex:
            print(f"[WARN] Chargement quetes_hex.json échoué : {ex}")

    monde_dynamique = None
    cours_royales = None

    if not lazy:
        monde_dynamique_path = cb / "monde_dynamique.json"
        if monde_dynamique_path.exists() or monde_dynamique_path.with_suffix('.json.gz').exists():
            try:
                monde_dynamique = DH.charger_monde(monde_dynamique_path)
            except Exception as ex:
                print(f"[WARN] Chargement monde_dynamique.json échoué : {ex}")

        cours_royales_path = cb / "cours_royales.json"
        if cours_royales_path.exists() or cours_royales_path.with_suffix('.json.gz').exists():
            try:
                cours_royales = PH_PNJ.charger_cours_royales(cours_royales_path)
            except Exception as ex:
                print(f"[WARN] Chargement cours_royales.json échoué : {ex}")

    meteo_continent = None
    meteo_path = cb / "meteo.json"
    if meteo_path.exists() or meteo_path.with_suffix('.json.gz').exists():
        try:
            meteo_continent = MH.charger_meteo(meteo_path)
        except Exception as ex:
            print(f"[WARN] Chargement meteo.json échoué : {ex}")

    W = {
        "meta": meta, "seed": meta["seed"],
        "fiches": fiches,
        "fiches_heraldique": fiches_heraldique,
        "bundle": cb, "cid": cid,
        "grid_continent": grid_continent,
        "grid_royaume": grid_royaume,
        "grid_duche": grid_duche,
        "grid_tactique": grid_tactique,
        "grid": grid_tactique,
        "pol_continent": pol_continent,
        "bords_continent": bords_continent,
        "peages_continent": peages_continent,
        "pol_royaume": pol_royaume,
        "bords_royaume": bords_royaume,
        "peages_royaume": peages_royaume,
        "pol_duche": pol_duche,
        "bords_duche": bords_duche,
        "peages_duche": peages_duche,
        "pol_tactique": pol_tactique,
        "bords_tactique": bords_tactique,
        "peages_tactique": peages_tactique,
        "pol": pol,
        "bords": bords,
        "peages": peages,
        "royaumes": royaumes,
        "tables": tables,
        "fam_sit": fam_sit,
        "P": P,
        "quetes": quetes,
        "monde_dynamique": monde_dynamique,
        "cours_royales": cours_royales,
        "meteo": meteo_continent,
    }

    WORLD_CACHE[cache_key] = W
    return W

# ===========================================================================
# 11) OPÉRATIONS À LA DEMANDE
# ===========================================================================
def openable_ids():
    return sorted(IH.MAP_HEX_PROFIL.keys())

def interieur_bytes(wid, x, y, sat, cid=0, cell=256):
    W = load_world(wid, cid)
    if not W or W.get("grid_tactique") is None:
        return None, None

    grid_tact = W["grid_tactique"]
    if not (0 <= y < len(grid_tact) and 0 <= x < len(grid_tact[0])):
        return None, None

    tile_hex, k, e = grid_tact[y][x]
    if not IH.est_ouvrable(tile_hex):
        return None, None

    seed_int = W["seed"] + x * 31 + y * 17
    profil, grid_int, img = IH.generer_et_rendre(tile_hex, seed_int, cell=cell, sat=sat)
    if img is None:
        return None, None

    buf = io.BytesIO()
    img.save(buf, "PNG")
    buf.seek(0)
    return buf, profil

def get_tile_info(wid, x, y, cid=0):
    W = load_world(wid, cid)
    if not W or W.get("grid_tactique") is None:
        return None
    grid_tact = W["grid_tactique"]
    if not (0 <= y < len(grid_tact) and 0 <= x < len(grid_tact[0])):
        return None
    tile_hex, k, e = grid_tact[y][x]
    ouvrable = IH.est_ouvrable(tile_hex)
    profil = IH.profil_pour_hex(tile_hex) if ouvrable else None
    return {
        "id": tile_hex["id"],
        "nom": tile_hex["nom"],
        "fam": tile_hex["fam"],
        "rotation": k,
        "ouvrable": ouvrable,
        "profil": profil
    }

def table_locale(wid, x, y, cid=0):
    W = load_world(wid, cid)
    if not W or W.get("grid_tactique") is None or W.get("P") is None:
        return None, None

    grid_tact = W["grid_tactique"]
    if not (0 <= y < len(grid_tact) and 0 <= x < len(grid_tact[0])):
        return None, None

    tab = RH.table_locale_hex(grid_tact, W["P"], x, y)
    sits = W.get("fam_sit", {})
    return tab, sits

def voyage(wid, dep, arr, cid=0):
    W = load_world(wid, cid)
    if not W or W.get("grid_tactique") is None or W.get("P") is None or W.get("tables") is None:
        return None

    rng = random.Random(W["seed"] + 777)
    chemin, journal = RH.voyage_hex(W["grid_tactique"], W["P"], W["tables"],
                                     tuple(dep), tuple(arr), rng)
    return {"chemin": chemin, "journal": journal}

def get_elevation(wid, level, cid=0):
    if level not in ("continent", "royaume", "duche", "tactique"):
        return None
    W = load_world(wid, cid)
    if not W:
        return None
    cb = W["bundle"]
    data = _load_json(cb / f"elev_{level}.json")
    return data

# ===========================================================================
# 12) QUÊTES NARRATIVES
# ===========================================================================
def generer_quetes_continent(wid, cid=0, nombre=20, seed_offset=5000, repartition=None):
    W = load_world(wid, cid)
    if not W or W.get("grid_tactique") is None or W.get("P") is None:
        print(f"[quetes] Monde {wid} cid={cid} invalide ou contexte manquant")
        return []

    monde_dynamique = W.get("monde_dynamique")
    if monde_dynamique is None:
        monde_dynamique = get_monde_dynamique(wid, cid)

    quetes = QH.generer_lot_quetes(
        W["grid_tactique"], W["P"],
        nombre=nombre,
        seed=W["seed"] + seed_offset,
        repartition=repartition,
        monde_dynamique=monde_dynamique
    )

    path = W["bundle"] / "quetes_hex.json"
    QH.sauvegarder_quetes(quetes, path)
    print(f"[quetes] {len(quetes)} quêtes générées pour {wid} cid={cid} (avec PNJ donneurs)")

    W["quetes"] = quetes

    return quetes

def get_quetes(wid, cid=0, type_contexte=None, difficulte=None, statut=None, region_id=None):
    W = load_world(wid, cid)
    if not W:
        return []

    quetes = W.get("quetes", [])

    if not quetes:
        quetes_path = W["bundle"] / "quetes_hex.json"
        if quetes_path.exists():
            quetes = QH.charger_quetes(quetes_path)
            W["quetes"] = quetes

    if type_contexte or difficulte or statut or region_id is not None:
        quetes = QH.filtrer_quetes(
            quetes,
            type_contexte=type_contexte,
            difficulte=difficulte,
            statut=statut,
            region_id=region_id
        )

    return quetes

def get_quete_par_id(wid, quete_id, cid=0):
    quetes = get_quetes(wid, cid)
    for q in quetes:
        if q["id"] == quete_id:
            return q
    return None

def get_quete_avec_pnj(wid, quete_id, cid=0):
    quete = get_quete_par_id(wid, quete_id, cid)
    if not quete:
        return None

    if quete.get("pnj_donneur"):
        return quete

    W = load_world(wid, cid)
    if not W:
        return quete

    monde_dynamique = W.get("monde_dynamique")
    if monde_dynamique is None:
        monde_dynamique = get_monde_dynamique(wid, cid)

    pnj_donneur = PH_PNJ.generer_pnj_donneur_quete(
        quete,
        monde_dynamique=monde_dynamique,
        region_id=quete.get("region_id"),
        seed=W["seed"] + hash(quete_id) % 10000
    )
    quete["pnj_donneur"] = pnj_donneur
    return quete

def mettre_a_jour_statut_quete(wid, quete_id, nouveau_statut, cid=0):
    W = load_world(wid, cid)
    if not W:
        return False

    quetes_path = W["bundle"] / "quetes_hex.json"
    quetes = QH.charger_quetes(quetes_path)

    for q in quetes:
        if q["id"] == quete_id:
            q["statut"] = nouveau_statut
            QH.sauvegarder_quetes(quetes, quetes_path)
            print(f"[quetes] Quête {quete_id} → statut '{nouveau_statut}'")
            W["quetes"] = quetes
            return True

    return False

def get_quetes_par_region(wid, cid=0):
    quetes = get_quetes(wid, cid)
    return QH.quetes_par_region(quetes)

def get_quetes_par_difficulte(wid, cid=0):
    quetes = get_quetes(wid, cid)
    return QH.quetes_par_difficulte(quetes)

def get_quetes_par_race_donneur(wid, race, cid=0):
    quetes = get_quetes(wid, cid)
    return QH.filtrer_quetes_par_race_donneur(quetes, race)

def get_statistiques_quetes(wid, cid=0):
    quetes = get_quetes(wid, cid)

    if not quetes:
        return {
            "total": 0,
            "par_contexte": {},
            "par_difficulte": {},
            "par_statut": {},
            "par_race_donneur": {},
        }

    par_contexte = {}
    par_difficulte = {}
    par_statut = {}
    par_race_donneur = {}

    for q in quetes:
        ctx = q["type_contexte"]
        diff = q["difficulte"]
        stat = q["statut"]

        par_contexte[ctx] = par_contexte.get(ctx, 0) + 1
        par_difficulte[diff] = par_difficulte.get(diff, 0) + 1
        par_statut[stat] = par_statut.get(stat, 0) + 1

        pnj = q.get("pnj_donneur")
        if pnj:
            race = pnj.get("race", "inconnu")
            par_race_donneur[race] = par_race_donneur.get(race, 0) + 1

    return {
        "total": len(quetes),
        "par_contexte": par_contexte,
        "par_difficulte": par_difficulte,
        "par_statut": par_statut,
        "par_race_donneur": par_race_donneur,
    }

# ===========================================================================
# 13) HÉRALDIQUE
# ===========================================================================
def get_fiches_heraldique(wid, cid=0):
    W = load_world(wid, cid)
    if not W:
        return {}
    return W.get("fiches_heraldique", {})

def get_fiche_continent(wid, cid=0):
    fiches = get_fiches_heraldique(wid, cid)
    return fiches.get("continent", {})

def get_fiches_royaumes(wid, cid=0):
    fiches = get_fiches_heraldique(wid, cid)
    return fiches.get("royaumes", [])

def get_fiches_duches(wid, cid=0):
    fiches = get_fiches_heraldique(wid, cid)
    return fiches.get("duches", [])

def get_fiches_baronnies(wid, cid=0):
    fiches = get_fiches_heraldique(wid, cid)
    return fiches.get("baronnies", [])

def get_feuille_blasons(wid, cid=0):
    W = load_world(wid, cid)
    if not W:
        return None

    fiches = W.get("fiches_heraldique", {})
    toutes_fiches = []

    if "continent" in fiches:
        toutes_fiches.append(fiches["continent"])
    if "royaumes" in fiches:
        toutes_fiches.extend(fiches["royaumes"])
    if "duches" in fiches:
        toutes_fiches.extend(fiches["duches"])
    if "baronnies" in fiches:
        toutes_fiches.extend(fiches["baronnies"])

    if not toutes_fiches:
        return None

    path = W["bundle"] / "feuille_blasons.txt"
    HH.generer_feuille_blasons_hex(toutes_fiches, path)

    return path

def get_statistiques_heraldique(wid, cid=0):
    fiches = get_fiches_heraldique(wid, cid)

    if not fiches:
        return {
            "continent": None,
            "royaumes_count": 0,
            "duches_count": 0,
            "baronnies_count": 0,
        }

    return {
        "continent": fiches.get("continent", {}).get("nom"),
        "royaumes_count": len(fiches.get("royaumes", [])),
        "duches_count": len(fiches.get("duches", [])),
        "baronnies_count": len(fiches.get("baronnies", [])),
    }

# ===========================================================================
# 14) DYNAMIQUE HEXAGONALE
# ===========================================================================
def get_monde_dynamique(wid, cid=0):
    W = load_world(wid, cid)
    if not W:
        return None

    monde = W.get("monde_dynamique")
    if monde:
        return monde

    monde_dynamique_path = W["bundle"] / "monde_dynamique.json"
    if monde_dynamique_path.exists() or monde_dynamique_path.with_suffix('.json.gz').exists():
        try:
            monde = DH.charger_monde(monde_dynamique_path)
            W["monde_dynamique"] = monde
            return monde
        except Exception as ex:
            print(f"[WARN] Chargement monde_dynamique.json échoué : {ex}")

    if not W.get("grid_tactique") or not W.get("pol_tactique"):
        return None

    try:
        P = W.get("P")
        if P is None:
            P = RH.precompute_hex(W["grid_tactique"], W["pol_tactique"], seed=W["seed"])

        monde = DH.construire_monde_hex(
            W["pol_tactique"],
            W.get("fiches_heraldique", {}),
            seed=W["seed"],
            grid_tactique=W["grid_tactique"]
        )

        DH.chronique_hex(monde, annees=5, seed=W["seed"], P=P,
                         style_narratif="annales_royales")

        DH.sauvegarder_monde(monde, W["bundle"] / "monde_dynamique.json")
        W["monde_dynamique"] = monde

        return monde
    except Exception as e:
        print(f"[WARN] get_monde_dynamique échoué : {e}")
        return None

def simuler_annees_supplementaires(wid, cid=0, annees=5, style="annales_royales"):
    monde = get_monde_dynamique(wid, cid)
    if not monde:
        return None

    W = load_world(wid, cid)
    if not W:
        return None

    P = W.get("P")
    if P is None:
        P = RH.precompute_hex(W["grid_tactique"], W["pol_tactique"], seed=W["seed"])

    annee_depart = monde["annee"] + 1
    DH.chronique_hex(monde, annees=annees, seed=W["seed"] + annee_depart * 100,
                     P=P, style_narratif=style)

    DH.sauvegarder_monde(monde, W["bundle"] / "monde_dynamique.json")

    return monde

def get_statistiques_dynamique(wid, cid=0):
    monde = get_monde_dynamique(wid, cid)
    if not monde:
        return {}
    return DH.get_statistiques_monde(monde)

def get_regions_en_guerre(wid, cid=0):
    monde = get_monde_dynamique(wid, cid)
    if not monde:
        return []
    return DH.get_regions_en_guerre(monde)

def get_rivalites(wid, cid=0):
    monde = get_monde_dynamique(wid, cid)
    if not monde:
        return []
    return DH.get_rivalites(monde)

def get_alliances(wid, cid=0):
    monde = get_monde_dynamique(wid, cid)
    if not monde:
        return []
    return DH.get_alliances(monde)

def get_chronique_textuelle(wid, cid=0, style="annales_royales"):
    monde = get_monde_dynamique(wid, cid)
    if not monde:
        return ""
    return DH.generer_chronique_textuelle(monde)

def get_chronique_region(wid, region_id, cid=0, style="annales_royales"):
    monde = get_monde_dynamique(wid, cid)
    if not monde:
        return ""
    return DH.generer_chronique_regionale(monde, region_id, style=style, seed=monde.get("seed", 42))

def get_chronique_royaume(wid, royaume_nom, regions_ids, cid=0, style="annales_royales"):
    monde = get_monde_dynamique(wid, cid)
    if not monde:
        return ""
    return DH.generer_chronique_royaume(monde, royaume_nom, regions_ids,
                                        style=style, seed=monde.get("seed", 42))

def get_chronique_continent(wid, royaumes_dict, cid=0, style="annales_royales"):
    monde = get_monde_dynamique(wid, cid)
    if not monde:
        return ""
    continent_nom = get_fiche_continent(wid, cid).get("nom", "Continent inconnu")
    return DH.generer_chronique_continent(monde, continent_nom, royaumes_dict,
                                          style=style, seed=monde.get("seed", 42))

# ===========================================================================
# 15) PNJ POLITIQUES
# ===========================================================================
def get_cours_royales(wid, cid=0):
    W = load_world(wid, cid)
    if not W:
        return None

    cours = W.get("cours_royales")
    if cours:
        return cours

    cours_royales_path = W["bundle"] / "cours_royales.json"
    if cours_royales_path.exists() or cours_royales_path.with_suffix('.json.gz').exists():
        try:
            cours = PH_PNJ.charger_cours_royales(cours_royales_path)
            W["cours_royales"] = cours
            return cours
        except Exception as ex:
            print(f"[WARN] Chargement cours_royales.json échoué : {ex}")

    fiches_heraldique = W.get("fiches_heraldique", {})
    if not fiches_heraldique:
        return None

    monde_dynamique = W.get("monde_dynamique")
    if monde_dynamique is None:
        monde_dynamique = get_monde_dynamique(wid, cid)

    try:
        cours = PH_PNJ.generer_cours_royales_monde(
            fiches_heraldique, monde_dynamique, seed=W["seed"]
        )
        PH_PNJ.sauvegarder_cours_royales(cours, W["bundle"] / "cours_royales.json")
        W["cours_royales"] = cours
        return cours
    except Exception as e:
        print(f"[WARN] get_cours_royales échoué : {e}")
        return None

def get_cour_royaume(wid, nom_royaume, cid=0):
    cours = get_cours_royales(wid, cid)
    if not cours:
        return None
    return cours.get("royaumes", {}).get(nom_royaume)

def get_cour_duche(wid, nom_duche, cid=0):
    cours = get_cours_royales(wid, cid)
    if not cours:
        return None
    return cours.get("duches", {}).get(nom_duche)

def get_cour_baronnie(wid, nom_baronnie, cid=0):
    cours = get_cours_royales(wid, cid)
    if not cours:
        return None
    return cours.get("baronnies", {}).get(nom_baronnie)

def get_souverain(wid, nom_territoire, niveau="royaume", cid=0):
    W = load_world(wid, cid)
    if W and W.get("fiches_heraldique"):
        fiches = W["fiches_heraldique"]
        niveau_map = {
            "royaume": "royaumes",
            "duche": "duches",
            "baronnie": "baronnies",
        }
        cle = niveau_map.get(niveau)
        if cle and cle in fiches:
            for fiche in fiches[cle]:
                if fiche.get("nom") == nom_territoire:
                    break
            else:
                monde_dyn = W.get("monde_dynamique")
                if monde_dyn is None:
                    monde_dyn = get_monde_dynamique(wid, cid)
                if monde_dyn:
                    for rid, region in monde_dyn.get("regions", {}).items():
                        if region.get("nom") == nom_territoire:
                            if cle in fiches and rid < len(fiches[cle]):
                                nom_territoire = fiches[cle][rid].get("nom", nom_territoire)
                            break

    if niveau == "royaume":
        cour = get_cour_royaume(wid, nom_territoire, cid)
    elif niveau == "duche":
        cour = get_cour_duche(wid, nom_territoire, cid)
    elif niveau == "baronnie":
        cour = get_cour_baronnie(wid, nom_territoire, cid)
    else:
        return None

    if not cour:
        return None
    return cour.get("souverain")

def get_conseillers(wid, nom_territoire, niveau="royaume", cid=0):
    if niveau == "royaume":
        cour = get_cour_royaume(wid, nom_territoire, cid)
    elif niveau == "duche":
        cour = get_cour_duche(wid, nom_territoire, cid)
    elif niveau == "baronnie":
        cour = get_cour_baronnie(wid, nom_territoire, cid)
    else:
        return None

    if not cour:
        return None
    return cour.get("conseillers", {})

def generer_pnj_politique(wid, niveau_hierarchique, nom_territoire, cid=0,
                           race=None, sexe=None):
    W = load_world(wid, cid)
    if not W:
        return None

    fiches_heraldique = W.get("fiches_heraldique", {})

    fiche = None
    if niveau_hierarchique == "royaume":
        for f in fiches_heraldique.get("royaumes", []):
            if f.get("nom") == nom_territoire:
                fiche = f
                break
    elif niveau_hierarchique == "duche":
        for f in fiches_heraldique.get("duches", []):
            if f.get("nom") == nom_territoire:
                fiche = f
                break
    elif niveau_hierarchique == "baronnie":
        for f in fiches_heraldique.get("baronnies", []):
            if f.get("nom") == nom_territoire:
                fiche = f
                break

    if not fiche:
        fiche = {"nom": nom_territoire, "blason": {}, "devise": ""}

    monde_dynamique = W.get("monde_dynamique")
    if monde_dynamique is None:
        monde_dynamique = get_monde_dynamique(wid, cid)

    region_id = None
    if monde_dynamique:
        for rid, region in monde_dynamique.get("regions", {}).items():
            if region.get("nom") == nom_territoire:
                region_id = rid
                break

    return PH_PNJ.generer_pnj_politique(
        niveau_hierarchique, fiche, monde_dynamique, region_id,
        race=race, sexe=sexe, seed=W["seed"] + hash(nom_territoire) % 10000
    )

def get_resume_cours_royales(wid, cid=0):
    cours = get_cours_royales(wid, cid)
    if not cours:
        return ""
    return PH_PNJ.generer_resume_cours(cours)

# ===========================================================================
# 16) PNJ DE RENCONTRE
# ===========================================================================
def voyage_enrichi(wid, dep, arr, cid=0):
    W = load_world(wid, cid)
    if not W or W.get("grid_tactique") is None or W.get("P") is None or W.get("tables") is None:
        return None

    rng = random.Random(W["seed"] + 777)
    chemin, journal = RH.voyage_hex(W["grid_tactique"], W["P"], W["tables"],
                                     tuple(dep), tuple(arr), rng)

    monde_dynamique = W.get("monde_dynamique")
    if monde_dynamique is None:
        monde_dynamique = get_monde_dynamique(wid, cid)

    voyage_data = PRH.enrichir_journal_voyage(
        chemin, journal, monde_dynamique, seed=W["seed"] + 777
    )

    return voyage_data

def get_pnj_rencontre(wid, x, y, type_rencontre, cid=0):
    W = load_world(wid, cid)
    if not W:
        return None

    monde_dynamique = W.get("monde_dynamique")
    if monde_dynamique is None:
        monde_dynamique = get_monde_dynamique(wid, cid)

    region_id = None
    if monde_dynamique and W.get("pol_tactique"):
        realm = W["pol_tactique"].get("realm", [])
        if realm and 0 <= y < len(realm) and 0 <= x < len(realm[0]):
            region_id = realm[y][x]

    contexte = "interieur_royaume"
    if W.get("P"):
        try:
            ctx = RH.get_contexte_hex(W["P"], x, y)
            contexte = ctx.get("contexte_type", "interieur_royaume")
        except Exception:
            pass

    return PRH.generer_pnj_rencontre(
        type_rencontre, contexte, monde_dynamique, region_id,
        seed=W["seed"] + x * 31 + y * 17
    )

def get_recit_voyage(wid, dep, arr, cid=0, style="annales_royales"):
    voyage_data = voyage_enrichi(wid, dep, arr, cid)
    if not voyage_data:
        return ""
    return PRH.generer_recit_voyage(voyage_data, style=style)

# ===========================================================================
# 17) OPÉRATIONS HEXAGONALES (v2.11)
# ===========================================================================
def heraldry_sheet(n, seed):
    rng = random.Random(seed)

    fiches = []
    for i in range(n):
        fiche = HH.generer_fiche_region(
            niveau="royaume",
            nom=None,
            biome_dominant=rng.choice(["PL", "FO", "MO", "EA", "DE", "MA"]),
            contexte=rng.choice(["interieur_royaume", "frontiere", "capitale_proche"]),
            seed=seed + i * 100,
        )
        fiches.append(fiche)

    out_path = DATA / "tmp_sheet_hex.txt"
    HH.generer_feuille_blasons_hex(fiches, out_path)
    return out_path

def audit():
    checks = []
    modules_ok = True

    modules_a_verifier = {
        'GH': GH, 'IH': IH, 'HU': HU, 'PH': PH, 'KH': KH,
        'RH': RH, 'QH': QH, 'HH': HH, 'CH': CH, 'DH': DH,
        'PH_PNJ': PH_PNJ, 'PRH': PRH, 'MH': MH, 'CB': CB, 'DJ': DJ, 'EH': EH
    }

    for mod_name, mod in modules_a_verifier.items():
        if mod is None:
            checks.append(f"❌ Module {mod_name} introuvable")
            modules_ok = False

    if modules_ok:
        checks.append("✅ Tous les modules hexagonaux chargés (16/16)")

    try:
        nb_tuiles = len(GH.CATALOGUE_HEX)
        checks.append(f"✅ Catalogue : {nb_tuiles} tuiles hexagonales")
    except Exception as e:
        checks.append(f"❌ Catalogue : {e}")
        modules_ok = False

    try:
        nb_profils = len(IH.MAP_HEX_PROFIL)
        checks.append(f"✅ Profils intérieur : {nb_profils}")
    except Exception as e:
        checks.append(f"❌ Profils intérieur : {e}")
        modules_ok = False

    try:
        nb_races = len(PH_PNJ.RACES)
        checks.append(f"✅ Races PNJ : {nb_races}")
    except Exception as e:
        checks.append(f"❌ Races PNJ : {e}")

    try:
        contextes = ["zone_guerre", "frontiere", "peage", "capitale_proche", "interieur_royaume"]
        checks.append(f"✅ Contextes politiques : {len(contextes)}")
    except Exception as e:
        checks.append(f"❌ Contextes : {e}")

    checks.append("✅ Architecture : Crop BBox densité dynamique v2.19.27")

    return {
        "ok": modules_ok,
        "report": "\n".join(checks),
    }

def catalog_hex():
    return {t["id"]: [list(e) for e in t["edges"]] for t in GH.CATALOGUE_HEX}

# ===========================================================================
# 18) MÉTÉO DYNAMIQUE (v2.16 : FIX get_bulletin_meteo)
# ===========================================================================
def get_meteo_actuelle(wid, x, y, cid=0):
    W = load_world(wid, cid)
    if not W:
        return None

    monde = W.get("monde_dynamique")
    if not monde:
        monde = get_monde_dynamique(wid, cid)
        if not monde:
            return None

    mois_ecoule = monde.get("mois_ecoule", 0)
    grid_tactique = monde.get("grid_tactique") or W.get("grid_tactique")
    pol_tactique = monde.get("pol_tactique") or W.get("pol_tactique")

    return MH.get_meteo_actuelle(
        grid_tactique, pol_tactique, x, y,
        mois_ecoule, W["seed"]
    )

def get_meteo_region(wid, region_id, cid=0):
    W = load_world(wid, cid)
    if not W:
        return None

    monde = W.get("monde_dynamique")
    if not monde:
        monde = get_monde_dynamique(wid, cid)
        if not monde:
            return None

    mois_ecoule = monde.get("mois_ecoule", 0)
    grid_tactique = monde.get("grid_tactique") or W.get("grid_tactique")
    pol_tactique = monde.get("pol_tactique") or W.get("pol_tactique")

    return MH.generer_meteo_region(
        region_id, grid_tactique, pol_tactique,
        mois_ecoule, W["seed"]
    )

def get_prevision_meteo(wid, x, y, nb_mois=3, cid=0):
    W = load_world(wid, cid)
    if not W:
        return []

    monde = W.get("monde_dynamique")
    if not monde:
        monde = get_monde_dynamique(wid, cid)
        if not monde:
            return []

    mois_ecoule = monde.get("mois_ecoule", 0)
    grid_tactique = monde.get("grid_tactique") or W.get("grid_tactique")
    pol_tactique = monde.get("pol_tactique") or W.get("pol_tactique")

    return MH.get_prevision_meteo(
        grid_tactique, pol_tactique, x, y,
        mois_ecoule, W["seed"], nb_mois
    )

def get_bulletin_meteo(wid, cid=0):
    W = load_world(wid, cid)
    if not W:
        return ""

    monde = W.get("monde_dynamique")
    if monde is None:
        monde = get_monde_dynamique(wid, cid)

    meteo = W.get("meteo")
    if not meteo:
        if not monde:
            return ""
        mois_ecoule = monde.get("mois_ecoule", 0)
        grid_tactique = monde.get("grid_tactique") or W.get("grid_tactique")
        pol_tactique = monde.get("pol_tactique") or W.get("pol_tactique")
        meteo = MH.generer_meteo_continent(
            grid_tactique, pol_tactique, mois_ecoule, W["seed"]
        )

    return MH.generer_resume_meteo(meteo, monde)

# ===========================================================================
# 19) COMBATS HEXAGONAUX (v2.17) — FIX v2.19.28 : NORMALISATION STR/INT
# ===========================================================================
def simuler_bataille(wid, region_att_id, region_def_id, cid=0,
                     type_bataille=None, echelle="mixte"):
    """
    Simule une bataille entre deux régions.
    
    FIX v2.19.28 :
      - Normalisation des IDs (str ↔ int) pour compatibilité JSON.
      - Vérification explicite de l'existence des régions AVANT l'appel à CB.
      - Message d'erreur précis avec liste des régions disponibles.
      - Invalidation du cache après sauvegarde.
    """
    monde = get_monde_dynamique(wid, cid)
    if not monde:
        return {"erreur": "Monde dynamique non disponible"}

    W = load_world(wid, cid)
    if not W:
        return {"erreur": "Monde introuvable"}

    # --- FIX v2.19.28 : Normaliser les IDs en int ---
    try:
        att_id = int(region_att_id)
        def_id = int(region_def_id)
    except (ValueError, TypeError):
        return {
            "erreur": f"IDs de région invalides : "
                      f"att={region_att_id!r}, def={region_def_id!r}"
        }

    # --- FIX v2.19.28 : Vérifier l'existence des régions ---
    if not _region_exists(monde, att_id):
        return {
            "erreur": f"Région att_id={att_id} inconnue",
            "regions_disponibles": _list_available_region_ids(monde),
        }
    if not _region_exists(monde, def_id):
        return {
            "erreur": f"Région def_id={def_id} inconnue",
            "regions_disponibles": _list_available_region_ids(monde),
        }

    if att_id == def_id:
        return {"erreur": "Impossible d'attaquer sa propre région"}

    # --- FIX v2.19.28 : Normaliser les clés de regions en int pour CB ---
    monde_norm = _normalize_regions_keys(monde)

    # --- Appel à combats_hex ---
    try:
        resultat = CB.resoudre_bataille(
            att_id, def_id, monde_norm,
            seed=W["seed"] + int(time.time()) % 100000,
            type_bataille=type_bataille,
            echelle=echelle,
        )
    except Exception as e:
        print(f"[simuler_bataille] ❌ Erreur CB.resoudre_bataille : {e}")
        import traceback
        traceback.print_exc()
        return {"erreur": f"Erreur interne de simulation : {e}"}

    if "erreur" in resultat:
        return resultat

    # --- Appliquer les conséquences ---
    try:
        CB.appliquer_consequences_bataille(resultat, monde_norm)
        # Sauvegarder (re-sérialisera les clés en string → cohérent)
        DH.sauvegarder_monde(monde_norm, W["bundle"] / "monde_dynamique.json")
        # Invalider le cache pour refléter les changements
        for cache_key in list(WORLD_CACHE.keys()):
            if cache_key.startswith(f"{wid}_{cid}_"):
                del WORLD_CACHE[cache_key]
    except Exception as e:
        print(f"[simuler_bataille] ⚠️ Erreur appliquer_consequences : {e}")

    return resultat

def get_batailles(wid, cid=0, region_id=None, annee=None):
    monde = get_monde_dynamique(wid, cid)
    if not monde:
        return []
    return CB.get_historique_batailles(monde, region_id=region_id, annee=annee)

def get_statistiques_batailles(wid, cid=0):
    monde = get_monde_dynamique(wid, cid)
    if not monde:
        return {}
    return CB.get_statistiques_batailles(monde)

def get_recit_bataille(wid, bataille_id, cid=0, style="annales_royales"):
    monde = get_monde_dynamique(wid, cid)
    if not monde:
        return ""

    for b in monde.get("batailles", []):
        if b.get("id") == bataille_id:
            return CB.generer_recit_bataille_narratif(b, style=style)

    return ""

def get_bulletin_batailles(wid, cid=0, max_batailles=10):
    monde = get_monde_dynamique(wid, cid)
    if not monde:
        return ""
    return CB.generer_bulletin_batailles(monde, max_batailles=max_batailles)

# ===========================================================================
# 20) DONJONS HEXAGONAUX (v2.18)
# ===========================================================================
def generer_donjon(wid, x, y, difficulte="moyenne", type_donjon=None, cid=0):
    W = load_world(wid, cid)
    if not W or W.get("grid_tactique") is None:
        return {"erreur": "Monde ou grille non disponible"}

    grid_tact = W["grid_tactique"]
    if not (0 <= y < len(grid_tact) and 0 <= x < len(grid_tact[0])):
        return {"erreur": "Position hors limites"}

    tile_hex, k, e = grid_tact[y][x]
    biome = tile_hex.get("fam", "PL")

    if biome not in ("DN", "UD"):
        return {"erreur": f"La tuile ({x}, {y}) n'est pas un donjon (biome: {biome})"}

    monde_dynamique = W.get("monde_dynamique")
    if monde_dynamique is None:
        monde_dynamique = get_monde_dynamique(wid, cid)

    region_id = None
    if monde_dynamique and W.get("pol_tactique"):
        realm = W["pol_tactique"].get("realm", [])
        if realm and 0 <= y < len(realm) and 0 <= x < len(realm[0]):
            region_id = realm[y][x]

    donjon = DJ.generer_donjon(
        x=x, y=y, biome=biome, difficulte=difficulte,
        seed=W["seed"] + x * 31 + y * 17,
        type_donjon=type_donjon,
        monde_dynamique=monde_dynamique,
        region_id=region_id
    )

    donjons_dir = W["bundle"] / "donjons"
    donjons_dir.mkdir(parents=True, exist_ok=True)
    DJ.sauvegarder_donjon(donjon, donjons_dir / f"{donjon['id']}.json")

    return donjon

def get_donjon(wid, donjon_id, cid=0):
    W = load_world(wid, cid)
    if not W:
        return None

    donjons_dir = W["bundle"] / "donjons"
    path = donjons_dir / f"{donjon_id}.json"

    return DJ.charger_donjon(path)

def regenerer_monstres_donjon(wid, donjon_id, cid=0):
    donjon = get_donjon(wid, donjon_id, cid)
    if not donjon:
        return None

    donjon = DJ.regenerer_monstres(donjon)

    W = load_world(wid, cid)
    if W:
        donjons_dir = W["bundle"] / "donjons"
        DJ.sauvegarder_donjon(donjon, donjons_dir / f"{donjon_id}.json")

    return donjon

def lister_donjons(wid, cid=0):
    W = load_world(wid, cid)
    if not W:
        return []

    donjons_dir = W["bundle"] / "donjons"
    if not donjons_dir.exists():
        return []

    donjons = []
    for path in donjons_dir.glob("*.json"):
        donjon = DJ.charger_donjon(path)
        if donjon:
            donjons.append({
                "id": donjon.get("id"),
                "theme": donjon.get("theme"),
                "type": donjon.get("type"),
                "difficulte": donjon.get("difficulte"),
                "position": donjon.get("position"),
                "nb_salles": donjon.get("nb_salles"),
            })

    return donjons

# ===========================================================================
# 21) ÉVÉNEMENTS MJ — OPÉRATIONS À LA DEMANDE (v2.19)
# ===========================================================================
def declencher_evenement(wid, categorie, region_id=None, intensite=None, cid=0):
    monde = get_monde_dynamique(wid, cid)
    if not monde:
        return {"erreur": "Monde dynamique non disponible"}

    W = load_world(wid, cid)
    if not W:
        return {"erreur": "Monde introuvable"}

    evenements_categorie = [
        (type_evt, data)
        for type_evt, data in EH.EVENEMENTS.items()
        if data["categorie"] == categorie
    ]

    if not evenements_categorie:
        return {"erreur": f"Catégorie inconnue : {categorie}"}

    type_evenement, _ = random.choice(evenements_categorie)

    evenement = EH.generer_evenement(
        type_evenement, monde,
        region_id=region_id,
        intensite=intensite,
        seed=W["seed"] + int(time.time()) % 100000
    )

    if "erreur" in evenement:
        return evenement

    EH.appliquer_consequences_evenement(evenement, monde)
    DH.sauvegarder_monde(monde, W["bundle"] / "monde_dynamique.json")

    return evenement

def get_evenements(wid, cid=0, categorie=None, region_id=None):
    monde = get_monde_dynamique(wid, cid)
    if not monde:
        return []

    if categorie:
        return EH.get_evenements_par_categorie(monde, categorie)
    if region_id is not None:
        return EH.get_evenements_par_region(monde, region_id)

    return monde.get("evenements_globaux", [])

def get_statistiques_evenements(wid, cid=0):
    monde = get_monde_dynamique(wid, cid)
    if not monde:
        return {}
    return EH.get_statistiques_evenements(monde)

def get_chaines_actives(wid, cid=0):
    monde = get_monde_dynamique(wid, cid)
    if not monde:
        return []
    return EH.get_chaines_actives(monde)

def get_chaine_evenements(wid, chaine_id, cid=0):
    monde = get_monde_dynamique(wid, cid)
    if not monde:
        return None
    return EH.get_chaine_evenements(monde, chaine_id)

def get_bulletin_evenements(wid, cid=0, max_evenements=10):
    monde = get_monde_dynamique(wid, cid)
    if not monde:
        return ""
    return EH.generer_bulletin_evenements(monde, max_evenements)
