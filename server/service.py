#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Couche service du Kit Géomorphes Web — v2.6 (HEX FRACTAL + MODULES ADAPTÉS)
============================================================================

ARCHITECTURE :
  Pipeline hexagonal unique avec 4 niveaux fractals :
    Continent (20×14, 25 km/hex) → Royaume (10×7, 5 km/hex)
    → Duché (10×10, 1 km/hex) → Tactique (20×20, 25 m/hex)
  
  Héritage automatique des biomes (Option B) :
    Chaque niveau hérite du biome dominant du niveau supérieur.
  
  Modules adaptés pour hex :
    - hex_utils : primitives hexagonales (distances, A*, Voronoï)
    - kit_extensions_hex : politique hexagonale (frontières Voronoï)
    - rencontres_dyn_hex : tables régionales + voyages hex

CORRECTIFS v2.6 :
  * Intégration complète de hex_utils, kit_extensions_hex, rencontres_dyn_hex
  * _build_continent() : politique hex + rencontres hex + voyages hex
  * load_world() : charge aussi pol, P, tables, fam_sit hexagonaux
  * table_locale() : utilise RH.table_locale_hex()
  * voyage() : utilise RH.voyage_hex() avec pathfinding A*
  * submit_atlas() / submit_foundry() : placeholders adaptés hex
"""
import io, json, os, random, shutil, sqlite3, sys, time, uuid, zipfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

# ===========================================================================
# IMPORTS : Pipeline Hexagonal Fractal
# ===========================================================================
import generateur_geomorphes_hex as GH
import interieur_hex as IH

# Modules hexagonaux adaptés
import hex_utils as HU
import kit_extensions_hex as KH
import rencontres_dyn_hex as RH

# Modules de logique (gardés pour compatibilité)
import heraldique as H
import chronique as C
import dynamique as D
import quetes as Q
import interieur as I
import batailles_2 as B2
import atlas_pdf as A
import foundry_native as FN
import hexmaps as HM  # Gardé pour gen_name() et fallbacks

# ===========================================================================
# CONFIGURATION GLOBALE
# ===========================================================================
DATA = ROOT / "data"
WORLD_DIR = DATA / "worlds"
WORLD_DIR.mkdir(parents=True, exist_ok=True)
DB_PATH = DATA / "kit.db"
EX = ThreadPoolExecutor(max_workers=2)

# ===========================================================================
# 1) BIBLIOTHÈQUE SQLITE (v2.3 — GARDÉ INTACT)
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
        try: params = json.loads(r[3])
        except Exception: params = []
        out.append({"id": r[0], "name": r[1], "seed": r[2], "params": params, "created": r[4]})
    return out

# ===========================================================================
# 2) SYSTÈME DE JOBS (v2.3 — GARDÉ INTACT)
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
# 3) HELPERS ROBUSTES (v2.3 — ADAPTÉS POUR HEX)
# ===========================================================================
_TILE_CACHE = {}
def _find_tile_hex(tid):
    """Retourne la tuile hexagonale du catalogue, avec cache et fallback."""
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

def _normalize_monde_robuste(m):
    """Normalise les structures JSON pour routes[].pts et peages[].pair (tuples)."""
    routes_normalized = []
    for r in m.get("routes", []):
        r_copy = dict(r)
        if "pts" in r_copy:
            r_copy["pts"] = [tuple(p) if isinstance(p, list) else p for p in r_copy["pts"]]
        routes_normalized.append(r_copy)
    peages_normalized = []
    for p in m.get("peages", []):
        p_copy = dict(p)
        if "pair" in p_copy and isinstance(p_copy["pair"], list):
            p_copy["pair"] = tuple(p_copy["pair"])
        peages_normalized.append(p_copy)
    return {
        "realm": m.get("realm"),
        "caps": m.get("caps", []),
        "routes": routes_normalized,
        "peages": peages_normalized,
        "rel": m.get("rel", {})
    }

def _normalize_ev_robuste(ev):
    """Chaque événement : 5e champ (xy) -> tuple."""
    out = []
    for e in ev:
        e_list = list(e) if not isinstance(e, list) else e[:]
        if len(e_list) >= 5:
            if isinstance(e_list[4], list):
                e_list[4] = tuple(e_list[4])
        out.append(tuple(e_list))
    return out

# ===========================================================================
# 4) DÉDUPLICATION DES NOMS (v2.3 — GARDÉ INTACT)
# ===========================================================================
def _dedupliquer_noms_royaumes(fiches, noms_royaumes_pris, cid, rng_nom):
    """Garantit l'unicité des noms de royaumes à l'échelle du monde."""
    for f in fiches:
        base_nom = f.get("nom", "")
        tentatives = 0
        while f["nom"] in noms_royaumes_pris and tentatives < 100:
            f["nom"] = HM.gen_name(rng_nom, HM.ROYAUME_PREFIXES, HM.ROYAUME_SUFFIXES)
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
# 5) HÉRITAGE FRACTAL (v2.4 — NOUVEAU)
# ===========================================================================
def _apply_biome_inheritance(biome_map, dominant_biome, seed, strength=0.60):
    """Modifie biome_map pour qu'elle soit cohérente avec dominant_biome."""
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
    """Génère un niveau hexagonal avec héritage du biome dominant du parent."""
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

