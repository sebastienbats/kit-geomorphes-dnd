#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
API FastAPI du Kit Géomorphes Web — v2.19.8 (ÉLÉVATION PERSISTÉE)
==================================================================
- Sert aussi le frontend statique depuis web/ (ou web/dist/ après build)
- CORS ouvert en dev
- Tous les endpoints attendus par le React frontend
- Support multi-continents (Option A : continents autonomes)
- Support des tailles individuelles par continent (continents_sizes)
- Rétrocompatibilité totale avec les mondes monolithiques (v1.x)
- Gestion transparente des fichiers JSON compressés (.json.gz)
- Exposition des fichiers de politique (pol_*.json) pour les frontières
- Endpoint /tuile/{x}/{y} pour les infos détaillées d'une tuile
- Protection contre les collisions de seed (409 Conflict)
- Endpoint /continents listant les continents réellement présents
- Endpoint /elev/{level} exposant l'élévation (altimétrie) par niveau fractal

CORRECTIFS :
  v1.1  : "meta" ajouté à la liste blanche de /api/worlds/{wid}/data/{key}
  v1.2  : endpoints POST /atlas et /foundry ajoutés
  v1.7  : endpoint GET /api/openable
  v1.8  : champ "name" ajouté à WorldIn
  v1.11 : Endpoints Hexmaps : GET /api/worlds/{wid}/hex/{type}
  v1.12 : Endpoints Royaume : GET /api/worlds/{wid}/royaumes
  v2.0  : Multi-continents (endpoints /continent/{cid}/...)
  v2.1  : Tailles individuelles par continent
  v2.11 : Intégration narration + PNJ
  v2.15 : Intégration météo dynamique (meteo_hex.py)
  v2.16 : Intégration combats hexagonaux (combats_hex.py)
  v2.17 : Intégration donjons hexagonaux (donjons_hex.py)
  v2.18 : Intégration événements MJ (evenements_hex.py)
  v2.19 : Fix lecture gzip pour les grilles hex et données brutes
  v2.19.1 : Exposition des fichiers de politique (pol_*.json)
  v2.19.2 : Endpoint /tuile/{x}/{y}
  v2.19.5 : Protection contre les collisions de seed (409)
  v2.19.6 : Endpoint /continents (liste des continents réellement présents)
  v2.19.7 : Diagnostic tailles continents
  v2.19.8 (NOUVEAU) : Endpoint /elev/{level}
          * Expose l'élévation (altimétrie) par niveau fractal
          * Format : { w, h, elev: [[float,...], ...] }
          * Permet au frontend de pondérer les rivières par altitude
          * Clés elev_* ajoutées à la whitelist de /data/{key}
"""
import gzip  # NOUVEAU v2.19 : pour lire les fichiers .json.gz
import json as _json
import zipfile
from pathlib import Path
from typing import Optional, List, Dict, Any

from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from . import service as S

ROOT = Path(__file__).resolve().parents[1]

app = FastAPI(
    title="Kit Géomorphes D&D — API",
    description="API REST pour la génération de mondes hexagonaux fractals avec narration, PNJ, météo, combats, donjons et événements MJ",
    version="2.19.8",
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# ---------------------------------------------------------------------------
# Modèles Pydantic
# ---------------------------------------------------------------------------
class ContinentSize(BaseModel):
    """Taille individuelle d'un continent."""
    w: int = 20
    h: int = 14
    royaumes: int = 4

class WorldIn(BaseModel):
    name: str | None = None
    seed: int | None = None
    w: int = 20
    h: int = 14
    royaumes: int = 4
    ans: int = 5
    n_continents: int = 1
    continents_sizes: list[ContinentSize] | None = None

class VoyageIn(BaseModel):
    dep: list[int]
    arr: list[int]
    cid: int = 0

class BatailleIn(BaseModel):
    """Données pour simuler une bataille (v2.16)."""
    region_att_id: int
    region_def_id: int
    type_bataille: Optional[str] = None
    echelle: str = "mixte"

class DonjonIn(BaseModel):
    """Données pour générer un donjon (v2.17)."""
    x: int
    y: int
    difficulte: str = "moyenne"
    type_donjon: Optional[str] = None

class EvenementIn(BaseModel):
    """Données pour déclencher un événement MJ (v2.18)."""
    categorie: str  # crise, opportunite, mystere, social, naturel, magique
    region_id: Optional[int] = None
    intensite: Optional[str] = None  # mineure, moyenne, majeure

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
    return B(wid)

def load_json_any(p: Path):
    """
    Charge un fichier JSON en gérant le fallback .json / .json.gz.
    NOUVEAU v2.19 : permet de lire les grilles hex compressées par GZIP.
    """
    p = Path(p)
    p_gz = p.with_suffix(p.suffix + '.gz')
    if p_gz.exists():
        with gzip.open(p_gz, 'rt', encoding='utf-8') as f:
            return _json.load(f)
    elif p.exists():
        with open(p, 'r', encoding='utf-8') as f:
            return _json.load(f)
    return None

