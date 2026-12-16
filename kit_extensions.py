#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""EXTENSIONS : rencontres par région (liées aux IDs), politique automatique (royaumes, blasons,
péages), export VTT Foundry/Roll20."""
import random, json, os, argparse, heapq
import generateur_geomorphes as G
from PIL import Image, ImageDraw
MARGE_SCHEMA=G.MARGE
GEN={"PL":[(4,"Caravane de marchands","sur la route",["T101","T103"]),(3,"Meute de loups","",["T002"]),(3,"Paysan en détresse","chariot brisé",["T014"]),(2,"Patrouille du royaume","taxe",[]),(2,"Ermite prophète","",["T002"])],
 "FO":[(4,"Harde de sangliers","",[]),(3,"Chasse elfique","",[]),(2,"Camp de charbonniers","",[]),(2,"Araignées géantes","",[]),(1,"Cromlech féerique","",[])],
 "DE":[(4,"Tempête de sable","",[]),(3,"Nomades voilés","",[]),(2,"Wyverne assoiffée","",[]),(2,"Mirage de l'oasis","",["T017"]),(1,"Ruine enfouie","",[])],
 "MO":[(4,"Éboulement","",[]),(3,"Contrebandiers au col","",["T402"]),(2,"Ogre péagiste","",["T404"]),(2,"Chèvres","",[]),(1,"Aigle","",[])],
 "MA":[(4,"Sangsues géantes","",[]),(3,"Feux follets","",["T507"]),(2,"Noyés-revenants","",["T506"]),(2,"Sorcière des roseaux","",["T511"]),(1,"La cabane parle","",["T513"])],
 "EA":[(4,"Grain soudain","",[]),(3,"Pirates : abordage (P16-A)","",[]),(2,"Récif : échouement","",["T208"]),(2,"Pêche des ondins","",[]),(1,"Serpent de mer","",[])],
 "TU":[(4,"Loups blancs","",[]),(3,"Ours de glace","",[]),(2,"Errant gelé","",[]),(2,"Crevasse masquée","",["T301"]),(1,"Aurore","",[])],
 "JU":[(4,"Panthère","",[]),(3,"Constrictor","",[]),(2,"Explorateurs perdus","",[]),(2,"Sables mouvants","",[]),(1,"Gardien de la pyramide","",["T609"])],
 "UD":[(4,"Patrouille drow","",[]),(3,"Gaz des cristaux","",[]),(2,"Caravane duergar","",[]),(2,"Horreur crochue","",[]),(1,"La grotte descend","",["T1016"])],
 "DN":[(4,"Morts qui se relèvent","",["T1013"]),(3,"Piège fosse/piques","",[]),(2,"Sectateurs","",["T1015"]),(2,"La rivière monte","",["T1011"]),(1,"Porte verrouillée","",["T1004"])],
 "VI":[(4,"Pickpocket","",[]),(3,"Guet : couvre-feu","",[]),(2,"Incendie","",[]),(2,"Rumeur au puits","",["T703"]),(1,"Duel","",["T809"])],
 "CD":[(4,"Sable sur terrasses","",[]),(3,"Chameau empoisonné","",["T906"]),(2,"Voleurs d'eau","",["T911"]),(2,"Espion voilé","",[]),(1,"Porte close","",["T905"])]}
def construire_d20(entries):
    tot=sum(p for p,_,_,_ in entries) or 1; out=[]; cur=1
    for p,n,d,tu in entries:
        hi=min(20,cur+max(1,round(20*p/tot))-1); out.append((cur,hi,n,d,tu)); cur=hi+1
        if cur>20: break
    if out and out[-1][1]<20:
        lo,_,n,d,tu=out[-1]; out[-1]=(lo,20,n,d,tu)
    return out
def tables_rencontres(grid):
    present={}
    for row in grid:
        for t,k,e in row: present.setdefault(t["fam"],set()).add(t["id"])
    return {fam:construire_d20(GEN.get(fam,[])) for fam in present}
def tirer_rencontre(tables,fam,tid,rng):
    tab=tables.get(fam,[])
    if not tab: return None
    pool=[((hi-lo+1)*(2 if tid in tu else 1),(lo,hi,n,d,tu)) for lo,hi,n,d,tu in tab]
    tot=sum(w for w,_ in pool); r=rng.randrange(tot)
    for w,e in pool:
        if r<w: return e
        r-=w
    return tab[-1]
ROYAUMES=[("Valbois","chene",(46,125,79)),("Cendrelune","croissant",(58,110,165)),("Zephir","soleil",(201,162,39)),("Nord","loup",(120,130,140)),("Canopee","dragon",(63,127,127)),("VillesLibres","tour",(138,109,59))]
COUT={"EA":4,"MO":2,"MA":2,"TU":2}
def calcul_politique(grid,seed,n=3):
    rng=random.Random((seed or 0)+1); h=len(grid); w=len(grid[0])
    caps=[(x,y) for y in range(h) for x in range(w) if grid[y][x][0]["fam"] in ("VI","CD")]
    if len(caps)<n: caps=[(x,y) for y in range(h) for x in range(w)]
    caps=rng.sample(caps,min(n,len(caps))); realm=[[None]*w for _ in range(h)]
    pq=[(0,i,x,y) for i,(x,y) in enumerate(caps)]; heapq.heapify(pq)
    while pq:
        c,i,x,y=heapq.heappop(pq)
        if realm[y][x] is not None: continue
        realm[y][x]=i
        for dx,dy in ((1,0),(-1,0),(0,1),(0,-1)):
            nx,ny=x+dx,y+dy
            if 0<=nx<w and 0<=ny<h and realm[ny][nx] is None:
                heapq.heappush(pq,(c+COUT.get(grid[ny][nx][0]["fam"],1),i,nx,ny))
    return {"caps":caps,"realm":realm}
def bords_politique(grid,pol):
    bords=[]; peages=[]; h=len(grid); w=len(grid[0])
    for y in range(h):
        for x in range(w):
            r=pol["realm"][y][x]
            for dx,dy,ei in ((1,0,1),(0,1,2)):
                nx,ny=x+dx,y+dy
                if nx>=w or ny>=h: continue
                r2=pol["realm"][ny][nx]
                if r2==r: continue
                bords.append((x,y,dx,dy,r,r2))
                if grid[y][x][2][ei][1] in ("r","c","k"): peages.append((x,y,dx,dy,r,r2))
    return bords,peages
def _pointille(d,p0,p1,coul):
    import math
    (x0,y0),(x1,y1)=p0,p1; L=math.hypot(x1-x0,y1-y0)
    for i in range(int(L//11)+1):
        t0=i*11/L; t1=min(L,i*11+6)/L
        d.line([(x0+(x1-x0)*t0,y0+(y1-y0)*t0),(x0+(x1-x0)*t1,y0+(y1-y0)*t1)],fill=coul,width=3)
def _ecu(d,cx,cy,s,coul,embleme):
    d.polygon([(cx-s/2,cy-s/2),(cx+s/2,cy-s/2),(cx+s/2,cy+s*.1),(cx,cy+s/2),(cx-s/2,cy+s*.1)],fill=coul,outline=(30,30,30),width=2)
    w=(250,250,240)
    if embleme=="croissant": d.ellipse([cx-s*.22,cy-s*.22,cx+s*.14,cy+s*.14],fill=w); d.ellipse([cx-s*.10,cy-s*.22,cx+s*.26,cy+s*.14],fill=coul)
    elif embleme=="soleil":
        d.ellipse([cx-s*.16,cy-s*.16,cx+s*.16,cy+s*.16],fill=(250,220,90))
        for a in range(8):
            import math; ax,ay=math.cos(a*.785),math.sin(a*.785); d.line([(cx+ax*s*.18,cy+ay*s*.18),(cx+ax*s*.30,cy+ay*s*.30)],fill=(250,220,90),width=2)
    elif embleme=="chene": d.ellipse([cx-s*.20,cy-s*.25,cx+s*.20,cy+s*.10],fill=(60,120,60)); d.rectangle([cx-s*.05,cy+s*.05,cx+s*.05,cy+s*.28],fill=(110,70,40))
    elif embleme=="tour":
        d.rectangle([cx-s*.12,cy-s*.15,cx+s*.12,cy+s*.25],fill=(220,220,220))
        for i in (-1,0,1): d.rectangle([cx+i*s*.10-s*.04,cy-s*.28,cx+i*s*.10+s*.04,cy-s*.15],fill=(220,220,220))
    elif embleme=="loup":
        d.ellipse([cx-s*.18,cy-s*.10,cx+s*.18,cy+s*.22],fill=(90,90,95))
        d.polygon([(cx-s*.16,cy-s*.06),(cx-s*.06,cy-s*.30),(cx-s*.02,cy-s*.06)],fill=(90,90,95)); d.polygon([(cx+s*.02,cy-s*.06),(cx+s*.10,cy-s*.30),(cx+s*.18,cy-s*.06)],fill=(90,90,95))
    elif embleme=="dragon": d.line([(cx-s*.25,cy+s*.2),(cx-s*.05,cy-s*.15),(cx+s*.10,cy+s*.10),(cx+s*.25,cy-s*.2)],fill=(60,160,90),width=3)
def overlay_politique(img,grid,pol,bords,peages,cell,marge):
    d=ImageDraw.Draw(img)
    for x,y,dx,dy,r,r2 in bords:
        X0=marge+x*cell; Y0=marge+y*cell
        if dx: _pointille(d,(X0+cell,Y0),(X0+cell,Y0+cell),ROYAUMES[r][2])
        else: _pointille(d,(X0,Y0+cell),(X0+cell,Y0+cell),ROYAUMES[r][2])
    for x,y,dx,dy,r,r2 in peages:
        X0=marge+x*cell; Y0=marge+y*cell; px,py=(X0+cell,Y0+cell//2) if dx else (X0+cell//2,Y0+cell)
        d.rectangle([px-2,py-10,px+2,py+6],fill=(90,60,30)); d.polygon([(px+2,py-10),(px+12,py-7),(px+2,py-4)],fill=ROYAUMES[r2][2])
    for i,(cx,cy) in enumerate(pol["caps"]):
        nom,emb,coul=ROYAUMES[i%len(ROYAUMES)]; _ecu(d,marge+cx*cell+cell//2,marge+cy*cell+cell//2,cell*.55,coul,emb)
    return img
def export_vtt(grid,seed,png,out_base,cell,pol=None,bords=None,peages=None,tables=None):
    w=len(grid[0]); h=len(grid)
    tuiles=[[{"id":t["id"],"rot":k,"fam":t["fam"],"realm":(ROYAUMES[pol["realm"][y][x]][0] if pol else None)} for x,(t,k,e) in enumerate(row)] for y,row in enumerate(grid)]
    rolltables=[{"name":"Rencontres — %s"%G.TERRAINS.get(f,f),"formula":"1d20",
      "results":[{"type":0,"text":"%s%s"%(n,(" — "+d) if d else ""),"range":[lo,hi],"weight":1,"flags":{"geomorphes":{"tuiles":tu}}} for lo,hi,n,d,tu in tab]} for f,tab in (tables or {}).items()]
    foundry={"scene":{"name":"Carte %s"%seed,"img":os.path.basename(png),"width":w*cell+2*MARGE_SCHEMA,"height":h*cell+2*MARGE_SCHEMA,"grid":{"size":cell,"type":1},"padding":0,
      "flags":{"geomorphes":{"tuiles":tuiles,"bords":bords or [],"peages":peages or []}}},"rolltables":rolltables}
    md_tab="\n".join("### %s\n"%G.TERRAINS.get(f,f)+"\n".join("- %d–%d %s"%(lo,hi,n) for lo,hi,n,_,_ in tab) for f,tab in (tables or {}).items())
    roll20={"page":{"name":"Carte %s"%seed,"width":round(w*cell/70.0,2),"height":round(h*cell/70.0,2),"grid_type":"square","grid_size":cell/70.0*.5,"scale":1},
      "handouts":[{"name":"Tables de rencontres","content":md_tab},{"name":"Royaumes & péages","content":json.dumps({"royaumes":[r[0] for r in ROYAUMES],"peages":peages or []},ensure_ascii=False)}]}
    json.dump(foundry,open(out_base+".foundry.json","w",encoding="utf-8"),ensure_ascii=False,indent=1)
    json.dump(roll20,open(out_base+".roll20.json","w",encoding="utf-8"),ensure_ascii=False,indent=1)
def append_markdown(md,tables,pol,bords,peages):
    L=["","## Tables de rencontres (d20)",""]
    for fam,tab in tables.items():
        L+=["### %s"%G.TERRAINS.get(fam,fam),"","| d20 | Rencontre | Tuiles |","|---|---|---|"]
        for lo,hi,n,d,tu in tab: L.append("| %s | %s%s | %s |"%(lo if lo==hi else "%d–%d"%(lo,hi),n,(" — "+d) if d else "",", ".join(tu) or "—"))
    if pol:
        L+=["","## Politique","","| # | Royaume | Capitale | Blason |","|---|---|---|---|"]
        for i,(cx,cy) in enumerate(pol["caps"]):
            nom,emb,_=ROYAUMES[i%len(ROYAUMES)]; L.append("| %d | %s | (%d,%d) | %s |"%(i+1,nom,cx,cy,emb))
        L+=["","### Péages","","| x | y | axe | royaumes |","|---|---|---|---|"]
        for x,y,dx,dy,r,r2 in peages: L.append("| %d | %d | %s | %s ↔ %s |"%(x,y,"E" if dx else "S",ROYAUMES[r][0],ROYAUMES[r2][0]))
    open(md,"a",encoding="utf-8").write("\n".join(L))
if __name__=="__main__":
    ap=argparse.ArgumentParser(); ap.add_argument("--w",type=int,default=10); ap.add_argument("--h",type=int,default=8)
    ap.add_argument("--seed",type=int,default=None); ap.add_argument("--mode",choices=["schema","images"],default="schema")
    ap.add_argument("--sheets-dir",default=None); ap.add_argument("--cell",type=int,default=72); ap.add_argument("--familles",default=None)
    ap.add_argument("--politique",action="store_true"); ap.add_argument("--royaumes",type=int,default=3)
    ap.add_argument("--rencontres",action="store_true"); ap.add_argument("--vtt",action="store_true"); ap.add_argument("--out",default="carte.png")
    a=ap.parse_args(); seed=a.seed if a.seed is not None else random.randrange(10**6)
    grid=G.generer(a.w,a.h,seed=seed,familles=a.familles.split(",") if a.familles else None)
    img=(G.rendu_images(grid,cell=a.cell,sheets_dir=a.sheets_dir) if a.mode=="images" else G.rendu_schema(grid,cell=a.cell))
    marge=0 if a.mode=="images" else MARGE_SCHEMA; pol=bords=peages=None
    if a.politique:
        pol=calcul_politique(grid,seed,a.royaumes); bords,peages=bords_politique(grid,pol); overlay_politique(img,grid,pol,bords,peages,a.cell,marge)
    tables=tables_rencontres(grid) if (a.rencontres or a.vtt) else {}
    img.save(a.out); md=os.path.splitext(a.out)[0]+".md"; G.export_markdown(grid,seed,a.out,md); append_markdown(md,tables or {},pol,bords or [],peages or [])
    if a.vtt: export_vtt(grid,seed,a.out,os.path.splitext(a.out)[0],a.cell,pol,bords,peages,tables)
    print("seed=%s PNG=%s MD=%s%s"%(seed,a.out,md," +VTT" if a.vtt else ""))
