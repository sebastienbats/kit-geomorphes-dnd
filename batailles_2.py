#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""P20 (poursuite navale & météo) & P21 (bataille urbaine) — patch du kit."""
import random, argparse
import kit_extensions as K
HIST=[("P20","Poursuite navale & météo","A tempête, B maelström, C brume."),("P21","Bataille urbaine","A pont, B place, C remparts — guerre/émeute sur tuiles VI/CD.")]
def patcher_kit():
    for e in HIST:
        if e not in K.G.HISTORIQUE: K.G.HISTORIQUE.append(e)
    K.GEN["EA"]+=[(2,"Pavillon noir","",[]),(1,"Maelström en vue","",[]),(1,"Banc de brume","",[])]
    K.GEN["VI"]+=[(2,"Émeute : champ de bataille","",["T804","T809"]),(1,"Assaut des remparts","",["T807"]),(1,"Barricade au pont","",["T806"])]
patcher_kit()
METEO=[("calme",26,"mouvement ÷2"),("vent_arriere",24,"plus rapide ×2"),("grain",14,"jet coque/voile"),("brume",14,"visibilité 1 hex"),("tempete",14,"mouvement nul → P20-A"),("maelstrom",4,"évitement → P20-B"),("hivernage",8,"mouvement −1")]
def tirer_meteo(rng):
    tot=sum(m[1] for m in METEO); r=rng.randrange(tot)
    for nom,p,eff in METEO:
        if r<p: return nom,eff
        r-=p
    return METEO[-1][0],METEO[-1][2]
def mouv_mer(meteo,v):
    if meteo=="tempete": return 0
    if meteo=="calme": return max(1,v//2)
    if meteo=="hivernage": return max(0,v-1)
    return v
def poursuite(rng,vf,vp,meteo):
    d=vf-vp
    if meteo=="tempete":
        r=rng.random()
        return ("naufrage fuyard" if r<.25 else "naufrage poursuivant" if r<.45 else "dispersion"),"P20-A"
    if meteo=="maelstrom": return ("évitement" if vf>=vp else "fuyard happé"),"P20-B"
    if meteo=="brume": return "fuite brume","P20-C"
    if meteo in ("calme","hivernage"):
        if d>0: return "fuite lente","P20-C"
        if d<0: return "abordage","P16-A"
        return "immobilité","P16-A"
    if d>0: return "fuite","P20-C"
    if d<0: return "abordage","P16-A"
    return ("contact grain" if meteo=="grain" else "bord à bord"),"P16-A"
URBAIN={"P21-A pont":{"tuiles":["T806","T107","T109","T713"],"mod":"front étroit ; défenseurs +2 ; chute au canal"},
 "P21-B place":{"tuiles":["T804","T809","T902","T908","T703","T704"],"mod":"couverts ; fontaine = haute ; foule −2 tirs"},
 "P21-C remparts":{"tuiles":["T807","T905","T901","T711"],"mod":"assaillants −2 ; échelles/sape ; herse/huile/torches"}}
def panneau_urbain(tid):
    for cle,v in URBAIN.items():
        if tid in v["tuiles"]: return cle,v["mod"]
    return None,None
def index_villes(monde):
    idx={}
    for y,row in enumerate(monde["grid"]):
        for x,(t,k,e) in enumerate(row):
            if t["fam"] in ("VI","CD"): idx.setdefault(monde["realm"][y][x],[]).append((x,y,t["id"]))
    return idx
def surveillance(monde,etats,ev_an,rng):
    idx=index_villes(monde); out=[]
    for an,txt,typ,k,xy in ev_an:
        if typ not in ("guerre","bataille","revolte","embargo"): continue
        for r in k:
            for x,y,tid in idx.get(r,[]):
                cle,mod=panneau_urbain(tid)
                if cle and rng.random()<.6: out.append((an,"urbain",cle,tid,(x,y),mod,txt)); break
        m,eff=tirer_meteo(rng)
        if rng.random()<.4:
            issue,pann=poursuite(rng,rng.randint(1,3),rng.randint(1,3),m); out.append((an,"naval",pann,m,xy,issue,txt))
    return out
def export_md(path):
    L=["\n## P20 — Poursuite navale & météo\n\n| Météo | Poids | Effet |\n|---|---|---|"]
    for nom,p,eff in METEO: L.append("| %s | %d | %s |"%(nom,p,eff))
    L+=["\nPoursuite : vitesses après météo ; tempête→P20-A, maelström→P20-B, brume/fuite→P20-C, abordage→P16-A.\n\n## P21 — Bataille urbaine\n","| Panneau | Tuiles | Modifs |\n|---|---|---|"]
    for cle,v in URBAIN.items(): L.append("| %s | %s | %s |"%(cle,", ".join(v["tuiles"]),v["mod"]))
    open(path,"a",encoding="utf-8").write("\n".join(L))
if __name__=="__main__":
    ap=argparse.ArgumentParser()
    ap.add_argument("--seed",type=int,default=None); ap.add_argument("--demo",action="store_true"); ap.add_argument("--md",default=None)
    a=ap.parse_args(); seed=a.seed if a.seed is not None else random.randrange(10**6); rng=random.Random(seed)
    if a.md: export_md(a.md); print("sections P20/P21 →",a.md)
    if a.demo:
        print("Météo :",tirer_meteo(rng))
        for vf,vp in ((2,3),(3,2),(2,2)):
            m,_=tirer_meteo(rng); print("vf=%d vp=%d météo=%s → %s"%(vf,vp,m,poursuite(rng,vf,vp,m)))
        for tid in ("T806","T809","T807","T001"): print("Tuile %s → %s"%(tid,panneau_urbain(tid)[0] or "—"))