# ===========================================================================
# ENDPOINTS : RACINE
# ===========================================================================
@app.get("/")
def root():
    """Page d'accueil de l'API."""
    return {
        "name": "Kit Géomorphes Web API",
        "version": "2.19.8",
        "description": "API REST pour la génération de mondes hexagonaux fractals avec narration, PNJ, météo, combats, donjons et événements MJ",
        "endpoints": {
            "mondes": [
                "GET /api/worlds",
                "POST /api/worlds",
                "GET /api/worlds/{wid}",
                "GET /api/worlds/{wid}/continents",
            ],
            "grilles": [
                "GET /api/worlds/{wid}/hexmap/{level}",
                "GET /api/worlds/{wid}/tuile/{x}/{y}",
                "GET /api/worlds/{wid}/continent/{cid}/elev/{level}",  # NOUVEAU v2.19.8
            ],
            "dynamique": ["GET /api/worlds/{wid}/dynamique", "GET /api/worlds/{wid}/dynamique/regions_guerre"],
            "chroniques": ["GET /api/worlds/{wid}/chronique", "GET /api/worlds/{wid}/chronique/texte"],
            "cours_royales": ["GET /api/worlds/{wid}/cours", "GET /api/worlds/{wid}/cours/{niveau}/{nom}"],
            "quetes": ["GET /api/worlds/{wid}/quetes", "GET /api/worlds/{wid}/quetes/{id}"],
            "voyages": ["POST /api/worlds/{wid}/voyage", "GET /api/worlds/{wid}/voyage/recit"],
            "pnj": ["GET /api/worlds/{wid}/pnj/{x}/{y}/{type}"],
            "heraldique": ["GET /api/worlds/{wid}/heraldique", "GET /api/worlds/{wid}/heraldique/blasons"],
            "meteo": ["GET /api/worlds/{wid}/meteo/{x}/{y}", "GET /api/worlds/{wid}/meteo/bulletin"],
            "combats": [
                "POST /api/worlds/{wid}/bataille",
                "GET /api/worlds/{wid}/batailles",
                "GET /api/worlds/{wid}/batailles/stats",
                "GET /api/worlds/{wid}/batailles/bulletin"
            ],
            "donjons": [
                "POST /api/worlds/{wid}/donjon",
                "GET /api/worlds/{wid}/donjon/{id}",
                "POST /api/worlds/{wid}/donjon/{id}/regen",
                "GET /api/worlds/{wid}/donjons",
                "GET /api/worlds/{wid}/donjon/{id}/resume",
                "GET /api/worlds/{wid}/donjon/{id}/stats"
            ],
            "evenements": [
                "POST /api/worlds/{wid}/evenement",
                "GET /api/worlds/{wid}/evenements",
                "GET /api/worlds/{wid}/evenements/stats",
                "GET /api/worlds/{wid}/evenements/chaines",
                "GET /api/worlds/{wid}/evenements/chaines/{id}",
                "GET /api/worlds/{wid}/evenements/bulletin"
            ],
            "politique": [
                "GET /api/worlds/{wid}/continent/{cid}/data/pol_{level}"
            ],
            "elevation": [  # NOUVEAU v2.19.8
                "GET /api/worlds/{wid}/continent/{cid}/elev/{level}"
            ],
        },
    }

# ===========================================================================
# ENDPOINTS : BIBLIOTHÈQUE DE MONDES
# ===========================================================================
@app.get("/api/worlds")
def worlds():
    """Liste tous les mondes disponibles."""
    return S.list_worlds()

@app.post("/api/worlds")
def create(w: WorldIn):
    """
    Crée un nouveau monde (job asynchrone).
    FIX v2.19.5 : refuse les seeds déjà utilisés (HTTP 409 Conflict).
    FIX v2.19.7 : log diagnostic des tailles reçues.
    """
    import random as rnd
    seed = w.seed if w.seed is not None else rnd.randrange(10 ** 6)

    # NOUVEAU v2.19.5 : refus des seeds déjà utilisés (409)
    existing = {m["seed"] for m in S.list_worlds()}
    if seed in existing:
        raise HTTPException(409, f"Le seed {seed} est déjà utilisé par un autre monde")

    if w.continents_sizes and len(w.continents_sizes) > 0:
        sizes = [{"w": cs.w, "h": cs.h, "royaumes": cs.royaumes} for cs in w.continents_sizes]
        n_cont = len(sizes)
    else:
        sizes = [{"w": w.w, "h": w.h, "royaumes": w.royaumes}] * w.n_continents
        n_cont = w.n_continents

    # NOUVEAU v2.19.7 : diagnostic des tailles réellement reçues
    print(f"[create] continents_sizes reçus = {sizes}")
    print(f"[create] n_continents = {n_cont}")
    print(f"[create] seed = {seed}")

    wid, jid, seed = S.submit_build(
        seed, sizes, w.ans, w.name, n_continents=n_cont
    )
    return {"world_id": wid, "seed": seed, "job_id": jid, "n_continents": n_cont}

@app.get("/api/worlds/{wid}")
def get_world(wid: str, cid: int = 0):
    """Récupère les détails d'un monde."""
    W = S.load_world(wid, cid)
    if not W:
        raise HTTPException(status_code=404, detail="Monde introuvable")

    return {
        "id": wid,
        "cid": cid,
        "meta": W.get("meta"),
        "seed": W.get("seed"),
        "heraldique": S.get_statistiques_heraldique(wid, cid),
        "quetes_count": len(W.get("quetes", [])),
        "dynamique_disponible": W.get("monde_dynamique") is not None,
        "cours_royales_disponibles": W.get("cours_royales") is not None,
    }

