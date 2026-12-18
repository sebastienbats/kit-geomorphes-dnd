#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
API FastAPI du Kit Géomorphes Web — consolidée v2.1 (Multi-continents + tailles individuelles).
- Sert aussi le frontend statique depuis web/ (ou web/dist/ après build)
- CORS ouvert en dev
- Tous les endpoints attendus par le React frontend
- Support multi-continents (Option A : continents autonomes)
- Support des tailles individuelles par continent (continents_sizes)
- Rétrocompatibilité totale avec les mondes monolithiques (v1.x)

CORRECTIFS v1.1 :
  * "meta" ajouté à la liste blanche de /api/worlds/{wid}/data/{key}
  * fallback SPA robuste (chemins sans extension, exclusion /api/*)
CORRECTIFS v1.2 :
  * endpoints POST /atlas et /foundry ajoutés (déclenchement des jobs)
  * validation des bornes sur /interieur/{x}/{y} (IndexError)
CORRECTIFS v1.7 :
  * endpoint GET /api/openable (liste des IDs de tuiles ouvrables DN/VI/CD)
CORRECTIFS v1.8 :
  * champ "name" ajouté à WorldIn pour nommer les mondes
  * transmission du nom au backend via submit_build()
CORRECTIFS v1.11 :
  * Endpoints Hexmaps : GET /api/worlds/{wid}/hex/{type} (JSON) et .png
  * Support des cartes multi-échelles (Continent, Duché) pour Option B
CORRECTIFS v1.12 :
  * Endpoints Royaume : GET /api/worlds/{wid}/royaumes et /royaume/{rid}
  * Support de l'échelle Royaume (hexmap 25 km) dans la navigation multi-échelles
CORRECTIF v2.0 (MULTI-CONTINENTS) :
  * WorldIn : ajout de n_continents (défaut 1 = rétrocompatibilité)
  * Nouveaux endpoints préfixés /continent/{cid}/ pour tous les accès
  * Endpoint /api/worlds/{wid}/monde pour la vue géopolitique
  * Endpoints /duches et /duche/{rid} pour les duchés nommés
  * Rétrocompatibilité : les anciens endpoints redirigent vers cid=0
CORRECTIF v2.1 (TAILLES INDIVIDUELLES) :
  * Nouveau modèle ContinentSize (w, h, royaumes)
  * WorldIn.continents_sizes : liste optionnelle de tailles par continent
  * Endpoint create() : construit le tableau sizes selon le mode
"""
import json as _json
import zipfile
from pathlib import Path

from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from . import service as S

ROOT = Path(__file__).resolve().parents[1]

app = FastAPI(title="Kit Géomorphes D&D — API", version="2.1")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])

# ---------------------------------------------------------------------------
# Modèles
# ---------------------------------------------------------------------------
class ContinentSize(BaseModel):
    """Taille individuelle d'un continent (CORRECTIF v2.1)."""
    w: int = 21
    h: int = 8
    royaumes: int = 4

class WorldIn(BaseModel):
    name: str | None = None
    seed: int | None = None
    w: int = 21           # Taille commune (rétrocompatibilité)
    h: int = 8
    royaumes: int = 4
    ans: int = 3
    n_continents: int = 1
    continents_sizes: list[ContinentSize] | None = None  # CORRECTIF v2.1 : tailles individuelles

class VoyageIn(BaseModel):
    dep: list[int]
    arr: list[int]

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------
def B(wid: str) -> Path:
    return S.WORLD_DIR / wid

def continent_path(wid: str, cid: int) -> Path:
    """Retourne le chemin du continent cid (ou racine pour rétrocompatibilité)."""
    cb = B(wid) / "continents" / str(cid)
    if cb.exists():
        return cb
    # Rétrocompatibilité : monde monolithique
    return B(wid)

# ---------------------------------------------------------------------------
# Bibliothèque de mondes
# ---------------------------------------------------------------------------
@app.get("/api/worlds")
def worlds():
    return S.list_worlds()

# ---------------------------------------------------------------------------
# Création d'un monde — CORRECTIF v2.1 : support continents_sizes
# ---------------------------------------------------------------------------
@app.post("/api/worlds")
def create(w: WorldIn):
    import random as rnd
    seed = w.seed if w.seed is not None else rnd.randrange(10 ** 6)
    
    # CORRECTIF v2.1 : construire le tableau sizes selon le mode
    if w.continents_sizes and len(w.continents_sizes) > 0:
        # Mode tailles individuelles : utiliser le tableau fourni
        sizes = [{"w": cs.w, "h": cs.h, "royaumes": cs.royaumes} for cs in w.continents_sizes]
        n_cont = len(sizes)
    else:
        # Mode classique : tous les continents ont la même taille
        sizes = [{"w": w.w, "h": w.h, "royaumes": w.royaumes}] * w.n_continents
        n_cont = w.n_continents
    
    wid, jid, seed = S.submit_build(
        seed, sizes, w.ans, w.name, n_continents=n_cont
    )
    return {"world_id": wid, "seed": seed, "job_id": jid, "n_continents": n_cont}

# ---------------------------------------------------------------------------
# Jobs
# ---------------------------------------------------------------------------
@app.get("/api/jobs/{jid}")
def job(jid: str):
    j = S.get_job(jid)
    if not j:
        raise HTTPException(404, "job inconnu")
    return j

# ---------------------------------------------------------------------------
# Catalogue des tuiles (pour l'inspecteur frontend)
# ---------------------------------------------------------------------------
@app.get("/api/catalog")
def catalog():
    import generateur_geomorphes as G
    return {t["id"]: [list(e) for e in t["edges"]] for t in G.CATALOGUE}

# ---------------------------------------------------------------------------
# IDs de tuiles ouvrables sur un plan Intérieur (P22)
# ---------------------------------------------------------------------------
@app.get("/api/openable")
def openable():
    """Retourne la liste des IDs de tuiles ayant un profil Intérieur (DN/VI/CD)."""
    return {"ids": S.openable_ids()}

# ===========================================================================
# CORRECTIF v2.0 : NOUVEAUX ENDPOINTS MULTI-CONTINENTS
# ===========================================================================

# ---------------------------------------------------------------------------
# Vue d'ensemble du monde (carte géopolitique)
# ---------------------------------------------------------------------------
@app.get("/api/worlds/{wid}/monde")
def monde(wid: str):
    """Retourne les métadonnées de la carte monde (continents + capitales)."""
    p = B(wid) / "monde.json"
    if not p.exists():
        raise HTTPException(404, "Carte monde non générée")
    return JSONResponse(_json.load(open(p)))

@app.get("/api/worlds/{wid}/monde.png")
def monde_png(wid: str):
    """Retourne l'image PNG de la carte monde."""
    p = B(wid) / "monde.png"
    if not p.exists():
        raise HTTPException(404, "Image monde non générée")
    return FileResponse(p, media_type="image/png")

# ---------------------------------------------------------------------------
# Endpoints préfixés par continent (cid)
# ---------------------------------------------------------------------------

@app.get("/api/worlds/{wid}/continent/{cid}/meta")
def continent_meta(wid: str, cid: int):
    """Métadonnées d'un continent spécifique."""
    p = continent_path(wid, cid) / "meta.json"
    if not p.exists():
        raise HTTPException(404, f"Continent {cid} introuvable")
    return JSONResponse(_json.load(open(p)))

@app.get("/api/worlds/{wid}/continent/{cid}/map.png")
def continent_map(wid: str, cid: int, an: int = 0):
    """Carte tactique d'un continent."""
    cb = continent_path(wid, cid)
    if an:
        p = cb / "frames" / ("an%02d.png" % an)
    else:
        p = cb / "map.png"
    if not p.exists():
        raise HTTPException(404, f"Carte continent {cid} non trouvée")
    return FileResponse(p)

@app.get("/api/worlds/{wid}/continent/{cid}/dyn.gif")
def continent_gif(wid: str, cid: int):
    """GIF animé d'un continent."""
    p = continent_path(wid, cid) / "dyn.gif"
    if not p.exists():
        raise HTTPException(404)
    return FileResponse(p)

# ---------------------------------------------------------------------------
# Hexmaps par continent (Continent, Royaume, Duché)
# ---------------------------------------------------------------------------

@app.get("/api/worlds/{wid}/continent/{cid}/hex/continent")
def hex_continent(wid: str, cid: int):
    """Carte continent (1 hex = 1 royaume, 100 km) d'un continent."""
    p = continent_path(wid, cid) / "continent.json"
    if not p.exists():
        raise HTTPException(404, f"Carte continent {cid} non générée")
    return JSONResponse(_json.load(open(p)))

@app.get("/api/worlds/{wid}/continent/{cid}/hex/continent.png")
def hex_continent_png(wid: str, cid: int):
    p = continent_path(wid, cid) / "continent.png"
    if not p.exists():
        raise HTTPException(404)
    return FileResponse(p, media_type="image/png")

@app.get("/api/worlds/{wid}/continent/{cid}/hex/duche")
def hex_duche(wid: str, cid: int):
    """Carte duché globale (legacy) d'un continent."""
    p = continent_path(wid, cid) / "duche.json"
    if not p.exists():
        raise HTTPException(404, f"Carte duché {cid} non générée")
    return JSONResponse(_json.load(open(p)))

@app.get("/api/worlds/{wid}/continent/{cid}/hex/duche.png")
def hex_duche_png(wid: str, cid: int):
    p = continent_path(wid, cid) / "duche.png"
    if not p.exists():
        raise HTTPException(404)
    return FileResponse(p, media_type="image/png")

# ---------------------------------------------------------------------------
# Royaumes par continent
# ---------------------------------------------------------------------------

@app.get("/api/worlds/{wid}/continent/{cid}/royaumes")
def royaumes_index(wid: str, cid: int):
    """Index des royaumes d'un continent."""
    p = continent_path(wid, cid) / "royaumes" / "royaumes_index.json"
    if not p.exists():
        raise HTTPException(404, f"Aucun royaume pour le continent {cid}")
    return JSONResponse(_json.load(open(p)))

@app.get("/api/worlds/{wid}/continent/{cid}/royaume/{rid}")
def royaume_json(wid: str, cid: int, rid: int):
    """Données JSON d'un royaume spécifique."""
    p = continent_path(wid, cid) / "royaumes" / f"royaume_{rid}.json"
    if not p.exists():
        raise HTTPException(404, f"Royaume {rid} non trouvé dans continent {cid}")
    return JSONResponse(_json.load(open(p)))

@app.get("/api/worlds/{wid}/continent/{cid}/royaume/{rid}.png")
def royaume_png(wid: str, cid: int, rid: int):
    """Image PNG d'un royaume spécifique."""
    p = continent_path(wid, cid) / "royaumes" / f"royaume_{rid}.png"
    if not p.exists():
        raise HTTPException(404, f"Image royaume {rid} non trouvée")
    return FileResponse(p, media_type="image/png")

# ---------------------------------------------------------------------------
# Duchés nommés par continent (CORRECTIF v2.0)
# ---------------------------------------------------------------------------

@app.get("/api/worlds/{wid}/continent/{cid}/duches")
def duches_index(wid: str, cid: int):
    """Index des duchés nommés d'un continent."""
    p = continent_path(wid, cid) / "duches" / "duches_index.json"
    if not p.exists():
        raise HTTPException(404, f"Aucun duché pour le continent {cid}")
    return JSONResponse(_json.load(open(p)))

@app.get("/api/worlds/{wid}/continent/{cid}/duche/{rid}")
def duche_json(wid: str, cid: int, rid: int):
    """Données JSON d'un duché (carte 5 km/hex) d'un royaume."""
    p = continent_path(wid, cid) / "duches" / f"duche_{rid}.json"
    if not p.exists():
        raise HTTPException(404, f"Duché {rid} non trouvé dans continent {cid}")
    return JSONResponse(_json.load(open(p)))

@app.get("/api/worlds/{wid}/continent/{cid}/duche/{rid}.png")
def duche_png(wid: str, cid: int, rid: int):
    """Image PNG d'un duché."""
    p = continent_path(wid, cid) / "duches" / f"duche_{rid}.png"
    if not p.exists():
        raise HTTPException(404, f"Image duché {rid} non trouvée")
    return FileResponse(p, media_type="image/png")

# ---------------------------------------------------------------------------
# Données brutes par continent (grid, monde, etats, etc.)
# ---------------------------------------------------------------------------

@app.get("/api/worlds/{wid}/continent/{cid}/data/{key}")
def continent_data(wid: str, cid: int, key: str):
    """Données JSON brutes d'un continent."""
    allowed = {"meta", "grid", "monde", "etats", "fiches", "ev", "tables", "quetes", "bords"}
    if key not in allowed:
        raise HTTPException(400, "clé inconnue")
    p = continent_path(wid, cid) / (key + ".json")
    if not p.exists():
        raise HTTPException(404, f"Donnée {key} indisponible pour continent {cid}")
    return JSONResponse(_json.load(open(p)))

# ---------------------------------------------------------------------------
# Tables locales, batailles, intérieurs, voyage (par continent)
# ---------------------------------------------------------------------------

@app.get("/api/worlds/{wid}/continent/{cid}/tables/local")
def tlocal_cid(wid: str, cid: int, x: int, y: int):
    tab, sits = S.table_locale(wid, x, y, cid)
    if tab is None:
        raise HTTPException(404)
    return {"tab": tab, "sits": sits}

@app.get("/api/worlds/{wid}/continent/{cid}/bataille")
def bataille_cid(wid: str, cid: int, tid: str):
    import batailles_2 as B2
    cle, mod = B2.panneau_urbain(tid)
    return {"panneau": cle, "modifs": mod}

@app.get("/api/worlds/{wid}/continent/{cid}/interieur/{x}/{y}")
def interieur_cid(wid: str, cid: int, x: int, y: int, sat: float = 1.0):
    W = S.load_world(wid, cid)
    if not W:
        raise HTTPException(404, f"Continent {cid} absent")
    h = len(W["grid"])
    w = len(W["grid"][0]) if h > 0 else 0
    if not (0 <= x < w and 0 <= y < h):
        raise HTTPException(400, f"coordonnées hors limites : grille {w}x{h}, reçu ({x},{y})")
    buf, prof = S.interieur_bytes(wid, x, y, sat, cid)
    if buf is None:
        raise HTTPException(404, "tuile non ouvrable (pas de plan intérieur)")
    return StreamingResponse(buf, media_type="image/png", headers={"X-Profil": prof or ""})

@app.post("/api/worlds/{wid}/continent/{cid}/voyage")
def voy_cid(wid: str, cid: int, v: VoyageIn):
    res = S.voyage(wid, v.dep, v.arr, cid)
    if res is None:
        raise HTTPException(404)
    return res

# ===========================================================================
# CORRECTIF v1.11/v1.12 : ENDPOINTS HÉRITÉS (rétrocompatibilité cid=0)
# Ces endpoints restent fonctionnels pour les mondes monolithiques et
# redirigent implicitement vers cid=0 pour les multi-continents.
# ===========================================================================

@app.get("/api/worlds/{wid}/hex/{type}")
def hex_map(wid: str, type: str):
    """Sert les données JSON des cartes hex (continent, duche) — cid=0 implicite."""
    if type not in ("continent", "duche"):
        raise HTTPException(400, "type doit être 'continent' ou 'duche'")
    p_json = B(wid) / f"{type}.json"
    if not p_json.exists():
        # Fallback multi-continents : continent 0
        p_json = continent_path(wid, 0) / f"{type}.json"
    if not p_json.exists():
        raise HTTPException(404, f"Carte {type} non générée pour ce monde")
    return JSONResponse(_json.load(open(p_json)))

@app.get("/api/worlds/{wid}/hex/{type}.png")
def hex_map_png(wid: str, type: str):
    """Sert directement l'image PNG de la carte hex — cid=0 implicite."""
    if type not in ("continent", "duche"):
        raise HTTPException(400, "type doit être 'continent' ou 'duche'")
    p_png = B(wid) / f"{type}.png"
    if not p_png.exists():
        p_png = continent_path(wid, 0) / f"{type}.png"
    if not p_png.exists():
        raise HTTPException(404, f"Image {type}.png non générée pour ce monde")
    return FileResponse(p_png, media_type="image/png")

@app.get("/api/worlds/{wid}/royaumes")
def royaumes_index_legacy(wid: str):
    """Index des royaumes — cid=0 implicite."""
    p = B(wid) / "royaumes" / "royaumes_index.json"
    if not p.exists():
        p = continent_path(wid, 0) / "royaumes" / "royaumes_index.json"
    if not p.exists():
        raise HTTPException(404, "Aucun royaume généré pour ce monde")
    return JSONResponse(_json.load(open(p)))

@app.get("/api/worlds/{wid}/royaume/{rid}")
def royaume_json_legacy(wid: str, rid: int):
    """Données JSON d'un royaume — cid=0 implicite."""
    p = B(wid) / "royaumes" / f"royaume_{rid}.json"
    if not p.exists():
        p = continent_path(wid, 0) / "royaumes" / f"royaume_{rid}.json"
    if not p.exists():
        raise HTTPException(404, f"Royaume {rid} non trouvé")
    return JSONResponse(_json.load(open(p)))

@app.get("/api/worlds/{wid}/royaume/{rid}.png")
def royaume_png_legacy(wid: str, rid: int):
    """Image PNG d'un royaume — cid=0 implicite."""
    p = B(wid) / "royaumes" / f"royaume_{rid}.png"
    if not p.exists():
        p = continent_path(wid, 0) / "royaumes" / f"royaume_{rid}.png"
    if not p.exists():
        raise HTTPException(404, f"Image royaume {rid} non trouvée")
    return FileResponse(p, media_type="image/png")

# ---------------------------------------------------------------------------
# Métadonnées et données d'un monde (rétrocompatibilité)
# ---------------------------------------------------------------------------
@app.get("/api/worlds/{wid}/meta")
def meta(wid: str):
    p = B(wid) / "meta.json"
    if not p.exists():
        raise HTTPException(404, "monde absent")
    return JSONResponse(_json.load(open(p)))

@app.get("/api/worlds/{wid}/data/{key}")
def data(wid: str, key: str):
    """Données brutes — cid=0 implicite."""
    allowed = {"meta", "grid", "monde", "etats", "fiches", "ev", "tables", "quetes", "bords"}
    if key not in allowed:
        raise HTTPException(400, "clé inconnue")
    p = B(wid) / (key + ".json")
    if not p.exists():
        p = continent_path(wid, 0) / (key + ".json")
    if not p.exists():
        raise HTTPException(404, "donnée indisponible")
    return JSONResponse(_json.load(open(p)))

# ---------------------------------------------------------------------------
# Carte et GIF (rétrocompatibilité)
# ---------------------------------------------------------------------------
@app.get("/api/worlds/{wid}/map.png")
def map_png(wid: str, an: int = 0):
    cb = B(wid)
    if not (cb / "map.png").exists():
        cb = continent_path(wid, 0)
    if an:
        p = cb / "frames" / ("an%02d.png" % an)
    else:
        p = cb / "map.png"
    if not p.exists():
        raise HTTPException(404)
    return FileResponse(p)

@app.get("/api/worlds/{wid}/dyn.gif")
def gif(wid: str):
    p = B(wid) / "dyn.gif"
    if not p.exists():
        p = continent_path(wid, 0) / "dyn.gif"
    if not p.exists():
        raise HTTPException(404)
    return FileResponse(p)

# ---------------------------------------------------------------------------
# Intérieurs (P22) — rétrocompatibilité cid=0
# ---------------------------------------------------------------------------
@app.get("/api/worlds/{wid}/interieur/{x}/{y}")
def interieur(wid: str, x: int, y: int, sat: float = 1.0):
    W = S.load_world(wid, 0)
    if not W:
        raise HTTPException(404, "monde absent")
    h = len(W["grid"])
    w = len(W["grid"][0]) if h > 0 else 0
    if not (0 <= x < w and 0 <= y < h):
        raise HTTPException(400, f"coordonnées hors limites : grille {w}x{h}, reçu ({x},{y})")
    buf, prof = S.interieur_bytes(wid, x, y, sat, 0)
    if buf is None:
        raise HTTPException(404, "tuile non ouvrable (pas de plan intérieur)")
    return StreamingResponse(buf, media_type="image/png", headers={"X-Profil": prof or ""})

# ---------------------------------------------------------------------------
# Tables locales et batailles — rétrocompatibilité cid=0
# ---------------------------------------------------------------------------
@app.get("/api/worlds/{wid}/tables/local")
def tlocal(wid: str, x: int, y: int):
    tab, sits = S.table_locale(wid, x, y, 0)
    if tab is None:
        raise HTTPException(404)
    return {"tab": tab, "sits": sits}

@app.get("/api/worlds/{wid}/bataille")
def bataille(wid: str, tid: str):
    import batailles_2 as B2
    cle, mod = B2.panneau_urbain(tid)
    return {"panneau": cle, "modifs": mod}

# ---------------------------------------------------------------------------
# Voyage — rétrocompatibilité cid=0
# ---------------------------------------------------------------------------
@app.post("/api/worlds/{wid}/voyage")
def voy(wid: str, v: VoyageIn):
    res = S.voyage(wid, v.dep, v.arr, 0)
    if res is None:
        raise HTTPException(404)
    return res

# ---------------------------------------------------------------------------
# Exports : déclenchement (POST) + téléchargement (GET)
# ---------------------------------------------------------------------------

# --- Atlas PDF ---
@app.post("/api/worlds/{wid}/atlas")
def trigger_atlas(wid: str):
    """Déclenche la génération de l'atlas PDF en job."""
    W = S.load_world(wid, 0)
    if not W:
        raise HTTPException(404, "monde absent")
    jid = S.submit_atlas(wid)
    return {"job_id": jid}

@app.get("/api/worlds/{wid}/atlas.pdf")
def atlas_pdf(wid: str):
    p = B(wid) / "atlas.pdf"
    if not p.exists():
        raise HTTPException(404, "atlas non généré")
    return FileResponse(p, media_type="application/pdf")

# --- Module Foundry ---
@app.post("/api/worlds/{wid}/foundry")
def trigger_foundry(wid: str):
    """Déclenche la génération du module Foundry en job."""
    W = S.load_world(wid, 0)
    if not W:
        raise HTTPException(404, "monde absent")
    jid = S.submit_foundry(wid)
    return {"job_id": jid}

@app.get("/api/worlds/{wid}/foundry.zip")
def foundry_zip(wid: str):
    p = B(wid) / "foundry.zip"
    if not p.exists():
        raise HTTPException(404)
    return FileResponse(p, media_type="application/zip")

# --- Markdown ---
@app.get("/api/worlds/{wid}/md.zip")
def md_zip(wid: str):
    p = B(wid) / "world_md.zip"
    if not p.exists():
        src = B(wid) / "world.md"
        if not src.exists():
            src = continent_path(wid, 0) / "world.md"
        if not src.exists():
            raise HTTPException(404, "world.md absent")
        with zipfile.ZipFile(p, "w") as zf:
            zf.write(src, arcname="world.md")
    return FileResponse(p, media_type="application/zip")

# --- VTT JSON ---
@app.get("/api/worlds/{wid}/vtt/{kind}")
def vtt(wid: str, kind: str):
    if kind == "foundry":
        p = B(wid) / "vtt.foundry.json"
        if not p.exists():
            p = continent_path(wid, 0) / "vtt.foundry.json"
    elif kind == "roll20":
        p = B(wid) / "vtt.roll20.json"
        if not p.exists():
            p = continent_path(wid, 0) / "vtt.roll20.json"
    else:
        raise HTTPException(400, "kind doit être foundry ou roll20")
    if not p.exists():
        raise HTTPException(404)
    return FileResponse(p)

# ---------------------------------------------------------------------------
# Héraldique (feuille de blasons)
# ---------------------------------------------------------------------------
@app.get("/api/heraldique/sheet")
def sheet(n: int = 8, seed: int = 0):
    p = S.heraldry_sheet(n, seed)
    if not p.exists():
        raise HTTPException(500)
    return FileResponse(p)

# ---------------------------------------------------------------------------
# Audit (exhaustivité Intérieur)
# ---------------------------------------------------------------------------
@app.get("/api/audit")
def audit():
    return S.audit()

# ---------------------------------------------------------------------------
# Frontend statique (servi par FastAPI quand web/ ou web/dist/ existe)
# ---------------------------------------------------------------------------
def _mount_frontend():
    dist = ROOT / "web" / "dist"
    web = ROOT / "web"
    static_dir = dist if dist.exists() else web
    if static_dir.exists():
        assets_dir = static_dir / "assets"
        if assets_dir.exists():
            app.mount("/assets", StaticFiles(directory=str(assets_dir)), name="assets")

        @app.get("/")
        async def index():
            return FileResponse(static_dir / "index.html")

        @app.get("/{path:path}")
        async def spa_fallback(path: str):
            if path.startswith("api/"):
                raise HTTPException(404)
            fp = static_dir / path
            if fp.exists() and fp.is_file():
                return FileResponse(fp)
            idx = static_dir / "index.html"
            if idx.exists():
                return FileResponse(idx)
            raise HTTPException(404)

_mount_frontend()
