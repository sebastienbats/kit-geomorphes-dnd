#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Couche service du Kit Géomorphes Web — v2.8 (QUÊTES FRACTALES INTÉGRÉES)
=========================================================================

ARCHITECTURE :
  Pipeline hexagonal unique avec 4 niveaux fractals :
    Continent (20×14, 25 km/hex) → Royaume (10×7, 5 km/hex)
    → Duché (10×10, 1 km/hex) → Tactique (20×20, 25 m/hex)
  
  Héritage automatique des biomes (Option B) :
    Chaque niveau hérite du biome dominant du niveau supérieur.
  
  Politique hiérarchique (v2.7) :
    Chaque niveau calcule ses propres frontières Voronoï,
    avec contraintes parentales : les frontières enfants
    ne traversent JAMAIS les frontières parentes.
  
  Rencontres fractales (v2.1) :
    Tables de rencontres contextuelles (biome + politique).
  
  Quêtes narratives (v2.8 — NOUVEAU) :
    Quêtes générées selon le contexte politique (frontière/péage/capitale/intérieur).
    Voyages simulés avec obstacles via voyage_hex().
    Récompenses pondérées par difficulté.

  Modules adaptés pour hex :
    - hex_utils : primitives hexagonales (distances, A*, Voronoï)
    - politique_hex : politique hiérarchique avec contraintes parentales
    - kit_extensions_hex : politique hexagonale simple (fallback)
    - rencontres_dyn_hex : tables régionales + voyages hex
    - quetes_hex : quêtes narratives contextuelles
    - interieur_hex : pont hex→carré pour intérieurs

CORRECTIFS v2.8 :
  * Intégration de quetes_hex.py (génération, sauvegarde, chargement, filtrage)
  * generer_quetes_continent() : génère et sauvegarde les quêtes d'un continent
  * get_quetes() : récupère les quêtes avec filtrage (contexte/difficulté/statut)
  * get_quete_par_id() : récupère une quête spécifique
  * mettre_a_jour_statut_quete() : modifie le statut d'une quête
  * _build_continent() : génère les quêtes après les rencontres (Partie C.5)
  * load_world() : charge les quêtes depuis quetes_hex.json
