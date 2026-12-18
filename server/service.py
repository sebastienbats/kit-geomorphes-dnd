#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Couche service du Kit Géomorphes Web — consolidée v1.13.
- Construit et charge les mondes (artefacts dans data/worlds/<wid>/)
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
  * interieur_bytes() retourne None si la tuile n'a pas de profil (plaine, eau...)
  * openable_ids() : liste des IDs de tuiles ouvrables (DN/VI/CD)
CORRECTIFS v1.8 :
  * Paramètre `name` pour nommer les mondes (stocké dans meta.json + SQLite)
  * Fallback automatique "Monde <seed>" si aucun nom fourni
CORRECTIFS v1.10 :
  * Normalisation PROFONDE et ROBUSTE des tuples JSON (création de nouveaux objets)
  * Validation explicite que routes[].pts contient bien des tuples hashables
CORRECTIFS v1.11 :
  * Intégration de HM.generer_royaumes() dans _build() (hexmaps Royaume)
  * Chargement de royaumes_index dans load_world()
  * Invalidation du cache WORLD_CACHE au chargement (évite les données corrompues)
CORRECTIFS v1.12 :
  * Filtrage des royaumes dans _build() : fiches[:royaumes] pour n'afficher que N royaumes
  * Paramètre nombre_royaumes passé à HM.generer_continent()
CORRECTIF v1.13 (PATCH NUCLÉAIRE) :
  * _force_tuples_in_monde() convertit TOUTES les listes en tuples AVANT precompute()
  * Rend le patch de rencontres_dyn.py OPTIONNEL
  * Élimine définitivement le bug "TypeError: unhashable type: 'list'"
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
    """
    Normalise les structures JSON pour garantir que routes[].pts et peages[].pair
    sont des tuples (hashables). Retourne un NOUVEAU dict pour éviter les effets de bord.
    """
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
    """
    Convertit TOUTES les listes en tuples dans monde["routes"] et monde["peages"].
    Ce patch est appliqué JUSTE AVANT precompute() pour garantir que les données
    sont hashables, même si rencontres_dyn.py n'est pas patché ou utilise un cache obsolète.
    """
    # Convertir routes[].pts
    for i, route in enumerate(monde.get("routes", [])):
        if "pts" in route:
            new_pts = []
            for pt in route["pts"]:
                if isinstance(pt, list):
                    new_pts.append(tuple(pt))
                else:
                    new_pts.append(pt)
            monde["routes"][i]["pts"] = new_pts
    
    # Convertir peages[].pair
    for i, peage in enumerate(monde.get("peages", [])):
        if "pair" in peage and isinstance(peage["pair"], list):
            monde["peages"][i]["pair"] = tuple(peage["pair"])
    
    return monde

