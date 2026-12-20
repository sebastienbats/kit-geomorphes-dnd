#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Couche service du Kit Géomorphes Web — consolidée v2.3 (Multi-continents + tailles individuelles + noms uniques + imbrication fractale).
- Construit et charge les mondes (artefacts dans data/worlds/<wid>/)
- Supporte N continents par monde (Option A : continents autonomes)
- Support des tailles individuelles par continent (continents_sizes)
- Déduplication GLOBALE des noms de royaumes entre continents (registry partagé)
- Imbrication fractale des hexmaps : Continent ⊃ Royaume ⊃ Duché ⊃ Tactique
  (chaque niveau dessine les hex du niveau inférieur en fond)
- Bibliothèque SQLite des mondes créés
- Jobs dans ThreadPoolExecutor (CPU-bound) avec progression
- Génération des intérieurs, tables locales, batailles à la demande
- Tous les exports (MD, VTT, Atlas PDF, Foundry, Hexmaps) en try/except non bloquants
- Format d'événements unifié 5-tuples (an, txt, typ, pair, xy)
- Références K.G.* pour CHARTE, TERRAINS, FAM_COLORS, CATALOGUE

CORRECTIFS v1.2 :
  * Ajout de submit_atlas() et submit_foundry() pour les endpoints POST
  * load_world() robuste : fallback si ID de tuile absent du catalogue
  * Helper _find_tile() centralisé
CORRECTIFS v1.7 :
  * interieur_bytes() retourne None si la tuile n'a pas de profil
  * openable_ids() : liste des IDs de tuiles ouvrables (DN/VI/CD)
CORRECTIFS v1.8 :
  * Paramètre `name` pour nommer les mondes
  * Fallback automatique "Monde <seed>" si aucun nom fourni
CORRECTIFS v1.10 :
  * Normalisation PROFONDE et ROBUSTE des tuples JSON
CORRECTIFS v1.11 :
  * Intégration de HM.generer_royaumes() dans _build()
  * Chargement de royaumes_index dans load_world()
CORRECTIFS v1.12 :
  * Filtrage des royaumes : fiches[:royaumes]
  * Paramètre nombre_royaumes passé à HM.generer_continent()
CORRECTIF v1.13 (PATCH NUCLÉAIRE) :
  * _force_tuples_in_monde() convertit TOUTES les listes en tuples AVANT precompute()
CORRECTIF v2.0 (MULTI-CONTINENTS) :
  * _build_continent() : extrait la logique de construction d'un continent
  * _build() : boucle sur N continents + generer_monde() pour la vue d'ensemble
  * load_world(wid, cid=0) : charge un continent spécifique (0 par défaut)
  * interieur_bytes/table_locale/voyage(wid, ..., cid=0) : opèrent sur le bon continent
  * Générateurs de noms pour continents (importés depuis hexmaps)
CORRECTIF v2.1 (TAILLES INDIVIDUELLES) :
  * _build() et submit_build() acceptent continents_sizes (liste de dicts {w, h, royaumes})
  * Rétrocompatibilité : si continents_sizes absent, construit depuis w/h/royaumes communs
  * Chaque continent peut avoir sa propre grille et son nombre de royaumes
CORRECTIF v2.2 (NOMS UNIQUES) :
  * _build_continent() accepte un paramètre `noms_royaumes_pris` (set partagé)
  * Après le slicing des fiches, chaque nom de royaume est vérifié :
    - Si déjà présent dans le set, on régénère un nom via HM.ROYAUME_PREFIXES/SUFFIXES
    - Le champ "titre" est mis à jour si l'ancien nom y apparaissait
    - Le nouveau nom est ajouté au set pour les continents suivants
  * _build() crée le set `noms_royaumes_pris` et le passe à chaque continent
  * Log de vérification : "[noms] Continent {cid}: [...]"