def _save_grid_hex(path, grid):
    """Sérialise et sauvegarde une grille hexagonale."""
    data = GH.serialiser_grid_hex(grid)
    json.dump(data, open(path, "w"))

# ===========================================================================
# 6) CONSTRUCTION D'UN CONTINENT (HEX FRACTAL + MODULES ADAPTÉS)
# ===========================================================================
def _build_continent(cb, c_seed, w, h, royaumes, ans, job, cid, nom_continent, noms_royaumes_pris=None):
    """
    Construit un continent avec pipeline hexagonal fractal complet.
    4 niveaux : Continent → Royaume → Duché → Tactique
    + Politique hex, Rencontres hex, Quêtes (à adapter)
    """
    # =======================================================================
    # PARTIE A : GÉNÉRATION HEXAGONALE FRACTALE
    # =======================================================================
    job.stage = f"Continent {cid} ({nom_continent}): pipeline hex fractal"
    job.pct = 5

    # Niveau 1 : Continent hexagonal (20×14, 25 km/hex) — génération libre
    hex_config = {
        "sea_level": 0.30, "continental_scale": 6.0, "mountain_level": 0.62,
        "temp_range": (0.0, 1.0), "river_count": 5, "route_count": 3, "feature_count": 20
    }
    h_config = GH.HexMapConfig()
    h_config.seed = c_seed; h_config.w = 20; h_config.h = 14
    for k, v in hex_config.items(): setattr(h_config, k, v)
    biome_map_c, elev_map_c, _, _ = GH.make_biome_map_advanced(20, 14, h_config)
    grid_continent = GH.generer_hex(20, 14, seed=c_seed, biome_map=biome_map_c)
    GH.add_rivers(grid_continent, elev_map_c, c_seed, num_rivers=5, max_len=300)
    GH.add_routes(grid_continent, c_seed, num_routes=3)
    GH.add_smart_features(grid_continent, elev_map_c, c_seed, num_features=20)
    GH.replace_tiles_with_traversals(grid_continent, elev_map_c, c_seed)
    _save_grid_hex(cb / "grid_continent.json", grid_continent)
    job.pct = 20

    # Niveau 2 : Royaume (10×7, 5 km/hex) — hérite du continent
    grid_royaume = _generate_hex_level(grid_continent, 10, 7, c_seed + 1000, "Royaume", {
        "sea_level": 0.25, "continental_scale": 5.0, "mountain_level": 0.65,
        "temp_range": (0.1, 0.9), "river_count": 3, "route_count": 2, "feature_count": 10
    })
    _save_grid_hex(cb / "grid_royaume.json", grid_royaume)
    job.pct = 40

    # Niveau 3 : Duché (10×10, 1 km/hex) — hérite du royaume
    grid_duche = _generate_hex_level(grid_royaume, 10, 10, c_seed + 2000, "Duché", {
        "sea_level": 0.20, "continental_scale": 4.0, "mountain_level": 0.70,
        "temp_range": (0.2, 0.8), "river_count": 2, "route_count": 2, "feature_count": 8
    })
    _save_grid_hex(cb / "grid_duche.json", grid_duche)
    job.pct = 60

    # Niveau 4 : Tactique (20×20, 25 m/hex) — hérite du duché
    grid_tactique, _, _ = GH.generer_tactique_hex(
        w=20, h=20, seed=c_seed + 3000,
        biome_dominant='auto', grid_parent=grid_duche,
        sea_level=0.20, scale=8.0, mountain_level=0.75,
        temp_range=(0.30, 0.60), river_max_len=300
    )
    _save_grid_hex(cb / "grid_tactique.json", grid_tactique)
    job.pct = 80

    # =======================================================================
    # PARTIE B : POLITIQUE HEXAGONALE (Voronoï)
    # =======================================================================
    job.stage = f"Continent {cid}: politique hexagonale"
    job.pct = 85
    
    # Génération des royaumes nommés
    royaumes_l, fiches = H.royaumes_pour_politique(c_seed, royaumes)
    fiches = fiches[:royaumes]
    royaumes_l = royaumes_l[:royaumes]
    
    if noms_royaumes_pris is None:
        noms_royaumes_pris = set()
    rng_nom = random.Random(c_seed + 31337)
    fiches = _dedupliquer_noms_royaumes(fiches, noms_royaumes_pris, cid, rng_nom)
    print(f"[noms] Continent {cid} ({nom_continent}): {sorted(f['nom'] for f in fiches)}")
    
    # Politique hexagonale (Voronoï)
    pol = KH.calcul_politique_hex(grid_tactique, c_seed, min(royaumes, len(royaumes_l)))
    bords, peages = KH.bords_politique_hex(grid_tactique, pol)
    
    # Nommer les royaumes dans la politique
    for i, fiche in enumerate(fiches):
        if i < len(pol["royaumes"]):
            pol["royaumes"][i]["nom"] = fiche["nom"]
            if "titre" in fiche:
                pol["royaumes"][i]["titre"] = fiche["titre"]
            if "devise" in fiche:
                pol["royaumes"][i]["devise"] = fiche["devise"]
            if "blason" in fiche:
                pol["royaumes"][i]["blason"] = fiche["blason"]
    
    json.dump(fiches, open(cb / "fiches.json", "w"))
    job.pct = 88

    # =======================================================================
    # PARTIE C : RENCONTRES & TABLES RÉGIONALES HEX
    # =======================================================================
    job.stage = f"Continent {cid}: rencontres hexagonales"
    job.pct = 90
    
    P = RH.precompute_hex(grid_tactique, pol)
    tables, fam_sit = RH.tables_regionales_dyn_hex(grid_tactique, P)
    
    # Persistance des données hex
    json.dump({
        "realm": pol["realm"],
        "caps": pol["caps"],
        "royaumes": pol["royaumes"],
        "bords": [list(b) for b in bords],
        "peages": [{"pair": [list(p[0]), list(p[1])], "royaumes": list(p["royaumes"])} for p in peages],
    }, open(cb / "monde_hex.json", "w"))
    
    json.dump({"tables": tables, "fam_sit": {k: sorted(v) for k, v in fam_sit.items()}}, 
              open(cb / "tables_hex.json", "w"))
    job.pct = 92

    # =======================================================================
    # PARTIE D : MÉTADONNÉES
    # =======================================================================
    json.dump({
        "seed": c_seed, "w": w, "h": h, "royaumes": royaumes, "ans": ans,
        "name": nom_continent, "created": time.time(),
        "levels": {
            "continent": {"w": 20, "h": 14, "scale": "25km"},
            "royaume": {"w": 10, "h": 7, "scale": "5km"},
            "duche": {"w": 10, "h": 10, "scale": "1km"},
            "tactique": {"w": 20, "h": 20, "scale": "25m"}
        }
    }, open(cb / "meta.json", "w"))

    print(f"[hexmaps] Continent {cid} : pipeline fractal hexagonal complet")
    job.pct = 95

    return {
        "cid": cid, "seed": c_seed, "nom": nom_continent,
        "w": w, "h": h, "royaumes": royaumes, "ans": ans,
    }

