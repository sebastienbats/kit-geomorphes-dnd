#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
API FastAPI du Kit Géomorphes Web — consolidée.
- Sert aussi le frontend statique depuis web/ (ou web/dist/ après build)
- CORS ouvert en dev
- Tous les endpoints attendus par le React frontend
CORRECTIFS :
  * "meta" ajouté à la liste blanche de /api/worlds/{wid}/data/{key}
  * suppression du polling infini : le job est marqué "done" et n'est plus requêté
  * fallback SPA robuste (chemins sans extension)
"""
from pathlib import Path
from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, StreamingResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from . import service as S
import json as _json

ROOT = Path(__file__).resolve().parents[1]

app = FastAPI(title="Kit Géomorphes D&D — API", version="1.1")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])

# ---------------------------------------------------------------------------
# Modèles
# ---------------------------------------------------------------------------
class WorldIn(BaseModel):
    seed: int | None = None
    w: int = 11
    h: int = 8
    royaumes: int = 4
    ans: int = 8

class VoyageIn(BaseModel):
    dep: list[int]
    arr: list[int]

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------
def B(wid: str) -> Path:
    return S.WORLD_DIR / wid

# ---------------------------------------------------------------------------
# Bibliothèque de mondes
# ---------------------------------------------------------------------------
@app.get("/api/worlds")
def worlds():
    return S.list_worlds()

# ---------------------------------------------------------------------------
# Création d'un monde
# ---------------------------------------------------------------------------
@app.post("/api/worlds")
def create(w: WorldIn):
    import random as rnd
    seed = w.seed if w.seed is not None else rnd.randrange(10 ** 6)
    wid, jid, seed = S.submit_build(seed, w.w, w.h, w.royaumes, w.ans)
    return {"world_id": wid, "seed": seed, "job_id": jid}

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
# Métadonnées et données d'un monde
# ---------------------------------------------------------------------------
@app.get("/api/worlds/{wid}/meta")
def meta(wid: str):
    p = B(wid) / "meta.json"
    if not p.exists():
        raise HTTPException(404, "monde absent")
    return JSONResponse(_json.load(open(p)))

@app.get("/api/worlds/{wid}/data/{key}")
def data(wid: str, key: str):
    # CORRECTIF : "meta" ajouté à la liste blanche
    allowed = {"meta", "grid", "monde", "etats", "fiches", "ev", "tables", "quetes", "bords"}
    if key not in allowed:
        raise HTTPException(400, "clé inconnue")
    p = B(wid) / (key + ".json")
    if not p.exists():
        raise HTTPException(404, "donnée indisponible")
    return JSONResponse(_json.load(open(p)))

# ---------------------------------------------------------------------------
# Carte et GIF
# ---------------------------------------------------------------------------
@app.get("/api/worlds/{wid}/map.png")
def map_png(wid: str, an: int = 0):
    if an:
        p = B(wid) / "frames" / ("an%02d.png" % an)
    else:
        p = B(wid) / "map.png"
    if not p.exists():
        raise HTTPException(404)
    return FileResponse(p)

@app.get("/api/worlds/{wid}/dyn.gif")
def gif(wid: str):
    p = B(wid) / "dyn.gif"
    if not p.exists():
        raise HTTPException(404)
    return FileResponse(p)

# ---------------------------------------------------------------------------
# Intérieurs (P22)
# ---------------------------------------------------------------------------
@app.get("/api/worlds/{wid}/interieur/{x}/{y}")
def interieur(wid: str, x: int, y: int, sat: float = 1.0):
    buf, prof = S.interieur_bytes(wid, x, y, sat)
    if buf is None:
        raise HTTPException(404)
    return StreamingResponse(buf, media_type="image/png", headers={"X-Profil": prof or ""})

# ---------------------------------------------------------------------------
# Tables locales et batailles
# ---------------------------------------------------------------------------
@app.get("/api/worlds/{wid}/tables/local")
def tlocal(wid: str, x: int, y: int):
    tab, sits = S.table_locale(wid, x, y)
    if tab is None:
        raise HTTPException(404)
    return {"tab": tab, "sits": sits}

@app.get("/api/worlds/{wid}/bataille")
def bataille(wid: str, tid: str):
    import batailles_2 as B2
    cle, mod = B2.panneau_urbain(tid)
    return {"panneau": cle, "modifs": mod}

# ---------------------------------------------------------------------------
# Voyage
# ---------------------------------------------------------------------------
@app.post("/api/worlds/{wid}/voyage")
def voy(wid: str, v: VoyageIn):
    res = S.voyage(wid, v.dep, v.arr)
    if res is None:
        raise HTTPException(404)
    return res

# ---------------------------------------------------------------------------
# Exports (PDF, Foundry, MD, VTT)
# ---------------------------------------------------------------------------
@app.get("/api/worlds/{wid}/atlas.pdf")
def atlas_pdf(wid: str):
    p = B(wid) / "atlas.pdf"
    if not p.exists():
        raise HTTPException(404, "atlas non généré")
    return FileResponse(p, media_type="application/pdf")

@app.get("/api/worlds/{wid}/foundry.zip")
def foundry_zip(wid: str):
    p = B(wid) / "foundry.zip"
    if not p.exists():
        raise HTTPException(404)
    return FileResponse(p, media_type="application/zip")

@app.get("/api/worlds/{wid}/md.zip")
def md_zip(wid: str):
    import zipfile
    p = B(wid) / "world_md.zip"
    if not p.exists():
        src = B(wid) / "world.md"
        if not src.exists():
            raise HTTPException(404, "world.md absent")
        with zipfile.ZipFile(p, "w") as zf:
            zf.write(src, arcname="world.md")
    return FileResponse(p, media_type="application/zip")

@app.get("/api/worlds/{wid}/vtt/{kind}")
def vtt(wid: str, kind: str):
    if kind == "foundry":
        p = B(wid) / "vtt.foundry.json"
    elif kind == "roll20":
        p = B(wid) / "vtt.roll20.json"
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
