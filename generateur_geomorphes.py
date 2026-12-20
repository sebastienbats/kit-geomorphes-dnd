#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""KIT GÉOMORPHES D&D — MODULE DE BASE (consolidé v2.5)
Catalogue de tuiles (ID, famille, codes H/B/G/D, source planche), standard de connexion
(terrain+traversée, matrice de raccord), rotations 90°, génération backtracking+MRV
(contraintes sur les 4 voisins assignés), rendus schématique/images, exports PNG+MD,
historique complet des chartes graphiques.

CORRECTIF v2.5 (solution définitive au blocage) :
  * Exception BacktrackLimit + compteur d'itérations intégré DIRECTEMENT dans
    generer() (plus besoin de threading côté service.py).
  * MAX_ITER = 200 000 : au-delà, on considère le seed "malchanceux".
  * Restart automatique avec seed dérivé (jusqu'à MAX_RETRIES=8 tentatives).
  * Si toutes les tentatives échouent -> RuntimeError clair (le job passe en
    statut "error" au lieu de tourner en boucle silencieuse).
  * Prints [generer] pour tracer chaque tentative.
  * Le GIL Python empêche de tuer un thread CPU-bound : le compteur interne
    est LA seule solution fiable.

Dépendance : pip install pillow
CLI : python generateur_geomorphes.py --w 10 --h 8 --seed 42 --out carte.png
"""
import random, argparse, os, sys

# ---------------------------------------------------------------------------
# CORRECTIF v2.5 : contrôle du backtracking
# ---------------------------------------------------------------------------
class BacktrackLimit(Exception):
    """Levée quand le backtracking dépasse MAX_ITER."""
    pass

MAX_ITER = 200_000      # seuil d'itérations par tentative
MAX_RETRIES = 8         # nombre de seeds dérivés tentés

# ---------------------------------------------------------------------------
# 1) CODES, FAMILLES, MATRICE DE RACCORD
# ---------------------------------------------------------------------------
TERRAINS={"PL":"plaine","FO":"forêt","DE":"désert","MO":"montagne","MA":"marais","EA":"eau",
 "TU":"toundra/neige","JU":"jungle","UD":"underdark","DN":"donjon","VI":"village/ville","CD":"cité désertique"}
TRAVERSEES={None:"—","r":"route","c":"chemin/piste","v":"rivière/chenal",
 "p":"passerelle","u":"col/tunnel","k":"couloir"}
MATRICE={t:set() for t in TERRAINS}
def _allow(a,*bs):
    for b in bs: MATRICE[a].add(b); MATRICE[b].add(a)
_allow("PL","PL","FO","DE","MA","TU","JU","VI","EA","MO","CD")
_allow("FO","FO","JU","MO","TU","VI")
_allow("DE","DE","MO","EA","CD")
_allow("MO","MO","TU","EA","UD")
_allow("MA","MA","EA","FO")
_allow("EA","EA","TU","VI","CD")
_allow("TU","TU")
_allow("JU","JU","EA","MA")
_allow("UD","UD")
_allow("DN","DN","UD")
_allow("VI","VI")
_allow("CD","CD")

def parse_edge(s):
    t,x=s.split(":") if ":" in s else (s,None)
    return (t,x)
def compat(e1,e2):
    """Arêtes compatibles ssi traversées égales ET paire de terrains autorisée (matrice symétrique)."""
    return e1[1]==e2[1] and e2[0] in MATRICE[e1[0]]
def rot_edges(edges,k):
    """Rotation horaire k*90° : (H,D,B,G) -> (G,H,D,B)."""
    for _ in range(k%4):
        H,D,B,G=edges; edges=(G,H,D,B)
    return edges

# ---------------------------------------------------------------------------
# 2) CATALOGUE DES TUILES (id, nom, famille, src(planche,ligne,col), desc, H,D,B,G)
# ---------------------------------------------------------------------------
def T(tid,nom,fam,src,desc,H,D,B,G):
    return {"id":tid,"nom":nom,"fam":fam,"src":src,"desc":desc,
            "edges":tuple(parse_edge(s) for s in (H,D,B,G))}
CATALOGUE=[
 T("T001","plaine","PL",(1,0,0),"prairie herbeuse","PL","PL","PL","PL"),
 T("T002","foret","FO",(1,0,1),"bois feuillu","FO","FO","FO","FO"),
 T("T003","lac","PL",(1,0,2),"lac, rive sud-ouest","PL","EA","EA","PL"),
 T("T004","dunes","DE",(1,0,3),"dunes de sable","DE","DE","DE","DE"),
 T("T005","montagne","MO",(1,0,4),"pics rocheux","MO","MO","MO","MO"),
 T("T007","marais","MA",(1,1,0),"marais à roseaux","MA","MA","MA","MA"),
 T("T008","marais_chenal","MA",(1,1,1),"chenal entre roseaux","MA","MA:v","MA:v","MA"),
 T("T009","volcan","MO",(1,1,2),"volcan en éruption","MO","MO","MO","MO"),
 T("T012","riviere","PL",(1,1,5),"rivière N-S","EA:v","PL","EA:v","PL"),
 T("T014","cultures","PL",(1,2,1),"terres cultivées","PL","PL","PL","PL"),
 T("T017","oasis","DE",(1,2,4),"oasis à palmiers","DE","DE","DE","DE"),
 T("T018","glacier","TU",(1,2,5),"glacier crevassé","TU","TU","TU","TU"),
 T("T101","route_droite","PL",(2,0,0),"route N-S","PL:r","PL","PL:r","PL"),
 T("T102","route_courbe","PL",(2,0,1),"route tournante","PL:r","PL:r","PL","PL"),
 T("T103","carrefour","PL",(2,0,2),"carrefour routier","PL:r","PL:r","PL:r","PL:r"),
 T("T104","route_T","PL",(2,0,3),"intersection en T","PL:r","PL:r","PL","PL:r"),
 T("T105","riviere_sinueuse","PL",(2,1,0),"rivière sinueuse","EA:v","PL","EA:v","PL"),
 T("T106","piste","PL",(2,1,1),"piste de terre N-S","PL:c","PL","PL:c","PL"),
 T("T107","pont_route","PL",(2,1,2),"pont (route E-O, rivière N-S)","EA:v","PL:r","EA:v","PL:r"),
 T("T109","pont_chemin","PL",(2,2,0),"pont (chemin E-O, rivière N-S)","EA:v","PL:c","EA:v","PL:c"),
 T("T111","riviere_courbe","PL",(2,2,2),"rivière coudée N-E","EA:v","EA:v","PL","PL"),
 T("T113","confluent","PL",(2,3,0),"confluent trois branches","EA:v","EA:v","EA:v","PL"),
 T("T116","embranch_ruines","PL",(2,3,3),"embranchement vers ruines","PL:c","PL:c","PL","PL:c"),
 T("T201","mer","EA",(5,0,0),"mer ouverte","EA","EA","EA","EA"),
 T("T203","plage","EA",(5,0,2),"plage diagonale","EA","EA","PL","PL"),
 T("T204","falaise","EA",(5,0,3),"falaise sur mer","MO","EA","EA","MO"),
 T("T206","ile_palmier","EA",(5,0,5),"île à palmier","EA","EA","EA","EA"),
 T("T208","recif","EA",(5,1,1),"récif corallien","EA","EA","EA","EA"),
 T("T210","port_ponton","EA",(5,1,3),"port, ponton et navire","EA","EA","PL","PL"),
 T("T212","baie","EA",(5,1,5),"baie abritée","EA","EA","PL","PL"),
 T("T217","detroit","EA",(5,2,5),"détroit entre falaises","EA:v","EA","EA:v","EA"),
 T("T301","neige","TU",(6,0,0),"champ de neige","TU","TU","TU","TU"),
 T("T304","sapiniere_neige","TU",(6,0,3),"sapins enneigés","TU","TU","TU","TU"),
 T("T306","piste_neige","TU",(6,1,1),"piste à traces N-S","TU:c","TU","TU:c","TU"),
 T("T307","igloos","TU",(6,1,2),"camp d'igloos","TU","TU","TU","TU"),
 T("T309","grotte_glace","TU",(6,2,2),"grotte de glace","TU","TU","TU","TU"),
 T("T401","pic","MO",(11,0,0),"pic enneigé","MO","MO","MO","MO"),
 T("T402","col","MO",(11,0,1),"col entre falaises","MO:u","MO","MO:u","MO"),
 T("T403","crete","MO",(11,0,2),"chemin de crête","MO:c","MO","MO:c","MO"),
 T("T404","pont_gouffre","MO",(11,0,3),"pont de pierre sur gouffre","MO:c","MO","MO:c","MO"),
 T("T407","lac_montagne","MO",(11,1,0),"lac de montagne","MO","EA","EA","MO"),
 T("T408","cascade","MO",(11,1,1),"cascade N-S","EA:v","MO","EA:v","MO"),
 T("T410","tunnel","MO",(11,1,3),"tunnel à portail","MO:u","MO","MO:u","MO"),
 T("T501","mare_noire","MA",(12,0,0),"mare noire aux cyprès","MA","MA","MA","MA"),
 T("T506","chenal_vase","MA",(12,0,5),"chenal de vase","MA:v","MA","MA:v","MA"),
 T("T507","passerelle_follets","MA",(12,1,0),"passerelle, feux follets","MA:p","MA","MA:p","MA"),
 T("T509","passerelle","MA",(12,1,2),"passerelle de bois N-S","MA:p","MA","MA:p","MA"),
 T("T511","roseliere","MA",(12,1,5),"roselière à quenouilles","MA","MA","MA","MA"),
 T("T513","cabane","MA",(12,2,2),"cabane engloutie","MA","MA","MA","MA"),
 T("T514","chenal","MA",(12,2,5),"chenal entre berges","MA:v","MA","MA:v","MA"),
 T("T601","canopee","JU",(10,0,0),"canopée dense","JU","JU","JU","JU"),
 T("T604","riviere_jungle","JU",(10,0,3),"rivière de jungle","EA:v","JU","EA:v","JU"),
 T("T605","piste_jungle","JU",(10,0,4),"piste aux contreforts","JU:c","JU","JU:c","JU"),
 T("T609","pyramide","JU",(10,1,3),"pyramide-temple","JU","JU","JU","JU"),
 T("T611","mangrove","JU",(10,1,5),"mangrove sur eau","JU","EA","EA","JU"),
 T("T612","pont_singe","JU",(10,2,0),"pont de singe N-S","JU:c","JU","JU:c","JU"),
 T("T614","grotte_jungle","JU",(10,2,5),"grotte (vers Underdark)","JU","JU","JU","UD"),
 T("T701","ruelle","VI",(8,0,0),"ruelle entre chaumières","VI:c","VI","VI:c","VI"),
 T("T702","voie_courbe","VI",(8,0,1),"voie courbe","VI:c","VI:c","VI","VI"),
 T("T703","carrefour_puits","VI",(8,0,2),"carrefour au puits","VI:c","VI:c","VI:c","VI:c"),
 T("T704","marche_village","VI",(8,0,3),"place de marché","VI:c","VI:c","VI:c","VI:c"),
 T("T706","chapelle","VI",(8,0,5),"chapelle","VI:c","VI","VI:c","VI"),
 T("T708","paturage","VI",(8,1,1),"pâturage à moutons","VI","VI","VI","VI"),
 T("T711","palissade_portail","VI",(8,2,5),"palissade + portail N-S","VI:c","VI","VI:c","VI"),
 T("T713","moulin","VI",(8,3,4),"moulin sur ruisseau","VI:c","EA:v","VI:c","EA:v"),
 T("T801","rue_pavee","VI",(9,0,0),"rue pavée N-S","VI:r","VI","VI:r","VI"),
 T("T803","carrefour_ville","VI",(9,0,2),"carrefour pavé","VI:r","VI:r","VI:r","VI:r"),
 T("T804","marche_ville","VI",(9,0,3),"marché aux auvents","VI:r","VI:r","VI:r","VI:r"),
 T("T806","canal_pont","VI",(9,0,5),"canal + pont (rue N-S)","VI:r","EA:v","VI:r","EA:v"),
 T("T807","porte_remparts","VI",(9,1,0),"porte de rempart N-S","VI:r","VI","VI:r","VI"),
 T("T809","place_fontaine","VI",(9,2,1),"place à fontaine","VI:r","VI:r","VI:r","VI:r"),
 T("T810","quais","VI",(9,2,5),"quais aux barques","VI:r","EA:v","VI:r","EA:v"),
 T("T901","kasbah","CD",(14,0,0),"kasbah crénelée","CD","CD","CD","CD"),
 T("T902","bazar","CD",(14,0,1),"bazar aux auvents","CD:c","CD:c","CD:c","CD:c"),
 T("T905","porte_monumentale","CD",(14,0,4),"porte en arc outrepassé","CD:c","CD","CD:c","CD"),
 T("T906","caravanserail","CD",(14,0,5),"caravansérail, chameaux","CD:c","CD","CD:c","CD"),
 T("T907","ruelles_kasbah","CD",(14,1,0),"ruelles ocre N-S","CD:c","CD","CD:c","CD"),
 T("T908","place_fontaine_cd","CD",(14,1,2),"place à fontaine octogonale","CD:c","CD:c","CD:c","CD:c"),
 T("T911","rigoles","CD",(14,2,0),"rigoles d'irrigation E-O","CD:c","EA:v","CD:c","EA:v"),
 T("T913","caravane","CD",(14,2,5),"caravane au départ","CD:c","CD","CD:c","CD"),
 T("T1001","couloir_T","DN",(3,0,0),"couloir en T","DN:k","DN:k","DN:k","DN"),
 T("T1002","couloir_courbe","DN",(3,0,1),"couloir coudé","DN:k","DN:k","DN","DN"),
 T("T1004","porte","DN",(3,0,3),"porte fermée N-S","DN:k","DN","DN:k","DN"),
 T("T1006","salle","DN",(3,1,0),"salle à portes N-S","DN:k","DN","DN:k","DN"),
 T("T1009","escalier","DN",(3,1,3),"escalier descendant N-S","DN:k","DN","DN:k","DN"),
 T("T1011","riviere_sout","DN",(3,1,5),"rivière souterraine N-S","DN:v","DN","DN:v","DN"),
 T("T1012","crypte","DN",(3,2,0),"crypte au sarcophage N-S","DN:k","DN","DN:k","DN"),
 T("T1013","catacombes","DN",(3,2,1),"catacombes, ossements N-S","DN:k","DN","DN:k","DN"),
 T("T1015","autel","DN",(3,2,4),"autel rituel N-S","DN:k","DN","DN:k","DN"),
 T("T1016","caverne","DN",(3,2,5),"caverne (vers Underdark)","DN:k","UD","DN:k","UD"),
]

# ---------------------------------------------------------------------------
# 3) GÉNÉRATION — backtracking + MRV avec compteur d'itérations (v2.5)
# ---------------------------------------------------------------------------
def generer(w, h, seed=None, rotations=True, familles=None, max_retries=MAX_RETRIES,
            max_iter=MAX_ITER):
    """
    Génère une grille w×h (backtracking + MRV) avec PROTECTION anti-boucle infinie.

    CORRECTIF v2.5 :
      - Compteur d'itérations intégré (BacktrackLimit au-delà de max_iter)
      - Restart auto avec seed dérivé (jusqu'à max_retries tentatives)
      - RuntimeError clair si tout échoue (le job passe en "error", pas en boucle)
    Retourne la grille (list[list[(tuile, k, edges)]]).
    """
    pool = [t for t in CATALOGUE if not familles or t["fam"] in familles]
    if not pool:
        raise SystemExit("Aucune tuile dans les familles choisies.")
    variants = [(t, k, rot_edges(t["edges"], k)) for t in pool
                for k in ([0, 1, 2, 3] if rotations else [0])]
    hh, hw = h, w

    base_seed = seed if seed is not None else random.randrange(10 ** 6)
    last_err = None

    for attempt in range(max_retries):
        cur_seed = base_seed + attempt * 10007
        rng = random.Random(cur_seed)
        grid = [[None] * w for _ in range(h)]
        libres = [(x, y) for y in range(h) for x in range(w)]
        counter = [0]

        def candidats(x, y):
            out = []
            for v in variants:
                e = v[2]
                if y > 0    and grid[y-1][x] is not None and not compat(e[0], grid[y-1][x][2][2]): continue
                if y+1 < hh and grid[y+1][x] is not None and not compat(e[2], grid[y+1][x][2][0]): continue
                if x > 0    and grid[y][x-1] is not None and not compat(e[3], grid[y][x-1][2][1]): continue
                if x+1 < hw and grid[y][x+1] is not None and not compat(e[1], grid[y][x+1][2][3]): continue
                out.append(v)
            return out

        def bt():
            counter[0] += 1
            if counter[0] > max_iter:
                raise BacktrackLimit(f"dépassé {max_iter} itérations")
            if not libres:
                return True
            meil = None; mc = None
            for i, (x, y) in enumerate(libres):
                c = candidats(x, y)
                if not c:
                    return False
                if mc is None or len(c) < len(mc):
                    meil, mc = i, c
                if len(mc) == 1:
                    break
            x, y = libres.pop(meil)
            for ch in rng.sample(mc, len(mc)):
                grid[y][x] = ch
                if bt():
                    return True
                grid[y][x] = None
            libres.insert(meil, (x, y))
            return False

        try:
            if bt():
                print(f"[generer] OK {w}×{h} seed={cur_seed} itérations={counter[0]}")
                return grid
            last_err = f"impasse après {counter[0]} itérations (seed={cur_seed})"
            print(f"[generer] {last_err} — seed dérivé")
        except BacktrackLimit as e:
            last_err = str(e)
            print(f"[generer] {e} (seed={cur_seed}) — seed dérivé")
        except RecursionError:
            last_err = "récursion trop profonde"
            print(f"[generer] {last_err} (seed={cur_seed}) — seed dérivé")

    raise RuntimeError(
        f"generer({w},{h}) impossible après {max_retries} tentatives. "
        f"Dernier problème : {last_err}. "
        f"Vérifiez les dimensions (min 5×5) ou changez de seed."
    )

# ---------------------------------------------------------------------------
# 4) RENDUS (Pillow)
# ---------------------------------------------------------------------------
try:
    from PIL import Image, ImageDraw
except ImportError:
    Image=None
MARGE=12
FAM_COLORS={"PL":(168,208,141),"FO":(88,140,88),"DE":(232,201,127),"MO":(176,160,144),
 "MA":(122,146,110),"EA":(111,168,220),"TU":(235,244,248),"JU":(72,150,102),
 "UD":(95,95,110),"DN":(141,141,157),"VI":(217,179,141),"CD":(224,185,138)}
CROSS_COL={"r":(122,74,31),"c":(170,120,70),"v":(63,127,191),"p":(107,74,47),"u":(120,120,120),"k":(90,90,90)}
CROSS_WID={"r":7,"c":4,"v":6,"p":5,"u":6,"k":6}

def rendu_schema(grid,cell=72):
    h=len(grid); w=len(grid[0])
    img=Image.new("RGB",(w*cell+2*MARGE,h*cell+2*MARGE),(250,247,238))
    d=ImageDraw.Draw(img)
    for y,row in enumerate(grid):
        for x,(t,k,e) in enumerate(row):
            x0,y0=MARGE+x*cell,MARGE+y*cell
            d.rectangle([x0,y0,x0+cell,y0+cell],fill=FAM_COLORS[t["fam"]],outline=(60,60,60))
            cx,cy=x0+cell//2,y0+cell//2
            mids=[(cx,y0),(x0+cell,cy),(cx,y0+cell),(x0,cy)]
            for i,(terr,trav) in enumerate(e):
                if trav: d.line([mids[i],(cx,cy)],fill=CROSS_COL[trav],width=CROSS_WID[trav])
            d.text((x0+3,y0+3),t["id"],fill=(30,30,30))
            if k: d.text((x0+cell-16,y0+3),"r%d"%k,fill=(30,30,30))
    return img

SHEET_LAYOUT={1:(3,6),2:(4,4),3:(3,6),5:(3,6),6:(4,4),8:(4,6),9:(3,6),10:(3,6),11:(3,6),12:(3,6),14:(3,6)}
def _crop(t,sheets_dir,cell):
    if not sheets_dir or t["src"][0] not in SHEET_LAYOUT: return None
    path=os.path.join(sheets_dir,"planche_P%02d.png"%t["src"][0])
    if not os.path.exists(path): return None
    sh=Image.open(path); rows,cols=SHEET_LAYOUT[t["src"][0]]
    tw,th=sh.width//cols,sh.height//rows
    r,c=t["src"][1],t["src"][2]
    return sh.crop((c*tw,r*th,(c+1)*tw,(r+1)*th)).resize((cell,cell))
def rendu_images(grid,cell=256,sheets_dir=None):
    h=len(grid); w=len(grid[0])
    img=Image.new("RGB",(w*cell,h*cell),(40,40,40))
    for y,row in enumerate(grid):
        for x,(t,k,e) in enumerate(row):
            c=_crop(t,sheets_dir,cell)
            if c is None:
                s=rendu_schema([[(t,k,e)]],cell)
                img.paste(s.crop((MARGE,MARGE,MARGE+cell,MARGE+cell)),(x*cell,y*cell)); continue
            if k: c=c.rotate(-90*k)
            img.paste(c,(x*cell,y*cell))
    return img
def exporter_tuiles(sheets_dir,out_dir,cell=256):
    os.makedirs(out_dir,exist_ok=True); n=0
    for t in CATALOGUE:
        c=_crop(t,sheets_dir,cell)
        if c is None: c=rendu_schema([[(t,0,t["edges"])]],cell)
        c.save(os.path.join(out_dir,"%s_%s.png"%(t["id"],t["nom"])))
        n+=1
    return n

# ---------------------------------------------------------------------------
# 5) HISTORIQUE DES CHARTES + RÈGLES
# ---------------------------------------------------------------------------
HISTORIQUE=[
 ("P01","Terrains naturels","plaines, forêts, lacs, déserts, montagnes, marais, volcan, oasis, glacier."),
 ("P02","Connecteurs","routes, chemins, carrefours, rivières, ponts, confluents raccordés aux bords."),
 ("P03","Donjons & catacombes","couloirs, portes, salles, escalier, crypte, autel, caverne."),
 ("P04","Structures (surcouche)","châteaux, tours, villes, villages, camps, nécropole."),
 ("P05","Côtes / îles / mer","plages, falaises, estuaires, récifs, ports, phares, baies, détroits."),
 ("P06","Toundra / neige","neige, lac gelé, igloos, source chaude, grotte de glace, tanière."),
 ("P07","Underdark (carré)","cité drow, champignons lumineux, cristaux, magma, forge duergar."),
 ("P08","Village","ruelles, puits, marché, chapelle, pâtures, palissades, moulin."),
 ("P09","Ville","rues pavées, marché, cathédrale, canal, remparts, quais, places."),
 ("P10","Jungle","canopée, ruines, rivière, pyramide, mangrove, pont de singe, cénote, grotte."),
 ("P11","Montagnes & cols","pics, cols, crêtes, ponts de gouffre, tunnels, cascades."),
 ("P12","Marécages profonds","mares noires, passerelles, feux follets, chenaux, cabane engloutie."),
 ("P13","Icônes étendues","auberge isolée, tour de guet, cromlech, repaire de dragon + rappels."),
 ("P14","Ville désertique","kasbah, bazar, minaret, mosquée, caravansérail, fontaine, rigoles."),
 ("P15","Batailles terrestres","A passerelle du marais, B col de montagne, C cour d'auberge."),
 ("P16","Batailles navales","A abordage, B récifs, C crique d'embuscade."),
 ("P17","Frontières politiques","hex pointillés colorés, pierres-frontières, péages, 6 blasons."),
 ("P18","Underdark hex","cité drow, champignons, cristaux, magma, gouffres, pont, toile géante."),
 ("P19","Tuiles hex de base","17 hex de biomes + connecteurs rivière/pont/passerelle."),
 ("P20","Poursuite navale & météo","A poursuite en tempête, B maelström, C banc de brume."),
 ("P21","Bataille urbaine","A pont de ville, B place de marché, C remparts."),
 ("P22","Intérieurs — plan plongé (v3.0)","double trait, hachures externes, connexions 1/5, objets à plat."),
 ("M1–M8","Cartes & atlas","cartes assemblées, hexmaps 5/25/100 km, atlas d'Aeloria imbriqué."),
]
CHARTE=[
 "Style global : encre + aquarelle, vue de dessus/isométrique ; planches fond sombre à bord noir ; cartes sur parchemin ; légendes en français + rose des vents.",
 "Voies terrestres : double trait brun continu = route/caravanière ; tirets bruns = chemin/piste ; pointillés = sentier.",
 "Voies maritimes : tirets bleus reliant des ancres (ports), jamais sur la terre.",
 "Icônes : village (maisons+clocher), ville fortifiée, château à bannière, donjon = crâne, ruines = colonnes, bataille = épées, port = ancre, cromlech, auberge, tour de guet, repaire de dragon.",
 "Politique : frontières pointillées colorées par royaume, blason à la capitale, péage au franchissement.",
]

# ---------------------------------------------------------------------------
# 6) EXPORT MARKDOWN
# ---------------------------------------------------------------------------
def export_markdown(grid,seed,path_png,path_md):
    L=["# Carte géomorphe — seed %s (%dx%d)"%(seed,len(grid[0]),len(grid)),
       "![carte](%s)"%os.path.basename(path_png),"","## Grille (ID·rotation)",""]
    L.append("| "+" | ".join("x%d"%x for x in range(len(grid[0])))+" |")
    L.append("|"+"---|"*len(grid[0]))
    for y,row in enumerate(grid):
        L.append("| y%d |"%y+" | ".join("%s·r%d"%(t["id"],k) for t,k,e in row)+" |")
    L+=["","## Catalogue des tuiles","",
        "| ID | Nom | Famille | H | B | G | D | Source | Description |","|---|"+"---|"*9]
    for t in CATALOGUE:
        H,D,B,G=t["edges"]
        f=lambda e:"%s%s"%(e[0],(":"+e[1]) if e[1] else "")
        L.append("| %s | %s | %s | %s | %s | %s | %s | P%02d·L%d·C%d | %s |"%(
            t["id"],t["nom"],t["fam"],f(H),f(B),f(G),f(D),t["src"][0],t["src"][1],t["src"][2],t["desc"]))
    L+=["","## Standard de connexion","",
        "Chaque arête porte un code `(TERRAIN, TRAVERSÉE)`. Deux tuiles voisines sont compatibles ssi :",
        "1. traversées identiques (une route continue une route…) ; 2. paire de terrains autorisée par la matrice.",
        "Rotation horaire k×90° : `(H,D,B,G) → (G,H,D,B)` appliqué k fois.","",
        "### Matrice de raccord (terrains)","","| "+" | ".join(TERRAINS)+" |","|"+"---|"*len(TERRAINS)]
    for a in TERRAINS:
        L.append("| %s |"%a+" | ".join("✓" if b in MATRICE[a] else "·" for b in TERRAINS)+" |")
    L+=["","### Codes traversées","","| Code | Sens |","|---|---|"]
    for k,v in TRAVERSEES.items(): L.append("| %s | %s |"%(k or "—",v))
    L+=["","## Historique complet des chartes graphiques",""]
    for ref,tit,txt in HISTORIQUE: L.append("- **%s — %s** : %s"%(ref,tit,txt))
    L+=["","### Règles de charte",""]+["- "+c for c in CHARTE]
    open(path_md,"w",encoding="utf-8").write("\n".join(L))

# ---------------------------------------------------------------------------
# 7) CLI
# ---------------------------------------------------------------------------
if __name__=="__main__":
    ap=argparse.ArgumentParser(description="Générateur de cartes géomorphes (backtracking + matrice de raccord)")
    ap.add_argument("--w",type=int,default=8); ap.add_argument("--h",type=int,default=6)
    ap.add_argument("--seed",type=int,default=None)
    ap.add_argument("--cell",type=int,default=0,help="px/case (défaut : 72 schéma, 256 images)")
    ap.add_argument("--mode",choices=["schema","images"],default="schema")
    ap.add_argument("--sheets-dir",default=None,help="dossier des planches planche_P01.png …")
    ap.add_argument("--familles",default=None,help="ex : PL,FO,DE,MO,MA,EA,TU,JU,UD,DN,VI,CD")
    ap.add_argument("--out",default="carte.png")
    ap.add_argument("--export-tiles",action="store_true",help="découpe chaque tuile en PNG nommé par ID")
    ap.add_argument("--tiles-dir",default="tuiles")
    a=ap.parse_args()
    if Image is None: sys.exit("Pillow requis : pip install pillow")
    if a.export_tiles:
        print("%d tuiles exportées dans %s/"%(exporter_tuiles(a.sheets_dir,a.tiles_dir),a.tiles_dir))
    seed=a.seed if a.seed is not None else random.randrange(10**6)
    fam=a.familles.split(",") if a.familles else None
    grid=generer(a.w,a.h,seed=seed,familles=fam)
    cell=a.cell or (256 if a.mode=="images" else 72)
    img=rendu_images(grid,cell=cell,sheets_dir=a.sheets_dir) if a.mode=="images" else rendu_schema(grid,cell=cell)
    img.save(a.out)
    md=os.path.splitext(a.out)[0]+".md"
    export_markdown(grid,seed,a.out,md)
    print("seed=%s  PNG=%s  Markdown=%s"%(seed,a.out,md))
