#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Couche service : construit/charge les mondes du kit, gère jobs & artefacts disque."""
import os, json, random, sqlite3, shutil, io, sys, time, uuid
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
ROOT=Path(__file__).resolve().parents[1]; sys.path.insert(0,str(ROOT))
import generateur_geomorphes as G, kit_extensions as K, heraldique as H, chronique as C
import dynamique as D, rencontres_dyn as R, quetes as Q, interieur as I
import atlas_pdf as A, foundry_native as FN, batailles_2 as B2
DATA=ROOT/"data"; (DATA/"worlds").mkdir(parents=True,exist_ok=True)
DB=DATA/"kit.db"; EX=ThreadPoolExecutor(max_workers=1)
JOBS={}; WORLDS={}; CAT={t["id"]:t for t in G.CATALOGUE}
def db():
    c=sqlite3.connect(DB); c.execute("CREATE TABLE IF NOT EXISTS worlds(id TEXT PRIMARY KEY,name TEXT,seed INT,params TEXT,created REAL)"); return c
class Job:
    def __init__(s): s.status="running"; s.stage="file"; s.pct=0
def _png(img,path): img.save(path)
def build(wid,seed,w,h,royaumes,ans,job):
    b=DATA/"worlds"/wid; b.mkdir(parents=True,exist_ok=True)
    job.stage="génération des tuiles"; job.pct=5
    grid=G.generer(w,h,seed=seed)
    job.stage="politique & blasons"; job.pct=15
    royaumes_l,fiches=H.royaumes_pour_politique(seed,royaumes); K.ROYAUMES=royaumes_l; K._ecu=H.dessine_ecu
    pol=K.calcul_politique(grid,seed,min(royaumes,len(royaumes))); bords,peages=K.bords_politique(grid,pol)
    job.stage="réseau routier & chronique dynamique"; job.pct=25
    monde=D.construire_monde(grid,pol,bords,seed,royaumes)
    etats={k:C.etat_initial(D.score(monde,k),monde["rng"]) for k in monde["rel"]}; ev=[]
    base=G.rendu_schema(grid,cell=72); frames=[]
    for an in range(1,ans+1):
        e=[]; D.pas_annee(monde,etats,an,e); ev+=e
        img=D.frame(monde,base,K.MARGE_SCHEMA,72,an,e,etats); K.overlay_politique(img,grid,pol,bords,[],72,K.MARGE_SCHEMA)
        frames.append(img); job.stage=f"an {an}/{ans}"; job.pct=25+int(50*an/ans)
    (b/"frames").mkdir(exist_ok=True)
    for i,f in enumerate(frames): f.save(b/"frames"/("an%02d.png"%(i+1)))
    frames[0].save(b/"dyn.gif",save_all=True,append_images=frames[1:],duration=700,loop=0)
    final=frames[-1]; K.overlay_politique(final,grid,pol,bords,peages,72,K.MARGE_SCHEMA); final.save(b/"map.png")
    job.stage="tables, quêtes, exports"; job.pct=80
    P=R.precompute(monde,etats); tables,fam_sit=R.tables_regionales_dyn(grid,P)
    rng=random.Random(seed+4242); qu=Q.generer_quetes(monde,etats,ev,fiches,rng,6)
    rel=C.calcul_relations(bords,peages,random.Random(seed+5))
    json.dump([[ [t["id"],k] for t,k,e in row] for row in grid],open(b/"grid.json","w"))
    json.dump({"realm":monde["realm"],"caps":monde["caps"],"routes":monde["routes"],"peages":monde["peages"],"rel":monde["rel"]},open(b/"monde.json","w"))
    json.dump({"%d,%d"%k:v for k,v in etats.items()},open(b/"etats.json","w"))
    json.dump(fiches,open(b/"fiches.json","w")); json.dump(ev,open(b/"ev.json","w"))
    json.dump({"tables":tables,"fam_sit":{k:sorted(v) for k,v in fam_sit.items()}},open(b/"tables.json","w"))
    json.dump(qu,open(b/"quetes.json","w")); json.dump(bords,open(b/"bords.json","w"))
    json.dump({"seed":seed,"w":w,"h":h,"royaumes":royaumes,"ans":ans,"created":time.time()},open(b/"meta.json","w"))
    md=b/"world.md"; G.export_markdown(grid,seed,"map.png",str(md))
    K.append_markdown(str(md),tables,pol,bords,peages); C.append_chronique(str(md),fiches,rel,etats,ev); Q.export_md(str(md),qu)
    K.export_vtt(grid,seed,str(b/"map.png"),str(b/"vtt"),72,pol,bords,peages,tables)
    job.status="done"; job.pct=100; job.stage="terminé"
    c=db(); c.execute("INSERT OR REPLACE INTO worlds VALUES(?,?,?,?,?)",(wid,"Monde %d"%seed,seed,json.dumps([w,h,royaumes,ans]),time.time())); c.commit()
    WORLDS.pop(wid,None); return wid
