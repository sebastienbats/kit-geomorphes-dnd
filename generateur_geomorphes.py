#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""KIT GÉOMORPHES D&D — socle : catalogue, codes, matrice de raccord, rotations, backtracking+MRV,
rendus schéma/images, exports PNG+MD, historique des chartes. pip install pillow"""
import random, argparse, os, sys
TERRAINS={"PL":"plaine","FO":"forêt","DE":"désert","MO":"montagne","MA":"marais","EA":"eau","TU":"toundra/neige","JU":"jungle","UD":"underdark","DN":"donjon","VI":"village/ville","CD":"cité désertique"}
TRAVERSEES={None:"—","r":"route","c":"chemin/piste","v":"rivière/chenal","p":"passerelle","u":"col/tunnel","k":"couloir"}
MATRICE={t:set() for t in TERRAINS}
def _allow(a,*bs):
    for b in bs: MATRICE[a].add(b); MATRICE[b].add(a)
_allow("PL","PL","FO","DE","MA","TU","JU","VI","EA","MO","CD");_allow("FO","FO","JU","MO","TU","VI")
_allow("DE","DE","MO","EA","CD");_allow("MO","MO","TU","EA","UD");_allow("MA","MA","EA","FO")
_allow("EA","EA","TU","VI","CD");_allow("TU","TU");_allow("JU","JU","EA","MA");_allow("UD","UD")
_allow("DN","DN","UD");_allow("VI","VI");_allow("CD","CD")
def parse_edge(s):
    t,x=s.split(":") if ":" in s else (s,None); return (t,x)
def compat(e1,e2): return e1[1]==e2[1] and e2[0] in MATRICE[e1[0]]
def rot_edges(edges,k):
    for _ in range(k%4):
        H,D,B,G=edges; edges=(G,H,D,B)
    return edges
def T(tid,nom,fam,src,desc,H,D,B,G):
    return {"id":tid,"nom":nom,"fam":fam,"src":src,"desc":desc,"edges":tuple(parse_edge(s) for s in (H,D,B,G))}
CATALOGUE=[
 T("T001","plaine","PL",(1,0,0),"prairie","PL","PL","PL","PL"),T("T002","foret","FO",(1,0,1),"bois feuillu","FO","FO","FO","FO"),
 T("T003","lac","PL",(1,0,2),"lac rive SO","PL","EA","EA","PL"),T("T004","dunes","DE",(1,0,3),"dunes","DE","DE","DE","DE"),
 T("T005","montagne","MO",(1,0,4),"pics","MO","MO","MO","MO"),T("T007","marais","MA",(1,1,0),"marais roseaux","MA","MA","MA","MA"),
 T("T008","marais_chenal","MA",(1,1,1),"chenal","MA","MA:v","MA:v","MA"),T("T009","volcan","MO",(1,1,2),"volcan","MO","MO","MO","MO"),
 T("T012","riviere","PL",(1,1,5),"rivière N-S","EA:v","PL","EA:v","PL"),T("T014","cultures","PL",(1,2,1),"cultures","PL","PL","PL","PL"),
 T("T017","oasis","DE",(1,2,4),"oasis","DE","DE","DE","DE"),T("T018","glacier","TU",(1,2,5),"glacier","TU","TU","TU","TU"),
 T("T101","route_droite","PL",(2,0,0),"route N-S","PL:r","PL","PL:r","PL"),T("T102","route_courbe","PL",(2,0,1),"route courbe","PL:r","PL:r","PL","PL"),
 T("T103","carrefour","PL",(2,0,2),"carrefour","PL:r","PL:r","PL:r","PL:r"),T("T104","route_T","PL",(2,0,3),"T","PL:r","PL:r","PL","PL:r"),
 T("T105","riviere_sinueuse","PL",(2,1,0),"rivière sinueuse","EA:v","PL","EA:v","PL"),T("T106","piste","PL",(2,1,1),"piste N-S","PL:c","PL","PL:c","PL"),
 T("T107","pont_route","PL",(2,1,2),"pont route","EA:v","PL:r","EA:v","PL:r"),T("T109","pont_chemin","PL",(2,2,0),"pont chemin","EA:v","PL:c","EA:v","PL:c"),
 T("T111","riviere_courbe","PL",(2,2,2),"rivière coudée","EA:v","EA:v","PL","PL"),T("T113","confluent","PL",(2,3,0),"confluent","EA:v","EA:v","EA:v","PL"),
 T("T116","embranch_ruines","PL",(2,3,3),"embranch. ruines","PL:c","PL:c","PL","PL:c"),
 T("T201","mer","EA",(5,0,0),"mer","EA","EA","EA","EA"),T("T203","plage","EA",(5,0,2),"plage","EA","EA","PL","PL"),
 T("T204","falaise","EA",(5,0,3),"falaise","MO","EA","EA","MO"),T("T206","ile_palmier","EA",(5,0,5),"île","EA","EA","EA","EA"),
 T("T208","recif","EA",(5,1,1),"récif","EA","EA","EA","EA"),T("T210","port_ponton","EA",(5,1,3),"port","EA","EA","PL","PL"),
 T("T212","baie","EA",(5,1,5),"baie","EA","EA","PL","PL"),T("T217","detroit","EA",(5,2,5),"détroit","EA:v","EA","EA:v","EA"),
 T("T301","neige","TU",(6,0,0),"neige","TU","TU","TU","TU"),T("T304","sapiniere_neige","TU",(6,0,3),"sapins neige","TU","TU","TU","TU"),
 T("T306","piste_neige","TU",(6,1,1),"piste neige","TU:c","TU","TU:c","TU"),T("T307","igloos","TU",(6,1,2),"igloos","TU","TU","TU","TU"),
 T("T309","grotte_glace","TU",(6,2,2),"grotte glace","TU","TU","TU","TU"),
 T("T401","pic","MO",(11,0,0),"pic","MO","MO","MO","MO"),T("T402","col","MO",(11,0,1),"col","MO:u","MO","MO:u","MO"),
 T("T403","crete","MO",(11,0,2),"crête","MO:c","MO","MO:c","MO"),T("T404","pont_gouffre","MO",(11,0,3),"pont gouffre","MO:c","MO","MO:c","MO"),
 T("T407","lac_montagne","MO",(11,1,0),"lac montagne","MO","EA","EA","MO"),T("T408","cascade","MO",(11,1,1),"cascade","EA:v","MO","EA:v","MO"),
 T("T410","tunnel","MO",(11,1,3),"tunnel","MO:u","MO","MO:u","MO"),
 T("T501","mare_noire","MA",(12,0,0),"mare noire","MA","MA","MA","MA"),T("T506","chenal_vase","MA",(12,0,5),"chenal vase","MA:v","MA","MA:v","MA"),
 T("T507","passerelle_follets","MA",(12,1,0),"passerelle follets","MA:p","MA","MA:p","MA"),T("T509","passerelle","MA",(12,1,2),"passerelle","MA:p","MA","MA:p","MA"),
 T("T511","roseliere","MA",(12,1,5),"roselière","MA","MA","MA","MA"),T("T513","cabane","MA",(12,2,2),"cabane","MA","MA","MA","MA"),
 T("T514","chenal","MA",(12,2,5),"chenal","MA:v","MA","MA:v","MA"),
 T("T601","canopee","JU",(10,0,0),"canopée","JU","JU","JU","JU"),T("T604","riviere_jungle","JU",(10,0,3),"rivière jungle","EA:v","JU","EA:v","JU"),
 T("T605","piste_jungle","JU",(10,0,4),"piste jungle","JU:c","JU","JU:c","JU"),T("T609","pyramide","JU",(10,1,3),"pyramide","JU","JU","JU","JU"),
 T("T611","mangrove","JU",(10,1,5),"mangrove","JU","EA","EA","JU"),T("T612","pont_singe","JU",(10,2,0),"pont singe","JU:c","JU","JU:c","JU"),
 T("T614","grotte_jungle","JU",(10,2,5),"grotte jungle","JU","JU","JU","UD"),
 T("T701","ruelle","VI",(8,0,0),"ruelle","VI:c","VI","VI:c","VI"),T("T702","voie_courbe","VI",(8,0,1),"voie courbe","VI:c","VI:c","VI","VI"),
 T("T703","carrefour_puits","VI",(8,0,2),"carrefour puits","VI:c","VI:c","VI:c","VI:c"),T("T704","marche_village","VI",(8,0,3),"marché","VI:c","VI:c","VI:c","VI:c"),
 T("T706","chapelle","VI",(8,0,5),"chapelle","VI:c","VI","VI:c","VI"),T("T708","paturage","VI",(8,1,1),"pâturage","VI","VI","VI","VI"),
 T("T711","palissade_portail","VI",(8,2,5),"palissade","VI:c","VI","VI:c","VI"),T("T713","moulin","VI",(8,3,4),"moulin","VI:c","EA:v","VI:c","EA:v"),
 T("T801","rue_pavee","VI",(9,0,0),"rue pavée","VI:r","VI","VI:r","VI"),T("T803","carrefour_ville","VI",(9,0,2),"carrefour ville","VI:r","VI:r","VI:r","VI:r"),
 T("T804","marche_ville","VI",(9,0,3),"marché ville","VI:r","VI:r","VI:r","VI:r"),T("T806","canal_pont","VI",(9,0,5),"canal+pont","VI:r","EA:v","VI:r","EA:v"),
 T("T807","porte_remparts","VI",(9,1,0),"porte remparts","VI:r","VI","VI:r","VI"),T("T809","place_fontaine","VI",(9,2,1),"place fontaine","VI:r","VI:r","VI:r","VI:r"),
 T("T810","quais","VI",(9,2,5),"quais","VI:r","EA:v","VI:r","EA:v"),
 T("T901","kasbah","CD",(14,0,0),"kasbah","CD","CD","CD","CD"),T("T902","bazar","CD",(14,0,1),"bazar","CD:c","CD:c","CD:c","CD:c"),
 T("T905","porte_monumentale","CD",(14,0,4),"porte","CD:c","CD","CD:c","CD"),T("T906","caravanserail","CD",(14,0,5),"caravansérail","CD:c","CD","CD:c","CD"),
 T("T907","ruelles_kasbah","CD",(14,1,0),"ruelles kasbah","CD:c","CD","CD:c","CD"),T("T908","place_fontaine_cd","CD",(14,1,2),"place fontaine","CD:c","CD:c","CD:c","CD:c"),
 T("T911","rigoles","CD",(14,2,0),"rigoles","CD:c","EA:v","CD:c","EA:v"),T("T913","caravane","CD",(14,2,5),"caravane","CD:c","CD","CD:c","CD"),
 T("T1001","couloir_T","DN",(3,0,0),"couloir T","DN:k","DN:k","DN:k","DN"),T("T1002","couloir_courbe","DN",(3,0,1),"couloir coude","DN:k","DN:k","DN","DN"),
 T("T1004","porte","DN",(3,0,3),"porte","DN:k","DN","DN:k","DN"),T("T1006","salle","DN",(3,1,0),"salle","DN:k","DN","DN:k","DN"),
 T("T1009","escalier","DN",(3,1,3),"escalier","DN:k","DN","DN:k","DN"),T("T1011","riviere_sout","DN",(3,1,5),"riv. souterraine","DN:v","DN","DN:v","DN"),
 T("T1012","crypte","DN",(3,2,0),"crypte","DN:k","DN","DN:k","DN"),T("T1013","catacombes","DN",(3,2,1),"catacombes","DN:k","DN","DN:k","DN"),
 T("T1015","autel","DN",(3,2,4),"autel","DN:k","DN","DN:k","DN"),T("T1016","caverne","DN",(3,2,5),"caverne","DN:k","UD","DN:k","UD")]
def generer(w,h,seed=None,rotations=True,familles=None):
    rng=random.Random(seed)
    pool=[t for t in CATALOGUE if not familles or t["fam"] in familles]
    if not pool: raise SystemExit("Aucune tuile dans les familles choisies.")
    variants=[(t,k,rot_edges(t["edges"],k)) for t in pool for k in ([0,1,2,3] if rotations else [0])]
    grid=[[None]*w for _ in range(h)]; libres=[(x,y) for y in range(h) for x in range(w)]
    def candidats(x,y):
        out=[]
        for v in variants:
            e=v[2]
            if y>0 and not compat(e[0],grid[y-1][x][2][2]): continue
            if x>0 and not compat(e[3],grid[y][x-1][2][1]): continue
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
        libres.insert(meil,(x,y)); return False
    if not bt(): raise SystemExit("Impasse globale : autre seed, plus de tuiles ou moins de contraintes.")
    return grid
try:
    from PIL import Image, ImageDraw
except ImportError:
    Image=None
MARGE=12
FAM_COLORS={"PL":(168,208,141),"FO":(88,140,88),"DE":(232,201,127),"MO":(176,160,144),"MA":(122,146,110),"EA":(111,168,220),"TU":(235,244,248),"JU":(72,150,102),"UD":(95,95,110),"DN":(141,141,157),"VI":(217,179,141),"CD":(224,185,138)}
CROSS_COL={"r":(122,74,31),"c":(170,120,70),"v":(63,127,191),"p":(107,74,47),"u":(120,120,120),"k":(90,90,90)}
CROSS_WID={"r":7,"c":4,"v":6,"p":5,"u":6,"k":6}
def rendu_schema(grid,cell=72):
    h=len(grid); w=len(grid[0])
    img=Image.new("RGB",(w*cell+2*MARGE,h*cell+2*MARGE),(250,247,238)); d=ImageDraw.Draw(img)
    for y,row in enumerate(grid):
        for x,(t,k,e) in enumerate(row):
            x0,y0=MARGE+x*cell,MARGE+y*cell
            d.rectangle([x0,y0,x0+cell,y0+cell],fill=FAM_COLORS[t["fam"]],outline=(60,60,60))
            cx,cy=x0+cell//2,y0+cell//2; mids=[(cx,y0),(x0+cell,cy),(cx,y0+cell),(x0,cy)]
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
    sh=Image.open(path); rows,cols=SHEET_LAYOUT[t["src"][0]]; tw,th=sh.width//cols,sh.height//rows
    r,c=t["src"][1],t["src"][2]
    return sh.crop((c*tw,r*th,(c+1)*tw,(r+1)*th)).resize((cell,cell))
def rendu_images(grid,cell=256,sheets_dir=None):
    h=len(grid); w=len(grid[0]); img=Image.new("RGB",(w*cell,h*cell),(40,40,40))
    for y,row in enumerate(grid):
        for x,(t,k,e) in enumerate(row):
            c=_crop(t,sheets_dir,cell)
            if c is None:
                s=rendu_schema([[(t,k,e)]],cell); img.paste(s.crop((MARGE,MARGE,MARGE+cell,MARGE+cell)),(x*cell,y*cell)); continue
            if k: c=c.rotate(-90*k)
            img.paste(c,(x*cell,y*cell))
    return img
def exporter_tuiles(sheets_dir,out_dir,cell=256):
    os.makedirs(out_dir,exist_ok=True); n=0
    for t in CATALOGUE:
        c=_crop(t,sheets_dir,cell)
        if c is None: c=rendu_schema([[(t,0,t["edges"])]],cell)
        c.save(os.path.join(out_dir,"%s_%s.png"%(t["id"],t["nom"]))); n+=1
    return n
HISTORIQUE=[("P01","Terrains naturels","plaines, forêts, lacs, déserts, montagnes, marais, volcan, oasis, glacier."),
 ("P02","Connecteurs","routes, chemins, carrefours, rivières, ponts, confluents."),("P03","Donjons & catacombes","couloirs, portes, salles, escalier, crypte, autel, caverne."),
 ("P04","Structures","châteaux, tours, villes, villages, camps, nécropole."),("P05","Côtes / îles / mer","plages, falaises, récifs, ports, phares, baies, détroits."),
 ("P06","Toundra / neige","neige, lac gelé, igloos, grotte de glace."),("P07","Underdark (carré)","cité drow, cristaux, magma, forge duergar."),
 ("P08","Village","ruelles, puits, marché, chapelle, moulin."),("P09","Ville","rues, cathédrale, canal, remparts, quais."),
 ("P10","Jungle","canopée, pyramide, mangrove, pont de singe, cénote."),("P11","Montagnes & cols","pics, cols, ponts de gouffre, tunnels, cascades."),
 ("P12","Marécages profonds","mares noires, passerelles, feux follets, cabane engloutie."),("P13","Icônes étendues","auberge, tour de guet, cromlech, repaire de dragon."),
 ("P14","Ville désertique","kasbah, bazar, mosquée, caravansérail, fontaine."),("P15","Batailles terrestres","A passerelle, B col, C cour d'auberge."),
 ("P16","Batailles navales","A abordage, B récifs, C crique."),("P17","Frontières politiques","hex pointillés, péages, 6 blasons."),
 ("P18","Underdark hex","cité drow, champignons, cristaux, gouffres, pont."),("P19","Tuiles hex de base","17 hex + connecteurs."),
 ("P20","Poursuite navale & météo","A tempête, B maelström, C brume."),("P21","Bataille urbaine","A pont, B place, C remparts."),
 ("P22","Intérieurs — plan plongé (v3.0)","double trait, hachures, connexions 1/5, objets à plat."),("M1–M8","Cartes & atlas","hexmaps 5/25/100 km, atlas d'Aeloria.")]
CHARTE=["Style : encre + aquarelle, vue dessus/isométrique ; planches fond sombre ; cartes parchemin ; légendes FR + rose des vents.",
 "Routes = double trait brun ; pistes = tirets bruns ; voies maritimes = tirets bleus entre ancres.",
 "Icônes : village, ville fortifiée, château à bannière, donjon = crâne, ruines, épées, ancre, cromlech, auberge, tour de guet, repaire de dragon.",
 "Politique : frontières pointillées colorées, blason à la capitale, péage au franchissement."]
def export_markdown(grid,seed,path_png,path_md):
    L=["# Carte géomorphe — seed %s (%dx%d)"%(seed,len(grid[0]),len(grid)),"![carte](%s)"%os.path.basename(path_png),"","## Grille (ID·rotation)",""]
    L.append("| "+" | ".join("x%d"%x for x in range(len(grid[0])))+" |"); L.append("|"+"---|"*len(grid[0]))
    for y,row in enumerate(grid): L.append("| y%d |"%y+" | ".join("%s·r%d"%(t["id"],k) for t,k,e in row)+" |")
    L+=["","## Catalogue","","| ID | Nom | Fam | H | B | G | D | Source | Desc |","|---|"+"---|"*8]
    for t in CATALOGUE:
        H,D,B,G=t["edges"]; f=lambda e:"%s%s"%(e[0],(":"+e[1]) if e[1] else "")
        L.append("| %s | %s | %s | %s | %s | %s | %s | P%02d·L%d·C%d | %s |"%(t["id"],t["nom"],t["fam"],f(H),f(B),f(G),f(D),t["src"][0],t["src"][1],t["src"][2],t["desc"]))
    L+=["","## Standard de connexion","","Arête = (TERRAIN, TRAVERSÉE) ; compatible ssi traversées égales ET paire autorisée. Rotation k×90° : (H,D,B,G)→(G,H,D,B).","",
        "### Matrice de raccord","","| "+" | ".join(TERRAINS)+" |","|"+"---|"*len(TERRAINS)]
    for a in TERRAINS: L.append("| %s |"%a+" | ".join("✓" if b in MATRICE[a] else "·" for b in TERRAINS)+" |")
    L+=["","### Traversées","","| Code | Sens |","|---|---|"]+["| %s | %s |"%(k or "—",v) for k,v in TRAVERSEES.items()]
    L+=["","## Historique des chartes",""]+["- **%s — %s** : %s"%(r,t,x) for r,t,x in HISTORIQUE]+["","### Charte",""]+["- "+c for c in CHARTE]
    open(path_md,"w",encoding="utf-8").write("\n".join(L))
if __name__=="__main__":
    ap=argparse.ArgumentParser(); ap.add_argument("--w",type=int,default=8); ap.add_argument("--h",type=int,default=6)
    ap.add_argument("--seed",type=int,default=None); ap.add_argument("--cell",type=int,default=0)
    ap.add_argument("--mode",choices=["schema","images"],default="schema"); ap.add_argument("--sheets-dir",default=None)
    ap.add_argument("--familles",default=None); ap.add_argument("--out",default="carte.png")
    ap.add_argument("--export-tiles",action="store_true"); ap.add_argument("--tiles-dir",default="tuiles")
    a=ap.parse_args()
    if Image is None: sys.exit("Pillow requis : pip install pillow")
    if a.export_tiles: print("%d tuiles → %s/"%(exporter_tuiles(a.sheets_dir,a.tiles_dir),a.tiles_dir))
    seed=a.seed if a.seed is not None else random.randrange(10**6)
    grid=generer(a.w,a.h,seed=seed,familles=a.familles.split(",") if a.familles else None)
    cell=a.cell or (256 if a.mode=="images" else 72)
    img=rendu_images(grid,cell=cell,sheets_dir=a.sheets_dir) if a.mode=="images" else rendu_schema(grid,cell=cell)
    img.save(a.out); md=os.path.splitext(a.out)[0]+".md"; export_markdown(grid,seed,a.out,md)
    print("seed=%s PNG=%s MD=%s"%(seed,a.out,md))