"""
import io, json, os, random, shutil, sqlite3, sys, time, uuid, zipfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

# ===========================================================================
# GESTION DES CHEMINS D'IMPORT
# ===========================================================================
# service.py est dans server/, les modules sont à la racine du projet
# ROOT doit pointer vers la racine du projet (parent de server/)
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

# Vérification des modules requis
_MODULES_REQUIS = [
    'generateur_geomorphes_hex',
    'interieur_hex',
    'hex_utils',
    'politique_hex',
    'kit_extensions_hex',
    'rencontres_dyn_hex',
    'quetes_hex',
    'heraldique',
    'chronique',
    'interieur',
    'hexmaps',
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

# Modules hexagonaux adaptés
import hex_utils as HU
import politique_hex as PH
import kit_extensions_hex as KH
import rencontres_dyn_hex as RH
import quetes_hex as QH

# Modules de logique (gardés pour compatibilité)
import heraldique as H
import chronique as C
import interieur as I
import hexmaps as HM  # Gardé pour gen_name()

# ===========================================================================
# CONFIGURATION GLOBALE
# ===========================================================================
DATA = ROOT / "data"
WORLD_DIR = DATA / "worlds"
WORLD_DIR.mkdir(parents=True, exist_ok=True)
DB_PATH = DATA / "kit.db"
EX = ThreadPoolExecutor(max_workers=2)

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
        try: params = json.loads(r[3])
        except Exception: params = []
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
# 4) HÉRITAGE FRACTAL (biomes)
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
# 5) HELPERS POLITIQUE HIÉRARCHIQUE (v2.7.1)
# ===========================================================================
def _upsample_realm(parent_realm, pw, ph, cw, ch):
    """
    Projette un realm parent (pw×ph) vers une grille enfant (cw×ch).
    Utilise le nearest-neighbor avec coordonnées normalisées.
    """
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
    """
    Sérialise et sauvegarde une politique hexagonale.
    CORRECTIF v2.7.1 : accès correct aux clés dict des péages
    (p["pair"][0] au lieu de p[0]).
    """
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
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    json.dump(data, open(path, "w"))

def _load_politique(path):
    """Charge une politique hexagonale depuis un fichier JSON."""
    path = Path(path)
    if not path.exists():
        return None, [], []
    try:
        data = json.load(open(path))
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
# 6) CONSTRUCTION D'UN CONTINENT (HEX FRACTAL + POLITIQUE + QUÊTES)
# ===========================================================================
def _build_continent(cb, c_seed, w, h, royaumes, ans, job, cid, nom_continent, noms_royaumes_pris=None):
    """
    Construit un continent avec pipeline hexagonal fractal complet.
    4 niveaux : Continent → Royaume → Duché → Tactique
    + Politique hiérarchique (contraintes parentales)
    + Rencontres hex
    + Quêtes narratives contextuelles (v2.8)
    """
    # =======================================================================
    # PARTIE A : GÉNÉRATION HEXAGONALE FRACTALE
    # =======================================================================
    job.stage = f"Continent {cid} ({nom_continent}): pipeline hex fractal"
    job.pct = 5

    # Niveau 1 : Continent hexagonal (20×14, 25 km/hex)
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

    # Niveau 2 : Royaume (10×7, 5 km/hex)
    grid_royaume = _generate_hex_level(grid_continent, 10, 7, c_seed + 1000, "Royaume", {
        "sea_level": 0.25, "continental_scale": 5.0, "mountain_level": 0.65,
        "temp_range": (0.1, 0.9), "river_count": 3, "route_count": 2, "feature_count": 10
    })
    _save_grid_hex(cb / "grid_royaume.json", grid_royaume)
    job.pct = 40

    # Niveau 3 : Duché (10×10, 1 km/hex)
    grid_duche = _generate_hex_level(grid_royaume, 10, 10, c_seed + 2000, "Duché", {
        "sea_level": 0.20, "continental_scale": 4.0, "mountain_level": 0.70,
        "temp_range": (0.2, 0.8), "river_count": 2, "route_count": 2, "feature_count": 8
    })
    _save_grid_hex(cb / "grid_duche.json", grid_duche)
    job.pct = 60

    # Niveau 4 : Tactique (20×20, 25 m/hex)
    grid_tactique, _, _ = GH.generer_tactique_hex(
        w=20, h=20, seed=c_seed + 3000,
        biome_dominant='auto', grid_parent=grid_duche,
        sea_level=0.20, scale=8.0, mountain_level=0.75,
        temp_range=(0.30, 0.60), river_max_len=300
    )
    _save_grid_hex(cb / "grid_tactique.json", grid_tactique)
    job.pct = 80

    # =======================================================================
    # PARTIE B : POLITIQUE HIÉRARCHIQUE (Voronoï avec contraintes)
    # =======================================================================
    job.stage = f"Continent {cid}: politique hiérarchique"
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
    
    # --- Niveau 1 : Politique CONTINENT (macro-royaumes) ---
    pol_continent = PH.calcul_politique_hex_contraint(
        grid_continent, c_seed, 
        num_regions=royaumes, 
        parent_realm=None  # Pas de parent au niveau continent
    )
    bords_continent, peages_continent = PH.bords_politique_hex(
        pol_continent["realm"], 20, 14)
    
    # Nommer les macro-royaumes
    for i, fiche in enumerate(fiches):
        if i < len(pol_continent["regions"]):
            pol_continent["regions"][i]["nom"] = fiche["nom"]
    
    _save_politique(cb / "pol_continent.json", pol_continent, bords_continent, peages_continent)
    job.pct = 87

    # --- Niveau 2 : Politique ROYAUME (sous-divisions) ---
    realm_continent_up = _upsample_realm(pol_continent["realm"], 20, 14, 10, 7)
    pol_royaume = PH.calcul_politique_hex_contraint(
        grid_royaume, c_seed + 1000,
        num_regions=royaumes * 2,
        parent_realm=realm_continent_up
    )
    bords_royaume, peages_royaume = PH.bords_politique_hex(
        pol_royaume["realm"], 10, 7)
    _save_politique(cb / "pol_royaume.json", pol_royaume, bords_royaume, peages_royaume)
    job.pct = 89

    # --- Niveau 3 : Politique DUCHÉ ---
    realm_royaume_up = _upsample_realm(pol_royaume["realm"], 10, 7, 10, 10)
    pol_duche = PH.calcul_politique_hex_contraint(
        grid_duche, c_seed + 2000,
        num_regions=royaumes * 4,
        parent_realm=realm_royaume_up
    )
    bords_duche, peages_duche = PH.bords_politique_hex(
        pol_duche["realm"], 10, 10)
    _save_politique(cb / "pol_duche.json", pol_duche, bords_duche, peages_duche)
    job.pct = 91

    # --- Niveau 4 : Politique TACTIQUE ---
    realm_duche_up = _upsample_realm(pol_duche["realm"], 10, 10, 20, 20)
    pol_tactique = PH.calcul_politique_hex_contraint(
        grid_tactique, c_seed + 3000,
        num_regions=royaumes * 8,
        parent_realm=realm_duche_up
    )
    bords_tactique, peages_tactique = PH.bords_politique_hex(
        pol_tactique["realm"], 20, 20)
    _save_politique(cb / "pol_tactique.json", pol_tactique, bords_tactique, peages_tactique)
    job.pct = 92

    # Legacy : monde_hex.json (pour rétrocompatibilité)
    # CORRECTIF v2.7.1 : même correction d'accès aux clés dict
    json.dump({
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
    }, open(cb / "monde_hex.json", "w"))
    
    # Fiches
    json.dump(fiches, open(cb / "fiches.json", "w"))

    # =======================================================================
    # PARTIE C : RENCONTRES & TABLES RÉGIONALES HEX
    # =======================================================================
    job.stage = f"Continent {cid}: rencontres hexagonales"
    job.pct = 93
    
    P = RH.precompute_hex(grid_tactique, pol_tactique)
    tables, fam_sit = RH.tables_regionales_dyn_hex(grid_tactique, P)
    
    json.dump({"tables": tables, "fam_sit": {k: sorted(v) for k, v in fam_sit.items()}}, 
              open(cb / "tables_hex.json", "w"))
    job.pct = 94

    # =======================================================================
    # PARTIE C.5 : QUÊTES NARRATIVES CONTEXTUELLES (v2.8 — NOUVEAU)
    # =======================================================================
    job.stage = f"Continent {cid}: quêtes narratives"
    job.pct = 94.5
    
    # Générer les quêtes (10 quêtes par défaut, seed dérivé)
    nombre_quetes = max(10, royaumes * 5)  # Proportionnel au nombre de royaumes
    quetes = QH.generer_lot_quetes(
        grid_tactique, P,
        nombre=nombre_quetes,
        seed=c_seed + 5000  # Seed décorrélé pour reproductibilité
    )
    
    # Sauvegarder les quêtes
    QH.sauvegarder_quetes(quetes, cb / "quetes_hex.json")
    print(f"[quetes] Continent {cid} : {len(quetes)} quêtes générées")
    job.pct = 95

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
        },
        "quetes_count": len(quetes)
    }, open(cb / "meta.json", "w"))

    print(f"[hexmaps] Continent {cid} : pipeline fractal hexagonal complet (avec quêtes)")
    job.pct = 96

    return {
        "cid": cid, "seed": c_seed, "nom": nom_continent,
        "w": w, "h": h, "royaumes": royaumes, "ans": ans,
        "quetes_count": len(quetes),
    }

# ===========================================================================
# 7) CONSTRUCTION D'UN MONDE COMPLET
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
# 8) JOBS DE RÉGÉNÉRATION (TODO)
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
            job.status = "done"; job.pct = 100; job.stage = "atlas hex généré"
        except Exception as e:
            job.status = "error"; job.stage = str(e)[:500]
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
            job.status = "done"; job.pct = 100; job.stage = "foundry hex généré"
        except Exception as e:
            job.status = "error"; job.stage = str(e)[:500]
    EX.submit(run)
    return jid

# ===========================================================================
# 9) CHARGEMENT D'UN MONDE (HEX FRACTAL + POLITIQUE + QUÊTES)
# ===========================================================================
WORLD_CACHE = {}

def load_world(wid, cid=0):
    """
    Charge un monde hexagonal fractal (4 niveaux) + politique hiérarchique + quêtes.
    Charge :
    - 4 grilles hexagonales (continent, royaume, duché, tactique)
    - 4 politiques hiérarchiques (continent, royaume, duché, tactique)
    - Tables de rencontres hex (tables, fam_sit, P)
    - Fiches de royaumes
    - Quêtes narratives contextuelles (v2.8)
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

    # Charger les 4 politiques hiérarchiques
    pol_continent, bords_continent, peages_continent = _load_politique(cb / "pol_continent.json")
    pol_royaume, bords_royaume, peages_royaume = _load_politique(cb / "pol_royaume.json")
    pol_duche, bords_duche, peages_duche = _load_politique(cb / "pol_duche.json")
    pol_tactique, bords_tactique, peages_tactique = _load_politique(cb / "pol_tactique.json")

    # Legacy : monde_hex.json (politique tactique)
    pol = None
    bords = []
    peages = []
    royaumes = []
    monde_hex_path = cb / "monde_hex.json"
    if monde_hex_path.exists() and pol_tactique is None:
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
    if tables_hex_path.exists():
        try:
            T = json.load(open(tables_hex_path))
            tables = T.get("tables", {})
            fam_sit = T.get("fam_sit", {})
            if grid_tactique and pol_tactique:
                P = RH.precompute_hex(grid_tactique, pol_tactique)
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

    # Charger les quêtes (v2.8 — NOUVEAU)
    quetes = []
    quetes_path = cb / "quetes_hex.json"
    if quetes_path.exists():
        try:
            quetes = QH.charger_quetes(quetes_path)
        except Exception as ex:
            print(f"[WARN] Chargement quetes_hex.json échoué : {ex}")

    W = {
        "meta": meta, "seed": meta["seed"],
        "fiches": fiches,
        "bundle": cb, "cid": cid,
        # Grilles hexagonales
        "grid_continent": grid_continent,
        "grid_royaume": grid_royaume,
        "grid_duche": grid_duche,
        "grid_tactique": grid_tactique,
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
        # Quêtes narratives (v2.8)
        "quetes": quetes,
    }

    WORLD_CACHE[cache_key] = W
    return W