CORRECTIF v2.3 (IMBRICATION FRACTALE) :
  * Ordre de génération : Tactique → Duchés (avec tactique) → Royaumes (avec duchés)
    → Continent (avec royaumes) pour créer un effet de zoom fractal
  * HM.generer_tactique() : nouveau niveau (1 hex = 1 tuile, 25 m)
  * HM.generer_duches_par_royaume(inclure_tactique=True)
  * HM.generer_royaumes(inclure_duches=True)
  * HM.generer_continent(inclure_royaumes=True)
  * Chargement de tactiques_index dans load_world()
"""
import io, json, os, random, shutil, sqlite3, sys, time, uuid, zipfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import generateur_geomorphes as G
import kit_extensions as K
import heraldique as H
import chronique as C
import dynamique as D
import rencontres_dyn as R
import quetes as Q
import interieur as I
import batailles_2 as B2
import atlas_pdf as A
import foundry_native as FN
import hexmaps as HM

DATA = ROOT / "data"
WORLD_DIR = DATA / "worlds"
WORLD_DIR.mkdir(parents=True, exist_ok=True)
DB_PATH = DATA / "kit.db"
EX = ThreadPoolExecutor(max_workers=2)

# ---------------------------------------------------------------------------
# Bibliothèque SQLite
# ---------------------------------------------------------------------------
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

# ---------------------------------------------------------------------------
# Jobs
# ---------------------------------------------------------------------------
class Job:
    def __init__(self):
        self.status = "running"
        self.stage = "initialisation"
        self.pct = 0
        self.world = None

JOBS = {}

# ---------------------------------------------------------------------------
# Helper : recherche de tuile robuste
# ---------------------------------------------------------------------------
_TILE_CACHE = {}
def _find_tile(tid):
    """Retourne la tuile du catalogue, avec cache et fallback sur tuile vide."""
    if tid in _TILE_CACHE:
        return _TILE_CACHE[tid]
    for t in G.CATALOGUE:
        if t["id"] == tid:
            _TILE_CACHE[tid] = t
            return t
    fallback = {"id": tid, "nom": "inconnu", "fam": "PL", "src": None, "desc": "tuile inconnue",
                "edges": (("PL", None), ("PL", None), ("PL", None), ("PL", None))}
    _TILE_CACHE[tid] = fallback
    return fallback

# ---------------------------------------------------------------------------
# CORRECTIF v1.10 : normalisation JSON -> tuples (version robuste)
# ---------------------------------------------------------------------------
def _to_tuple_list(pts):
    """Convertit [[x,y], ...] en [(x,y), ...] de façon défensive."""
    if not pts:
        return []
    result = []
    for p in pts:
        if isinstance(p, (list, tuple)):
            result.append(tuple(p))
        else:
            print(f"[WARN] _to_tuple_list: élément invalide ignoré: {p}")
    return result

def _normalize_monde_robuste(m):
    """Normalise les structures JSON pour garantir que routes[].pts et peages[].pair sont des tuples."""
    routes_normalized = []
    for r in m.get("routes", []):
        r_copy = dict(r)
        if "pts" in r_copy:
            r_copy["pts"] = _to_tuple_list(r_copy["pts"])
            for i, p in enumerate(r_copy["pts"]):
                if not isinstance(p, tuple):
                    print(f"[ERROR] Route pts[{i}] n'est pas un tuple: {p} (type={type(p)})")
                    r_copy["pts"][i] = tuple(p)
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
    """Chaque événement : 5e champ (xy) -> tuple. Version robuste."""
    out = []
    for e in ev:
        e_list = list(e) if not isinstance(e, list) else e[:]
        if len(e_list) >= 5:
            if isinstance(e_list[4], list):
                e_list[4] = tuple(e_list[4])
            elif not isinstance(e_list[4], tuple):
                try:
                    e_list[4] = tuple(e_list[4])
                except:
                    print(f"[WARN] _normalize_ev: impossible de convertir xy={e_list[4]}")
        out.append(tuple(e_list))
    return out

# ---------------------------------------------------------------------------
# CORRECTIF v1.13 : PATCH NUCLÉAIRE - Conversion forcée des tuples
# ---------------------------------------------------------------------------
def _force_tuples_in_monde(monde):
    """Convertit TOUTES les listes en tuples dans monde["routes"] et monde["peages"]."""
    for i, route in enumerate(monde.get("routes", [])):
        if "pts" in route:
            new_pts = []
            for pt in route["pts"]:
                if isinstance(pt, list):
                    new_pts.append(tuple(pt))
                else:
                    new_pts.append(pt)
            monde["routes"][i]["pts"] = new_pts
    
    for i, peage in enumerate(monde.get("peages", [])):
        if "pair" in peage and isinstance(peage["pair"], list):
            monde["peages"][i]["pair"] = tuple(peage["pair"])
    
    return monde

# ---------------------------------------------------------------------------
# CORRECTIF v2.0 + v2.2 + v2.3 : Construction d'UN continent (avec déduplication des noms et imbrication fractale)
# ---------------------------------------------------------------------------
def _build_continent(cb, c_seed, w, h, royaumes, ans, job, cid, nom_continent, noms_royaumes_pris=None):
    """
    Construit un seul continent dans le dossier cb.
    Extrait de l'ancien _build() pour être appelé N fois.
    
    CORRECTIF v2.2 : noms_royaumes_pris est un set partagé entre continents
    pour garantir l'unicité des noms de royaumes à l'échelle du monde.
    
    CORRECTIF v2.3 : génération des hexmaps dans l'ordre du plus fin au plus
    grossier pour permettre l'imbrication fractale (Tactique → Duché → Royaume → Continent).
    """
    job.stage = f"Continent {cid} ({nom_continent}): tuiles"
    job.pct = 5
    
    grid = G.generer(w, h, seed=c_seed)
    
    job.stage = f"Continent {cid}: politique & blasons"
    job.pct = 15
    royaumes_l, fiches = H.royaumes_pour_politique(c_seed, royaumes)
    
    # CORRECTIF v1.12 : tronquer au nombre demandé
    fiches = fiches[:royaumes]
    royaumes_l = royaumes_l[:royaumes]
    
    # CORRECTIF v2.2 : déduplication GLOBALE des noms de royaumes
    # Si le set n'est pas fourni, on en crée un local (rétrocompatibilité)
    if noms_royaumes_pris is None:
        noms_royaumes_pris = set()
    
    # Graine dédiée au renommage (décorrélée de c_seed pour éviter les collisions systématiques)
    rng_nom = random.Random(c_seed + 31337)
    
    for f in fiches:
        base_nom = f.get("nom", "")
        # Tant que le nom existe déjà dans un autre continent, on régénère
        tentatives = 0
        while f["nom"] in noms_royaumes_pris:
            f["nom"] = HM.gen_name(rng_nom, HM.ROYAUME_PREFIXES, HM.ROYAUME_SUFFIXES)
            tentatives += 1
            if tentatives > 100:
                # Sécurité : si trop de collisions, on ajoute un suffixe numérique
                f["nom"] = f"{f['nom']}{cid}"
                break
        # Mettre à jour le titre si l'ancien nom y apparaissait
        if "titre" in f and base_nom and base_nom in f["titre"]:
            f["titre"] = f["titre"].replace(base_nom, f["nom"])
        # Ajouter au set global
        noms_royaumes_pris.add(f["nom"])
    
    # Log de vérification
    noms_fiches = sorted(f["nom"] for f in fiches)
    print(f"[noms] Continent {cid} ({nom_continent}): {noms_fiches}")
    
    K.ROYAUMES = royaumes_l
    K._ecu = H.dessine_ecu
    pol = K.calcul_politique(grid, c_seed, min(royaumes, len(royaumes_l)))
    bords, peages = K.bords_politique(grid, pol)

    job.stage = f"Continent {cid}: réseau & chronique dynamique"
    job.pct = 30
    monde = D.construire_monde(grid, pol, bords, c_seed, royaumes)
    etats = {k: C.etat_initial(D.score(monde, k), monde["rng"]) for k in monde["rel"]}
    ev = []
    base = G.rendu_schema(grid, cell=72)
    frames_dir = cb / "frames"
    frames_dir.mkdir(exist_ok=True)
    frames = []
    for an in range(1, ans + 1):
        e = []
        D.pas_annee(monde, etats, an, e)
        ev += e
        img = D.frame(monde, base, K.MARGE_SCHEMA, 72, an, e, etats)
        K.overlay_politique(img, grid, pol, bords, [], 72, K.MARGE_SCHEMA)
        frames.append(img)
        img.save(frames_dir / ("an%02d.png" % an))
        job.stage = f"Continent {cid}: an {an}/{ans}"
        job.pct = 30 + int(50 * an / max(ans, 1))
    frames[0].save(cb / "dyn.gif", save_all=True, append_images=frames[1:], duration=700, loop=0)
    final = frames[-1]
    K.overlay_politique(final, grid, pol, bords, peages, 72, K.MARGE_SCHEMA)
    final.save(cb / "map.png")

    job.stage = f"Continent {cid}: tables & quêtes"
    job.pct = 85
    
    # CORRECTIF v1.13 : patch défensif AVANT precompute()
    for r in monde.get("routes", []):
        if "pts" in r:
            r["pts"] = [tuple(p) if isinstance(p, list) else p for p in r["pts"]]
    for p in monde.get("peages", []):
        if "pair" in p and isinstance(p["pair"], list):
            p["pair"] = tuple(p["pair"])
    
    P = R.precompute(monde, etats)
    tables, fam_sit = R.tables_regionales_dyn(grid, P)
    rng_dev = random.Random(c_seed + 99)
    for f in fiches:
        if "devise" not in f:
            f["devise"] = C.devise(f, rng_dev)
    rng_q = random.Random(c_seed + 4242)
    qu = Q.generer_quetes(monde, etats, ev, fiches, rng_q, 8)

    # Persistance JSON dans cb/
    grid_ser = [[[t["id"], k] for t, k, e in row] for row in grid]
    json.dump(grid_ser, open(cb / "grid.json", "w"))
    json.dump({
        "realm": monde["realm"],
        "caps": monde["caps"],
        "routes": monde["routes"],
        "peages": monde["peages"],
        "rel": {f"{k[0]},{k[1]}": v for k, v in monde["rel"].items()}
    }, open(cb / "monde.json", "w"))
    json.dump({f"{k[0]},{k[1]}": v for k, v in etats.items()}, open(cb / "etats.json", "w"))
    json.dump(fiches, open(cb / "fiches.json", "w"))
    json.dump([list(e) for e in ev], open(cb / "ev.json", "w"))
    json.dump({"tables": tables, "fam_sit": {k: sorted(v) for k, v in fam_sit.items()}}, open(cb / "tables.json", "w"))
    json.dump(qu, open(cb / "quetes.json", "w"))
    json.dump([list(x) for x in bords], open(cb / "bords.json", "w"))
    json.dump({"seed": c_seed, "w": w, "h": h, "royaumes": royaumes, "ans": ans,
               "name": nom_continent, "created": time.time()},
              open(cb / "meta.json", "w"))

    # ===================================================================
    # CORRECTIF v2.3 : Hexmaps imbriqués (ordre du plus fin au plus grossier)
    # ===================================================================
    job.stage = f"Continent {cid}: hexmaps (imbrication fractale)"
    job.pct = 90
    try:
        # 1. Carte tactique (niveau le plus fin : 1 hex = 1 tuile, 25 m)
        HM.generer_tactique(monde, fiches, cb / "tactiques", seed_offset=cid*100)
        print(f"[hexmaps] Continent {cid} : cartes tactiques générées")
        
        # 2. Duchés localisés nommés (5 km/hex) AVEC inclusion des hex tactiques en fond
        HM.generer_duches_par_royaume(monde, fiches, cb / "duches",
                                       seed_offset=cid*100, inclure_tactique=True)
        print(f"[hexmaps] Continent {cid} : duchés (avec tactique) générés")
        
        # 3. Royaumes (25 km/hex) AVEC inclusion des hex duchés en fond
        HM.generer_royaumes(monde, fiches, cb / "royaumes", inclure_duches=True)
        print(f"[hexmaps] Continent {cid} : royaumes (avec duchés) générés")
        
        # 4. Duché global (legacy, conservé pour rétrocompatibilité)
        HM.generer_duche(grid, pol, str(cb / "duche.png"), str(cb / "duche.json"))
        
        # 5. Continent (100 km/hex) AVEC inclusion des hex royaumes en fond
        HM.generer_continent(monde, fiches, str(cb / "continent.png"), str(cb / "continent.json"),
                             nombre_royaumes=royaumes, inclure_royaumes=True)
        print(f"[hexmaps] Continent {cid} ({nom_continent}) : hexmaps imbriqués générés")
    except Exception as ex:
        print(f"[hexmaps continent {cid}] échec non bloquant : {ex}")
        import traceback
        traceback.print_exc()

    # Markdown + VTT (non bloquant)
    try:
        md_path = cb / "world.md"
        G.export_markdown(grid, c_seed, "map.png", str(md_path))
        K.append_markdown(str(md_path), tables, pol, bords, peages)
        C.append_chronique(str(md_path), fiches,
                           C.calcul_relations(bords, peages, random.Random(c_seed + 5)), etats, ev)
        Q.export_md(str(md_path), qu)
        K.export_vtt(grid, c_seed, str(cb / "map.png"), str(cb / "vtt"), 72, pol, bords, peages, tables)
    except Exception as ex:
        print(f"[md/vtt continent {cid}] échec non bloquant :", ex)

    # Atlas PDF (non bloquant) - skip pour multi-continents (trop complexe)
    # Foundry module (non bloquant) - skip pour multi-continents

    # Retourne les métadonnées du continent pour la carte monde
    return {
        "cid": cid,
        "seed": c_seed,
        "nom": nom_continent,
        "w": w, "h": h,
        "caps": monde["caps"],
        "royaumes": royaumes,
        "ans": ans,
    }

# ---------------------------------------------------------------------------
# CORRECTIF v2.1 + v2.2 : Construction d'un monde complet (boucle avec tailles individuelles + noms uniques)
# ---------------------------------------------------------------------------
def _build(wid, seed, continents_sizes, ans, job, name=None, n_continents=None):
    """
    Construit un monde avec N continents autonomes, chacun pouvant avoir sa propre taille.
    
    CORRECTIF v2.2 : un set `noms_royaumes_pris` est partagé entre tous les continents
    pour garantir l'unicité des noms de royaumes à l'échelle du monde.
    
    continents_sizes : liste de dicts [{"w": 21, "h": 8, "royaumes": 4}, ...]
                       Si None ou vide, utilise les valeurs par défaut.
    n_continents : nombre de continents (déduit de continents_sizes si absent)
    """
    b = WORLD_DIR / wid
    b.mkdir(parents=True, exist_ok=True)
    job.world = wid
    
    # CORRECTIF v2.1 : normalisation de continents_sizes
    if not continents_sizes:
        # Fallback : taille commune par défaut
        continents_sizes = [{"w": 21, "h": 8, "royaumes": 4}]
    
    if n_continents is None:
        n_continents = len(continents_sizes)
    
    # S'assurer que le tableau a assez d'éléments
    while len(continents_sizes) < n_continents:
        # Dupliquer le dernier élément connu
        continents_sizes.append(dict(continents_sizes[-1]))
    
    # Générateur de noms pour les continents
    rng_noms = random.Random(seed)
    
    # CORRECTIF v2.2 : registry global des noms de royaumes (set partagé)
    noms_royaumes_pris = set()
    
    continents_meta = []
    
    for cid in range(n_continents):
        c_seed = seed + cid * 7919  # Graine décorrélée par continent
        c_nom = HM.gen_name(rng_noms, HM.CONTINENT_PREFIXES, HM.CONTINENT_SUFFIXES)
        cb = b / "continents" / str(cid)
        cb.mkdir(parents=True, exist_ok=True)
        
        # CORRECTIF v2.1 : tailles individuelles par continent
        cs = continents_sizes[cid] if cid < len(continents_sizes) else continents_sizes[0]
        c_w = cs.get("w", 21)
        c_h = cs.get("h", 8)
        c_royaumes = cs.get("royaumes", 4)
        
        job.stage = f"Construction continent {cid}/{n_continents} ({c_nom}: {c_w}×{c_h})"
        # CORRECTIF v2.2 : on passe le set partagé à chaque continent
        meta_c = _build_continent(cb, c_seed, c_w, c_h, c_royaumes, ans, job, cid, c_nom, noms_royaumes_pris)
        continents_meta.append(meta_c)
        job.pct = int((cid + 1) / n_continents * 90)
    
    # Carte Monde (vue géopolitique)
    job.stage = "Carte Monde"
    job.pct = 95
    try:
        HM.generer_monde(continents_meta, b / "monde.png", b / "monde.json")
        print(f"[hexmaps] Monde généré : {b / 'monde.png'} ({n_continents} continents)")
    except Exception as ex:
        print(f"[hexmaps monde] échec non bloquant : {ex}")
        import traceback
        traceback.print_exc()
    
    # Meta global
    json.dump({
        "name": name or f"Monde {seed}",
        "seed": seed,
        "n_continents": n_continents,
        "continents": continents_meta,
        "created": time.time()
    }, open(b / "meta.json", "w"))

    job.status = "done"
    job.pct = 100
    job.stage = "terminé"

    c = db()
    c.execute("INSERT OR REPLACE INTO worlds VALUES(?,?,?,?,?)",
              (wid, name or f"Monde {seed}", seed, json.dumps(continents_sizes + [ans, n_continents]), time.time()))
    c.commit()
    c.close()
    return wid

def submit_build(seed, continents_sizes, ans, name=None, n_continents=None):
    """
    Lance la génération asynchrone d'un monde.
    
    continents_sizes : liste de dicts [{"w": 21, "h": 8, "royaumes": 4}, ...]
                       ou valeurs scalaires w, h, royaumes pour rétrocompatibilité.
    """
    # CORRECTIF v2.1 : rétrocompatibilité avec l'ancienne signature (w, h, royaumes scalaires)
    # Si continents_sizes est un entier (ancien paramètre w), on reconstruit
    if isinstance(continents_sizes, (int, float)):
        # Ancienne signature : submit_build(seed, w, h, royaumes, ans, ...)
        # On ne peut pas deviner, donc on lève une erreur claire
        raise TypeError(
            "submit_build() attend continents_sizes (liste de dicts). "
            "Utilisez la nouvelle signature : submit_build(seed, [{'w':21,'h':8,'royaumes':4}], ans, ...)"
        )
    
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

# ---------------------------------------------------------------------------
# Jobs de régénération
# ---------------------------------------------------------------------------
def submit_atlas(wid):
    job = Job()
    jid = uuid.uuid4().hex[:8]
    JOBS[jid] = job
    def run():
        try:
            W = load_world(wid)
            if not W:
                job.status = "error"; job.stage = "monde introuvable"; return
            job.stage = "atlas PDF"; job.pct = 10
            rng_v = random.Random(W["seed"] + 5)
            chemin, journal = R.voyage(W["monde"], W["P"], W["tables"],
                                       W["pol"]["caps"][0], W["pol"]["caps"][-1], rng_v)
            job.pct = 30
            pages = [A.page_couverture(W["seed"], W["fiches"]), A.page_charte()]
            pd, idx = A.page_duche(W["grid"], W["pol"], W["monde"])
            pages += [pd, A.page_index(idx)]
            pages.append(A.page_royaume(W["grid"], W["pol"], W["monde"],
                                        W["etats"], W["bords"], W["meta"]["ans"]))
            pages.append(A.page_continent(W["fiches"], W["seed"]))
            pages += A.page_tables(W["tables"], W["fam_sit"])
            pages.append(A.page_armorial(W["fiches"]))
            pages += A.page_chronique(W["ev"])
            pages.append(A.page_voyage(W["monde"], W["P"], W["tables"],
                                       chemin, journal, W["fiches"]))
            job.pct = 70
            for i, p in enumerate(pages):
                A.center(p.d, A.Hh - 70,
                         "Atlas — seed %d — p. %d/%d" % (W["seed"], i + 1, len(pages)),
                         A.F(14), (90, 70, 40))
            pages[0].img.save(W["bundle"] / "atlas.pdf",
                              save_all=True, append_images=[p.img for p in pages[1:]],
                              resolution=150)
            job.status = "done"; job.pct = 100; job.stage = "atlas généré"
        except Exception as e:
            job.status = "error"; job.stage = str(e)[:500]
            import traceback; traceback.print_exc()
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
                job.status = "error"; job.stage = "monde introuvable"; return
            job.stage = "module Foundry"; job.pct = 20
            out_dir = W["bundle"] / "foundry_module"
            FN.export_foundry_module(str(out_dir), W["seed"],
                                     str(W["bundle"] / "map.png"),
                                     W["grid"], W["pol"], W["monde"], W["etats"],
                                     W["fiches"], W["tables"], W["quetes"],
                                     W["bords"], W["monde"]["peages"], W["ev"], 72)
            job.pct = 80
            zip_path = W["bundle"] / "foundry.zip"
            with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as zf:
                for root, dirs, files in os.walk(out_dir):
                    for f in files:
                        full = Path(root) / f
                        zf.write(full, arcname=full.relative_to(out_dir))
            job.status = "done"; job.pct = 100; job.stage = "foundry généré"
        except Exception as e:
            job.status = "error"; job.stage = str(e)[:500]
            import traceback; traceback.print_exc()
    EX.submit(run)
    return jid

def get_job(jid):
    j = JOBS.get(jid)
    if not j:
        return None
    return {"status": j.status, "stage": j.stage, "pct": j.pct, "world": j.world}

# ---------------------------------------------------------------------------
# CORRECTIF v2.0 + v2.3 : Chargement d'un monde/continent (avec index tactique)
# ---------------------------------------------------------------------------
WORLD_CACHE = {}

def load_world(wid, cid=0):
    """
    Charge un monde (ou un continent spécifique si cid > 0).
    
    cid=0 : rétrocompatibilité (charge le continent 0 ou le monde monolithique)
    cid>0 : charge le continent cid dans data/worlds/<wid>/continents/<cid>/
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
    
    # Déterminer le dossier du continent
    if cid > 0:
        cb = b / "continents" / str(cid)
    else:
        # Rétrocompatibilité : essayer d'abord le format monolithique, puis continent 0
        if (b / "grid.json").exists():
            cb = b  # Format monolithique (ancien)
        else:
            cb = b / "continents" / "0"
    
    if not (cb / "meta.json").exists():
        return None
    
    meta = json.load(open(cb / "meta.json"))
    grid_ser = json.load(open(cb / "grid.json"))
    grid = [[(_find_tile(i), k, G.rot_edges(_find_tile(i)["edges"], k))
             for i, k in row] for row in grid_ser]
    m = json.load(open(cb / "monde.json"))
    
    # CORRECTIF v1.10 : normalisation ROBUSTE
    m_norm = _normalize_monde_robuste(m)
    
    monde = {
        "grid": grid,
        "realm": m_norm["realm"],
        "caps": [tuple(c) for c in m_norm["caps"]],
        "routes": m_norm["routes"],
        "peages": m_norm["peages"],
        "rel": {tuple(int(z) for z in k.split(",")): v for k, v in m_norm["rel"].items()}
    }
    
    # CORRECTIF v1.13 : PATCH NUCLÉAIRE
    monde = _force_tuples_in_monde(monde)
    
    etats = {tuple(int(z) for z in k.split(",")): v for k, v in json.load(open(cb / "etats.json")).items()}
    T = json.load(open(cb / "tables.json"))
    ev = _normalize_ev_robuste(json.load(open(cb / "ev.json")))
    
    # Chargement de l'index des royaumes
    royaumes_index_path = cb / "royaumes" / "royaumes_index.json"
    royaumes_index = []
    if royaumes_index_path.exists():
        try:
            royaumes_index = json.load(open(royaumes_index_path))
        except Exception as ex:
            print(f"[WARN] Impossible de charger royaumes_index.json: {ex}")
    
    # Chargement de l'index des duchés
    duches_index_path = cb / "duches" / "duches_index.json"
    duches_index = []
    if duches_index_path.exists():
        try:
            duches_index = json.load(open(duches_index_path))
        except Exception as ex:
            print(f"[WARN] Impossible de charger duches_index.json: {ex}")
    
    # CORRECTIF v2.3 : Chargement de l'index des cartes tactiques
    tactiques_index_path = cb / "tactiques" / "tactiques_index.json"
    tactiques_index = []
    if tactiques_index_path.exists():
        try:
            tactiques_index = json.load(open(tactiques_index_path))
        except Exception as ex:
            print(f"[WARN] Impossible de charger tactiques_index.json: {ex}")
    
    W = {
        "meta": meta, "seed": meta["seed"], "grid": grid, "monde": monde, "etats": etats,
        "fiches": json.load(open(cb / "fiches.json")),
        "ev": ev,
        "tables": T["tables"], "fam_sit": T["fam_sit"],
        "quetes": json.load(open(cb / "quetes.json")),
        "bords": json.load(open(cb / "bords.json")),
        "pol": {"caps": [tuple(c) for c in m_norm["caps"]], "realm": m_norm["realm"]},
        "bundle": cb,
        "royaumes_index": royaumes_index,
        "duches_index": duches_index,
        "tactiques_index": tactiques_index,  # CORRECTIF v2.3
        "cid": cid,
    }
    
    # CORRECTIF v1.13 : precompute() avec données GARANTIES hashables
    try:
        W["P"] = R.precompute(monde, etats)
    except TypeError as e:
        print(f"[ERROR CRITIQUE] precompute a échoué pour {wid} cid={cid}: {e}")
        raise
    
    WORLD_CACHE[cache_key] = W
    return W