def load(wid):
    if wid in WORLDS: return WORLDS[wid]
    b=DATA/"worlds"/wid; meta=json.load(open(b/"meta.json")); seed=meta["seed"]
    grid=[[ (CAT[i],k,G.rot_edges(CAT[i]["edges"],k)) for i,k in row] for row in json.load(open(b/"grid.json"))]
    m=json.load(open(b/"monde.json")); monde={"grid":grid,"realm":m["realm"],"caps":[tuple(c) for c in m["caps"]],
        "routes":m["routes"],"peages":m["peages"],"rel":{tuple(int(z) for z in k.split(",")):v for k,v in m["rel"].items()}}
    etats={tuple(int(z) for z in k.split(",")):v for k,v in json.load(open(b/"etats.json")).items()}
    T=json.load(open(b/"tables.json")); W={"meta":meta,"seed":seed,"grid":grid,"monde":monde,"etats":etats,
        "fiches":json.load(open(b/"fiches.json")),"ev":json.load(open(b/"ev.json")),"tables":T["tables"],
        "fam_sit":T["fam_sit"],"quetes":json.load(open(b/"quetes.json")),"bords":json.load(open(b/"bords.json")),
        "pol":{"caps":[tuple(c) for c in m["caps"]],"realm":m["realm"]},"bundle":b}
    W["P"]=R.precompute(monde,etats); WORLDS[wid]=W; return W
def voyage(wid,dep,arr):
    W=load(wid); rng=random.Random(W["seed"]+777)
    ch,jr=R.voyage(W["monde"],W["P"],W["tables"],tuple(dep),tuple(arr),rng)
    return {"chemin":ch,"journal":jr}
def interieur_bytes(wid,x,y,sat):
    W=load(wid); t=W["grid"][y][x][0]; prof,gi=I.ouvrir_interieur(t,W["seed"]+x*31+y*17)
    img=I.rendu_interieur(gi,cell=140,sat=sat); buf=io.BytesIO(); img.save(buf,"PNG"); buf.seek(0); return buf,prof
def atlas_pdf(wid):
    W=load(wid); b=W["bundle"]; rng=random.Random(W["seed"]+5)
    ch,jr=R.voyage(W["monde"],W["P"],W["tables"],W["pol"]["caps"][0],W["pol"]["caps"][-1],rng)
    pages=[A.page_couverture(W["seed"],W["fiches"]),A.page_charte()]
    pd,idx=A.page_duche(W["grid"],W["pol"],W["monde"]); pages+=[pd,A.page_index(idx)]
    pages.append(A.page_royaume(W["grid"],W["pol"],W["monde"],W["etats"],W["bords"],W["meta"]["ans"]))
    pages.append(A.page_continent(W["fiches"],W["seed"])); pages+=A.page_tables(W["tables"],W["fam_sit"])
    pages.append(A.page_armorial(W["fiches"])); pages+=A.page_chronique(W["ev"])
    pages.append(A.page_voyage(W["monde"],W["P"],W["tables"],ch,jr,W["fiches"]))
    for i,p in enumerate(pages): A.center(p.d,A.Hh-70,"Atlas — seed %d — p.%d/%d"%(W["seed"],i+1,len(pages)),A.F(14),(90,70,40))
    pages[0].img.save(b/"atlas.pdf",save_all=True,append_images=[p.img for p in pages[1:]],resolution=150)
    return b/"atlas.pdf"
def foundry_zip(wid):
    W=load(wid); b=W["bundle"]; out=b/"foundry_module"
    FN.export_foundry_module(str(out),W["seed"],str(b/"map.png"),W["grid"],W["pol"],W["monde"],W["etats"],
        W["fiches"],W["tables"],W["quetes"],W["bords"],W["monde"]["peages"],W["ev"],72)
    zipb=b/"foundry"; shutil.make_archive(str(zipb),"zip",str(out)); return Path(str(zipb)+".zip")
def md_zip(wid):
    b=load(wid)["bundle"]; z=b/"world_md"; shutil.make_archive(str(z),"zip",str(b),"world.md"); return Path(str(z)+".zip")
def heraldry_sheet(n,seed):
    rng=random.Random(seed); ex={r["nom"] for r in H.CANON}; gen=[H.genere_realm(rng,ex) for _ in range(n)]
    img=H.feuille_blasons(list(H.CANON)+gen,None) if False else H.feuille_blasons(list(H.CANON)+gen,_tmp())
    buf=io.BytesIO(); img.save(buf,"PNG"); buf.seek(0); return buf
def _tmp():
    p=DATA/"tmp"; p.mkdir(exist_ok=True); return str(p/"sheet.png")
def submit(fn,*a):
    jid=uuid.uuid4().hex[:8]; JOBS[jid]=Job()
    def run():
        try: fn(*a)
        except Exception as e: JOBS[jid].status="error"; JOBS[jid].stage=str(e)
    EX.submit(run); return jid