# ---------------------------------------------------------------------------
# Construction d'un monde complet — v1.13 (tous correctifs intégrés)
# ---------------------------------------------------------------------------
def _build(wid, seed, w, h, royaumes, ans, job, name=None):
    b = WORLD_DIR / wid
    b.mkdir(parents=True, exist_ok=True)
    job.world = wid
    job.stage = "génération des tuiles"
    job.pct = 5

    grid = G.generer(w, h, seed=seed)
    job.stage = "politique & blasons"
    job.pct = 15
    royaumes_l, fiches = H.royaumes_pour_politique(seed, royaumes)
    
    # CORRECTIF v1.12 : tronquer fiches et royaumes_l au nombre demandé
    # (H.royaumes_pour_politique retourne 6 royaumes canoniques + générés)
    fiches = fiches[:royaumes]
    royaumes_l = royaumes_l[:royaumes]
    
    K.ROYAUMES = royaumes_l
    K._ecu = H.dessine_ecu
    pol = K.calcul_politique(grid, seed, min(royaumes, len(royaumes_l)))
    bords, peages = K.bords_politique(grid, pol)

    job.stage = "réseau & chronique dynamique"
    job.pct = 30
    monde = D.construire_monde(grid, pol, bords, seed, royaumes)
    etats = {k: C.etat_initial(D.score(monde, k), monde["rng"]) for k in monde["rel"]}
    ev = []
    base = G.rendu_schema(grid, cell=72)
    frames_dir = b / "frames"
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
        job.stage = "an %d/%d" % (an, ans)
        job.pct = 30 + int(50 * an / max(ans, 1))
    frames[0].save(b / "dyn.gif", save_all=True, append_images=frames[1:], duration=700, loop=0)
    final = frames[-1]
    K.overlay_politique(final, grid, pol, bords, peages, 72, K.MARGE_SCHEMA)
    final.save(b / "map.png")

    job.stage = "tables & quêtes"
    job.pct = 85
    
    # CORRECTIF v1.13 : patch défensif AVANT precompute()
    # Convertit les listes en tuples dans monde["routes"] (sécurité maximale)
    for r in monde.get("routes", []):
        if "pts" in r:
            r["pts"] = [tuple(p) if isinstance(p, list) else p for p in r["pts"]]
    for p in monde.get("peages", []):
        if "pair" in p and isinstance(p["pair"], list):
            p["pair"] = tuple(p["pair"])
    
    P = R.precompute(monde, etats)
    tables, fam_sit = R.tables_regionales_dyn(grid, P)
    rng_dev = random.Random(seed + 99)
    for f in fiches:
        if "devise" not in f:
            f["devise"] = C.devise(f, rng_dev)
    rng_q = random.Random(seed + 4242)
    qu = Q.generer_quetes(monde, etats, ev, fiches, rng_q, 8)

    # Persistance JSON
    grid_ser = [[[t["id"], k] for t, k, e in row] for row in grid]
    json.dump(grid_ser, open(b / "grid.json", "w"))
    json.dump({
        "realm": monde["realm"],
        "caps": monde["caps"],
        "routes": monde["routes"],
        "peages": monde["peages"],
        "rel": {f"{k[0]},{k[1]}": v for k, v in monde["rel"].items()}
    }, open(b / "monde.json", "w"))
    json.dump({f"{k[0]},{k[1]}": v for k, v in etats.items()}, open(b / "etats.json", "w"))
    json.dump(fiches, open(b / "fiches.json", "w"))
    json.dump([list(e) for e in ev], open(b / "ev.json", "w"))
    json.dump({"tables": tables, "fam_sit": {k: sorted(v) for k, v in fam_sit.items()}}, open(b / "tables.json", "w"))
    json.dump(qu, open(b / "quetes.json", "w"))
    json.dump([list(x) for x in bords], open(b / "bords.json", "w"))
    json.dump({"seed": seed, "w": w, "h": h, "royaumes": royaumes, "ans": ans,
               "name": name or ("Monde %d" % seed), "created": time.time()},
              open(b / "meta.json", "w"))

    # CORRECTIF v1.10 + v1.11 + v1.12 : Génération des Hexmaps (Duché + Continent + Royaume)
    job.stage = "génération hexmaps"
    job.pct = 90
    try:
        HM.generer_duche(grid, pol, str(b / "duche.png"), str(b / "duche.json"))
        # CORRECTIF v1.12 : passer nombre_royaumes pour filtrer
        HM.generer_continent(monde, fiches, str(b / "continent.png"), str(b / "continent.json"),
                             nombre_royaumes=royaumes)
        print(f"[hexmaps] Duché + Continent générés pour {wid}")
    except Exception as ex:
        print(f"[hexmaps] échec non bloquant : {ex}")
        import traceback
        traceback.print_exc()

    job.stage = "génération hexmaps royaumes"
    job.pct = 94
    try:
        royaumes_dir = b / "royaumes"
        HM.generer_royaumes(monde, fiches, royaumes_dir)
    except Exception as ex:
        print(f"[hexmaps royaumes] échec non bloquant : {ex}")
        import traceback
        traceback.print_exc()

    # Markdown + VTT (non bloquant)
    try:
        md_path = b / "world.md"
        G.export_markdown(grid, seed, "map.png", str(md_path))
        K.append_markdown(str(md_path), tables, pol, bords, peages)
        C.append_chronique(str(md_path), fiches,
                           C.calcul_relations(bords, peages, random.Random(seed + 5)), etats, ev)
        Q.export_md(str(md_path), qu)
        K.export_vtt(grid, seed, str(b / "map.png"), str(b / "vtt"), 72, pol, bords, peages, tables)
    except Exception as ex:
        print("[md/vtt] échec non bloquant :", ex)

    # Atlas PDF (non bloquant)
    try:
        rng_v = random.Random(seed + 5)
        chemin, journal = R.voyage(monde, P, tables, pol["caps"][0], pol["caps"][-1], rng_v)
        pages = [A.page_couverture(seed, fiches), A.page_charte()]
        pd, idx = A.page_duche(grid, pol, monde)
        pages += [pd, A.page_index(idx)]
        pages.append(A.page_royaume(grid, pol, monde, etats, bords, ans))
        pages.append(A.page_continent(fiches, seed))
        pages += A.page_tables(tables, fam_sit)
        pages.append(A.page_armorial(fiches))
        pages += A.page_chronique(ev)
        pages.append(A.page_voyage(monde, P, tables, chemin, journal, fiches))
        for i, p in enumerate(pages):
            A.center(p.d, A.Hh - 70, "Atlas — seed %d — p. %d/%d" % (seed, i + 1, len(pages)), A.F(14), (90, 70, 40))
        pages[0].img.save(b / "atlas.pdf", save_all=True, append_images=[p.img for p in pages[1:]], resolution=150)
    except Exception as ex:
        print("[atlas] échec non bloquant :", ex)

    # Foundry module (non bloquant)
    try:
        out_dir = b / "foundry_module"
        FN.export_foundry_module(str(out_dir), seed, str(b / "map.png"), grid, pol, monde, etats,
                                 fiches, tables, qu, bords, monde["peages"], ev, 72)
        zip_path = b / "foundry.zip"
        with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as zf:
            for root, dirs, files in os.walk(out_dir):
                for f in files:
                    full = Path(root) / f
                    zf.write(full, arcname=full.relative_to(out_dir))
    except Exception as ex:
        print("[foundry] échec non bloquant :", ex)

    job.status = "done"
    job.pct = 100
    job.stage = "terminé"

    c = db()
    c.execute("INSERT OR REPLACE INTO worlds VALUES(?,?,?,?,?)",
              (wid, name or ("Monde %d" % seed), seed, json.dumps([w, h, royaumes, ans]), time.time()))
    c.commit()
    c.close()
    return wid

