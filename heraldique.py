#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""HÉRALDIQUE — noms & blasons cohérents P17 (règle des teintes, blasons FR, noms style atlas).
CORRECTIF v1.1 : conversion systématique des couleurs en tuples pour résister à la
désérialisation JSON (qui transforme les tuples RGB en listes, ce qui fait planter Pillow)."""
import random, argparse, math, os
from PIL import Image, ImageDraw

TINCTURES={"or":(212,175,55),"argent":(235,235,230),"azur":(58,110,165),"gueules":(170,30,40),
 "sinople":(46,125,79),"sable":(45,45,50),"pourpre":(120,50,140)}
METAUX={"or","argent"}

def _as_tuple(c):
    """Convertit une couleur en tuple 3-uplet, tolérant aux listes (après json.load)."""
    if c is None:
        return (128, 128, 128)
    if isinstance(c, (list, tuple)):
        return tuple(int(v) for v in c[:3])
    return (int(c), int(c), int(c))

def lum(c):
    c = _as_tuple(c)
    return .299*c[0]+.587*c[1]+.114*c[2]

def champ_txt(t): return ("D'"+t) if t in ("azur","argent","or") else "De "+t
def teinte_txt(t): return ("d'"+t) if t in ("azur","argent","or") else "de "+t

ART={"croissant":"au croissant","soleil":"au soleil","loup":"au loup","chene":"au chêne",
 "dragon":"au dragon","tour":"à la tour","aigle":"à l'aigle","lion":"au lion","rose":"à la rose",
 "etoile":"à l'étoile","navire":"au navire","ancre":"à l'ancre","montagne":"à la montagne",
 "eclair":"à l'éclair","clef":"à la clef","cor":"au cor","grappe":"à la grappe",
 "coquille":"à la coquille","flamme":"à la flamme","sapin":"au sapin"}
DEF_T={"croissant":"argent","soleil":"or","loup":"sable","chene":"sinople","dragon":"sinople",
 "tour":"sable","aigle":"or","lion":"or","rose":"gueules","etoile":"or","navire":"sable",
 "ancre":"argent","montagne":"sinople","eclair":"or","clef":"or","cor":"or","grappe":"pourpre",
 "coquille":"argent","flamme":"gueules","sapin":"sinople"}

def teinte_contraste(cm,t):
    if cm==(t in METAUX): return "gueules" if t in METAUX else "or"
    return t

def _charge(d,cx,cy,s,emb,rgb,champ):
    """Dessine la charge héraldique. rgb et champ sont normalisés en tuples."""
    rgb = _as_tuple(rgb)
    champ = _as_tuple(champ)
    r=s*.30
    if emb=="croissant":
        d.ellipse([cx-r,cy-r,cx+r*.7,cy+r*.7],fill=rgb)
        d.ellipse([cx-r*.45,cy-r,cx+r*1.25,cy+r*.7],fill=champ)
    elif emb=="soleil":
        d.ellipse([cx-r*.6,cy-r*.6,cx+r*.6,cy+r*.6],fill=rgb)
        for a in range(8):
            ax,ay=math.cos(a*math.pi/4),math.sin(a*math.pi/4)
            d.line([(cx+ax*r*.7,cy+ay*r*.7),(cx+ax*r*1.15,cy+ay*r*1.15)],fill=rgb,width=2)
    elif emb=="loup":
        d.ellipse([cx-r*.7,cy-r*.3,cx+r*.7,cy+r*.8],fill=rgb)
        d.polygon([(cx-r*.6,cy-r*.2),(cx-r*.3,cy-r*.9),(cx-r*.05,cy-r*.2)],fill=rgb)
        d.polygon([(cx+r*.05,cy-r*.2),(cx+r*.35,cy-r*.9),(cx+r*.6,cy-r*.2)],fill=rgb)
    elif emb in ("chene","sapin"):
        if emb=="chene": d.ellipse([cx-r*.8,cy-r,cx+r*.8,cy+r*.3],fill=rgb)
        else: d.polygon([(cx,cy-r),(cx-r*.7,cy+r*.4),(cx+r*.7,cy+r*.4)],fill=rgb)
        d.rectangle([cx-r*.12,cy+r*.2,cx+r*.12,cy+r*.9],fill=(110,70,40))
    elif emb=="dragon":
        d.line([(cx-r,cy+r*.7),(cx-r*.3,cy-r*.5),(cx+r*.3,cy+r*.4),(cx+r,cy-r*.7)],fill=rgb,width=3)
        d.polygon([(cx+r,cy-r*.7),(cx+r*.6,cy-r*.5),(cx+r*.9,cy-r*.2)],fill=rgb)
    elif emb=="tour":
        d.rectangle([cx-r*.4,cy-r*.5,cx+r*.4,cy+r*.8],fill=rgb)
        for i in (-1,0,1): d.rectangle([cx+i*r*.3-r*.12,cy-r*.9,cx+i*r*.3+r*.12,cy-r*.5],fill=rgb)
    elif emb=="aigle":
        d.ellipse([cx-r*.3,cy-r*.4,cx+r*.3,cy+r*.6],fill=rgb)
        d.polygon([(cx-r*.3,cy),(cx-r,cy-r*.8),(cx-r*.2,cy-r*.3)],fill=rgb)
        d.polygon([(cx+r*.3,cy),(cx+r,cy-r*.8),(cx+r*.2,cy-r*.3)],fill=rgb)
        d.ellipse([cx-r*.15,cy-r*.7,cx+r*.15,cy-r*.4],fill=rgb)
    elif emb=="lion":
        d.ellipse([cx-r*.7,cy-r*.2,cx+r*.5,cy+r*.6],fill=rgb)
        d.ellipse([cx+r*.4,cy-r*.5,cx+r*.9,cy],fill=rgb)
        d.arc([cx-r*1.1,cy-r*.6,cx-r*.3,cy+r*.2],90,270,fill=rgb,width=3)
    elif emb=="rose":
        for a in range(5):
            ax,ay=math.cos(a*2*math.pi/5),math.sin(a*2*math.pi/5)
            d.ellipse([cx+ax*r*.4-r*.3,cy+ay*r*.4-r*.3,cx+ax*r*.4+r*.3,cy+ay*r*.4+r*.3],fill=rgb)
        d.ellipse([cx-r*.2,cy-r*.2,cx+r*.2,cy+r*.2],fill=(250,220,90))
    elif emb=="etoile":
        pts=[]
        for i in range(10):
            rr=r if i%2==0 else r*.45; a=-math.pi/2+i*math.pi/5
            pts.append((cx+rr*math.cos(a),cy+rr*math.sin(a)))
        d.polygon(pts,fill=rgb)
    elif emb=="navire":
        d.polygon([(cx-r,cy+r*.3),(cx+r,cy+r*.3),(cx+r*.6,cy+r*.8),(cx-r*.6,cy+r*.8)],fill=rgb)
        d.line([(cx,cy+r*.3),(cx,cy-r*.9)],fill=rgb,width=2)
        d.polygon([(cx,cy-r*.9),(cx+r*.7,cy-r*.2),(cx,cy-r*.1)],fill=rgb)
    elif emb=="ancre":
        d.line([(cx,cy-r*.8),(cx,cy+r*.6)],fill=rgb,width=3)
        d.line([(cx-r*.5,cy-r*.4),(cx+r*.5,cy-r*.4)],fill=rgb,width=3)
        d.arc([cx-r*.6,cy,cx+r*.6,cy+r*1.2],0,180,fill=rgb,width=3)
        d.ellipse([cx-r*.15,cy-r,cx+r*.15,cy-r*.7],outline=rgb,width=2)
    elif emb=="montagne":
        for i,off in enumerate((-.6,0,.6)):
            hgt=r*(.7 if i==1 else .5)
            d.polygon([(cx+off*r-r*.45,cy+r*.7),(cx+off*r,cy-hgt),(cx+off*r+r*.45,cy+r*.7)],fill=rgb)
    elif emb=="eclair":
        d.line([(cx+r*.5,cy-r),(cx-r*.2,cy-r*.1),(cx+r*.2,cy),(cx-r*.5,cy+r)],fill=rgb,width=3)
    elif emb=="clef":
        d.ellipse([cx-r*.3,cy-r*.9,cx+r*.3,cy-r*.3],outline=rgb,width=3)
        d.line([(cx,cy-r*.3),(cx,cy+r*.9)],fill=rgb,width=3)
        d.line([(cx,cy+r*.5),(cx+r*.4,cy+r*.5)],fill=rgb,width=3)
        d.line([(cx,cy+r*.9),(cx+r*.4,cy+r*.9)],fill=rgb,width=3)
    elif emb=="cor":
        d.arc([cx-r*.7,cy-r*.7,cx+r*.7,cy+r*.7],0,270,fill=rgb,width=4)
    elif emb=="grappe":
        for px,py in ((0,0),(-.35,.35),(.35,.35),(0,.7),(-.2,1),(.2,1)):
            d.ellipse([cx+px*r-r*.22,cy-r*.5+py*r-r*.22,cx+px*r+r*.22,cy-r*.5+py*r+r*.22],fill=rgb)
    elif emb=="coquille":
        d.pieslice([cx-r,cy-r,cx+r,cy+r],180,360,fill=rgb)
    elif emb=="flamme":
        d.polygon([(cx-r*.5,cy+r*.8),(cx-r*.5,cy),(cx,cy-r),(cx+r*.5,cy),(cx+r*.5,cy+r*.8)],fill=rgb)

def dessine_ecu(d,cx,cy,s,coul,embleme,charge_t=None):
    """Dessine un écu héraldique. coul est normalisé en tuple pour résister à json.load."""
    # CORRECTIF v1.1 : conversion en tuple (json.dump transforme les tuples en listes)
    coul = _as_tuple(coul)
    d.polygon([(cx-s/2,cy-s/2),(cx+s/2,cy-s/2),(cx+s/2,cy+s*.1),(cx,cy+s/2),(cx-s/2,cy+s*.1)],
              fill=coul,outline=(30,30,30),width=2)
    t=teinte_contraste(lum(coul)>140,charge_t or DEF_T.get(embleme,"or"))
    _charge(d,cx,cy-s*.05,s*.9,embleme,TINCTURES[t],coul)
    return t

LEX_A=["Val","Cendre","Argen","Roche","Aigue","Mont","Perle","Ombre","Fer","Brume","Épine","Vent","Sable","Lune"]
LEX_B=["bois","lune","fort","mont","vive","clair","brune","pierre","garde","bourg","flot","combe","lande","neuve"]
RAC=["Zeph","Ael","Silv","Mor","Tor","Bel","Drav","Ond","Canop","Vald","Eld","Nor"]
SUF=["ir","oria","ée","ar","eth","yn","a","ys"]
TITRES=["Royaume de","Duché de","Comté de","Marches de","Principauté de","Confédération de"]

def nom_compose(rng,prefixe=LEX_A,suffixe=LEX_B):
    return rng.choice(prefixe)+rng.choice(suffixe)

def genere_realm(rng,existants=()):
    for _ in range(60):
        nom=nom_compose(rng) if rng.random()<.6 else rng.choice(RAC)+rng.choice(SUF)
        if nom not in existants: break
    champ=rng.choice(list(TINCTURES)); charge=rng.choice(list(ART))
    t=teinte_contraste(lum(TINCTURES[champ])>140,DEF_T[charge])
    return {"nom":nom,"titre":rng.choice(TITRES),
            "capitale":nom_compose(rng,LEX_A,["fort","garde","bourg","port","pont"]),
            "champ":champ,"charge":charge,"teinte":t,
            "blason":"%s %s %s"%(champ_txt(champ),ART[charge],teinte_txt(t)),
            "rgb":TINCTURES[champ]}

CANON=[
 {"nom":"Valbois","titre":"Duché de","capitale":"Argenfort","champ":"or","charge":"chene","teinte":"sinople",
  "blason":"D'or au chêne de sinople","rgb":TINCTURES["or"]},
 {"nom":"Cendrelune","titre":"Royaume de","capitale":"Lunargent","champ":"azur","charge":"croissant","teinte":"argent",
  "blason":"D'azur au croissant d'argent","rgb":TINCTURES["azur"]},
 {"nom":"Zephir","titre":"Sultanat de","capitale":"Soleilport","champ":"gueules","charge":"soleil","teinte":"or",
  "blason":"De gueules au soleil d'or","rgb":TINCTURES["gueules"]},
 {"nom":"Nord","titre":"Jarldoms du","capitale":"Loupgris","champ":"argent","charge":"loup","teinte":"sable",
  "blason":"D'argent au loup de sable","rgb":TINCTURES["argent"]},
 {"nom":"Canopee","titre":"Empire de la","capitale":"Vertefeu","champ":"or","charge":"dragon","teinte":"sinople",
  "blason":"D'or au dragon de sinople","rgb":TINCTURES["or"]},
 {"nom":"VillesLibres","titre":"Villes libres du","capitale":"Tourfranche","champ":"or","charge":"tour","teinte":"sable",
  "blason":"D'or à la tour de sable","rgb":TINCTURES["or"]}]

def royaumes_pour_politique(seed,n=6):
    rng=random.Random((seed or 0)+7); out=list(CANON); ex={r["nom"] for r in out}
    while len(out)<n:
        r=genere_realm(rng,ex); ex.add(r["nom"]); out.append(r)
    return [(r["nom"],r["charge"],r["rgb"]) for r in out],out

def feuille_blasons(realmes,out):
    n=len(realmes); cols=4; rows=(n+cols-1)//cols; CW,CH=260,300
    img=Image.new("RGB",(cols*CW,rows*CH),(240,230,205)); d=ImageDraw.Draw(img)
    for i,r in enumerate(realmes):
        x,y=(i%cols)*CW,(i//cols)*CH
        d.rectangle([x+8,y+8,x+CW-8,y+CH-8],outline=(120,100,70),width=2)
        dessine_ecu(d,x+CW//2,y+110,130,r["rgb"],r["charge"],r["teinte"])
        d.text((x+20,y+200),"%s %s"%(r["titre"],r["nom"]),fill=(40,30,20))
        d.text((x+20,y+225),r["blason"],fill=(70,60,45))
        d.text((x+20,y+250),"cap. %s"%r["capitale"],fill=(70,60,45))
    if out:
        img.save(out)
    return img

if __name__=="__main__":
    ap=argparse.ArgumentParser()
    ap.add_argument("--sheet",type=int,default=0); ap.add_argument("--carte",action="store_true")
    ap.add_argument("--seed",type=int,default=None); ap.add_argument("--royaumes",type=int,default=6)
    ap.add_argument("--w",type=int,default=10); ap.add_argument("--h",type=int,default=8)
    ap.add_argument("--cell",type=int,default=72); ap.add_argument("--out",default="heraut.png")
    a=ap.parse_args(); seed=a.seed if a.seed is not None else random.randrange(10**6); rng=random.Random(seed)
    if a.sheet:
        ex={r["nom"] for r in CANON}; gen=[genere_realm(rng,ex) for _ in range(a.sheet)]
        feuille_blasons(CANON+gen,a.out); md=os.path.splitext(a.out)[0]+".md"
        open(md,"w",encoding="utf-8").write("# Armorial (seed %s)\n\n"%seed+"\n".join(
            "- **%s %s** — %s, cap. %s"%(r["titre"],r["nom"],r["blason"],r["capitale"]) for r in CANON+gen))
        print("feuille=%s md=%s"%(a.out,md))
    if a.carte:
        import kit_extensions as K
        royaumes,fiches=royaumes_pour_politique(seed,a.royaumes); K.ROYAUMES=royaumes; K._ecu=dessine_ecu
        grid=K.G.generer(a.w,a.h,seed=seed); img=K.G.rendu_schema(grid,cell=a.cell)
        pol=K.calcul_politique(grid,seed,min(a.royaumes,len(royaumes))); bords,peages=K.bords_politique(grid,pol)
        K.overlay_politique(img,grid,pol,bords,peages,a.cell,K.MARGE_SCHEMA); img.save(a.out)
        md=os.path.splitext(a.out)[0]+".md"; K.G.export_markdown(grid,seed,a.out,md)
        K.append_markdown(md,K.tables_rencontres(grid),pol,bords,peages)
        open(md,"a",encoding="utf-8").write("\n## Armorial du monde (seed %d)\n\n"%seed+"\n".join(
            "- **%s %s** — %s, cap. %s"%(fiches[i]["titre"],fiches[i]["nom"],fiches[i]["blason"],fiches[i]["capitale"])
            for i in range(len(pol["caps"]))))
        print("carte=%s md=%s"%(a.out,md))