# ---------------------------------------------------------------------------
# Liste des IDs de tuiles ouvrables
# ---------------------------------------------------------------------------
def openable_ids():
    return sorted(t["id"] for t in G.CATALOGUE if t["fam"] in ("DN", "VI", "CD"))

# ---------------------------------------------------------------------------
# Opérations à la demande (adaptées v2.0 : paramètre cid)
# ---------------------------------------------------------------------------
def interieur_bytes(wid, x, y, sat, cid=0):
    W = load_world(wid, cid)
    if not W:
        return None, None
    h = len(W["grid"])
    w = len(W["grid"][0]) if h > 0 else 0
    if not (0 <= x < w and 0 <= y < h):
        return None, None
    t = W["grid"][y][x][0]
    prof = I.profil_pour(t)
    if not prof:
        return None, None
    gi = I.generer_int(*I.TAILLES_PROFIL.get(prof, (6, 5)),
                       W["seed"] + x * 31 + y * 17, pool=I.PROFILS[prof])
    img = I.rendu_interieur(gi, cell=140, sat=sat)
    buf = io.BytesIO()
    img.save(buf, "PNG")
    buf.seek(0)
    return buf, prof

def table_locale(wid, x, y, cid=0):
    W = load_world(wid, cid)
    if not W:
        return None, None
    h = len(W["grid"])
    w = len(W["grid"][0]) if h > 0 else 0
    if not (0 <= x < w and 0 <= y < h):
        return None, None
    return R.table_locale(W["grid"], W["P"], x, y)

def voyage(wid, dep, arr, cid=0):
    W = load_world(wid, cid)
    if not W:
        return None
    rng = random.Random(W["seed"] + 777)
    chemin, journal = R.voyage(W["monde"], W["P"], W["tables"], tuple(dep), tuple(arr), rng)
    return {"chemin": chemin, "journal": journal}

def heraldry_sheet(n, seed):
    rng = random.Random(seed)
    ex = {r["nom"] for r in H.CANON}
    gen = [H.genere_realm(rng, ex) for _ in range(n)]
    out_path = DATA / "tmp_sheet.png"
    H.feuille_blasons(list(H.CANON) + gen, str(out_path))
    return out_path

def audit():
    ok, rep = I.verifier()
    return {"ok": ok, "report": rep}