# NOUVEAU v2.19.6 : endpoint /continents pour lister les continents réellement présents
@app.get("/api/worlds/{wid}/continents")
def continents_list(wid: str):
    """
    Liste les identifiants de continents réellement présents pour un monde.
    NOUVEAU v2.19.6 : évite au frontend de tester des cid inexistants (404).
    - Monde multi-continents → scan du dossier data/worlds/{wid}/continents/
    - Monde monolithique (pas de dossier) → [0]
    """
    base = B(wid) / "continents"
    if base.exists():
        ids = sorted(
            int(d.name)
            for d in base.iterdir()
            if d.is_dir() and d.name.isdigit()
        )
        return {"continent_ids": ids if ids else [0]}
    return {"continent_ids": [0]}

# ===========================================================================
# ENDPOINTS : JOBS
# ===========================================================================
@app.get("/api/jobs/{jid}")
def job(jid: str):
    """Récupère le statut d'un job."""
    j = S.get_job(jid)
    if not j:
        raise HTTPException(404, "job inconnu")
    return j

# ===========================================================================
# ENDPOINTS : CATALOGUE (v2.11 : hexagonal)
# ===========================================================================
@app.get("/api/catalog")
def catalog():
    """Catalogue des tuiles hexagonales (v2.11)."""
    return S.catalog_hex()

@app.get("/api/openable")
def openable():
    """Retourne la liste des IDs de tuiles ayant un profil Intérieur (DN/VI/CD)."""
    return {"ids": S.openable_ids()}

# ===========================================================================
# ENDPOINTS : VUE MONDE (carte géopolitique)
# ===========================================================================
@app.get("/api/worlds/{wid}/monde")
def monde(wid: str):
    """Retourne les métadonnées de la carte monde."""
    p = B(wid) / "monde.json"
    if not p.exists():
        p = continent_path(wid, 0) / "monde_hex.json"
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

# ===========================================================================
# ENDPOINTS : MULTI-CONTINENTS (préfixés par cid)
# ===========================================================================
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

# ===========================================================================
# ENDPOINTS : HEXMAPS PAR CONTINENT (FIX v2.19 : gestion gzip)
# ===========================================================================
@app.get("/api/worlds/{wid}/continent/{cid}/hex/{level}")
def hex_continent(wid: str, cid: int, level: str):
    """Carte hexagonale d'un continent (gère .json et .json.gz)."""
    level_files = {
        "continent": "grid_continent.json",
        "royaume": "grid_royaume.json",
        "duche": "grid_duche.json",
        "tactique": "grid_tactique.json",
    }
    if level not in level_files:
        raise HTTPException(400, "level doit être continent, royaume, duche ou tactique")

    data = load_json_any(continent_path(wid, cid) / level_files[level])
    if data is None:
        raise HTTPException(404, f"Carte {level} non générée pour continent {cid}")
    return JSONResponse(data)

@app.get("/api/worlds/{wid}/continent/{cid}/hex/{level}.png")
def hex_continent_png(wid: str, cid: int, level: str):
    """Image PNG de la carte hexagonale."""
    p = continent_path(wid, cid) / f"{level}.png"
    if not p.exists():
        raise HTTPException(404)
    return FileResponse(p, media_type="image/png")

# ===========================================================================
# ENDPOINTS : ÉLÉVATION PAR CONTINENT (NOUVEAU v2.19.8)
# ===========================================================================
@app.get("/api/worlds/{wid}/continent/{cid}/elev/{level}")
def elev_continent(wid: str, cid: int, level: str):
    """
    Élévation (altimétrie) d'un niveau fractal.
    NOUVEAU v2.19.8 : expose elev_{level}.json pour le frontend.
    Format : { "w": int, "h": int, "elev": [[float,...], ...] }
    level ∈ {continent, royaume, duche, tactique}
    """
    if level not in ("continent", "royaume", "duche", "tactique"):
        raise HTTPException(400, "level doit être continent, royaume, duche ou tactique")

    data = S.get_elevation(wid, level, cid)
    if data is None:
        raise HTTPException(404, f"Élévation {level} indisponible pour continent {cid}")
    return JSONResponse(data)

# ===========================================================================
# ENDPOINTS : ROYAUMES ET DUCHÉS PAR CONTINENT
# ===========================================================================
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

@app.get("/api/worlds/{wid}/continent/{cid}/duches")
def duches_index(wid: str, cid: int):
    """Index des duchés nommés d'un continent."""
    p = continent_path(wid, cid) / "duches" / "duches_index.json"
    if not p.exists():
        raise HTTPException(404, f"Aucun duché pour le continent {cid}")
    return JSONResponse(_json.load(open(p)))

@app.get("/api/worlds/{wid}/continent/{cid}/duche/{rid}")
def duche_json(wid: str, cid: int, rid: int):
    """Données JSON d'un duché."""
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