# ===========================================================================
# 7) CONSTRUCTION D'UN MONDE COMPLET (HEX FRACTAL)
# ===========================================================================
def _build(wid, seed, continents_sizes, ans, job, name=None, n_continents=None):
    """Construit un monde avec N continents hexagonaux fractals."""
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
    continents_meta = []

    for cid in range(n_continents):
        c_seed = seed + cid * 7919
        c_nom = HM.gen_name(rng_noms, HM.CONTINENT_PREFIXES, HM.CONTINENT_SUFFIXES)
        cb = b / "continents" / str(cid)
        cb.mkdir(parents=True, exist_ok=True)

        cs = continents_sizes[cid] if cid < len(continents_sizes) else continents_sizes[0]
        c_w = cs.get("w", 20); c_h = cs.get("h", 14); c_royaumes = cs.get("royaumes", 4)

        job.stage = f"Construction continent {cid}/{n_continents} ({c_nom}: {c_w}×{c_h})"
        meta_c = _build_continent(cb, c_seed, c_w, c_h, c_royaumes, ans, job, cid, c_nom, noms_royaumes_pris)
        continents_meta.append(meta_c)
        job.pct = int((cid + 1) / n_continents * 90)

    job.stage = "Finalisation"
    job.pct = 95
    json.dump({
        "name": name or f"Monde {seed}",
        "seed": seed,
        "n_continents": n_continents,
        "continents": continents_meta,
        "created": time.time()
    }, open(b / "meta.json", "w"))

    job.status = "done"; job.pct = 100; job.stage = "terminé"
    c = db()
    c.execute("INSERT OR REPLACE INTO worlds VALUES(?,?,?,?,?)",
              (wid, name or f"Monde {seed}", seed, json.dumps(continents_sizes + [ans, n_continents]), time.time()))
    c.commit(); c.close()
    return wid

