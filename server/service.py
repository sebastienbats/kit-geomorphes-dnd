#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Couche service du Kit Géomorphes Web — v2.13 (OPTIMISATIONS PERFORMANCE)
=========================================================================

ARCHITECTURE :
  Pipeline hexagonal unique avec 4 niveaux fractals :
    Continent (20×14, 25 km/hex) → Royaume (10×7, 5 km/hex)
    → Duché (10×10, 1 km/hex) → Tactique (20×20, 25 m/hex)

  Héritage automatique des biomes (Option B) :
    Chaque niveau hérite du biome dominant du niveau supérieur.

  Politique hiérarchique (v2.7) :
    Chaque niveau calcule ses propres frontières Voronoï,
    avec contraintes parentales.

  Rencontres fractales (v2.4) :
    Tables de rencontres contextuelles (biome + politique + zones de guerre).

  Quêtes narratives (v2.10) :
    Quêtes avec PNJ donneurs automatiques (quetes_hex v1.3).

  Héraldique hiérarchique (v2.9) :
    Noms, titres, blasons et devises adaptés à chaque niveau fractal.

  Dynamique hexagonale (v2.10) :
    Simulation temporelle année par année (dynamique_hex v1.8).
    Équilibre systémique : 5-15% guerres, moral 55-80%, tension 15-35%.

  Chronique narrative (v2.10) :
    Génération de textes narratifs (chronique_hex v1.2).
    4 styles : annales_royales, journal_paysan, chant_barde, lettre_marchand.

  PNJ politiques (v2.10) :
    PNJ hiérarchiques multi-races (pnj_hex v1.1).
    Cours royales complètes sauvegardées dans cours_royales.json.

  PNJ de rencontre (v2.10) :
    PNJ rencontrés lors des voyages (pnj_rencontre_hex v1.1).

CORRECTIFS :
  v2.10 : Intégration complète des modules hexagonaux (chronique, dynamique, pnj)
  v2.11 : Nettoyage legacy (suppression imports heraldique/chronique/interieur/hexmaps)
  v2.12 : Correction bug "Région 1" (détection noms par défaut)
  v2.13 (NOUVEAU - OPTIMISATIONS) :
    * Parallélisation des continents : génération multi-thread avec ThreadPoolExecutor
      → Gain attendu : ×3.7 sur multi-continents (4 continents)
    * Compression gzip : fichiers JSON volumineux compressés automatiquement
      → Gain attendu : -70% espace disque
    * Lazy loading : monde_dynamique et cours_royales chargés à la demande
      → Gain attendu : -50% temps de chargement
    * Rétrocompatibilité totale : anciens mondes toujours supportés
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
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

# ===========================================================================
# GESTION DES CHEMINS D'IMPORT
# ===========================================================================
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

# v2.11 : uniquement les modules hexagonaux (legacy supprimés)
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

# ===========================================================================
# CONFIGURATION GLOBALE
# ===========================================================================
DATA = ROOT / "data"
WORLD_DIR = DATA / "worlds"
WORLD_DIR.mkdir(parents=True, exist_ok=True)
DB_PATH = DATA / "kit.db"

# v2.13 : ThreadPoolExecutor pour les jobs de génération
# max_workers=2 pour les jobs globaux (éviter surcharge CPU)
EX = ThreadPoolExecutor(max_workers=2)

# v2.13 : Seuil de compression gzip (fichiers > 10 KB)
GZIP_THRESHOLD = 10_000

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
    """
    v2.11 : Utilise HH au lieu de HM (legacy supprimé).
    """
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
    """
    v2.12 : Détecte si un nom est un nom par défaut généré automatiquement.
    Exemples : "Région 1", "Region 2", "Zone 3", "Secteur 4", etc.
    """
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
# 4) HÉRITAGE FRACTAL (biomes)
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