# ===========================================================================
# ENDPOINTS : DONNÉES BRUTES PAR CONTINENT (FIX v2.19.1 + v2.19.8)
# ===========================================================================
@app.get("/api/worlds/{wid}/continent/{cid}/data/{key}")
def continent_data(wid: str, cid: int, key: str):
    """Données JSON brutes d'un continent (gère .json et .json.gz)."""
    allowed = {
        "meta", "grid", "grid_continent", "grid_royaume", "grid_duche", "grid_tactique",
        "monde", "monde_hex", "etats", "fiches", "fiches_heraldique", "ev", "tables", "quetes",
        "bords", "monde_dynamique", "cours_royales", "meteo", "batailles", "donjons", "evenements",
        # NOUVEAU v2.19.1 : fichiers de politique pour les frontières à chaque échelle
        "pol_continent", "pol_royaume", "pol_duche", "pol_tactique",
        # NOUVEAU v2.19.8 : fichiers d'élévation (altimétrie)
        "elev_continent", "elev_royaume", "elev_duche", "elev_tactique",
    }
    if key not in allowed:
        raise HTTPException(400, f"clé inconnue : {key}")

    data = load_json_any(continent_path(wid, cid) / (key + ".json"))
    if data is None:
        raise HTTPException(404, f"Donnée {key} indisponible pour continent {cid}")
    return JSONResponse(data)

# ===========================================================================
# ENDPOINTS : TABLES LOCALES, INTÉRIEURS, VOYAGES (par continent)
# ===========================================================================
@app.get("/api/worlds/{wid}/continent/{cid}/tables/local")
def tlocal_cid(wid: str, cid: int, x: int, y: int):
    tab, sits = S.table_locale(wid, x, y, cid)
    if tab is None:
        raise HTTPException(404)
    return {"tab": tab, "sits": sits}

@app.get("/api/worlds/{wid}/continent/{cid}/interieur/{x}/{y}")
def interieur_cid(wid: str, cid: int, x: int, y: int, sat: float = 1.0):
    W = S.load_world(wid, cid)
    if not W:
        raise HTTPException(404, f"Continent {cid} absent")
    grid = W.get("grid_tactique") or W.get("grid")
    if not grid:
        raise HTTPException(404, "Grille non disponible")
    h = len(grid)
    w = len(grid[0]) if h > 0 else 0
    if not (0 <= x < w and 0 <= y < h):
        raise HTTPException(400, f"coordonnées hors limites : grille {w}x{h}, reçu ({x},{y})")
    buf, prof = S.interieur_bytes(wid, x, y, sat, cid)
    if buf is None:
        raise HTTPException(404, "tuile non ouvrable (pas de plan intérieur)")
    return StreamingResponse(buf, media_type="image/png", headers={"X-Profil": prof or ""})

@app.post("/api/worlds/{wid}/continent/{cid}/voyage")
def voy_cid(wid: str, cid: int, v: VoyageIn):
    """Voyage simple (sans PNJ)."""
    res = S.voyage(wid, v.dep, v.arr, cid)
    if res is None:
        raise HTTPException(404)
    return res

@app.post("/api/worlds/{wid}/continent/{cid}/voyage_enrichi")
def voy_enrichi_cid(wid: str, cid: int, v: VoyageIn):
    """Voyage enrichi avec PNJ rencontrés (v2.11)."""
    res = S.voyage_enrichi(wid, v.dep, v.arr, cid)
    if res is None:
        raise HTTPException(404)
    return res

# ===========================================================================
# ENDPOINTS : DYNAMIQUE HEXAGONALE (v2.11)
# ===========================================================================
@app.get("/api/worlds/{wid}/dynamique")
def get_dynamique(wid: str, cid: int = 0):
    """Récupère le monde dynamique (simulation temporelle)."""
    stats = S.get_statistiques_dynamique(wid, cid)
    if not stats:
        raise HTTPException(404, "Monde dynamique non disponible")
    return stats

@app.get("/api/worlds/{wid}/dynamique/regions_guerre")
def get_regions_guerre(wid: str, cid: int = 0):
    """Liste des régions en guerre."""
    return S.get_regions_en_guerre(wid, cid)

@app.get("/api/worlds/{wid}/dynamique/rivalites")
def get_rivalites(wid: str, cid: int = 0):
    """Liste des rivalités structurelles."""
    return S.get_rivalites(wid, cid)

@app.get("/api/worlds/{wid}/dynamique/alliances")
def get_alliances(wid: str, cid: int = 0):
    """Liste des alliances."""
    return S.get_alliances(wid, cid)

# ===========================================================================
# ENDPOINTS : CHRONIQUES NARRATIVES (v2.11)
# ===========================================================================
@app.get("/api/worlds/{wid}/chronique")
def get_chronique(wid: str, cid: int = 0):
    """Récupère la chronique brute (JSON)."""
    monde = S.get_monde_dynamique(wid, cid)
    if not monde:
        raise HTTPException(404, "Chronique non disponible")
    return monde.get("chronique", [])

@app.get("/api/worlds/{wid}/chronique/texte")
def get_chronique_texte(wid: str, cid: int = 0, style: str = "annales_royales"):
    """Récupère la chronique sous forme de texte narratif."""
    texte = S.get_chronique_textuelle(wid, cid, style=style)
    if not texte:
        raise HTTPException(404, "Chronique non disponible")
    return {"style": style, "texte": texte}

@app.get("/api/worlds/{wid}/chronique/region/{region_id}")
def get_chronique_region(wid: str, region_id: int, cid: int = 0, style: str = "annales_royales"):
    """Chronique d'une région spécifique."""
    texte = S.get_chronique_region(wid, region_id, cid, style)
    return {"region_id": region_id, "style": style, "texte": texte}