def submit_build(seed, continents_sizes, ans, name=None, n_continents=None):
    """Lance la génération asynchrone d'un monde."""
    if isinstance(continents_sizes, (int, float)):
        raise TypeError("submit_build() attend continents_sizes (liste de dicts).")
    wid = uuid.uuid4().hex[:10]
    job = Job(); jid = uuid.uuid4().hex[:8]
    JOBS[jid] = job
    def run():
        try:
            _build(wid, seed, continents_sizes, ans, job, name, n_continents)
        except Exception as e:
            job.status = "error"; job.stage = str(e)[:500]
            import traceback; traceback.print_exc()
    EX.submit(run)
    return wid, jid, seed

# ===========================================================================
# 8) JOBS DE RÉGÉNÉRATION (v2.3 — ADAPTÉS POUR HEX)
# ===========================================================================
def submit_atlas(wid):
    """TODO: Adapter pour hex (atlas PDF hexagonal)."""
    job = Job(); jid = uuid.uuid4().hex[:8]; JOBS[jid] = job
    def run():
        try:
            W = load_world(wid)
            if not W:
                job.status = "error"; job.stage = "monde introuvable"; return
            job.stage = "atlas PDF hex"; job.pct = 50
            # TODO: Générer atlas PDF avec grilles hex
            job.status = "done"; job.pct = 100; job.stage = "atlas hex généré"
        except Exception as e:
            job.status = "error"; job.stage = str(e)[:500]
            import traceback; traceback.print_exc()
    EX.submit(run)
    return jid

def submit_foundry(wid):
    """TODO: Adapter pour hex (export Foundry VTT hexagonal)."""
    job = Job(); jid = uuid.uuid4().hex[:8]; JOBS[jid] = job
    def run():
        try:
            W = load_world(wid)
            if not W:
                job.status = "error"; job.stage = "monde introuvable"; return
            job.stage = "module Foundry hex"; job.pct = 50
            # TODO: Exporter module Foundry avec grilles hex
            job.status = "done"; job.pct = 100; job.stage = "foundry hex généré"
        except Exception as e:
            job.status = "error"; job.stage = str(e)[:500]
            import traceback; traceback.print_exc()
    EX.submit(run)
    return jid

# ===========================================================================
# 9) CHARGEMENT D'UN MONDE (HEX FRACTAL + DONNÉES ADAPTÉES)
# ===========================================================================
WORLD_CACHE = {}