# ===========================================================================
# 10) OPÉRATIONS À LA DEMANDE (HEX FRACTAL + QUÊTES)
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
    """Table de rencontres pour la tuile hex (x,y)."""
    W = load_world(wid, cid)
    if not W or W.get("grid_tactique") is None or W.get("P") is None:
        return None
    
    grid_tact = W["grid_tactique"]
    if not (0 <= y < len(grid_tact) and 0 <= x < len(grid_tact[0])):
        return None
    
    return RH.table_locale_hex(grid_tact, W["P"], x, y)

def voyage(wid, dep, arr, cid=0):
    """Voyage entre deux points hex avec pathfinding A*."""
    W = load_world(wid, cid)
    if not W or W.get("grid_tactique") is None or W.get("P") is None or W.get("tables") is None:
        return None
    
    rng = random.Random(W["seed"] + 777)
    chemin, journal = RH.voyage_hex(W["grid_tactique"], W["P"], W["tables"], 
                                     tuple(dep), tuple(arr), rng)
    return {"chemin": chemin, "journal": journal}

# ===========================================================================
# 11) QUÊTES NARRATIVES (v2.8 — NOUVEAU)
# ===========================================================================
def generer_quetes_continent(wid, cid=0, nombre=20, seed_offset=5000, repartition=None):
    """
    Génère des quêtes narratives pour un continent et les sauvegarde.
    
    PARAMÈTRES :
      wid : ID du monde
      cid : ID du continent (0 par défaut)
      nombre : nombre de quêtes à générer (20 par défaut)
      seed_offset : offset du seed pour reproductibilité (5000 par défaut)
      repartition : dict {contexte: proportion} (optionnel)
    
    RETOURNE : liste de quêtes (dicts)
    """
    W = load_world(wid, cid)
    if not W or W.get("grid_tactique") is None or W.get("P") is None:
        print(f"[quetes] Monde {wid} cid={cid} invalide ou contexte manquant")
        return []
    
    # Générer les quêtes
    quetes = QH.generer_lot_quetes(
        W["grid_tactique"], W["P"],
        nombre=nombre,
        seed=W["seed"] + seed_offset,
        repartition=repartition
    )
    
    # Sauvegarder
    path = W["bundle"] / "quetes_hex.json"
    QH.sauvegarder_quetes(quetes, path)
    print(f"[quetes] {len(quetes)} quêtes générées pour {wid} cid={cid}")
    
    # Mettre à jour le cache
    W["quetes"] = quetes
    
    return quetes