def submit_build(seed, w, h, royaumes, ans, name=None):
    wid = uuid.uuid4().hex[:10]
    job = Job()
    jid = uuid.uuid4().hex[:8]
    JOBS[jid] = job
    def run():
        try:
            _build(wid, seed, w, h, royaumes, ans, job, name)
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
# Chargement d'un monde — CORRECTIFS v1.10 + v1.11 + v1.13 (PATCH NUCLÉAIRE)
# ---------------------------------------------------------------------------
WORLD_CACHE = {}

def load_world(wid):
    # CORRECTIF v1.11 : invalider le cache si le monde a été régénéré
    if wid in WORLD_CACHE:
        cached = WORLD_CACHE[wid]
        meta_path = cached["bundle"] / "meta.json"
        if meta_path.exists():
            return cached
        else:
            del WORLD_CACHE[wid]
    
    b = WORLD_DIR / wid
    if not (b / "meta.json").exists():
        return None
    meta = json.load(open(b / "meta.json"))
    grid_ser = json.load(open(b / "grid.json"))
    grid = [[(_find_tile(i), k, G.rot_edges(_find_tile(i)["edges"], k))
             for i, k in row] for row in grid_ser]
    m = json.load(open(b / "monde.json"))
    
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
    
    # CORRECTIF v1.13 : PATCH NUCLÉAIRE - conversion forcée AVANT precompute()
    monde = _force_tuples_in_monde(monde)
    
    etats = {tuple(int(z) for z in k.split(",")): v for k, v in json.load(open(b / "etats.json")).items()}
    T = json.load(open(b / "tables.json"))
    ev = _normalize_ev_robuste(json.load(open(b / "ev.json")))
    
    # CORRECTIF v1.11 : chargement de l'index des royaumes
    royaumes_index_path = b / "royaumes" / "royaumes_index.json"
    royaumes_index = []
    if royaumes_index_path.exists():
        try:
            royaumes_index = json.load(open(royaumes_index_path))
        except Exception as ex:
            print(f"[WARN] Impossible de charger royaumes_index.json: {ex}")
    
    W = {
        "meta": meta, "seed": meta["seed"], "grid": grid, "monde": monde, "etats": etats,
        "fiches": json.load(open(b / "fiches.json")),
        "ev": ev,
        "tables": T["tables"], "fam_sit": T["fam_sit"],
        "quetes": json.load(open(b / "quetes.json")),
        "bords": json.load(open(b / "bords.json")),
        "pol": {"caps": [tuple(c) for c in m_norm["caps"]], "realm": m_norm["realm"]},
        "bundle": b,
        "royaumes_index": royaumes_index,
    }
    
    # CORRECTIF v1.13 : precompute() avec données GARANTIES hashables
    try:
        W["P"] = R.precompute(monde, etats)
    except TypeError as e:
        print(f"[ERROR CRITIQUE] precompute a échoué pour {wid}: {e}")
        raise
    
    WORLD_CACHE[wid] = W
    return W

# ---------------------------------------------------------------------------
# Liste des IDs de tuiles ouvrables
# ---------------------------------------------------------------------------
def openable_ids():
    return sorted(t["id"] for t in G.CATALOGUE if t["fam"] in ("DN", "VI", "CD"))

# ---------------------------------------------------------------------------
# Opérations à la demande
# ---------------------------------------------------------------------------
def interieur_bytes(wid, x, y, sat):
    W = load_world(wid)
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

def table_locale(wid, x, y):
    W = load_world(wid)
    if not W:
        return None, None
    h = len(W["grid"])
    w = len(W["grid"][0]) if h > 0 else 0
    if not (0 <= x < w and 0 <= y < h):
        return None, None
    return R.table_locale(W["grid"], W["P"], x, y)

def voyage(wid, dep, arr):
    W = load_world(wid)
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