def load_world(wid, cid=0):
    """
    Charge un monde hexagonal fractal (4 niveaux) + données adaptées.
    Charge :
    - 4 grilles hexagonales (continent, royaume, duché, tactique)
    - Politique hex (pol, bords, peages, royaumes)
    - Tables de rencontres hex (tables, fam_sit, P)
    - Fiches de royaumes
    """
    cache_key = f"{wid}_{cid}"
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

    meta = json.load(open(cb / "meta.json"))

    # Charger les 4 niveaux hexagonaux
    grid_continent = None
    grid_royaume = None
    grid_duche = None
    grid_tactique = None

    for level_name, var_name in [("grid_continent", "grid_continent"),
                                  ("grid_royaume", "grid_royaume"),
                                  ("grid_duche", "grid_duche"),
                                  ("grid_tactique", "grid_tactique")]:
        path = cb / f"{level_name}.json"
        if path.exists():
            try:
                data = json.load(open(path))
                grid = GH.deserialiser_grid_hex(data)
                if var_name == "grid_continent": grid_continent = grid
                elif var_name == "grid_royaume": grid_royaume = grid
                elif var_name == "grid_duche": grid_duche = grid
                elif var_name == "grid_tactique": grid_tactique = grid
            except Exception as ex:
                print(f"[WARN] Chargement {level_name}.json échoué : {ex}")

    # Charger la politique hex
    pol = None
    bords = []
    peages = []
    royaumes = []
    monde_hex_path = cb / "monde_hex.json"
    if monde_hex_path.exists():
        try:
            monde_hex = json.load(open(monde_hex_path))
            pol = {
                "realm": monde_hex.get("realm"),
                "caps": [tuple(c) for c in monde_hex.get("caps", [])],
                "royaumes": monde_hex.get("royaumes", []),
            }
            bords = [tuple(b) for b in monde_hex.get("bords", [])]
            peages = monde_hex.get("peages", [])
            royaumes = monde_hex.get("royaumes", [])
        except Exception as ex:
            print(f"[WARN] Chargement monde_hex.json échoué : {ex}")

    # Charger les tables de rencontres hex
    tables = {}
    fam_sit = {}
    P = None
    tables_hex_path = cb / "tables_hex.json"
    if tables_hex_path.exists():
        try:
            T = json.load(open(tables_hex_path))
            tables = T.get("tables", {})
            fam_sit = T.get("fam_sit", {})
            # Précalculer P si grille tactique disponible
            if grid_tactique and pol:
                P = RH.precompute_hex(grid_tactique, pol)
        except Exception as ex:
            print(f"[WARN] Chargement tables_hex.json échoué : {ex}")

    # Charger les fiches
    fiches = []
    fiches_path = cb / "fiches.json"
    if fiches_path.exists():
        try:
            fiches = json.load(open(fiches_path))
        except Exception as ex:
            print(f"[WARN] Chargement fiches.json échoué : {ex}")

    W = {
        "meta": meta, "seed": meta["seed"],
        "fiches": fiches,
        "bundle": cb, "cid": cid,
        # Grilles hexagonales
        "grid_continent": grid_continent,
        "grid_royaume": grid_royaume,
        "grid_duche": grid_duche,
        "grid_tactique": grid_tactique,
        # Politique hex
        "pol": pol,
        "bords": bords,
        "peages": peages,
        "royaumes": royaumes,
        # Rencontres hex
        "tables": tables,
        "fam_sit": fam_sit,
        "P": P,
    }

    WORLD_CACHE[cache_key] = W
    return W

# ===========================================================================
# 10) OPÉRATIONS À LA DEMANDE (HEX FRACTAL + MODULES ADAPTÉS)
# ===========================================================================
def openable_ids():
    """IDs de tuiles hexagonales ouvrables (bâtiments/donjons/châteaux)."""
    return sorted(IH.MAP_HEX_PROFIL.keys())

def interieur_bytes(wid, x, y, sat, cid=0, cell=256):
    """Génère un intérieur pour la tuile TACTIQUE (x,y) via pont hex→carré."""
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
    """Infos d'une tuile tactique (ID, famille, ouvrable, profil)."""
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
    """Table de rencontres pour la tuile hex (x,y) — adaptée pour hex."""
    W = load_world(wid, cid)
    if not W or W.get("grid_tactique") is None or W.get("P") is None:
        return None, None
    
    grid_tact = W["grid_tactique"]
    if not (0 <= y < len(grid_tact) and 0 <= x < len(grid_tact[0])):
        return None, None
    
    return RH.table_locale_hex(grid_tact, W["P"], x, y)

def voyage(wid, dep, arr, cid=0):
    """Voyage entre deux points hex — adapté pour hex avec pathfinding A*."""
    W = load_world(wid, cid)
    if not W or W.get("grid_tactique") is None or W.get("P") is None or W.get("tables") is None:
        return None
    
    rng = random.Random(W["seed"] + 777)
    chemin, journal = RH.voyage_hex(W["grid_tactique"], W["P"], W["tables"], 
                                     tuple(dep), tuple(arr), rng)
    return {"chemin": chemin, "journal": journal}

def heraldry_sheet(n, seed):
    """Génère une feuille de blasons."""
    rng = random.Random(seed)
    ex = {r["nom"] for r in H.CANON}
    gen = [H.genere_realm(rng, ex) for _ in range(n)]
    out_path = DATA / "tmp_sheet.png"
    H.feuille_blasons(list(H.CANON) + gen, str(out_path))
    return out_path

def audit():
    """Vérification du module intérieur."""
    ok, rep = I.verifier()
    return {"ok": ok, "report": rep}