def get_quetes(wid, cid=0, type_contexte=None, difficulte=None, statut=None, region_id=None):
    """
    Récupère les quêtes d'un continent avec filtrage optionnel.
    
    PARAMÈTRES :
      wid : ID du monde
      cid : ID du continent
      type_contexte : filtre par contexte ("frontiere", "peage", etc.)
      difficulte : filtre par difficulté ("facile", "moyenne", "élevée", "très_élevée")
      statut : filtre par statut ("disponible", "en_cours", "terminee", "echouee")
      region_id : filtre par région (int)
    
    RETOURNE : liste de quêtes filtrées
    """
    W = load_world(wid, cid)
    if not W:
        return []
    
    quetes = W.get("quetes", [])
    
    # Si pas de quêtes en cache, essayer de charger depuis le fichier
    if not quetes:
        quetes_path = W["bundle"] / "quetes_hex.json"
        if quetes_path.exists():
            quetes = QH.charger_quetes(quetes_path)
            W["quetes"] = quetes
    
    # Filtrage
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
    """
    Récupère une quête spécifique par son ID.
    
    RETOURNE : dict de la quête ou None si non trouvée
    """
    quetes = get_quetes(wid, cid)
    for q in quetes:
        if q["id"] == quete_id:
            return q
    return None

def mettre_a_jour_statut_quete(wid, quete_id, nouveau_statut, cid=0):
    """
    Met à jour le statut d'une quête (disponible, en_cours, terminee, echouee).
    
    PARAMÈTRES :
      wid : ID du monde
      quete_id : ID de la quête
      nouveau_statut : nouveau statut ("disponible", "en_cours", "terminee", "echouee")
      cid : ID du continent
    
    RETOURNE : True si succès, False sinon
    """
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
            
            # Mettre à jour le cache
            W["quetes"] = quetes
            return True
    
    return False