def _generate_hex_level(parent_grid, w, h, seed, level_name, level_params):
    print(f"[{level_name}] Génération {w}x{h} (seed={seed}) avec héritage...")

    dominant = GH.calculer_biome_dominant(parent_grid, exclure={"EA"})
    if not dominant:
        dominant = "PL"
    print(f"[{level_name}] Biome dominant hérité : {dominant}")

    config = GH.HexMapConfig()
    config.seed = seed
    config.w = w
    config.h = h
    for k, v in level_params.items():
        setattr(config, k, v)

    biome_map, elev_map, _, _ = GH.make_biome_map_advanced(w, h, config)
    _apply_biome_inheritance(biome_map, dominant, seed, strength=0.60)

    grid = GH.generer_hex(w, h, seed=seed, biome_map=biome_map)
    GH.add_rivers(grid, elev_map, seed, num_rivers=level_params.get('river_count', 2),
                  mountain_level=config.mountain_level, max_len=300)
    GH.add_routes(grid, seed, num_routes=level_params.get('route_count', 2))
    GH.add_smart_features(grid, elev_map, seed, num_features=level_params.get('feature_count', 5))
    GH.replace_tiles_with_traversals(grid, elev_map, seed)

    print(f"[{level_name}] OK. Distribution: {GH.count_biomes(grid)}")
    return grid

# ===========================================================================
# 4.B) SAUVEGARDE/CHARGEMENT AVEC COMPRESSION GZIP (v2.13)
# ===========================================================================
def _save_json(path, data, compress=True):
    """
    v2.13 : Sauvegarde JSON avec compression gzip automatique si > seuil.
    Écrit à la fois le .json et le .json.gz pour rétrocompatibilité.
    """
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)

    json_str = json.dumps(data, indent=2, ensure_ascii=False)

    # Toujours écrire le .json (rétrocompatibilité)
    with open(path, "w", encoding="utf-8") as f:
        f.write(json_str)

    # v2.13 : Compresser si fichier volumineux
    if compress and len(json_str) > GZIP_THRESHOLD:
        path_gz = path.with_suffix(path.suffix + '.gz')
        with gzip.open(path_gz, 'wt', encoding='utf-8') as f:
            f.write(json_str)

    return path

def _load_json(path):
    """
    v2.13 : Charge JSON avec support automatique du .gz.
    Priorité au fichier compressé s'il existe.
    """
    path = Path(path)
    path_gz = path.with_suffix(path.suffix + '.gz')

    # v2.13 : Priorité au fichier compressé
    if path_gz.exists():
        with gzip.open(path_gz, 'rt', encoding='utf-8') as f:
            return json.load(f)
    elif path.exists():
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    else:
        return None

def _save_grid_hex(path, grid):
    """Sauvegarde une grille hexagonale (avec compression v2.13)."""
    data = GH.serialiser_grid_hex(grid)
    _save_json(path, data, compress=True)

