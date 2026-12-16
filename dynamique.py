#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""MODE DYNAMIQUE — la chronique modifie la carte : péages détruits, routes déviées (A*),
embargos, nouvelles routes, raids. Exports PNG/an + GIF + MD.
Correctif : bloc if/elif/else pour (col,wid) dans frame()."""
import random, os, argparse, heapq
import kit_extensions as K
import heraldique as H
import chronique as C
from PIL import Image, ImageDraw
COUT={"EA":9,"MO":3,"MA":3,"TU":2,"JU":2}
def astar(grid,dep,arr,bloques):
    w=len(grid[0]); h=len(grid); g={dep:0}; pq=[(0,dep)]; came={}
    while pq:
        c,u=heapq.heappop(pq)
        if u==arr:
            p=[]
            while u in came: p.append(u); u=came[u]
            p.append(dep); return p[::-1]
        x,y=u
        for dx,dy in ((1,0),(-1,0),(0,1),(0,-1)):
            nx,ny=x+dx,y+dy
            if not(0<=nx<w and 0<=ny<h) or (nx,ny) in bloques: continue
            nc=c+COUT.get(grid[ny][nx][0]["fam"],1)
            if nc<g.get((nx,ny),1e9): g[(nx,ny)]=nc; came[(nx,ny)]=u; heapq.heappush(pq,(nc,(nx,ny)))
    return None
def construire_monde(grid,pol,bords,seed,n):
    rng=random.Random(seed+3); caps=pol["caps"]; realm=pol["realm"]; rel={}
    for x,y,dx,dy,r1,r2 in bords:
        k=(min(r1,r2),max(r1,r2)); rel.setdefault(k,{"front":0})["front"]+=1
    monde={"grid":grid,"pol":pol,"caps":caps,"realm":realm,"rel":rel,"bloques":set(),"routes":[],"peages":[],"rng":rng}
    for k in rel:
        pts=astar(grid,caps[k[0]],caps[k[1]],set())
        if pts: monde["routes"].append({"a":k[0],"b":k[1],"pts":pts,"etat":"route","danger":False})
    for ri,r in enumerate(monde["routes"]):
        for i in range(len(r["pts"])-1):
            a,b=r["pts"][i],r["pts"][i+1]
            if realm[a[1]][a[0]]!=realm[b[1]][b[0]]:
                monde["peages"].append({"x":b[0],"y":b[1],"route":ri,"pair":tuple(sorted((r["a"],r["b"]))),"nom":H.nom_compose(rng,H.LEX_A,["pertuis","pont","pas","col","gué"]),"etat":"actif"})
    return monde
def commerce(monde,k):
    return sum(1 for p in monde["peages"] if p["pair"]==k and p["etat"] in ("actif","franc") and monde["routes"][p["route"]]["etat"]=="route")
def score(monde,k): return 2*commerce(monde,k)-max(0,monde["rel"][k]["front"]-2*commerce(monde,k))
def detruire_peage(monde,p,ev,an,txt):
    p["etat"]="detruit"; monde["bloques"].add((p["x"],p["y"]))
    r=monde["routes"][p["route"]]; np=astar(monde["grid"],r["pts"][0],r["pts"][-1],monde["bloques"])
    if np: r["pts"]=np; r["etat"]="route"; suite="route déviée"
    else: r["etat"]="detruite"; suite="route coupée"
    ev.append((an,"%s ; péage de %s détruit — %s."%(txt,p["nom"],suite),"guerre",p["pair"],(p["x"],p["y"])))
def nouvelle_route(monde,k,ev,an,txt):
    pts=astar(monde["grid"],monde["caps"][k[0]],monde["caps"][k[1]],monde["bloques"])
    if not pts: return
    monde["routes"].append({"a":k[0],"b":k[1],"pts":pts,"etat":"route","danger":False}); ri=len(monde["routes"])-1
    for i in range(len(pts)-1):
        a,b=pts[i],pts[i+1]
        if monde["realm"][a[1]][a[0]]!=monde["realm"][b[1]][b[0]]:
            monde["peages"].append({"x":b[0],"y":b[1],"route":ri,"pair":k,"nom":H.nom_compose(monde["rng"],H.LEX_A,["pertuis","pont","pas","col","gué"]),"etat":"actif"})
    ev.append((an,"%s — nouvelle route tracée."%txt,"pacte",k,(pts[-1][0],pts[-1][1])))
def reparer(monde,p,ev,an,txt):
    p["etat"]="actif"; monde["bloques"].discard((p["x"],p["y"]))
    r=monde["routes"][p["route"]]; r["etat"]="route"; r["danger"]=False
    ev.append((an,"%s ; péage de %s réparé."%(txt,p["nom"]),"paix",p["pair"],(p["x"],p["y"])))
def pas_annee(monde,etats,an,ev):
    rng=monde["rng"]
    for k in list(monde["rel"]):
        s=score(monde,k); e=etats[k]; r=rng.random()
        pk=[p for p in monde["peages"] if p["pair"]==k]
        act=[p for p in pk if p["etat"]=="actif"]; det=[p for p in pk if p["etat"]=="detruit"]
        if e=="guerre":
            if act and r<.45: detruire_peage(monde,rng.choice(act),ev,an,"Sac du péage")
            elif r<.65 and pk: ev.append((an,"Bataille aux marches.","bataille",k,(rng.choice(pk)["x"],rng.choice(pk)["y"])))
            elif r<.85: etats[k]="froide"; ev.append((an,"Trêve convenue.","treve",k,monde["caps"][k[0]]))
        elif e=="hostile":
            if r<.25+.04*max(0,-s): etats[k]="guerre"; ev.append((an,"Guerre déclarée.","guerre",k,monde["caps"][k[1]]))
            elif act and r<.5:
                p=rng.choice(act); p["etat"]="ferme"; monde["routes"][p["route"]]["etat"]="piste"; monde["routes"][p["route"]]["danger"]=True
                ev.append((an,"Embargo : péage de %s fermé."%p["nom"],"embargo",k,(p["x"],p["y"])))
        elif e=="froide":
            if act and r<.2:
                p=rng.choice(act); p["etat"]="franc"; ev.append((an,"Révolte : péage de %s franc."%p["nom"],"revolte",k,(p["x"],p["y"])))
            elif s>0 and r<.4: etats[k]="cordiale"; ev.append((an,"Caravanes échangées.","ouverture",k,monde["caps"][k[0]]))
        elif e=="cordiale":
            if s>=2 and r<.3: etats[k]="alliee"; nouvelle_route(monde,k,ev,an,"Pacte de routes")
            elif det and r<.3: reparer(monde,det[0],ev,an,"Accord marchand")
        elif e=="alliee":
            if r<.15: ev.append((an,"Mariage princier.","mariage",k,monde["caps"][k[1]]))
            elif s<0 and r<.3: etats[k]="froide"; ev.append((an,"Querelle ; pacte vacille.","querelle",k,monde["caps"][k[0]]))
        rd=[rt for rt in monde["routes"] if tuple(sorted((rt["a"],rt["b"])))==k and rt["danger"]]
        if rd and r<.9: ev.append((an,"Raid sur axe dangereux.","raid",k,rd[0]["pts"][len(rd[0]["pts"])//2]))
def frame(monde,base,marge,cell,an,ev_an,etats):
    img=base.copy(); d=ImageDraw.Draw(img)
    Cc=lambda x,y:(marge+x*cell+cell//2,marge+y*cell+cell//2)
    for r in monde["routes"]:
        # CORRECTIF : bloc explicite au lieu du ternaire bogué
        if r["etat"]=="detruite":
            col,wid=(120,120,120),2
        elif r["etat"]=="piste":
            col,wid=(160,110,60),2
        else:
            col,wid=(122,74,31),5
        pts=[Cc(x,y) for x,y in r["pts"]]
        for i in range(len(pts)-1):
            if r["etat"]=="piste" and i%2: continue
            d.line([pts[i],pts[i+1]],fill=col,width=wid)
        if r["danger"]:
            mx,my=pts[len(pts)//2]; d.ellipse([mx-4,my-4,mx+4,my+4],fill=(200,30,30))
    for p in monde["peages"]:
        px,py=Cc(p["x"],p["y"])
        if p["etat"]=="detruit":
            d.rectangle([px-3,py-2,px+3,py+5],fill=(30,30,30))
            d.arc([px-6,py-12,px+2,py-4],0,180,fill=(90,90,90),width=2)
        elif p["etat"]=="ferme":
            d.rectangle([px-2,py-9,px+2,py+5],fill=(90,60,30))
            d.line([(px-6,py-4),(px+6,py-4)],fill=(170,30,40),width=3)
        else:
            d.rectangle([px-2,py-9,px+2,py+5],fill=(90,60,30))
            d.polygon([(px+2,py-9),(px+11,py-6),(px+2,py-3)],
                      fill=(240,240,235) if p["etat"]=="franc" else (170,30,40))
    for an_,txt,typ,k,xy in ev_an:
        px,py=Cc(*xy)
        if typ in ("guerre","bataille"):
            d.line([(px-8,py-8),(px+8,py+8)],fill=(170,30,40),width=3)
            d.line([(px+8,py-8),(px-8,py+8)],fill=(170,30,40),width=3)
        elif typ=="pacte":
            d.ellipse([px-9,py-6,px+1,py+6],outline=(46,125,79),width=3)
            d.ellipse([px-1,py-6,px+9,py+6],outline=(46,125,79),width=3)
    d.text((marge+4,4),"An %d"%an,fill=(30,30,30)); return img
if __name__=="__main__":
    ap=argparse.ArgumentParser()
    ap.add_argument("--seed",type=int,default=None); ap.add_argument("--ans",type=int,default=12)
    ap.add_argument("--w",type=int,default=11); ap.add_argument("--h",type=int,default=8)
    ap.add_argument("--royaumes",type=int,default=4); ap.add_argument("--cell",type=int,default=72)
    ap.add_argument("--mode",choices=["schema","images"],default="schema"); ap.add_argument("--sheets-dir",default=None)
    ap.add_argument("--out",default="dyn")
    a=ap.parse_args(); seed=a.seed if a.seed is not None else random.randrange(10**6)
    royaumes,fiches=H.royaumes_pour_politique(seed,a.royaumes); K.ROYAUMES=royaumes; K._ecu=H.dessine_ecu
    grid=K.G.generer(a.w,a.h,seed=seed)
    base=(K.G.rendu_images(grid,cell=a.cell,sheets_dir=a.sheets_dir) if a.mode=="images" else K.G.rendu_schema(grid,cell=a.cell))
    marge=0 if a.mode=="images" else K.MARGE_SCHEMA
    pol=K.calcul_politique(grid,seed,min(a.royaumes,len(royaumes))); bords,_=K.bords_politique(grid,pol)
    monde=construire_monde(grid,pol,bords,seed,a.royaumes)
    etats={k:C.etat_initial(score(monde,k),monde["rng"]) for k in monde["rel"]}
    frames=[]; md=["# Chronique dynamique (seed %d)\n"%seed]
    for an in range(1,a.ans+1):
        ev=[]; pas_annee(monde,etats,an,ev)
        img=frame(monde,base,marge,a.cell,an,ev,etats); K.overlay_politique(img,grid,pol,bords,[],a.cell,marge)
        frames.append(img); md.append("\n## An %d\n"%an+("\n".join("- %s"%t for _,t,_,_,_ in ev) or "- Calme."))
    os.makedirs(a.out,exist_ok=True)
    for i,f in enumerate(frames): f.save(os.path.join(a.out,"an%02d.png"%(i+1)))
    frames[0].save(os.path.join(a.out,"dyn.gif"),save_all=True,append_images=frames[1:],duration=700,loop=0)
    md.append("\n## État final du réseau\n\n| Paire | Actifs | Détruits | Fermés | Score |\n|---|---|---|---|---|")
    for k in monde["rel"]:
        pk=[p for p in monde["peages"] if p["pair"]==k]
        md.append("| %s ↔ %s | %d | %d | %d | %+d |"%(fiches[k[0]]["nom"],fiches[k[1]]["nom"],sum(p["etat"] in ("actif","franc") for p in pk),sum(p["etat"]=="detruit" for p in pk),sum(p["etat"]=="ferme" for p in pk),score(monde,k)))
    open(os.path.join(a.out,"dyn.md"),"w",encoding="utf-8").write("\n".join(md))
    print("seed=%s %d ans → %s/"%(seed,a.ans,a.out))
