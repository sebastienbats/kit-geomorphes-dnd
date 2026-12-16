#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""CHRONIQUE POLITIQUE — devises + événements (guerres/alliances) dérivés des frontières & péages.
CORRECTIF consolidé : format d'événement UNIFIÉ à 5 champs (an, txt, typ, pair, xy) +
append_chronique tolérant (4 OU 5 champs)."""
import random, os, argparse
import kit_extensions as K
import heraldique as H
from PIL import ImageDraw

DEV={"croissant":["La lune veille quand l'épée dort","Croître sous l'ombre","Argent de nuit, acier de jour"],
 "soleil":["Nul ne fait ombre au roi","Lumière passe tout","Un jour, un roi"],
 "loup":["La meute avant le loup","Mords sans aboyer","Qui hurle nous craint"],
 "chene":["Racines valent murs","Cent ans debout","Sève et fer"],
 "dragon":["Le feu se souvient","Cendre vient","Or né, non dompté"],
 "tour":["On ne passe qu'en priant","Pierre qui veille","Haute, close, libre"],
 "aigle":["Le ciel d'abord","De haut, tout se voit","Serre avant cri"],
 "lion":["Un cœur, une griffe","Rugis et viens","Couronne de crins"],
 "rose":["Beauté garde épine","Fleurit qui ose","Douce au fidèle, piquante au traître"],
 "etoile":["Brille et guide","Nuit n'éteint pas","Un point au ciel, un serment"],
 "navire":["Vague ou vent, nous passons","Coque tient foi","Marée ne ment pas"],
 "ancre":["Tient où d'autres chassent","Port après peine","Fond sûr, cœur sûr"],
 "montagne":["On ne nous déplace pas","Trois cimes, un serment","La pierre ne plie pas"],
 "eclair":["Frappe avant tonnerre","Vite et sans retour","Ciel fendu, ennemi fendu"],
 "clef":["Ouvre ou ferme, tel est notre droit","Garde la porte","Qui tient la clef tient la paix"],
 "cor":["Sonnera avant l'aube","Un appel, mille lames","L'écho nous suit"],
 "grappe":["Union fait la force, presse fait le vin","Grain à grain, richesse","Douceur d'automne, vigueur d'été"],
 "coquille":["La mer nous porte","Coquille va, serment demeure","Chemin de l'onde, foi du pèlerin"],
 "flamme":["Brûle qui s'y frotte","Flamme ne dort que d'un œil","Clarté se paie de cendre"],
 "sapin":["Vert même sous la neige","Droit dans le vent","Forêt nous garde"]}
DEV_GEN=["Ni or ni peur","Ce qui fut sera","Par le fer et par le serment","La parole lie, l'épée délie"]
def devise(f,rng): return rng.choice(DEV.get(f["charge"],DEV_GEN))

def calcul_relations(bords,peages,rng):
    rel={}
    for x,y,dx,dy,r1,r2 in bords:
        k=(min(r1,r2),max(r1,r2)); d=rel.setdefault(k,{"front":0,"lieux":[]}); d["front"]+=1; d["lieux"].append((x,y,dx,dy))
    for k in rel.values(): k["peages"]=0; k["peages_lieux"]=[]
    for x,y,dx,dy,r1,r2 in peages:
        k=(min(r1,r2),max(r1,r2)); d=rel.setdefault(k,{"front":0,"lieux":[],"peages":0,"peages_lieux":[]})
        d["peages"]+=1; d["peages_lieux"].append((x,y,dx,dy,H.nom_compose(rng,H.LEX_A,["pont","pertuis","pas","col","gué"])))
    for d in rel.values():
        d["commerce"]=d["peages"]; d["friction"]=max(0,d["front"]-2*d["peages"]); d["score"]=2*d["commerce"]-d["friction"]
    return rel

def etat_initial(s,rng):
    if s>=4: return rng.choice(["alliee","cordiale"])
    if s>=2: return "cordiale"
    if s>=0: return "froide"
    return "hostile"

def lieu_txt(d,rng):
    if d["peages_lieux"]:
        x,y,dx,dy,n=rng.choice(d["peages_lieux"]); return "péage de %s"%n
    return "marche de %s"%H.nom_compose(rng,H.LEX_A,["bourg","combe","lande"])

def chronique(fiches,rel,ans,seed,caps=None):
    rng=random.Random(seed+99); ev=[]; etats={k:etat_initial(d["score"],rng) for k,d in rel.items()}
    for an in range(1,ans+1):
        for k,d in rel.items():
            A,B=fiches[k[0]],fiches[k[1]]; e=etats[k]; s=d["score"]; r=rng.random(); L=lieu_txt(d,rng)
            if e=="guerre":
                if r<.25: etats[k]="froide"; ev.append((an,"Paix de %s : %s et %s déposent les épées."%(A["capitale"],A["nom"],B["nom"]),"paix",k))
                elif r<.55: ev.append((an,"Bataille du %s : %s repousse %s."%(L,A["nom"],B["nom"]),"bataille",k))
            elif e=="hostile":
                if r<.20+.04*max(0,-s): etats[k]="guerre"; ev.append((an,"Guerre du %s : %s conteste le %s."%(L,A["nom"],L),"guerre",k))
                elif r<.35: etats[k]="froide"; ev.append((an,"Trêve de %s après les raids."%B["capitale"],"treve",k))
                elif r<.55: ev.append((an,"Raids de %s sur le %s ; bannières vues."%(B["nom"],L),"raid",k))
            elif e=="froide":
                if s<0 and r<.15: etats[k]="hostile"; ev.append((an,"%s ferme le %s aux caravanes de %s."%(A["nom"],L,B["nom"]),"embargo",k))
                elif s>0 and r<.30: etats[k]="cordiale"; ev.append((an,"%s rouvre le %s ; %s répond par un présent."%(A["nom"],L,B["nom"]),"ouverture",k))
                elif r<.40: ev.append((an,"Les péagers du %s se révoltent ; %s temporise."%(L,A["nom"]),"revolte",k))
            elif e=="cordiale":
                if s>=2 and r<.25: etats[k]="alliee"; ev.append((an,"Pacte de %s : %s et %s lient leurs routes et leurs péages."%(A["capitale"],A["nom"],B["nom"]),"pacte",k))
                elif r<.10: etats[k]="froide"; ev.append((an,"%s double la taxe du %s ; %s proteste."%(A["nom"],L,B["nom"]),"taxe",k))
            elif e=="alliee":
                if r<.12: ev.append((an,"Mariage de %s et %s : serment renouvelé."%(A["capitale"],B["capitale"]),"mariage",k))
                elif s<0 and r<.20: etats[k]="froide"; ev.append((an,"Querelle de chasse entre %s et %s ; le pacte vacille."%(A["nom"],B["nom"]),"querelle",k))
    # === UNIFICATION DU FORMAT : 4-tuples -> 5-tuples (an, txt, typ, pair, xy) ===
    def _coord(k):
        if caps is None: return None
        c=caps[k[0]] if k[0]<len(caps) else (caps[-1] if caps else None)
        return tuple(c) if c is not None else None
    ev=[(an,txt,typ,k,_coord(k)) for an,txt,typ,k in ev]
    return ev,etats

def overlay_events(img,rel,etats,cell,marge):
    d=ImageDraw.Draw(img)
    for k,e in etats.items():
        if e not in ("guerre","hostile","alliee") or not rel[k]["lieux"]: continue
        x,y,dx,dy=rel[k]["lieux"][0]
        px=marge+(x+1)*cell if dx else marge+x*cell+cell//2; py=marge+y*cell+cell//2 if dx else marge+(y+1)*cell
        if e=="guerre":
            d.line([(px-8,py-8),(px+8,py+8)],fill=(170,30,40),width=3); d.line([(px+8,py-8),(px-8,py+8)],fill=(170,30,40),width=3)
        elif e=="hostile": d.line([(px-9,py+4),(px-3,py-5),(px+3,py+4),(px+9,py-5)],fill=(200,110,30),width=3)
        elif e=="alliee":
            d.ellipse([px-9,py-6,px+1,py+6],outline=(46,125,79),width=3); d.ellipse([px-1,py-6,px+9,py+6],outline=(46,125,79),width=3)
    return img

def append_chronique(md,fiches,rel,etats,ev):
    L=["","## Devises & chronique politique","","| Royaume | Blason | Devise |","|---|---|---|"]
    for f in fiches: L.append("| %s %s | %s | « %s » |"%(f["titre"],f["nom"],f["blason"],f.get("devise","")))
    L+=["","### Relations (commerce = péages partagés ; friction = frontière − 2×péages)","",
        "| Paire | Frontière | Péages | Score | État final |","|---|---|---|---|---|"]
    for k,d in rel.items():
        L.append("| %s ↔ %s | %d | %d | %+d | %s |"%(fiches[k[0]]["nom"],fiches[k[1]]["nom"],d["front"],d["peages"],d["score"],etats.get(k,"—")))
    L+=["","### Chronique","",""]
    # === TOLÉRANT : accepte les formats 4 OU 5 champs ===
    for e in ev:
        an,txt=e[0],e[1]; L.append("- **An %d** — %s"%(an,txt))
    open(md,"a",encoding="utf-8").write("\n".join(L))

if __name__=="__main__":
    ap=argparse.ArgumentParser()
    ap.add_argument("--seed",type=int,default=None)
    ap.add_argument("--w",type=int,default=11); ap.add_argument("--h",type=int,default=8)
    ap.add_argument("--royaumes",type=int,default=5); ap.add_argument("--ans",type=int,default=20)
    ap.add_argument("--cell",type=int,default=72); ap.add_argument("--out",default="monde.png")
    a=ap.parse_args()
    seed=a.seed if a.seed is not None else random.randrange(10**6)
    rng=random.Random(seed+5)
    royaumes,fiches=H.royaumes_pour_politique(seed,a.royaumes)
    for f in fiches: f["devise"]=devise(f,rng)
    K.ROYAUMES=royaumes; K._ecu=H.dessine_ecu
    grid=K.G.generer(a.w,a.h,seed=seed); img=K.G.rendu_schema(grid,cell=a.cell)
    pol=K.calcul_politique(grid,seed,min(a.royaumes,len(royaumes))); bords,peages=K.bords_politique(grid,pol)
    K.overlay_politique(img,grid,pol,bords,peages,a.cell,K.MARGE_SCHEMA)
    rel=calcul_relations(bords,peages,rng)
    ev,etats=chronique(fiches,rel,a.ans,seed,pol["caps"])   # <-- caps pour coord réelles
    overlay_events(img,rel,etats,a.cell,K.MARGE_SCHEMA); img.save(a.out)
    md=os.path.splitext(a.out)[0]+".md"; K.G.export_markdown(grid,seed,a.out,md)
    K.append_markdown(md,K.tables_rencontres(grid),pol,bords,peages); append_chronique(md,fiches,rel,etats,ev)
    print("seed=%s carte=%s md=%s (%d événements)"%(seed,a.out,md,len(ev)))
