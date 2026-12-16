#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
ÉCHELLE IMBRIQUÉE « INTÉRIEUR » (v3.0) — plus gros zoom du kit (bâtiments, donjons, châteaux).
Charte stricte appliquée au moteur de tuiles :
  * tuiles carrées, PLAN PLONGÉ STRICT (isométrie / 3/4 / élévation interdits)
  * murs parallèles aux bords, DOUBLE TRAIT, HACHURES EXTERNES côté massif
  * connexions CENTRÉES sur l'arête, largeur = 1/5 du carreau ; porte en plan (vantail + arc)
  * objets verticaux SYMBOLISÉS À PLAT : cercle, carré, silhouette, empreinte
  * accents teintés DÉSATURABLES (--sat 0..1)
  * CODES & RACCORDS INCHANGÉS : (terrain, traversée) = DN / DN:k ; même matrice, mêmes rotations
  * génération : backtracking + MRV avec contraintes sur les 4 voisins assignés
Chaîne d'échelles : continent(100 km/hex) → royaume(25 km) → duché(5 km) → tactique(25 m) → INTÉRIEUR(2 m)
CLI : python interieur.py --seed 3 --out donjon.png --md
      python interieur.py --batiment VI --sat 0.4 --out maison.png
      python interieur.py --profil caravanserai --out caravanserai.png
      python interieur.py --audit
