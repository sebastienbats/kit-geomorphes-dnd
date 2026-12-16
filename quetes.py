#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
QUÊTES — générateur branché sur la chronique & les péages (consolidé).
Chaque quête dérive d'un ÉTAT RÉEL de la carte :
  * péage détruit  → reprise / enquête          * péage fermé   → contrebande / diplomatie
  * péage franc    → ordre / protection         * axe dangereux → escorte / chasse
  * paire en guerre→ sauvetage / message / recon * tuile DN      → exploration (Intérieur P22)
  * événement de chronique (pacte, révolte)     → quête « écho »
Les scènes renvoient vers les planches du kit (P02 routes, P15/P21/P20 batailles, P22 Intérieurs).
Correctifs consolidés : clés constructeurs préfixées "peage_"+etat (KeyError 'ferme'),
signature src uniforme avec défaut, garde sur kinds inconnus.
CLI : python quetes.py --seed 7 --ans 8 --n 6 --out quetes.md
"""
import random, os, argparse
import rencontres_dyn as R
import interieur as I

COMP=["Le commanditaire cache une partie de la vérité (un second péage est impliqué).",
 "Une compagnie rivale arrive la première — ou pille la première.",
 "La météo tourne : tirez sur la table P20.",
 "Les péagers voisins exigent leur part de la récompense.",
 "Un culte tire les ficelles dans l'ombre.",
 "Le vrai coupable est l'intendant du commanditaire.",
 "La guerre/l'embargo bascule au pire moment (relancez la chronique)."]
CMD=["châtelain de {cap}","prévôt de {cap}","maître de guilde","reine des contrebandiers",
 "héraut de {roy}","évêque de {cap}","maître caravanier de {cap}"]

def _cmd(rng,fiches,roy):
    f=fiches[roy%len(fiches)]
    return rng.choice(CMD).format(cap=f["capitale"],roy=f["nom"])
def _scenes(rng,A,B,prof,fin):
    s=["Voyage : axe %s–%s (tables rencontres_dyn)"%(A,B)]
    s.append(rng.choice(["P15-B : embuscade au col","P15-A : passerelle du marais",
                         "P21-A : barricade au pont","P21-B : émeute sur la place"]))
    s.append("Intérieur (P22) : profil %s"%prof)
    s.append(fin)
    return s
def mk(qid,kind,titre,acc,obj,ant,lieu,coord,recomp,scenes,src,cmd):
    return {"id":"Q%02d"%qid,"type":kind,"titre":titre,"accroche":acc,"objectif":obj,"antagoniste":ant,
            "lieu":lieu,"coord":list(coord),"reward":recomp,"complications":random.sample(COMP,2),
            "scenes":scenes,"source":src,"commanditaire":cmd}

# ---------------------------------------------------------------------------
# Constructeurs par situation (signature uniforme : rng, obj, monde, fiches, qid, src="")
# ---------------------------------------------------------------------------
def c_peage_detruit(rng,p,monde,fiches,qid,src=""):
    k=p["pair"]; A,B=fiches[k[0]]["nom"],fiches[k[1]]["nom"]; lieu="péage de %s"%p["nom"]
    fam=monde["grid"][p["y"]][p["x"]][0]["fam"]
    prof=I.profil_pour({"id":"x","fam":fam}) or "donjon"
    if rng.random()<.6:
        return mk(qid,"reprise","Reprendre %s"%lieu,
          "Depuis le sac, la route déviée est rançonnée ; les caravanes ne passent plus.",
          "Chasser les squatteurs et rétablir le passage.",
          rng.choice(["chef des squatteurs","seigneur des charognards","pilleur à la solde de %s"%B]),
          lieu,(p["x"],p["y"]),120,_scenes(rng,A,B,prof,"Assaut : P21-C (remparts/palissades)"),src,_cmd(rng,fiches,k[0]))
    return mk(qid,"enquete","Qui a détruit %s ?"%lieu,
      "Les cendres fument encore ; %s jure n'y être pour rien."%B,
      "Prouver le sabotage avant que la guerre ne reprenne.","agent saboteur masqué",
      lieu,(p["x"],p["y"]),150,_scenes(rng,A,B,prof,"Enquête : Intérieur crypte + P03"),src,_cmd(rng,fiches,k[1]))
def c_peage_ferme(rng,p,monde,fiches,qid,src=""):
    k=p["pair"]; A,B=fiches[k[0]]["nom"],fiches[k[1]]["nom"]; lieu="péage de %s"%p["nom"]
    if rng.random()<.5:
        return mk(qid,"contrebande","Franchir %s fermé"%lieu,
          "L'embargo affame %s ; une cargaison doit passer."%B,
          "Escorter un convoi de contrebande par les pistes (dangereuses).","capitaine des douaniers zélés",
          lieu,(p["x"],p["y"]),100,_scenes(rng,A,B,"auberge","P20-C / P16-A si poursuite en mer"),src,_cmd(rng,fiches,k[1]))
    return mk(qid,"diplomatie","Rouvrir %s"%lieu,
      "Deux signatures manquent ; l'hiver approche.",
      "Négocier (ou forcer) la réouverture du péage.","juriste véal ou garnison butée",
      lieu,(p["x"],p["y"]),140,_scenes(rng,A,B,"kasbah","P21-B : place de marché en tension"),src,_cmd(rng,fiches,k[0]))
def c_peage_franc(rng,p,monde,fiches,qid,src=""):
    k=p["pair"]; A,B=fiches[k[0]]["nom"],fiches[k[1]]["nom"]
    return mk(qid,"ordre","Le péage franc de %s"%p["nom"],
      "Les péagers se sont déclarés francs ; le marché attire tout le ban — et le ban attire les loups.",
      "Ramener l'ordre OU protéger le marché franc, selon le commanditaire.","baron des routiers",
      "péage de %s"%p["nom"],(p["x"],p["y"]),110,_scenes(rng,A,B,"auberge","P21-B : bagarre de routiers"),src,_cmd(rng,fiches,k[0]))
def c_axe(rng,r,monde,fiches,qid,src=""):
    k=(r["a"],r["b"]); A,B=fiches[k[0]]["nom"],fiches[k[1]]["nom"]
    return mk(qid,"escorte","L'axe %s–%s"%(A,B),
      "Trois caravanes brûlées ce mois-ci ; la rumeur dit « embuscade à la lune rousse ».",
      "Escorter la caravane jusqu'au bout de l'axe dangereux.","maître des rançonneurs",
      "axe %s–%s"%(A,B),r["pts"][len(r["pts"])//2],130,
      _scenes(rng,A,B,"camp","Chasse : repaire (P22 profil repaire)"),src,_cmd(rng,fiches,k[0]))
def c_guerre(rng,k,monde,fiches,qid,src=""):
    A,B=fiches[k[0]]["nom"],fiches[k[1]]["nom"]; t=rng.choice(["sauvetage","message","recon"])
    if t=="sauvetage":
        return mk(qid,t,"Réfugiés de la guerre %s–%s"%(A,B),
          "Une colonne fuit les marches ; personne ne va à sa rencontre.",
          "Escorter les réfugiés jusqu'à %s."%fiches[k[1]]["capitale"],"capitaine pillard",
          "marches %s–%s"%(A,B),monde["caps"][k[0]],160,
          _scenes(rng,A,B,"camp","P15-A : passerelle sous feu"),src,_cmd(rng,fiches,k[1]))
    if t=="message":
        return mk(qid,t,"Parlementer sous la bannière %s"%A,
          "Un pli scellé doit atteindre %s avant la prochaine bataille."%B,
          "Porter le message à travers la zone de guerre.","émissaire traqué",
          "de %s à %s"%(fiches[k[0]]["capitale"],fiches[k[1]]["capitale"]),monde["caps"][k[1]],180,
          _scenes(rng,A,B,"tour","P21-C ou duel d'honneur"),src,_cmd(rng,fiches,k[0]))
    return mk(qid,t,"Reconnaître le camp %s"%B,
      "On ignore qui finance les raids ; le camp ennemi grossit de nuit.",
      "Compter les tentes, identifier la bannière, revenir vivant.","chef de guerre %s"%B,
      "marches %s–%s"%(A,B),monde["caps"][k[1]],170,
      _scenes(rng,A,B,"camp","P20-C : exfiltration dans la brume"),src,_cmd(rng,fiches,k[0]))
def c_donjon(rng,o,monde,fiches,qid,src=""):
    x,y,t=o; roy=monde["realm"][y][x]
    return mk(qid,"exploration","La crypte de l'hex (%d,%d)"%(x,y),
      "Les cloches du village sonnent seules ; la crypte, dit-on, respire.",
      "Explorer, cartographier (Intérieurs P22), sceller ou purger.","mort qui se relève",
      "donjon (%d,%d)"%(x,y),(x,y),200,
      ["Voyage jusqu'au donjon (tables dyn)","P03 : couloirs & portes",
       "Intérieur : profil donjon/crypte","P15-C : repli par l'auberge"],src,_cmd(rng,fiches,roy))
def c_chrono(rng,o,monde,fiches,qid,src=""):
    an,txt,kk=o; A,B=fiches[kk[0]]["nom"],fiches[kk[1]]["nom"]
    src=src or "An %d — %s"%(an,txt)
    return mk(qid,"chronique","Écho de l'an %d : %s"%(an,txt[:40]),
      "La chronique dit vrai ; il reste à en recoudre les conséquences.",
      "Stabiliser la situation née de l'événement (pacte ou révolte).","agitateur ou signataire félon",
      "marches %s–%s"%(A,B),monde["caps"][kk[0]],130,
      _scenes(rng,A,B,"auberge","P21-B : place publique"),src,_cmd(rng,fiches,kk[0]))

CONSTRUCTEURS={"peage_detruit":c_peage_detruit,"peage_ferme":c_peage_ferme,"peage_franc":c_peage_franc,
 "axe":c_axe,"guerre":c_guerre,"donjon":c_donjon,"chrono":c_chrono}

# ---------------------------------------------------------------------------
# Génération : candidats issus de l'état réel (péages, routes, guerres, DN, chronique)
# ---------------------------------------------------------------------------
def generer_quetes(monde,etats,ev,fiches,rng,n=8):
    cand=[]
    for p in monde["peages"]:
        if p["etat"] in ("detruit","ferme","franc"): cand.append(("peage_"+p["etat"],p))
    for r in monde["routes"]:
        if r["danger"]: cand.append(("axe",r))
    for k,e in etats.items():
        if e=="guerre": cand.append(("guerre",k))
    for y,row in enumerate(monde["grid"]):
        for x,(t,rot,e) in enumerate(row):
            if t["fam"]=="DN" and rng.random()<.15: cand.append(("donjon",(x,y,t)))
    for an,txt,typ,kk,xy in ev:
        if typ in ("pacte","revolte"): cand.append(("chrono",(an,txt,kk)))
    rng.shuffle(cand); quetes=[]; seen=set()
    for kind,obj in cand:
        if len(quetes)>=n: break
        if kind not in CONSTRUCTEURS: continue
        q=CONSTRUCTEURS[kind](rng,obj,monde,fiches,len(quetes)+1)
        if q["titre"] in seen: continue
        seen.add(q["titre"]); quetes.append(q)
    return quetes

# ---------------------------------------------------------------------------
# Exports : page de journal VTT + section Markdown
# ---------------------------------------------------------------------------
def page_vtt(q):
    return {"name":"%s — %s"%(q["id"],q["titre"]),"content":
      "<h2>%s</h2><p><i>%s</i></p><ul><li><b>Type</b> : %s</li><li><b>Commanditaire</b> : %s</li>"
      "<li><b>Lieu</b> : %s %s</li><li><b>Objectif</b> : %s</li><li><b>Antagoniste</b> : %s</li>"
      "<li><b>Récompense</b> : %d po</li></ul><p><b>Scènes</b> : <ol>%s</ol></p>"
      "<p><b>Complications</b> : <ul>%s</ul></p>%s"%(
      q["titre"],q["accroche"],q["type"],q["commanditaire"],q["lieu"],q["coord"],q["objectif"],
      q["antagoniste"],q["reward"],"".join("<li>%s</li>"%s for s in q["scenes"]),
      "".join("<li>%s</li>"%c for c in q["complications"]),
      ("<p><i>Source : %s</i></p>"%q["source"]) if q["source"] else "")}

def export_md(md,quetes):
    L=["\n## Quêtes du royaume (branchées chronique & péages)\n"]
    for q in quetes:
        L+=["### %s — %s (%d po)"%(q["id"],q["titre"],q["reward"]),
            "*%s*"%q["accroche"],
            "- Commanditaire : %s · Lieu : %s %s"%(q["commanditaire"],q["lieu"],q["coord"]),
            "- Objectif : %s · Antagoniste : %s"%(q["objectif"],q["antagoniste"]),
            "- Scènes : "+" → ".join(q["scenes"]),
            "- Complications : "+" ; ".join(q["complications"])]
        if q["source"]: L.append("- Source : %s"%q["source"])
        L.append("")
    open(md,"a",encoding="utf-8").write("\n".join(L))

# ---------------------------------------------------------------------------
if __name__=="__main__":
    ap=argparse.ArgumentParser()
    ap.add_argument("--seed",type=int,default=None); ap.add_argument("--ans",type=int,default=8)
    ap.add_argument("--w",type=int,default=11); ap.add_argument("--h",type=int,default=8)
    ap.add_argument("--royaumes",type=int,default=4); ap.add_argument("--n",type=int,default=6)
    ap.add_argument("--out",default="quetes.md")
    a=ap.parse_args()
    seed=a.seed if a.seed is not None else random.randrange(10**6)
    grid,pol,monde,etats,fiches,ev=R.pipeline(seed,a.w,a.h,a.royaumes,a.ans)
    rng=random.Random(seed+4242)
    quetes=generer_quetes(monde,etats,ev,fiches,rng,a.n)
    export_md(a.out,quetes)
    for q in quetes: print("%s %s — %d po [%s]"%(q["id"],q["titre"],q["reward"],q["type"]))
    print("seed=%s → %s (%d quêtes)"%(seed,a.out,len(quetes)))
