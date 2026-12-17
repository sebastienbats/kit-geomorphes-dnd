#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""RENCONTRES DYNAMIQUES — tables régionales modifiées par la dynamique, tables locales, API voyage, exports MD + rolltables Foundry.
CORRECTIF v1.1 :
  * precompute() : conversion défensive de r["pts"] en tuples pour éviter
    "TypeError: unhashable type: 'list'" lors du set.update() (round-trip JSON)
"""
import random, os, argparse, json
import kit_extensions as K
import dynamique as D
import heraldique as H
import chronique as C

DYN_ENC={
    "axe_dangereux":[(5,"Embuscade de bandits","axe dangereux",[]),(3,"Contrebandiers armés","paient passage",[]),(2,"Charrette renversée","piège ?",[]),(2,"Déserteurs rançonneurs","",[]),(1,"L'axe est observé","on vous suit",[])],
    "guerre":[(4,"Patrouille en armes","bannière",[]),(3,"Pillards sur colonne","",[]),(2,"Corbeaux au loin","",[]),(2,"Héraut : péage de guerre","",[]),(1,"Feu sur l'horizon","",[])],
    "peage_detruit":[(3,"Squatteurs dans la ruine","",[]),(2,"Charognards au péage","",[]),(2,"Le péage fume","",[]),(1,"Trésor enfoui","",[])],
    "embargo":[(3,"Douaniers zélés","amende",[]),(3,"Contrebande de nuit","",[]),(1,"Caravane sans papiers","",[])],
    "peage_franc":[(3,"Marché franc improvisé","",[]),(2,"Bagarre de routiers","",[]),(1,"Rumeur au comptoir","",[])]
}
SIT_TXT={"axe_dangereux":"axe dangereux","guerre":"zone de guerre","peage_detruit":"péage détruit","embargo":"embargo","peage_franc":"péage franc"}

def pipeline(seed,w,h,n,ans):
    royaumes,fiches=H.royaumes_pour_politique(seed,n); K.ROYAUMES=royaumes; K._ecu=H.dessine_ecu
    grid=K.G.generer(w,h,seed=seed); pol=K.calcul_politique(grid,seed,min(n,len(royaumes)))
    bords,_=K.bords_politique(grid,pol); monde=D.construire_monde(grid,pol,bords,seed,n)
    etats={k:C.etat_initial(D.score(monde,k),monde["rng"]) for k in monde["rel"]}; ev=[]
    for an in range(1,ans+1): D.pas_annee(monde,etats,an,ev)
    return grid,pol,monde,etats,fiches,ev

def precompute(monde,etats):
    """Précalcule les cellules dangereuses, de guerre et les péages.
    CORRECTIF v1.1 : conversion défensive des pts en tuples (hashables) pour le set."""
    P={"danger":set(),"guerre_cells":set(),"peages":{(p["x"],p["y"]):p for p in monde["peages"]}}
    for r in monde["routes"]:
        if r["danger"] and r["etat"]!="detruite":
            # CORRECTIF v1.1 : chaque point est converti en tuple si c'est une liste
            pts_tuples = [tuple(p) if isinstance(p, list) else p for p in r["pts"]]
            P["danger"].update(pts_tuples)
    realm=monde["realm"]; h=len(realm); w=len(realm[0])
    for y in range(h):
        for x in range(w):
            for dx,dy in ((1,0),(-1,0),(0,1),(0,-1)):
                nx,ny=x+dx,y+dy
                if 0<=nx<w and 0<=ny<h:
                    r0,r1=realm[y][x],realm[ny][nx]
                    if r0!=r1 and etats.get((min(r0,r1),max(r0,r1)))=="guerre":
                        P["guerre_cells"].add((x,y)); break
    return P

def situations_en(x,y,P):
    s=[]
    if (x,y) in P["danger"]: s.append("axe_dangereux")
    if (x,y) in P["guerre_cells"]: s.append("guerre")
    p=P["peages"].get((x,y))
    if p: s.append({"detruit":"peage_detruit","ferme":"embargo","franc":"peage_franc"}.get(p["etat"]))
    return [e for e in s if e]

def tables_regionales_dyn(grid,P):
    fams={}
    for y,row in enumerate(grid):
        for x,(t,k,e) in enumerate(row):
            s=fams.setdefault(t["fam"],set())
            for sit in situations_en(x,y,P): s.add(sit)
    out={}
    for fam,sits in fams.items():
        ent=list(K.GEN.get(fam,[]))
        for s in sits: ent+=DYN_ENC[s]
        out[fam]=K.construire_d20(ent)
    return out,fams

def table_locale(grid,P,x,y):
    fam=grid[y][x][0]["fam"]; ent=list(K.GEN.get(fam,[]))
    for s in situations_en(x,y,P): ent+=DYN_ENC[s]
    return K.construire_d20(ent),situations_en(x,y,P)

def tirer_local(tab,tid,rng):
    pool=[((hi-lo+1)*(2 if tid in tu else 1),(lo,hi,n,d,tu)) for lo,hi,n,d,tu in tab]
    tot=sum(w for w,_ in pool); r=rng.randrange(tot)
    for w,e in pool:
        if r<w: return e
        r-=w
    return tab[-1]

def voyage(monde,P,tables_reg,dep,arr,rng):
    chemin=D.astar(monde["grid"],dep,arr,set()) or [dep,arr]; journal=[]
    for i,(x,y) in enumerate(chemin):
        t,k,e=monde["grid"][y][x]; sits=situations_en(x,y,P)
        if rng.random()<.30+.30*min(1,len(sits)):
            tab,_=table_locale(monde["grid"],P,x,y); lo,hi,n,d,tu=tirer_local(tab,t["id"],rng)
            journal.append((i+1,x,y,t["id"],n,d,sits))
    return chemin,journal

def _tab_md(tab):
    L=["| d20 | Rencontre | Tuiles |","|---|---|---|"]
    for lo,hi,n,d,tu in tab: L.append("| %s | %s%s | %s |"%(lo if lo==hi else "%d–%d"%(lo,hi),n,(" — "+d) if d else "",", ".join(tu) or "—"))
    return L

def export_md(out,grid,P,tables_reg,fam_sit,monde,fiches,journal,chemin):
    L=["# Tables de rencontres dynamiques\n","## Situations actives\n"]
    for r in monde["routes"]:
        if r["danger"]: L.append("- Axe %s–%s : **dangereux** (%s)"%(fiches[r["a"]]["nom"],fiches[r["b"]]["nom"],r["etat"]))
    for p in monde["peages"]:
        if p["etat"]!="actif": L.append("- Péage %s (%d,%d) : **%s**"%(p["nom"],p["x"],p["y"],p["etat"]))
    L+=["\n## Tables régionales modifiées\n"]
    for fam,tab in tables_reg.items():
        sits=fam_sit.get(fam,set())
        L+=["### %s%s"%(K.G.TERRAINS.get(fam,fam),(" — "+", ".join(SIT_TXT[s] for s in sits)) if sits else "")]+_tab_md(tab)
    L+=["\n## Tables locales des péages\n"]
    for p in monde["peages"]:
        tab,sits=table_locale(grid,P,p["x"],p["y"])
        L+=["### Péage %s (%s)%s"%(p["nom"],p["etat"],(" — "+", ".join(SIT_TXT[s] for s in sits)) if sits else "")]+_tab_md(tab)
    if journal:
        L+=["\n## Journal de voyage %s→%s\n"%(chemin[0],chemin[-1])]
        for j,x,y,tid,n,d,sits in journal:
            L.append("- Jour %d (%d,%d) [%s] : **%s**%s%s"%(j,x,y,tid,n,(" — "+d) if d else "",(" ("+", ".join(SIT_TXT[s] for s in sits)+")") if sits else ""))
    open(out,"w",encoding="utf-8").write("\n".join(L))

def export_vtt(out,tables_reg,monde,P,grid):
    rt=[]
    for fam,tab in tables_reg.items():
        rt.append({"name":"Rencontres dyn. — %s"%K.G.TERRAINS.get(fam,fam),"formula":"1d20","results":[{"type":0,"text":"%s%s"%(n,(" — "+d) if d else ""),"range":[lo,hi],"weight":1,"flags":{"geomorphes":{"tuiles":tu}}} for lo,hi,n,d,tu in tab]})
    for p in monde["peages"]:
        tab,_=table_locale(grid,P,p["x"],p["y"])
        rt.append({"name":"Péage %s"%p["nom"],"formula":"1d20","results":[{"type":0,"text":n,"range":[lo,hi],"weight":1,"flags":{"geomorphes":{"pos":[p["x"],p["y"]]}}} for lo,hi,n,_,_ in tab]})
    json.dump({"rolltables":rt},open(out,"w",encoding="utf-8"),ensure_ascii=False,indent=1)

if __name__=="__main__":
    ap=argparse.ArgumentParser()
    ap.add_argument("--seed",type=int,default=None); ap.add_argument("--ans",type=int,default=8)
    ap.add_argument("--w",type=int,default=11); ap.add_argument("--h",type=int,default=8); ap.add_argument("--royaumes",type=int,default=4)
    ap.add_argument("--voyage",default=None); ap.add_argument("--export-tables",action="store_true"); ap.add_argument("--vtt",action="store_true")
    ap.add_argument("--out",default="dyn_jeu")
    a=ap.parse_args(); seed=a.seed if a.seed is not None else random.randrange(10**6); rng=random.Random(seed+777)
    grid,pol,monde,etats,fiches,ev=pipeline(seed,a.w,a.h,a.royaumes,a.ans)
    P=precompute(monde,etats); tables_reg,fam_sit=tables_regionales_dyn(grid,P); journal,chemin=[],None
    if a.voyage:
        (x0,y0),(x1,y1)=[tuple(map(int,p.split(","))) for p in a.voyage.split(">")]
        chemin,journal=voyage(monde,P,tables_reg,(x0,y0),(x1,y1),rng)
        for j,x,y,tid,n,d,sits in journal: print("Jour %d (%d,%d) [%s] : %s%s"%(j,x,y,tid,n,(" ("+", ".join(SIT_TXT[s] for s in sits)+")") if sits else ""))
    if a.export_tables or a.voyage: export_md(a.out+".md",grid,P,tables_reg,fam_sit,monde,fiches,journal,chemin); print("tables → %s.md"%a.out)
    if a.vtt: export_vtt(a.out+".foundry.json",tables_reg,monde,P,grid); print("rolltables → %s.foundry.json"%a.out)