def get_quetes_par_region(wid, cid=0):
    """
    Groupe les quêtes par région.
    
    RETOURNE : dict {region_id: [quetes]}
    """
    quetes = get_quetes(wid, cid)
    return QH.quetes_par_region(quetes)

def get_quetes_par_difficulte(wid, cid=0):
    """
    Groupe les quêtes par difficulté.
    
    RETOURNE : dict {"facile": [...], "moyenne": [...], "élevée": [...], "très_élevée": [...]}
    """
    quetes = get_quetes(wid, cid)
    return QH.quetes_par_difficulte(quetes)

def get_statistiques_quetes(wid, cid=0):
    """
    Retourne des statistiques sur les quêtes d'un continent.
    
    RETOURNE : dict avec statistiques
    """
    quetes = get_quetes(wid, cid)
    
    if not quetes:
        return {
            "total": 0,
            "par_contexte": {},
            "par_difficulte": {},
            "par_statut": {},
        }
    
    par_contexte = {}
    par_difficulte = {}
    par_statut = {}
    
    for q in quetes:
        ctx = q["type_contexte"]
        diff = q["difficulte"]
        stat = q["statut"]
        
        par_contexte[ctx] = par_contexte.get(ctx, 0) + 1
        par_difficulte[diff] = par_difficulte.get(diff, 0) + 1
        par_statut[stat] = par_statut.get(stat, 0) + 1
    
    return {
        "total": len(quetes),
        "par_contexte": par_contexte,
        "par_difficulte": par_difficulte,
        "par_statut": par_statut,
    }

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