"""
import random, os, argparse, math
import generateur_geomorphes as G
from PIL import Image, ImageDraw

# ---------------------------------------------------------------------------
# 0) Patch du kit & échelles
# ---------------------------------------------------------------------------
P22=("P22","Intérieurs — plan plongé (v3.0)",
     "tuiles carrées double trait à hachures externes ; connexions centrées 1/5 ; objets verticaux à plat ; accents désaturables.")
if P22 not in G.HISTORIQUE: G.HISTORIQUE.append(P22)
ECHELLES=[("continent",100000,"hex"),("royaume",25000,"hex"),("duche",5000,"hex"),
          ("tactique",25,"tuiles carrées"),("interieur",2,"tuiles carrées (plan plongé)")]
CHARTE_INT=[
 "Tuiles carrées, plan plongé strict : isométrie, 3/4 et élévation interdits.",
 "Murs parallèles aux bords, double trait ; hachures diagonales externes côté massif.",
 "Connexions centrées sur l'arête, largeur = 1/5 du carreau ; porte dessinée en plan (vantail + arc).",
 "Objets verticaux symbolisés à plat : cercle (colonne, tonneau, puits), carré/rectangle (lit, coffre, autel), silhouette (trône), empreinte (escalier fléché).",
 "Accents teintés désaturables (v3.0) : --sat 0 (n&b technique) à 1 (teinté).",
 "Codes & raccords inchangés : arête = (terrain, traversée) ; ici DN / DN:k ; matrice et rotations identiques au kit.",
 "Navires exclus (coques courbes ≠ murs parallèles) : traités en tactique P16/P20.",
]

def desat(c,s):
    g=int(0.299*c[0]+0.587*c[1]+0.114*c[2])
    return tuple(int(g+(v-g)*s) for v in c)
def rot_uv(u,v,k):
    for _ in range(k%4): u,v=1-v,u
    return u,v

# ---------------------------------------------------------------------------
# 1) Catalogue procédural (30 tuiles, objets à plat, teintes par profil)
# ---------------------------------------------------------------------------
W_="DN"; K_="DN:k"
def TI(tid,nom,H,D,B,Gg,objets,teinte=(235,232,220)):
    t=G.T(tid,nom,"DN",None,"intérieur : "+nom,H,D,B,Gg)
    t["objets"]=objets; t["teinte"]=teinte; return t
CATALOGUE_INT=[
 TI("I001","couloir NS",K_,W_,K_,W_,[],(225,222,210)),
 TI("I002","couloir coude",K_,K_,W_,W_,[],(225,222,210)),
 TI("I003","couloir T",K_,K_,K_,W_,[],(225,222,210)),
 TI("I004","carrefour",K_,K_,K_,K_,[],(225,222,210)),
 TI("I005","salle de garde",K_,W_,K_,W_,[("tonneau",.25,.3),("tonneau",.75,.3),("brasero",.5,.65)],(228,220,205)),
 TI("I006","chambre",W_,W_,K_,W_,[("lit",.3,.35),("coffre",.75,.7),("tapis",.55,.6)],(232,222,210)),
 TI("I007","cuisine",W_,K_,W_,W_,[("atre",.3,.3),("table",.65,.6),("tonneau",.8,.25)],(230,224,208)),
 TI("I008","grande salle",K_,W_,K_,W_,[("colonne",.3,.3),("colonne",.7,.3),("colonne",.3,.7),
    ("colonne",.7,.7),("tapis",.5,.55),("trone",.5,.2)],(235,228,214)),
 TI("I009","escalier",K_,W_,K_,W_,[("escalier",.5,.5)],(222,220,212)),
 TI("I010","cellier",K_,W_,W_,W_,[("tonneau",.25,.3),("tonneau",.5,.3),("tonneau",.75,.3),
    ("coffre",.3,.7),("coffre",.7,.7)],(226,218,200)),
 TI("I011","chapelle",W_,W_,K_,W_,[("autel",.5,.3),("colonne",.25,.6),("colonne",.75,.6)],(232,228,222)),
 TI("I012","bibliothèque",W_,K_,W_,W_,[("rayons",.15,.45),("rayons",.85,.45),("table",.5,.6)],(230,224,212)),
 TI("I013","armurerie",W_,W_,W_,K_,[("etabli",.5,.35),("coffre",.25,.7),("rayons",.8,.6)],(228,222,208)),
 TI("I014","salle du puits",W_,K_,W_,W_,[("puits",.5,.5)],(228,226,214)),
 TI("I015","crypte",K_,W_,W_,W_,[("sarco",.3,.4),("sarco",.7,.4),("sarco",.5,.75)],(220,220,224)),
 TI("I016","salle 1 porte",K_,W_,W_,W_,[("table",.5,.5)],(232,226,212)),
 TI("I017","cour & fontaine",K_,W_,K_,W_,[("fontaine",.5,.5),("palmier",.2,.25),("palmier",.8,.25)],(236,224,196)),
 TI("I018","étable",K_,W_,W_,W_,[("auge",.5,.3),("paille",.3,.65),("tonneau",.75,.7)],(230,220,200)),
 TI("I019","salle de prière",K_,W_,K_,W_,[("tapis",.5,.6),("colonne",.25,.3),("colonne",.75,.3),("niche",.5,.15)],(232,226,208)),
 TI("I020","cabinet d'étude",W_,K_,W_,W_,[("table",.5,.4),("rayons",.15,.5),("rayons",.85,.5)],(228,222,210)),
 TI("I021","meule",K_,W_,W_,W_,[("meule",.5,.4),("coffre",.75,.7)],(228,222,206)),
 TI("I022","grotte aux cristaux",K_,W_,K_,W_,[("cristaux",.3,.3),("cristaux",.7,.6)],(215,212,225)),
 TI("I023","bois de champignons",K_,W_,W_,W_,[("champignons",.3,.4),("champignons",.7,.5)],(215,222,215)),
 TI("I024","forge",K_,W_,K_,W_,[("enclume",.5,.5),("atre",.3,.3),("tonneau",.8,.7)],(222,216,206)),
 TI("I025","antre du trésor",K_,W_,W_,W_,[("tresor",.5,.4),("os",.3,.7),("os",.7,.7)],(225,218,205)),
 TI("I026","camp de tentes",W_,W_,K_,W_,[("tente",.35,.4),("tente",.7,.6),("brasero",.5,.75)],(230,226,210)),
 TI("I027","entrepôt",K_,W_,K_,W_,[("coffre",.3,.3),("coffre",.7,.3),("tonneau",.3,.7),("tonneau",.7,.7)],(226,220,206)),
 TI("I028","nef",K_,W_,K_,W_,[("colonne",.3,.3),("colonne",.7,.3),("colonne",.3,.7),("colonne",.7,.7),
    ("tapis",.5,.5),("autel",.5,.2)],(232,230,222)),
 TI("I029","igloo",K_,W_,W_,W_,[("igloo",.5,.45),("brasero",.5,.75)],(238,242,246)),
 TI("I030","taverne",K_,W_,K_,W_,[("table",.35,.4),("table",.7,.6),("tonneau",.2,.75),("atre",.8,.25)],(232,222,206)),
]

# ---------------------------------------------------------------------------
# 2) Profils d'architectures, tailles, inventaire, mapping tactique→profil
# ---------------------------------------------------------------------------
PROFILS={
 "donjon":["I001","I002","I003","I004","I005","I009","I010","I013","I014","I015","I016"],
 "chateau":["I001","I002","I003","I004","I005","I008","I009","I010","I011","I012","I013","I014","I015","I027"],
 "maison":["I002","I006","I007","I010","I016"],
 "auberge":["I002","I006","I007","I010","I030"],
 "moulin":["I010","I016","I021"],
 "chapelle":["I002","I011","I015","I028"],
 "cathedrale":["I001","I002","I011","I012","I015","I028"],
 "kasbah":["I002","I006","I010","I016","I017"],
 "caravanserai":["I006","I010","I017","I018","I027"],
 "mosquee":["I002","I009","I017","I019"],
 "tour":["I005","I009","I016","I020"],
 "underdark":["I001","I002","I003","I014","I022","I023","I024"],
 "crypte":["I002","I011","I014","I015","I016"],
 "temple_noir":["I002","I005","I015","I016"],
 "temple_jungle":["I002","I009","I011","I015","I016"],
 "igloo":["I016","I029"],
 "hutte":["I007","I010","I016"],
 "repaire":["I014","I016","I022","I025"],
 "camp":["I010","I016","I026"],
 "monastere":["I002","I006","I007","I011","I012"],
 "manoir":["I002","I006","I008","I012","I016"],
 "entrepot":["I010","I016","I027"],
}
TAILLES_PROFIL={"donjon":(9,7),"chateau":(10,8),"maison":(5,4),"auberge":(6,5),"moulin":(4,4),
 "chapelle":(5,5),"cathedrale":(8,6),"kasbah":(6,5),"caravanserai":(7,5),"mosquee":(6,5),
 "tour":(4,5),"underdark":(9,7),"crypte":(6,5),"temple_noir":(6,5),"temple_jungle":(6,6),
 "igloo":(3,3),"hutte":(3,3),"repaire":(5,4),"camp":(5,4),"monastere":(7,5),"manoir":(6,5),"entrepot":(5,4)}
INVENTAIRE=[
 ("Donjon & catacombes","P03","donjon"),("Château fort / forteresse","P04, M2","chateau"),
 ("Tour de guet / de mage / phare / minaret","P04, P05, P13, P14","tour"),
 ("Maison de village","P08","maison"),("Chapelle / église","P08, P09","chapelle"),
 ("Cathédrale","P09","cathedrale"),("Taverne / auberge isolée","P09, P13","auberge"),
 ("Moulin","P08","moulin"),("Grange / entrepôt / port","P05, P08, P09","entrepot"),
 ("Kasbah / maison désertique","P14","kasbah"),("Caravansérail","P14","caravanserai"),
 ("Mosquée","P14","mosquee"),("Mine / forge duergar","P04, P07, P18","underdark"),
 ("Underdark (cité drow, cristaux, champignons)","P07, P18","underdark"),
 ("Crypte / nécropole / ruines","P03, P04, P10","crypte"),("Temple noir / autel","P03","temple_noir"),
 ("Pyramide-temple de la jungle","P10","temple_jungle"),("Igloo","P06","igloo"),
 ("Cabane engloutie / hutte","P12","hutte"),("Repaire de dragon","P13","repaire"),
 ("Camp de tentes / camp orc","P04","camp"),("Monastère de montagne","P04","monastere"),
 ("Manoir / hôtel noble","P09","manoir"),
 ("Navires (exclus charte v3.0 : coques courbes)","P16, P20","—"),
]
MAP_PROFIL={"T1012":"crypte","T1013":"crypte","T1015":"temple_noir","T1016":"underdark",
 "T1009":"donjon","T1011":"donjon","T706":"chapelle","T713":"moulin","T708":"maison","T711":"maison",
 "T807":"chateau","T809":"manoir","T810":"entrepot","T901":"kasbah","T905":"kasbah","T906":"caravanserai",
 "T902":"entrepot","T908":"mosquee","T307":"igloo","T309":"underdark","T513":"hutte","T609":"temple_jungle",
 "T614":"underdark","T210":"entrepot"}
def profil_pour(t):
    if isinstance(t,dict):
        return MAP_PROFIL.get(t.get("id"),{"DN":"donjon","VI":"maison","CD":"kasbah"}.get(t.get("fam")))
    return {"DN":"donjon","VI":"maison","CD":"kasbah"}.get(t)

# ---------------------------------------------------------------------------
# 3) Dessin des objets (symbolisés à plat, charte v3.0)
# ---------------------------------------------------------------------------
def _obj(d,x0,y0,cell,o,sat):
    typ,u,v=o; x=x0+u*cell; y=y0+v*cell; s=cell; W=(60,60,60)
    if typ=="colonne": d.ellipse([x-s*.035,y-s*.035,x+s*.035,y+s*.035],fill=desat((120,120,125),sat),outline=W)
    elif typ=="table":
        d.ellipse([x-s*.09,y-s*.09,x+s*.09,y+s*.09],fill=desat((150,110,70),sat),outline=W)
        d.ellipse([x-s*.04,y-s*.04,x+s*.04,y+s*.04],outline=W)
    elif typ=="lit":
        d.rectangle([x-s*.06,y-s*.11,x+s*.06,y+s*.11],fill=desat((140,90,90),sat),outline=W)
        d.rectangle([x-s*.05,y-s*.10,x+s*.05,y-s*.06],fill=(240,240,235),outline=W)
    elif typ=="atre":
        d.rectangle([x-s*.07,y-s*.07,x+s*.07,y+s*.07],fill=desat((90,90,95),sat),outline=W)
        d.ellipse([x-s*.03,y-s*.03,x+s*.03,y+s*.03],fill=desat((200,120,60),sat))
    elif typ=="coffre":
        d.rectangle([x-s*.06,y-s*.04,x+s*.06,y+s*.04],fill=desat((130,95,55),sat),outline=W)
        d.line([(x-s*.06,y),(x+s*.06,y)],fill=W)
    elif typ=="tonneau":
        d.ellipse([x-s*.04,y-s*.04,x+s*.04,y+s*.04],fill=desat((120,85,50),sat),outline=W)
        d.line([(x-s*.04,y),(x+s*.04,y)],fill=W)
    elif typ=="escalier":
        d.rectangle([x-s*.08,y-s*.12,x+s*.08,y+s*.12],outline=W)
        for i in range(1,6): d.line([(x-s*.08,y-s*.12+i*s*.04),(x+s*.08,y-s*.12+i*s*.04)],fill=W)
        d.line([(x,y+s*.12),(x,y-s*.02)],fill=W,width=2)
        d.polygon([(x,y-s*.06),(x-s*.02,y-s*.02),(x+s*.02,y-s*.02)],fill=W)
    elif typ=="tapis": d.rectangle([x-s*.10,y-s*.16,x+s*.10,y+s*.16],fill=desat((150,60,60),sat))
    elif typ=="autel":
        d.rectangle([x-s*.08,y-s*.05,x+s*.08,y+s*.05],fill=desat((160,160,170),sat),outline=W)
        d.ellipse([x-s*.02,y-s*.02,x+s*.02,y+s*.02],fill=desat((200,170,60),sat))
    elif typ=="rayons": d.rectangle([x-s*.02,y-s*.12,x+s*.02,y+s*.12],fill=desat((110,80,50),sat),outline=W)
    elif typ=="etabli": d.rectangle([x-s*.10,y-s*.05,x+s*.10,y+s*.05],fill=desat((140,105,65),sat),outline=W)
    elif typ=="puits":
        d.ellipse([x-s*.07,y-s*.07,x+s*.07,y+s*.07],outline=W,width=3)
        d.ellipse([x-s*.04,y-s*.04,x+s*.04,y+s*.04],fill=desat((90,130,170),sat))
    elif typ=="trone":
        d.rectangle([x-s*.05,y-s*.05,x+s*.05,y+s*.05],fill=desat((170,140,60),sat),outline=W)
        d.arc([x-s*.07,y-s*.07,x+s*.07,y+s*.07],180,360,fill=W,width=3)
    elif typ=="sarco":
        d.rectangle([x-s*.05,y-s*.11,x+s*.05,y+s*.11],fill=desat((150,150,155),sat),outline=W)
        d.line([(x,y-s*.11),(x,y+s*.11)],fill=W)
    elif typ=="brasero":
        d.ellipse([x-s*.05,y-s*.05,x+s*.05,y+s*.05],fill=desat((90,90,95),sat),outline=W)
        d.ellipse([x-s*.02,y-s*.02,x+s*.02,y+s*.02],fill=desat((210,130,60),sat))
    elif typ=="fontaine":
        d.ellipse([x-s*.08,y-s*.08,x+s*.08,y+s*.08],outline=W,width=2)
        d.ellipse([x-s*.03,y-s*.03,x+s*.03,y+s*.03],fill=desat((90,130,170),sat))
        d.line([(x-s*.08,y),(x+s*.08,y)],fill=W); d.line([(x,y-s*.08),(x,y+s*.08)],fill=W)
    elif typ=="palmier":
        d.ellipse([x-s*.02,y-s*.02,x+s*.02,y+s*.02],fill=desat((90,110,60),sat))
        for a in range(6):
            ax,ay=math.cos(a*math.pi/3),math.sin(a*math.pi/3)
            d.line([(x,y),(x+ax*s*.06,y+ay*s*.06)],fill=desat((90,110,60),sat),width=2)
    elif typ=="auge": d.rectangle([x-s*.09,y-s*.03,x+s*.09,y+s*.03],fill=desat((120,90,55),sat),outline=W)
    elif typ=="paille": d.rectangle([x-s*.08,y-s*.06,x+s*.08,y+s*.06],fill=desat((210,190,120),sat))
    elif typ=="niche": d.rectangle([x-s*.03,y-s*.02,x+s*.03,y+s*.02],fill=desat((170,140,60),sat),outline=W)
    elif typ=="meule":
        d.ellipse([x-s*.08,y-s*.08,x+s*.08,y+s*.08],fill=desat((180,170,150),sat),outline=W)
        d.ellipse([x-s*.02,y-s*.02,x+s*.02,y+s*.02],outline=W)
        d.line([(x-s*.08,y),(x+s*.08,y)],fill=W); d.line([(x,y-s*.08),(x,y+s*.08)],fill=W)
    elif typ=="cristaux":
        for i,off in enumerate((-.04,0,.04)):
            hgt=s*(.06 if i==1 else .04)
            d.polygon([(x+off*s-s*.02,y+s*.04),(x+off*s,y-hgt),(x+off*s+s*.02,y+s*.04)],
                      fill=desat((150,110,200),sat),outline=W)
    elif typ=="champignons":
        for px,py in ((-.03,0),(.03,.02),(0,-.03)):
            d.ellipse([x+px*s-s*.015,y+py*s-s*.015,x+px*s+s*.015,y+py*s+s*.015],fill=desat((140,170,150),sat),outline=W)
    elif typ=="enclume":
        d.rectangle([x-s*.05,y-s*.02,x+s*.05,y+s*.02],fill=desat((70,70,75),sat),outline=W)
        d.rectangle([x-s*.02,y+s*.02,x+s*.02,y+s*.05],fill=desat((70,70,75),sat))
    elif typ=="tresor":
        d.ellipse([x-s*.08,y-s*.05,x+s*.08,y+s*.05],fill=desat((212,175,55),sat),outline=W)
        for px,py in ((-.03,-.01),(.02,-.02),(.04,.01)):
            d.ellipse([x+px*s-1,y+py*s-1,x+px*s+1,y+py*s+1],fill=(250,240,200))
    elif typ=="os":
        d.line([(x-s*.03,y-s*.02),(x+s*.03,y+s*.02)],fill=(230,230,225),width=2)
        d.line([(x-s*.03,y+s*.02),(x+s*.03,y-s*.02)],fill=(230,230,225),width=2)
    elif typ=="tente":
        d.rectangle([x-s*.07,y-s*.07,x+s*.07,y+s*.07],fill=desat((190,180,150),sat),outline=W)
        d.line([(x-s*.07,y-s*.07),(x+s*.07,y+s*.07)],fill=W)
        d.line([(x+s*.07,y-s*.07),(x-s*.07,y+s*.07)],fill=W)
    elif typ=="igloo":
        d.ellipse([x-s*.09,y-s*.09,x+s*.09,y+s*.09],fill=(245,248,252),outline=W,width=2)
        d.arc([x-s*.04,y-s*.04,x+s*.04,y+s*.04],0,180,fill=W,width=2)

# ---------------------------------------------------------------------------
# 4) Murs : double trait + hachures externes + connexion centrée 1/5 + porte en plan
# ---------------------------------------------------------------------------
def _murs(d,x0,y0,cell,edges,sat):
    W=(40,40,40); o1,o2=4,10; w=cell//5; c=cell; g0,g1=c//2-w//2,c//2+w//2
    segs=lambda p:[(0,c)] if not p else [(0,g0),(g1,c)]
    for i,(terr,trav) in enumerate(edges):
        p=trav is not None
        if i==0:   # arête H
            for a,b in segs(p):
                d.line([(x0+a,y0+o1),(x0+b,y0+o1)],fill=W,width=2)
                d.line([(x0+a,y0+o2),(x0+b,y0+o2)],fill=W,width=2)
            for xx in range(0,c,8): d.line([(x0+xx,y0),(x0+xx+4,y0+4)],fill=W)
            if p:
                d.rectangle([x0+g0-2,y0+o1-2,x0+g0+2,y0+o2+2],fill=W)
                d.rectangle([x0+g1-2,y0+o1-2,x0+g1+2,y0+o2+2],fill=W)
                d.line([(x0+g0,y0+o2),(x0+g0,y0+o2+w)],fill=W,width=2)
                d.arc([x0+g0,y0+o2,x0+g0+w,y0+o2+w],180,270,fill=W,width=1)
        elif i==2: # arête B
            for a,b in segs(p):
                d.line([(x0+a,y0+c-o1),(x0+b,y0+c-o1)],fill=W,width=2)
                d.line([(x0+a,y0+c-o2),(x0+b,y0+c-o2)],fill=W,width=2)
            for xx in range(0,c,8): d.line([(x0+xx,y0+c),(x0+xx+4,y0+c-4)],fill=W)
            if p:
                d.rectangle([x0+g0-2,y0+c-o2-2,x0+g0+2,y0+c-o1+2],fill=W)
                d.rectangle([x0+g1-2,y0+c-o2-2,x0+g1+2,y0+c-o1+2],fill=W)
                d.line([(x0+g0,y0+c-o2),(x0+g0,y0+c-o2-w)],fill=W,width=2)
                d.arc([x0+g0,y0+c-o2-w,x0+g0+w,y0+c-o2],90,180,fill=W,width=1)
        elif i==1: # arête D
            for a,b in segs(p):
                d.line([(x0+c-o1,y0+a),(x0+c-o1,y0+b)],fill=W,width=2)
                d.line([(x0+c-o2,y0+a),(x0+c-o2,y0+b)],fill=W,width=2)
            for yy in range(0,c,8): d.line([(x0+c,y0+yy),(x0+c-4,y0+yy+4)],fill=W)
            if p:
                d.rectangle([x0+c-o2-2,y0+g0-2,x0+c-o1+2,y0+g0+2],fill=W)
                d.rectangle([x0+c-o2-2,y0+g1-2,x0+c-o1+2,y0+g1+2],fill=W)
                d.line([(x0+c-o2,y0+g0),(x0+c-o2-w,y0+g0)],fill=W,width=2)
                d.arc([x0+c-o2-w,y0+g0,x0+c-o2,y0+g0+w],0,90,fill=W,width=1)
        else:      # arête G
            for a,b in segs(p):
                d.line([(x0+o1,y0+a),(x0+o1,y0+b)],fill=W,width=2)
                d.line([(x0+o2,y0+a),(x0+o2,y0+b)],fill=W,width=2)
            for yy in range(0,c,8): d.line([(x0,y0+yy),(x0+4,y0+yy+4)],fill=W)
            if p:
                d.rectangle([x0+o1-2,y0+g0-2,x0+o2+2,y0+g0+2],fill=W)
                d.rectangle([x0+o1-2,y0+g1-2,x0+o2+2,y0+g1+2],fill=W)
                d.line([(x0+o2,y0+g0),(x0+o2+w,y0+g0)],fill=W,width=2)
                d.arc([x0+o2,y0+g0,x0+o2+w,y0+g0+w],90,180,fill=W,width=1)

def rendu_interieur(grid,cell=256,sat=1.0):
    h=len(grid); w=len(grid[0])
    img=Image.new("RGB",(w*cell,h*cell),(250,247,238)); d=ImageDraw.Draw(img)
    for y,row in enumerate(grid):
        for x,(t,k,e) in enumerate(row):
            x0,y0=x*cell,y*cell
            d.rectangle([x0,y0,x0+cell,y0+cell],fill=desat(t["teinte"],sat))
            _murs(d,x0,y0,cell,e,sat)
            for o in t.get("objets",[]):
                uu,vv=rot_uv(o[1],o[2],k); _obj(d,x0,y0,cell,(o[0],uu,vv),sat)
            d.text((x0+3,y0+cell-16),t["id"],fill=(110,110,110))
    return img

# ---------------------------------------------------------------------------
# 5) Génération (codes inchangés) — backtracking MRV, 4 voisins assignés
# ---------------------------------------------------------------------------
def generer_int(w,h,seed=None,pool=None):
    rng=random.Random(seed)
    tiles=[t for t in CATALOGUE_INT if not pool or t["id"] in pool]
    variants=[(t,k,G.rot_edges(t["edges"],k)) for t in tiles for k in (0,1,2,3)]
    hh,hw=h,w
    compat=G.compat
    for essai in range(25):
        grid=[[None]*w for _ in range(h)]
        libres=[(x,y) for y in range(h) for x in range(w)]
        def candidats(x,y):
            out=[]
            for v in variants:
                e=v[2]
                if y>0    and grid[y-1][x] is not None and not compat(e[0],grid[y-1][x][2][2]): continue
                if y+1<hh and grid[y+1][x] is not None and not compat(e[2],grid[y+1][x][2][0]): continue
                if x>0    and grid[y][x-1] is not None and not compat(e[3],grid[y][x-1][2][1]): continue
                if x+1<hw and grid[y][x+1] is not None and not compat(e[1],grid[y][x+1][2][3]): continue
                out.append(v)
            return out
        def bt():
            if not libres: return True
            meil=None; mc=None
            for i,(x,y) in enumerate(libres):
                c=candidats(x,y)
                if not c: return False
                if mc is None or len(c)<len(mc): meil,mc=i,c
                if len(mc)==1: break
            x,y=libres.pop(meil)
            for ch in rng.sample(mc,len(mc)):
                grid[y][x]=ch
                if bt(): return True
                grid[y][x]=None
            libres.insert(meil,(x,y))
            return False
        if bt(): return grid
        rng=random.Random((seed or 0)+essai+1)
    raise SystemExit("Intérieur : impasse globale (seed/profil à changer).")

def ouvrir_interieur(tile_ou_fam,seed):
    """Imbrication : tuile tactique (ou famille) → plan intérieur du profil correspondant."""
    prof=profil_pour(tile_ou_fam) or "donjon"
    w,h=TAILLES_PROFIL.get(prof,(6,5))
    return prof,generer_int(w,h,seed,pool=PROFILS[prof])
def lier_interieurs(grid_tact,seed):
    out={}
    for y,row in enumerate(grid_tact):
        for x,(t,k,e) in enumerate(row):
            if profil_pour(t): out[(x,y)]=ouvrir_interieur(t,seed+x*31+y*17)
    return out

# ---------------------------------------------------------------------------
# 6) AUDIT d'exhaustivité (codes, couverture inventaire, génération de test)
# ---------------------------------------------------------------------------
def verifier(seed_test=1234):
    rep=[]; ok=True
    ids={t["id"] for t in CATALOGUE_INT}
    for t in CATALOGUE_INT:
        for e in t["edges"]:
            if e[0]!="DN" or e[1] not in (None,"k"): ok=False; rep.append("CODE INVALIDE : %s"%t["id"])
    for nom,ref,prof in INVENTAIRE:
        if prof=="—": rep.append("· %-38s (%s) : EXCLU charte v3.0 (navire)"%(nom,ref)); continue
        if prof not in PROFILS: ok=False; rep.append("✗ %-38s : profil manquant"%nom); continue
        manquants=[i for i in PROFILS[prof] if i not in ids]
        if manquants: ok=False; rep.append("✗ %s : tuiles manquantes %s"%(prof,manquants))
        else:
            try:
                w,h=TAILLES_PROFIL[prof]; generer_int(w,h,seed_test,pool=PROFILS[prof])
                rep.append("✓ %-38s (%s) → profil %s [%dx%d généré]"%(nom,ref,prof,w,h))
            except SystemExit:
                ok=False; rep.append("✗ %-38s : IMPASSE de génération"%nom)
    rep.append("")
    rep.append("RÉSULTAT : %s — %d architectures, %d profils, %d tuiles."%(
        "COUVERTURE OK ✔" if ok else "COUVERTURE INCOMPLÈTE ✘",
        len([i for i in INVENTAIRE if i[2]!="—"]),len(PROFILS),len(CATALOGUE_INT)))
    return ok,rep

# ---------------------------------------------------------------------------
# 7) Export Markdown + CLI
# ---------------------------------------------------------------------------
def export_md(path,grid,seed,sat,prof=None):
    L=["# Intérieur — seed %s (sat %.1f)%s\n"%(seed,sat," / profil %s"%prof if prof else ""),
       "## Charte v3.0 (échelle Intérieur)\n"]+["- "+c for c in CHARTE_INT]
    L+=["\n## Inventaire & profils\n","| Architecture | Source | Profil |","|---|---|---|"]
    for nom,ref,p in INVENTAIRE: L.append("| %s | %s | %s |"%(nom,ref,p))
    L+=["\n## Catalogue Intérieur\n","| ID | Nom | H | B | G | D | Objets |","|---|"+"---|"*7]
    for t in CATALOGUE_INT:
        eH,eD,eB,eG=t["edges"]                      # noms sans collision avec le module G
        f=lambda e:"%s%s"%(e[0],(":"+e[1]) if e[1] else "")
        L.append("| %s | %s | %s | %s | %s | %s | %s |"%(t["id"],t["nom"],f(eH),f(eB),f(eG),f(eD),
                 ", ".join(o[0] for o in t["objets"]) or "—"))
    L+=["\n## Grille\n","| "+" | ".join("x%d"%x for x in range(len(grid[0])))+" |","|"+"---|"*len(grid[0])]
    for y,row in enumerate(grid):
        L.append("| y%d |"%y+" | ".join("%s·r%d"%(t["id"],k) for t,k,e in row)+" |")
    open(path,"w",encoding="utf-8").write("\n".join(L))

if __name__=="__main__":
    ap=argparse.ArgumentParser()
    ap.add_argument("--w",type=int,default=8); ap.add_argument("--h",type=int,default=6)
    ap.add_argument("--seed",type=int,default=None); ap.add_argument("--cell",type=int,default=200)
    ap.add_argument("--sat",type=float,default=1.0)
    ap.add_argument("--batiment",choices=["DN","VI","CD"],default=None)
    ap.add_argument("--profil",choices=sorted(PROFILS),default=None)
    ap.add_argument("--audit",action="store_true")
    ap.add_argument("--out",default="interieur.png"); ap.add_argument("--md",action="store_true")
    a=ap.parse_args()
    seed=a.seed if a.seed is not None else random.randrange(10**6)
    if a.audit:
        ok,rep=verifier(); print("\n".join(rep)); raise SystemExit(0 if ok else 1)
    prof=None
    if a.profil:
        prof=a.profil; grid=generer_int(*TAILLES_PROFIL[prof],seed,pool=PROFILS[prof])
    elif a.batiment:
        prof,grid=ouvrir_interieur(a.batiment,seed)
    else:
        grid=generer_int(a.w,a.h,seed)
    img=rendu_interieur(grid,cell=a.cell,sat=max(0.0,min(1.0,a.sat)))
    img.save(a.out)
    if a.md: export_md(os.path.splitext(a.out)[0]+".md",grid,seed,a.sat,prof)
    print("échelle=interieur profil=%s seed=%s %s (%dx%d)"%(prof or "libre",seed,a.out,len(grid[0]),len(grid)))
