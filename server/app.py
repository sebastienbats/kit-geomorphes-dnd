#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""API FastAPI du Kit Géomorphes Web."""
import json, random
from pathlib import Path
from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import FileResponse, StreamingResponse, JSONResponse
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from . import service as S
app=FastAPI(title="Kit Géomorphes Web",version="1.0")
app.add_middleware(CORSMiddleware,allow_origins=["*"],allow_methods=["*"],allow_headers=["*"])
class WorldIn(BaseModel): seed:int|None=None; w:int=11; h:int=8; royaumes:int=4; ans:int=8
class VoyageIn(BaseModel): dep:list[int]; arr:list[int]
def B(wid): return S.DATA/"worlds"/wid
@app.get("/api/worlds")
def worlds():
    c=S.db(); out=[{"id":r[0],"name":r[1],"seed":r[2],"params":json.loads(r[3]),"created":r[4]} for r in c.execute("SELECT * FROM worlds ORDER BY created DESC")]
    return out
@app.post("/api/worlds")
def create(w:WorldIn):
    wid=random.randbytes(5).hex(); seed=w.seed if w.seed is not None else random.randrange(10**6)
    jid=S.submit(S.build,wid,seed,w.w,w.h,w.royaumes,w.ans,S.JOBS.setdefault(jid0:="x",S.Job()) if False else S.JOBS.__class__() and None or None)
    return {"world_id":wid,"seed":seed,"job_id":jid}
@app.get("/api/jobs/{jid}")
def job(jid:str):
    j=S.JOBS.get(jid)
    if not j: raise HTTPException(404)
    return {"status":j.status,"stage":j.stage,"pct":j.pct}
@app.get("/api/worlds/{wid}/meta")
def meta(wid:str): return JSONResponse(json.load(open(B(wid)/"meta.json")))
@app.get("/api/worlds/{wid}/data/{key}")
def data(wid:str,key:str):
    if key not in ("grid","monde","etats","fiches","ev","tables","quetes","bords"): raise HTTPException(400)
    return JSONResponse(json.load(open(B(wid)/f"{key}.json")))
@app.get("/api/worlds/{wid}/map.png")
def map_png(wid:str,an:int=0):
    p=B(wid)/("frames"/("an%02d.png"%an) if an else "map.png")
    if not p.exists(): raise HTTPException(404)
    return FileResponse(p)
@app.get("/api/worlds/{wid}/dyn.gif")
def gif(wid:str): return FileResponse(B(wid)/"dyn.gif")
@app.get("/api/worlds/{wid}/interieur/{x}/{y}")
def interieur(wid:str,x:int,y:int,sat:float=1.0):
    buf,prof=S.interieur_bytes(wid,x,y,sat)
    return StreamingResponse(buf,media_type="image/png",headers={"X-Profil":prof})
@app.get("/api/worlds/{wid}/tables/local")
def tlocal(wid:str,x:int=Query(...),y:int=Query(...)):
    W=S.load(wid); tab,sits=R_tab(W,x,y)
    return {"tab":tab,"sits":sits}
def R_tab(W,x,y):
    import rencontres_dyn as R; return R.table_locale(W["grid"],W["P"],x,y)
@app.get("/api/worlds/{wid}/bataille")
def bataille(wid:str,tid:str):
    import batailles_2 as B2; cle,mod=B2.panneau_urbain(tid)
    return {"panneau":cle,"modifs":mod}
@app.post("/api/worlds/{wid}/voyage")
def voy(wid:str,v:VoyageIn): return S.voyage(wid,v.dep,v.arr)
@app.post("/api/worlds/{wid}/atlas")
def atlas(wid:str): return {"job_id":S.submit(S.atlas_pdf,wid)}
@app.get("/api/worlds/{wid}/atlas.pdf")
def atlas_get(wid:str):
    p=B(wid)/"atlas.pdf"
    if not p.exists(): raise HTTPException(404,"atlas non généré")
    return FileResponse(p)
@app.post("/api/worlds/{wid}/foundry")
def foundry(wid:str): return {"job_id":S.submit(S.foundry_zip,wid)}
@app.get("/api/worlds/{wid}/foundry.zip")
def foundry_get(wid:str):
    p=B(wid)/"foundry.zip"
    if not p.exists(): raise HTTPException(404)
    return FileResponse(p)
@app.get("/api/worlds/{wid}/md.zip")
def mdz(wid:str):
    p=B(wid)/"world_md.zip"
    if not p.exists(): S.md_zip(wid)
    return FileResponse(B(wid)/"world_md.zip")
@app.get("/api/worlds/{wid}/vtt/{kind}")
def vtt(wid:str,kind:str):
    p=B(wid)/("vtt.foundry.json" if kind=="foundry" else "vtt.roll20.json")
    if not p.exists(): raise HTTPException(404)
    return FileResponse(p)
@app.get("/api/heraldique/sheet")
def sheet(n:int=8,seed:int=0): return StreamingResponse(S.heraldry_sheet(n,seed),media_type="image/png")
@app.get("/api/audit")
def audit():
    ok,rep=S.I.verifier(); return {"ok":ok,"report":rep}