# ===========================================================================
# ENDPOINTS : COURS ROYALES (v2.11)
# ===========================================================================
@app.get("/api/worlds/{wid}/cours")
def get_cours(wid: str, cid: int = 0):
    """Récupère toutes les cours royales."""
    cours = S.get_cours_royales(wid, cid)
    if not cours:
        raise HTTPException(404, "Cours royales non disponibles")
    return cours

@app.get("/api/worlds/{wid}/cours/resume")
def get_cours_resume(wid: str, cid: int = 0):
    """Récupère un résumé textuel des cours royales."""
    return S.get_resume_cours_royales(wid, cid)

@app.get("/api/worlds/{wid}/cours/{niveau}/{nom}")
def get_cour_specifique(wid: str, niveau: str, nom: str, cid: int = 0):
    """Récupère une cour spécifique (royaume, duche, baronnie)."""
    if niveau == "royaume":
        cour = S.get_cour_royaume(wid, nom, cid)
    elif niveau == "duche":
        cour = S.get_cour_duche(wid, nom, cid)
    elif niveau == "baronnie":
        cour = S.get_cour_baronnie(wid, nom, cid)
    else:
        raise HTTPException(400, f"Niveau invalide : {niveau}")

    if not cour:
        raise HTTPException(404, f"{niveau} '{nom}' introuvable")
    return cour

@app.get("/api/worlds/{wid}/cours/{niveau}/{nom}/souverain")
def get_souverain(wid: str, niveau: str, nom: str, cid: int = 0):
    """Récupère le souverain d'un territoire."""
    souverain = S.get_souverain(wid, nom, niveau, cid)
    if not souverain:
        raise HTTPException(404, "Souverain introuvable")
    return souverain

@app.get("/api/worlds/{wid}/cours/{niveau}/{nom}/conseillers")
def get_conseillers(wid: str, niveau: str, nom: str, cid: int = 0):
    """Récupère les conseillers d'un territoire."""
    conseillers = S.get_conseillers(wid, nom, niveau, cid)
    if conseillers is None:
        raise HTTPException(404, "Conseillers introuvables")
    return conseillers

# ===========================================================================
# ENDPOINTS : QUÊTES (v2.11 : avec PNJ donneurs)
# ===========================================================================
@app.get("/api/worlds/{wid}/quetes")
def get_quetes(
    wid: str,
    cid: int = 0,
    type_contexte: Optional[str] = None,
    difficulte: Optional[str] = None,
    statut: Optional[str] = None,
    region_id: Optional[int] = None,
    race_donneur: Optional[str] = None,
):
    """Récupère les quêtes avec filtres optionnels."""
    if race_donneur:
        return S.get_quetes_par_race_donneur(wid, race_donneur, cid)
    return S.get_quetes(wid, cid, type_contexte, difficulte, statut, region_id)

@app.get("/api/worlds/{wid}/quetes/stats")
def get_quetes_stats(wid: str, cid: int = 0):
    """Statistiques des quêtes (inclut par_race_donneur)."""
    return S.get_statistiques_quetes(wid, cid)

@app.get("/api/worlds/{wid}/quetes/{quete_id}")
def get_quete(wid: str, quete_id: str, cid: int = 0):
    """Récupère une quête avec son PNJ donneur."""
    quete = S.get_quete_avec_pnj(wid, quete_id, cid)
    if not quete:
        raise HTTPException(404, "Quête introuvable")
    return quete

# ===========================================================================
# ENDPOINTS : VOYAGES ENRICHIS (v2.11)
# ===========================================================================
@app.post("/api/worlds/{wid}/voyage_enrichi")
def voyage_enrichi(wid: str, v: VoyageIn):
    """Voyage enrichi avec PNJ rencontrés."""
    voyage = S.voyage_enrichi(wid, v.dep, v.arr, v.cid)
    if not voyage:
        raise HTTPException(404, "Voyage impossible")
    return voyage

@app.get("/api/worlds/{wid}/voyage/recit")
def get_recit_voyage(
    wid: str,
    dep_x: int, dep_y: int,
    arr_x: int, arr_y: int,
    cid: int = 0,
    style: str = "annales_royales"
):
    """Récupère le récit textuel d'un voyage."""
    return S.get_recit_voyage(wid, (dep_x, dep_y), (arr_x, arr_y), cid, style)

# ===========================================================================
# ENDPOINTS : PNJ DE RENCONTRE (v2.11)
# ===========================================================================
@app.get("/api/worlds/{wid}/pnj/{x}/{y}/{type_rencontre}")
def get_pnj_rencontre(wid: str, x: int, y: int, type_rencontre: str, cid: int = 0):
    """Génère un PNJ pour une rencontre à une position donnée."""
    pnj = S.get_pnj_rencontre(wid, x, y, type_rencontre, cid)
    if pnj is None:
        return {"type": type_rencontre, "pnj": None, "note": "Rencontre non-humaine"}
    return pnj

# ===========================================================================
# ENDPOINTS : MÉTÉO DYNAMIQUE (v2.15)
# ===========================================================================
@app.get("/api/worlds/{wid}/meteo/{x}/{y}")
def get_meteo_position(wid: str, x: int, y: int, cid: int = 0):
    """Météo actuelle à une position (x, y)."""
    meteo = S.get_meteo_actuelle(wid, x, y, cid)
    if not meteo:
        raise HTTPException(404, "Météo non disponible")
    return meteo