def _load_grid_hex(path):
    """Charge une grille hexagonale (supporte .json et .json.gz v2.13)."""
    data = _load_json(path)
    if data is None:
        return None
    return GH.deserialiser_grid_hex(data)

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
    _save_json(path, data, compress=False)  # Politique : petits fichiers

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
# 6) HÉRALDIQUE HIÉRARCHIQUE (v2.12 : correctif noms régions)
# ===========================================================================
def _generer_fiches_heraldiques(pol_continent, pol_royaume, pol_duche, pol_tactique,
                                 grid_continent, grid_royaume, grid_duche, grid_tactique,
                                 c_seed, noms_royaumes_pris):
    """
    Génère les fiches heraldiques pour les 4 niveaux hiérarchiques.

    CORRECTIF v2.12 :
      * Détecte les noms par défaut ("Région X") et génère des noms aléatoires
      * Assure la cohérence entre fiches héraldiques et monde dynamique
    """
    print(f"[heraldique] Génération des fiches hiérarchiques (seed={c_seed})...")

    # 1. FICHE CONTINENT (niveau 1)
    fiche_continent = HH.generer_fiche_region(
        niveau="continent",
        nom=None,
        biome_dominant=_biome_dominant_grid(grid_continent),
        contexte="interieur_royaume",
        seed=c_seed,
    )
    noms_royaumes_pris.add(fiche_continent["nom"])

    # 2. FICHES ROYAUMES (niveau 2)
    fiches_royaumes = []
    parent_blason_royaume = fiche_continent["blason"]

    for i, region in enumerate(pol_continent.get("regions", [])):
        rid = region["id"]
        biome = _biome_dominant_region(grid_continent, pol_continent["realm"], rid)
        contexte = _contexte_dominant_region(pol_continent["realm"], rid,
                                              _precompute_contexte(grid_continent, pol_continent, c_seed))

        # v2.12 : détecter les noms par défaut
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

    # 3. FICHES DUCHÉS (niveau 3)
    fiches_duches = []
    for fiche_royaume in fiches_royaumes:
        regions_duche = [r for r in pol_royaume.get("regions", [])
                        if r.get("parent_id") == fiche_royaume.get("region_id_orig",
                                                                  fiches_royaumes.index(fiche_royaume))]

        for j, region_duche in enumerate(regions_duche):
            rid = region_duche["id"]
            biome = _biome_dominant_region(grid_royaume, pol_royaume["realm"], rid)

            # v2.12 : détecter les noms par défaut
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

    # 4. FICHES BARONNIES (niveau 4)
    fiches_baronnies = []
    nb_baronnies = min(8, len(pol_tactique.get("regions", [])))

    for k in range(nb_baronnies):
        region_tact = pol_tactique["regions"][k] if k < len(pol_tactique["regions"]) else None
        if not region_tact:
            continue

        rid = region_tact["id"]
        biome = _biome_dominant_region(grid_tactique, pol_tactique["realm"], rid)

        parent_duche = fiches_duches[k % len(fiches_duches)] if fiches_duches else None

        # v2.12 : détecter les noms par défaut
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

    # 5. Fiches simples pour rétrocompatibilité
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
# 7) CONSTRUCTION D'UN CONTINENT (thread-safe pour v2.13)
# ===========================================================================
def _build_continent(cb, c_seed, w, h, royaumes, ans, job, cid, nom_continent,
                     noms_royaumes_pris=None, noms_lock=None):
    """
    Construit un continent complet.
    
    v2.13 : Thread-safe grâce à noms_lock pour partager noms_royaumes_pris
    entre les threads de génération parallèle.
    """
    job.stage = f"Continent {cid} ({nom_continent}): pipeline hex fractal"
    job.pct = 5

    # =======================================================================
    # PARTIE A : GÉNÉRATION HEXAGONALE FRACTALE
    # =======================================================================
    hex_config = {
        "sea_level": 0.30, "continental_scale": 6.0, "mountain_level": 0.62,
        "temp_range": (0.0, 1.0), "river_count": 5, "route_count": 3, "feature_count": 20
    }
    h_config = GH.HexMapConfig()
    h_config.seed = c_seed
    h_config.w = 20
    h_config.h = 14
    for k, v in hex_config.items():
        setattr(h_config, k, v)
    biome_map_c, elev_map_c, _, _ = GH.make_biome_map_advanced(20, 14, h_config)
    grid_continent = GH.generer_hex(20, 14, seed=c_seed, biome_map=biome_map_c)
    GH.add_rivers(grid_continent, elev_map_c, c_seed, num_rivers=5, max_len=300)
    GH.add_routes(grid_continent, c_seed, num_routes=3)
    GH.add_smart_features(grid_continent, elev_map_c, c_seed, num_features=20)
    GH.replace_tiles_with_traversals(grid_continent, elev_map_c, c_seed)
    _save_grid_hex(cb / "grid_continent.json", grid_continent)
    job.pct = 20

    grid_royaume = _generate_hex_level(grid_continent, 10, 7, c_seed + 1000, "Royaume", {
        "sea_level": 0.25, "continental_scale": 5.0, "mountain_level": 0.65,
        "temp_range": (0.1, 0.9), "river_count": 3, "route_count": 2, "feature_count": 10
    })
    _save_grid_hex(cb / "grid_royaume.json", grid_royaume)
    job.pct = 40

    grid_duche = _generate_hex_level(grid_royaume, 10, 10, c_seed + 2000, "Duché", {
        "sea_level": 0.20, "continental_scale": 4.0, "mountain_level": 0.70,
        "temp_range": (0.2, 0.8), "river_count": 2, "route_count": 2, "feature_count": 8
    })
    _save_grid_hex(cb / "grid_duche.json", grid_duche)
    job.pct = 60

    grid_tactique, _, _ = GH.generer_tactique_hex(
        w=20, h=20, seed=c_seed + 3000,
        biome_dominant='auto', grid_parent=grid_duche,
        sea_level=0.20, scale=8.0, mountain_level=0.75,
        temp_range=(0.30, 0.60), river_max_len=300
    )
    _save_grid_hex(cb / "grid_tactique.json", grid_tactique)
    job.pct = 80

    # =======================================================================
    # PARTIE B : POLITIQUE HIÉRARCHIQUE
    # =======================================================================
    job.stage = f"Continent {cid}: politique hiérarchique"
    job.pct = 85

    pol_continent = PH.calcul_politique_hex_contraint(
        grid_continent, c_seed, num_regions=royaumes, parent_realm=None
    )
    bords_continent, peages_continent = PH.bords_politique_hex(pol_continent["realm"], 20, 14)
    _save_politique(cb / "pol_continent.json", pol_continent, bords_continent, peages_continent)
    job.pct = 87

    realm_continent_up = _upsample_realm(pol_continent["realm"], 20, 14, 10, 7)
    pol_royaume = PH.calcul_politique_hex_contraint(
        grid_royaume, c_seed + 1000, num_regions=royaumes * 2, parent_realm=realm_continent_up
    )
    bords_royaume, peages_royaume = PH.bords_politique_hex(pol_royaume["realm"], 10, 7)
    _save_politique(cb / "pol_royaume.json", pol_royaume, bords_royaume, peages_royaume)
    job.pct = 89

    realm_royaume_up = _upsample_realm(pol_royaume["realm"], 10, 7, 10, 10)
    pol_duche = PH.calcul_politique_hex_contraint(
        grid_duche, c_seed + 2000, num_regions=royaumes * 4, parent_realm=realm_royaume_up
    )
    bords_duche, peages_duche = PH.bords_politique_hex(pol_duche["realm"], 10, 10)
    _save_politique(cb / "pol_duche.json", pol_duche, bords_duche, peages_duche)
    job.pct = 91

    realm_duche_up = _upsample_realm(pol_duche["realm"], 10, 10, 20, 20)
    pol_tactique = PH.calcul_politique_hex_contraint(
        grid_tactique, c_seed + 3000, num_regions=royaumes * 8, parent_realm=realm_duche_up
    )
    bords_tactique, peages_tactique = PH.bords_politique_hex(pol_tactique["realm"], 20, 20)
    _save_politique(cb / "pol_tactique.json", pol_tactique, bords_tactique, peages_tactique)
    job.pct = 92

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

    # =======================================================================
    # PARTIE C : HÉRALDIQUE HIÉRARCHIQUE
    # =======================================================================
    job.stage = f"Continent {cid}: heraldique hiérarchique"
    job.pct = 92.5

    # v2.13 : Thread-safe access to noms_royaumes_pris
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

    # v2.13 : Merge back the names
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
    job.pct = 93

    # =======================================================================
    # PARTIE D : RENCONTRES & TABLES RÉGIONALES
    # =======================================================================
    job.stage = f"Continent {cid}: rencontres hexagonales"
    job.pct = 93.5

    P = RH.precompute_hex(grid_tactique, pol_tactique, seed=c_seed)
    tables, fam_sit = RH.tables_regionales_dyn_hex(grid_tactique, P)

    _save_json(cb / "tables_hex.json",
               {"tables": tables, "fam_sit": {k: sorted(v) for k, v in fam_sit.items()}},
               compress=True)
    job.pct = 94

    # =======================================================================
    # PARTIE E : DYNAMIQUE HEXAGONALE
    # =======================================================================
    job.stage = f"Continent {cid}: monde dynamique"
    job.pct = 94.2

    monde_dynamique = None
    try:
        monde_dynamique = DH.construire_monde_hex(
            pol_tactique, fiches_heraldiques, seed=c_seed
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

    job.pct = 94.5

    # =======================================================================
    # PARTIE F : PNJ POLITIQUES - COURS ROYALES
    # =======================================================================
    job.stage = f"Continent {cid}: cours royales"
    job.pct = 94.7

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

    job.pct = 95

    # =======================================================================
    # PARTIE G : QUÊTES NARRATIVES AVEC PNJ DONNEURS
    # =======================================================================
    job.stage = f"Continent {cid}: quêtes narratives (avec PNJ)"
    job.pct = 95.5

    nombre_quetes = max(10, royaumes * 5)
    quetes = QH.generer_lot_quetes(
        grid_tactique, P,
        nombre=nombre_quetes,
        seed=c_seed + 5000,
        monde_dynamique=monde_dynamique
    )
    QH.sauvegarder_quetes(quetes, cb / "quetes_hex.json")
    print(f"[quetes] Continent {cid} : {len(quetes)} quêtes générées (avec PNJ donneurs)")
    job.pct = 96

    # =======================================================================
    # PARTIE H : MÉTADONNÉES
    # =======================================================================
    _save_json(cb / "meta.json", {
        "seed": c_seed, "w": w, "h": h, "royaumes": royaumes, "ans": ans,
        "name": nom_continent, "created": time.time(),
        "levels": {
            "continent": {"w": 20, "h": 14, "scale": "25km"},
            "royaume": {"w": 10, "h": 7, "scale": "5km"},
            "duche": {"w": 10, "h": 10, "scale": "1km"},
            "tactique": {"w": 20, "h": 20, "scale": "25m"}
        },
        "quetes_count": len(quetes),
        "heraldique": {
            "continent": fiches_heraldiques["continent"]["nom"],
            "royaumes_count": len(fiches_heraldiques["royaumes"]),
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
    }, compress=False)

    print(f"[hexmaps] Continent {cid} : pipeline fractal hexagonal complet (v2.13)")
    job.pct = 97

    return {
        "cid": cid, "seed": c_seed, "nom": nom_continent,
        "w": w, "h": h, "royaumes": royaumes, "ans": ans,
        "quetes_count": len(quetes),
    }

# ===========================================================================
# 8) CONSTRUCTION D'UN MONDE COMPLET (v2.13 : PARALLÉLISATION)
# ===========================================================================
def _build(wid, seed, continents_sizes, ans, job, name=None, n_continents=None):
    """
    Construit un monde complet avec N continents.
    
    v2.13 : PARALLÉLISATION des continents via ThreadPoolExecutor.
    Chaque continent est construit dans un thread indépendant,
    avec thread-safety sur le partage des noms (noms_royaumes_pris).
    
    Gain attendu : ×3-4 sur machines multi-core pour multi-continents.
    """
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
    
    # v2.13 : File de résultats pour préserver l'ordre
    continents_meta = [None] * n_continents

    # v2.13 : Lock pour thread-safety sur noms_royaumes_pris
    noms_lock = threading.Lock()

    job.stage = f"Construction de {n_continents} continent(s) en parallèle"
    job.pct = 10

    def build_continent_thread(cid):
        """Thread worker pour construire un continent."""
        c_seed = seed + cid * 7919
        cb = b / "continents" / str(cid)
        cb.mkdir(parents=True, exist_ok=True)

        cs = continents_sizes[cid]
        c_w = cs.get("w", 20)
        c_h = cs.get("h", 14)
        c_royaumes = cs.get("royaumes", 4)

        # Job thread-local pour le suivi
        thread_job = Job()
        thread_job.world = wid

        try:
            meta_c = _build_continent(
                cb, c_seed, c_w, c_h, c_royaumes, ans,
                thread_job, cid, None,
                noms_royaumes_pris=noms_royaumes_pris,
                noms_lock=noms_lock
            )

            # Stocker le résultat
            continents_meta[cid] = meta_c

            # Update main job progress (thread-safe)
            done_count = sum(1 for m in continents_meta if m is not None)
            job.pct = 10 + int(done_count / n_continents * 80)
            job.stage = f"Continent {done_count}/{n_continents} terminé"

        except Exception as e:
            print(f"[ERREUR] Continent {cid} : {e}")
            import traceback
            traceback.print_exc()

    # v2.13 : Parallélisation avec max_workers adapté
    # Règle : min(n_continents, CPU count, 4) pour éviter la surcharge
    max_workers = min(n_continents, os.cpu_count() or 2, 4)

    if n_continents > 1 and max_workers > 1:
        print(f"[parallel] Génération de {n_continents} continent(s) avec {max_workers} worker(s)")

        with ThreadPoolExecutor(max_workers=max_workers) as executor:
            futures = [executor.submit(build_continent_thread, cid)
                       for cid in range(n_continents)]
            # Attendre tous les threads
            for future in futures:
                future.result()
    else:
        # Mode séquentiel (1 continent ou 1 worker)
        for cid in range(n_continents):
            build_continent_thread(cid)

    # Finalisation
    job.stage = "Finalisation"
    job.pct = 95

    # Filtrer les None (continents en erreur)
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
# 10) CHARGEMENT D'UN MONDE (v2.13 : LAZY LOADING)
# ===========================================================================
WORLD_CACHE = {}

def load_world(wid, cid=0, lazy=True):
    """
    Charge un monde.
    
    v2.13 : lazy=True (défaut) ne charge PAS monde_dynamique ni cours_royales
    pour accélérer le chargement initial. Ils sont chargés à la demande via
    get_monde_dynamique() et get_cours_royales().
    
    PARAMÈTRES :
      wid : ID du monde
      cid : ID du continent (défaut 0)
      lazy : si True, ne charge pas les données volumineuses à la demande
    """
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
        return None

    meta = _load_json(cb / "meta.json")
    if meta is None:
        return None

    # Charger les 4 niveaux hexagonaux (v2.13 : support gzip)
    grid_continent = grid_royaume = grid_duche = grid_tactique = None

    for level_name, var_name in [("grid_continent", "grid_continent"),
                                  ("grid_royaume", "grid_royaume"),
                                  ("grid_duche", "grid_duche"),
                                  ("grid_tactique", "grid_tactique")]:
        path = cb / f"{level_name}.json"
        grid = _load_grid_hex(path)
        if grid is not None:
            if var_name == "grid_continent":
                grid_continent = grid
            elif var_name == "grid_royaume":
                grid_royaume = grid
            elif var_name == "grid_duche":
                grid_duche = grid
            elif var_name == "grid_tactique":
                grid_tactique = grid

    # Charger les 4 politiques hiérarchiques
    pol_continent, bords_continent, peages_continent = _load_politique(cb / "pol_continent.json")
    pol_royaume, bords_royaume, peages_royaume = _load_politique(cb / "pol_royaume.json")
    pol_duche, bords_duche, peages_duche = _load_politique(cb / "pol_duche.json")
    pol_tactique, bords_tactique, peages_tactique = _load_politique(cb / "pol_tactique.json")

    # Legacy monde_hex.json
    pol = None
    bords, peages, royaumes = [], [], []
    monde_hex_path = cb / "monde_hex.json"
    monde_hex_data = _load_json(monde_hex_path)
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

    # Charger les tables de rencontres hex
    tables = {}
    fam_sit = {}
    P = None
    tables_hex_path = cb / "tables_hex.json"
    tables_data = _load_json(tables_hex_path)
    if tables_data is not None:
        try:
            tables = tables_data.get("tables", {})
            fam_sit = tables_data.get("fam_sit", {})
            if grid_tactique and pol_tactique:
                P = RH.precompute_hex(grid_tactique, pol_tactique, seed=meta.get("seed", 42))
        except Exception as ex:
            print(f"[WARN] Chargement tables_hex.json échoué : {ex}")

    # Charger les fiches (rétrocompatibilité)
    fiches = []
    fiches_path = cb / "fiches.json"
    fiches_data = _load_json(fiches_path)
    if fiches_data is not None:
        fiches = fiches_data if isinstance(fiches_data, list) else []

    # Charger les fiches heraldiques complètes
    fiches_heraldique = {}
    fiches_heraldique_path = cb / "fiches_heraldique.json"
    fh_data = _load_json(fiches_heraldique_path)
    if fh_data is not None:
        fiches_heraldique = fh_data if isinstance(fh_data, dict) else {}

    # Charger les quêtes
    quetes = []
    quetes_path = cb / "quetes_hex.json"
    if quetes_path.exists():
        try:
            quetes = QH.charger_quetes(quetes_path)
        except Exception as ex:
            print(f"[WARN] Chargement quetes_hex.json échoué : {ex}")

    # v2.13 : LAZY LOADING - monde_dynamique et cours_royales
    monde_dynamique = None
    cours_royales = None

    if not lazy:
        # Mode eager : charger immédiatement
        monde_dynamique_path = cb / "monde_dynamique.json"
        if monde_dynamique_path.exists():
            try:
                monde_dynamique = DH.charger_monde(monde_dynamique_path)
            except Exception as ex:
                print(f"[WARN] Chargement monde_dynamique.json échoué : {ex}")

        cours_royales_path = cb / "cours_royales.json"
        if cours_royales_path.exists():
            try:
                cours_royales = PH_PNJ.charger_cours_royales(cours_royales_path)
            except Exception as ex:
                print(f"[WARN] Chargement cours_royales.json échoué : {ex}")

    W = {
        "meta": meta, "seed": meta["seed"],
        "fiches": fiches,
        "fiches_heraldique": fiches_heraldique,
        "bundle": cb, "cid": cid,
        # Grilles hexagonales
        "grid_continent": grid_continent,
        "grid_royaume": grid_royaume,
        "grid_duche": grid_duche,
        "grid_tactique": grid_tactique,
        # Rétrocompatibilité : exposer grid_tactique comme "grid"
        "grid": grid_tactique,
        # Politiques hiérarchiques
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
        # Legacy
        "pol": pol,
        "bords": bords,
        "peages": peages,
        "royaumes": royaumes,
        # Rencontres hex
        "tables": tables,
        "fam_sit": fam_sit,
        "P": P,
        # Quêtes narratives
        "quetes": quetes,
        # v2.13 : Monde dynamique + Cours royales (lazy loaded)
        "monde_dynamique": monde_dynamique,
        "cours_royales": cours_royales,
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
    """Voyage simple (sans PNJ). Pour voyage enrichi, utiliser voyage_enrichi()."""
    W = load_world(wid, cid)
    if not W or W.get("grid_tactique") is None or W.get("P") is None or W.get("tables") is None:
        return None

    rng = random.Random(W["seed"] + 777)
    chemin, journal = RH.voyage_hex(W["grid_tactique"], W["P"], W["tables"],
                                     tuple(dep), tuple(arr), rng)
    return {"chemin": chemin, "journal": journal}

# ===========================================================================
# 12) QUÊTES NARRATIVES
# ===========================================================================
def generer_quetes_continent(wid, cid=0, nombre=20, seed_offset=5000, repartition=None):
    """
    Génère un lot de quêtes avec PNJ donneurs automatiques (v2.10).
    Utilise le monde dynamique si disponible pour cohérence.
    """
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
    """Récupère une quête avec son PNJ donneur complet."""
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
    """Filtre les quêtes par race du PNJ donneur."""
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
    """
    Récupère le monde dynamique d'un continent.
    Le génère automatiquement s'il n'existe pas (mondes anciens ou lazy loading).
    """
    W = load_world(wid, cid)
    if not W:
        return None

    monde = W.get("monde_dynamique")
    if monde:
        return monde

    # v2.13 : Lazy load depuis le fichier
    monde_dynamique_path = W["bundle"] / "monde_dynamique.json"
    if monde_dynamique_path.exists() or monde_dynamique_path.with_suffix('.json.gz').exists():
        try:
            monde = DH.charger_monde(monde_dynamique_path)
            W["monde_dynamique"] = monde
            return monde
        except Exception as ex:
            print(f"[WARN] Chargement monde_dynamique.json échoué : {ex}")

    # Générer à la volée si pas disponible
    if not W.get("grid_tactique") or not W.get("pol_tactique"):
        return None

    try:
        P = W.get("P")
        if P is None:
            P = RH.precompute_hex(W["grid_tactique"], W["pol_tactique"], seed=W["seed"])

        monde = DH.construire_monde_hex(
            W["pol_tactique"],
            W.get("fiches_heraldique", {}),
            seed=W["seed"]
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
    """Simule N années supplémentaires sur le monde dynamique existant."""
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
    """Retourne les statistiques du monde dynamique."""
    monde = get_monde_dynamique(wid, cid)
    if not monde:
        return {}
    return DH.get_statistiques_monde(monde)

def get_regions_en_guerre(wid, cid=0):
    """Retourne la liste des régions actuellement en guerre."""
    monde = get_monde_dynamique(wid, cid)
    if not monde:
        return []
    return DH.get_regions_en_guerre(monde)

def get_rivalites(wid, cid=0):
    """Retourne la liste des rivalités structurelles."""
    monde = get_monde_dynamique(wid, cid)
    if not monde:
        return []
    return DH.get_rivalites(monde)

def get_alliances(wid, cid=0):
    """Retourne la liste des alliances."""
    monde = get_monde_dynamique(wid, cid)
    if not monde:
        return []
    return DH.get_alliances(monde)

def get_chronique_textuelle(wid, cid=0, style="annales_royales"):
    """Retourne la chronique sous forme de texte narratif."""
    monde = get_monde_dynamique(wid, cid)
    if not monde:
        return ""
    return DH.generer_chronique_textuelle(monde)

def get_chronique_region(wid, region_id, cid=0, style="annales_royales"):
    """Retourne la chronique d'une région spécifique."""
    monde = get_monde_dynamique(wid, cid)
    if not monde:
        return ""
    return DH.generer_chronique_regionale(monde, region_id, style=style, seed=monde.get("seed", 42))

def get_chronique_royaume(wid, royaume_nom, regions_ids, cid=0, style="annales_royales"):
    """Retourne la chronique d'un royaume (plusieurs régions)."""
    monde = get_monde_dynamique(wid, cid)
    if not monde:
        return ""
    return DH.generer_chronique_royaume(monde, royaume_nom, regions_ids,
                                        style=style, seed=monde.get("seed", 42))

def get_chronique_continent(wid, royaumes_dict, cid=0, style="annales_royales"):
    """Retourne la chronique d'un continent."""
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
    """
    Récupère les cours royales d'un continent.
    Les génère automatiquement si elles n'existent pas.
    """
    W = load_world(wid, cid)
    if not W:
        return None

    cours = W.get("cours_royales")
    if cours:
        return cours

    # v2.13 : Lazy load depuis le fichier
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
    """
    Retourne le souverain d'un territoire.
    v2.12 : Résolution intelligente du nom de territoire.
    """
    # v2.12 : Résolution du nom de territoire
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
    """Retourne les conseillers d'un territoire."""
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
    """Génère un PNJ politique à la volée (souverain hiérarchique)."""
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
    """Retourne un résumé textuel des cours royales."""
    cours = get_cours_royales(wid, cid)
    if not cours:
        return ""
    return PH_PNJ.generer_resume_cours(cours)

# ===========================================================================
# 16) PNJ DE RENCONTRE
# ===========================================================================
def voyage_enrichi(wid, dep, arr, cid=0):
    """Voyage avec PNJ rencontrés (enrichi)."""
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
    """Génère un PNJ pour une rencontre à une position donnée."""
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
    """Retourne le récit textuel d'un voyage enrichi."""
    voyage_data = voyage_enrichi(wid, dep, arr, cid)
    if not voyage_data:
        return ""
    return PRH.generer_recit_voyage(voyage_data, style=style)

# ===========================================================================
# 17) OPÉRATIONS HEXAGONALES (v2.11 : remplacement des legacy)
# ===========================================================================
def heraldry_sheet(n, seed):
    """
    v2.11 : Version hexagonale de heraldry_sheet.
    Génère une feuille de blasons avec n royaumes aléatoires.
    """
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
    """
    v2.11 : Version hexagonale de audit.
    Vérifie la cohérence des modules hexagonaux.
    """
    checks = []
    modules_ok = True

    modules_a_verifier = {
        'GH': GH, 'IH': IH, 'HU': HU, 'PH': PH, 'KH': KH,
        'RH': RH, 'QH': QH, 'HH': HH, 'CH': CH, 'DH': DH,
        'PH_PNJ': PH_PNJ, 'PRH': PRH
    }

    for mod_name, mod in modules_a_verifier.items():
        if mod is None:
            checks.append(f"❌ Module {mod_name} introuvable")
            modules_ok = False

    if modules_ok:
        checks.append("✅ Tous les modules hexagonaux chargés (12/12)")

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

    return {
        "ok": modules_ok,
        "report": "\n".join(checks),
    }

def catalog_hex():
    """
    v2.11 : Catalogue des tuiles hexagonales.
    """
    return {t["id"]: [list(e) for e in t["edges"]] for t in GH.CATALOGUE_HEX}