@app.get("/api/worlds/{wid}/meteo/region/{region_id}")
def get_meteo_region(wid: str, region_id: int, cid: int = 0):
    """Météo actuelle d'une région."""
    meteo = S.get_meteo_region(wid, region_id, cid)
    if not meteo:
        raise HTTPException(404, "Météo non disponible")
    return meteo

@app.get("/api/worlds/{wid}/meteo/prevision/{x}/{y}")
def get_prevision_meteo(wid: str, x: int, y: int, nb_mois: int = Query(3, ge=1, le=12), cid: int = 0):
    """Prévisions météo pour les N prochains mois (1 à 12)."""
    previsions = S.get_prevision_meteo(wid, x, y, nb_mois, cid)
    if not previsions:
        raise HTTPException(404, "Prévisions non disponibles")
    return previsions

@app.get("/api/worlds/{wid}/meteo/bulletin")
def get_bulletin_meteo(wid: str, cid: int = 0):
    """Bulletin météo complet du continent."""
    bulletin = S.get_bulletin_meteo(wid, cid)
    if not bulletin:
        raise HTTPException(404, "Bulletin non disponible")
    return {"bulletin": bulletin}

# ===========================================================================
# ENDPOINTS : COMBATS HEXAGONAUX (v2.16)
# ===========================================================================
@app.post("/api/worlds/{wid}/bataille")
def simuler_bataille(wid: str, data: BatailleIn, cid: int = 0):
    """Simule une bataille entre deux régions."""
    resultat = S.simuler_bataille(
        wid, data.region_att_id, data.region_def_id, cid,
        type_bataille=data.type_bataille,
        echelle=data.echelle
    )
    if "erreur" in resultat:
        raise HTTPException(400, resultat["erreur"])
    return resultat

@app.get("/api/worlds/{wid}/batailles")
def get_batailles(
    wid: str,
    cid: int = 0,
    region_id: Optional[int] = None,
    annee: Optional[int] = None
):
    """Retourne l'historique des batailles."""
    return S.get_batailles(wid, cid, region_id=region_id, annee=annee)

@app.get("/api/worlds/{wid}/batailles/stats")
def get_stats_batailles(wid: str, cid: int = 0):
    """Retourne les statistiques des batailles."""
    return S.get_statistiques_batailles(wid, cid)

@app.get("/api/worlds/{wid}/batailles/{bataille_id}/recit")
def get_recit_bataille(wid: str, bataille_id: str, cid: int = 0,
                       style: str = "annales_royales"):
    """Retourne le récit narratif d'une bataille."""
    texte = S.get_recit_bataille(wid, bataille_id, cid, style)
    if not texte:
        raise HTTPException(404, "Bataille introuvable")
    return {"bataille_id": bataille_id, "style": style, "texte": texte}

@app.get("/api/worlds/{wid}/batailles/bulletin")
def get_bulletin_batailles(wid: str, cid: int = 0, max_batailles: int = 10):
    """Retourne le bulletin des dernières batailles."""
    return S.get_bulletin_batailles(wid, cid, max_batailles)

# ===========================================================================
# ENDPOINTS : DONJONS HEXAGONAUX (v2.17)
# ===========================================================================
@app.post("/api/worlds/{wid}/donjon")
def generer_donjon(wid: str, data: DonjonIn, cid: int = 0):
    """Génère un donjon à une position donnée (tuile DN/UD requise)."""
    donjon = S.generer_donjon(
        wid, data.x, data.y, data.difficulte, data.type_donjon, cid
    )
    if "erreur" in donjon:
        raise HTTPException(400, donjon["erreur"])
    return donjon

@app.get("/api/worlds/{wid}/donjon/{donjon_id}")
def get_donjon(wid: str, donjon_id: str, cid: int = 0):
    """Récupère un donjon existant par son ID."""
    donjon = S.get_donjon(wid, donjon_id, cid)
    if not donjon:
        raise HTTPException(404, "Donjon introuvable")
    return donjon

@app.post("/api/worlds/{wid}/donjon/{donjon_id}/regen")
def regen_monstres(wid: str, donjon_id: str, cid: int = 0):
    """Régénère les monstres d'un donjon existant."""
    donjon = S.regenerer_monstres_donjon(wid, donjon_id, cid)
    if not donjon:
        raise HTTPException(404, "Donjon introuvable")
    return donjon

@app.get("/api/worlds/{wid}/donjons")
def lister_donjons(wid: str, cid: int = 0):
    """Liste tous les donjons générés pour un monde."""
    return S.lister_donjons(wid, cid)

@app.get("/api/worlds/{wid}/donjon/{donjon_id}/resume")
def get_resume_donjon(wid: str, donjon_id: str, cid: int = 0):
    """Retourne le résumé textuel d'un donjon."""
    donjon = S.get_donjon(wid, donjon_id, cid)
    if not donjon:
        raise HTTPException(404, "Donjon introuvable")
    import donjons_hex as DJ
    return {"resume": DJ.generer_resume_donjon(donjon)}

@app.get("/api/worlds/{wid}/donjon/{donjon_id}/stats")
def get_stats_donjon(wid: str, donjon_id: str, cid: int = 0):
    """Retourne les statistiques d'un donjon."""
    donjon = S.get_donjon(wid, donjon_id, cid)
    if not donjon:
        raise HTTPException(404, "Donjon introuvable")
    import donjons_hex as DJ
    return DJ.get_statistiques_donjon(donjon)

# ===========================================================================
# ENDPOINTS : ÉVÉNEMENTS MJ (v2.18)
# ===========================================================================
@app.post("/api/worlds/{wid}/evenement")
def declencher_evenement(wid: str, data: EvenementIn, cid: int = 0):
    """Déclenche manuellement un événement MJ."""
    resultat = S.declencher_evenement(
        wid, data.categorie, data.region_id, data.intensite, cid
    )
    if "erreur" in resultat:
        raise HTTPException(400, resultat["erreur"])
    return resultat

@app.get("/api/worlds/{wid}/evenements")
def get_evenements(
    wid: str,
    cid: int = 0,
    categorie: Optional[str] = None,
    region_id: Optional[int] = None
):
    """Retourne les événements, éventuellement filtrés."""
    return S.get_evenements(wid, cid, categorie=categorie, region_id=region_id)

@app.get("/api/worlds/{wid}/evenements/stats")
def get_stats_evenements(wid: str, cid: int = 0):
    """Retourne les statistiques des événements."""
    return S.get_statistiques_evenements(wid, cid)

@app.get("/api/worlds/{wid}/evenements/chaines")
def get_chaines_actives(wid: str, cid: int = 0):
    """Retourne les chaînes narratives actives."""
    return S.get_chaines_actives(wid, cid)

@app.get("/api/worlds/{wid}/evenements/chaines/{chaine_id}")
def get_chaine_evenements(wid: str, chaine_id: str, cid: int = 0):
    """Retourne l'historique d'une chaîne spécifique."""
    chaine = S.get_chaine_evenements(wid, chaine_id, cid)
    if not chaine:
        raise HTTPException(404, "Chaîne introuvable")
    return chaine

@app.get("/api/worlds/{wid}/evenements/bulletin")
def get_bulletin_evenements(wid: str, cid: int = 0, max_evenements: int = 10):
    """Retourne le bulletin textuel des événements."""
    return S.get_bulletin_evenements(wid, cid, max_evenements)

# ===========================================================================
# ENDPOINTS : HÉRALDIQUE
# ===========================================================================
@app.get("/api/worlds/{wid}/heraldique")
def get_heraldique(wid: str, cid: int = 0):
    """Récupère les fiches héraldiques complètes."""
    return S.get_fiches_heraldique(wid, cid)

@app.get("/api/worlds/{wid}/heraldique/blasons")
def get_blasons(wid: str, cid: int = 0):
    """Récupère la feuille de blasons (texte)."""
    path = S.get_feuille_blasons(wid, cid)
    if not path:
        raise HTTPException(404, "Blasons non disponibles")
    return {"path": str(path), "contenu": path.read_text(encoding="utf-8")}

@app.get("/api/heraldique/sheet")
def sheet(n: int = 8, seed: int = 0):
    """Génère une feuille de blasons aléatoires."""
    p = S.heraldry_sheet(n, seed)
    if not p.exists():
        raise HTTPException(500)
    return FileResponse(p)

# ===========================================================================
# ENDPOINTS : ENDPOINTS HÉRITÉS (rétrocompatibilité cid=0, FIX v2.19)
# ===========================================================================
@app.get("/api/worlds/{wid}/hex/{type}")
def hex_map(wid: str, type: str, cid: int = 0):
    """Sert les données JSON des cartes hex — gère gzip + multi-continent."""
    if type not in ("continent", "duche", "royaume", "tactique"):
        raise HTTPException(400, "type invalide")

    level_files = {
        "continent": "grid_continent.json",
        "royaume": "grid_royaume.json",
        "duche": "grid_duche.json",
        "tactique": "grid_tactique.json",
    }

    # Cherche d'abord le continent demandé, puis la racine (rétrocompat)
    data = load_json_any(continent_path(wid, cid) / level_files[type])
    if data is None:
        data = load_json_any(B(wid) / level_files[type])
    if data is None:
        raise HTTPException(404, f"Carte {type} non générée pour ce monde")
    return JSONResponse(data)

@app.get("/api/worlds/{wid}/hex/{type}.png")
def hex_map_png(wid: str, type: str):
    """Sert directement l'image PNG de la carte hex — cid=0 implicite."""
    if type not in ("continent", "duche", "royaume", "tactique"):
        raise HTTPException(400, "type invalide")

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

# ===========================================================================
# ENDPOINTS : MÉTADONNÉES ET DONNÉES BRUTES (rétrocompatibilité, FIX v2.19.1)
# ===========================================================================
@app.get("/api/worlds/{wid}/meta")
def meta(wid: str):
    p = B(wid) / "meta.json"
    if not p.exists():
        raise HTTPException(404, "monde absent")
    return JSONResponse(_json.load(open(p)))

@app.get("/api/worlds/{wid}/data/{key}")
def data(wid: str, key: str):
    """Données brutes — cid=0 implicite (gère .json et .json.gz)."""
    allowed = {
        "meta", "grid", "grid_continent", "grid_royaume", "grid_duche", "grid_tactique",
        "monde", "monde_hex", "etats", "fiches", "fiches_heraldique", "ev", "tables", "quetes",
        "bords", "monde_dynamique", "cours_royales", "meteo", "batailles", "donjons", "evenements",
        # NOUVEAU v2.19.1 : fichiers de politique pour les frontières à chaque échelle
        "pol_continent", "pol_royaume", "pol_duche", "pol_tactique",
        # NOUVEAU v2.19.8 : fichiers d'élévation (altimétrie)
        "elev_continent", "elev_royaume", "elev_duche", "elev_tactique",
    }
    if key not in allowed:
        raise HTTPException(400, "clé inconnue")

    # Cherche d'abord à la racine, puis dans le continent 0
    p = B(wid) / (key + ".json")
    data = load_json_any(p)
    if data is None:
        data = load_json_any(continent_path(wid, 0) / (key + ".json"))
    if data is None:
        raise HTTPException(404, "donnée indisponible")
    return JSONResponse(data)

# ===========================================================================
# ENDPOINTS : CARTE ET GIF (rétrocompatibilité)
# ===========================================================================
@app.get("/api/worlds/{wid}/map.png")
def map_png(wid: str, an: int = 0):
    cb = B(wid)
    if not (cb / "map.png").exists():
        cb = continent_path(wid, 0)
        if an:
            p = cb / "frames" / ("an%02d.png" % an)
        else:
            p = cb / "map.png"
    else:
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

# ===========================================================================
# ENDPOINTS : INTÉRIEURS, TABLES LOCALES, VOYAGES (rétrocompatibilité cid=0)
# ===========================================================================

# NOUVEAU v2.19.2 : endpoint /tuile/{x}/{y} pour les infos d'une tuile
@app.get("/api/worlds/{wid}/tuile/{x}/{y}")
def tuile_info(wid: str, x: int, y: int, cid: int = 0):
    """
    Récupère les infos d'une tuile spécifique (id, nom, biome, edges, rotation).
    NOUVEAU v2.19.2 : résout les 404 du frontend lors du survol des tuiles.
    """
    W = S.load_world(wid, cid)
    if not W:
        raise HTTPException(404, "monde absent")

    grid = W.get("grid_tactique") or W.get("grid")
    if not grid:
        raise HTTPException(404, "grille non disponible")

    h = len(grid)
    w = len(grid[0]) if h > 0 else 0
    if not (0 <= x < w and 0 <= y < h):
        raise HTTPException(400, f"coordonnées hors limites : grille {w}x{h}, reçu ({x},{y})")

    cell = grid[y][x]

    # Format backend : [id, rotation, edges]
    if isinstance(cell, (list, tuple)) and len(cell) >= 3:
        tile_id, rotation, edges = cell[0], cell[1], cell[2]

        # Extraire le biome dominant depuis les 6 arêtes
        biome_counts: Dict[str, int] = {}
        if isinstance(edges, list):
            for edge in edges:
                if isinstance(edge, (list, tuple)) and len(edge) >= 1 and isinstance(edge[0], str):
                    b = edge[0]
                    biome_counts[b] = biome_counts.get(b, 0) + 1

        dominant_biome = max(biome_counts, key=biome_counts.get) if biome_counts else "PL"

        return {
            "id": tile_id,
            "nom": tile_id,
            "fam": dominant_biome,
            "edges": edges,
            "rotation": rotation,
            "x": x,
            "y": y,
        }

    # Fallback si format objet
    if isinstance(cell, dict):
        return {**cell, "x": x, "y": y}

    raise HTTPException(500, f"format de cellule inconnu : {type(cell)}")

@app.get("/api/worlds/{wid}/interieur/{x}/{y}")
def interieur(wid: str, x: int, y: int, sat: float = 1.0):
    W = S.load_world(wid, 0)
    if not W:
        raise HTTPException(404, "monde absent")
    grid = W.get("grid_tactique") or W.get("grid")
    if not grid:
        raise HTTPException(404, "grille non disponible")
    h = len(grid)
    w = len(grid[0]) if h > 0 else 0
    if not (0 <= x < w and 0 <= y < h):
        raise HTTPException(400, f"coordonnées hors limites : grille {w}x{h}, reçu ({x},{y})")
    buf, prof = S.interieur_bytes(wid, x, y, sat, 0)
    if buf is None:
        raise HTTPException(404, "tuile non ouvrable (pas de plan intérieur)")
    return StreamingResponse(buf, media_type="image/png", headers={"X-Profil": prof or ""})

@app.get("/api/worlds/{wid}/tables/local")
def tlocal(wid: str, x: int, y: int):
    tab, sits = S.table_locale(wid, x, y, 0)
    if tab is None:
        raise HTTPException(404)
    return {"tab": tab, "sits": sits}

@app.post("/api/worlds/{wid}/voyage")
def voy(wid: str, v: VoyageIn):
    """Voyage simple (sans PNJ) — cid=0 implicite."""
    res = S.voyage(wid, v.dep, v.arr, 0)
    if res is None:
        raise HTTPException(404)
    return res

# ===========================================================================
# ENDPOINTS : EXPORTS (Atlas PDF, Foundry, Markdown, VTT)
# ===========================================================================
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

# ===========================================================================
# ENDPOINTS : AUDIT (v2.11 : version hexagonale)
# ===========================================================================
@app.get("/api/audit")
def audit():
    """Audit de l'intégrité des modules hexagonaux."""
    return S.audit()

# ===========================================================================
# FRONTEND STATIQUE
# ===========================================================================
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
