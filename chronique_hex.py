#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
CHRONIQUE HEXAGONALE NARRATIVE (v1.0)
======================================
Génère des textes narratifs de qualité à partir d'événements et de contexte.

Architecture :
  - generer_entree_chronique() : entrée de chronique pour un événement
  - generer_recit_bataille() : récit détaillé d'une bataille
  - generer_recit_evenement() : récit d'un événement spécifique
  - generer_chronique_region() : chronique complète d'une région
  - generer_chronique_reyaume() : chronique d'un royaume
  - generer_chronique_continent() : chronique d'un continent
  - generer_entree_journal() : journal intime d'un personnage

Styles narratifs :
  - "annales_royales" : style officiel, solennel
  - "journal_paysan" : style populaire, concret
  - "chant_barde" : style poétique, épique
  - "lettre_marchand" : style pratique, commercial

Intégration :
  - Utilise les fiches héraldiques (noms, titres, devises)
  - Compatible avec les événements de dynamique_hex.py
  - Utilise les contextes politiques et les biomes
  - Seed déterministe pour reproductibilité
"""
import random
from pathlib import Path

# ===========================================================================
# 1) TEMPLATES NARRATIFS PAR CONTEXTE
# ===========================================================================
TEMPLATES_EVENEMENTS = {
    "zone_guerre": {
        "annales_royales": [
            "En l'an {annee}, les armées de {region} s'illustrèrent par {nom}. {narration_epique}",
            "Les chroniqueurs rapportent qu'en {annee}, {region} fut le théâtre de {nom}. {narration_epique}",
            "L'histoire se souviendra de {annee} comme l'année où {region} connut {nom}. {narration_epique}",
        ],
        "journal_paysan": [
            "Cette année {annee}, on a eu {nom} chez nous à {region}. {narration_concrete}",
            "En {annee}, {nom} a frappé {region}. {narration_concrete}",
            "Je me souviendrai longtemps de {annee} à {region} : {nom}. {narration_concrete}",
        ],
        "chant_barde": [
            "Chantez, muses, les exploits de {annee} ! À {region}, {nom} fit trembler la terre. {narration_epique}",
            "Écoutez, braves gens, le récit de {nom} en {annee} ! {region} en porte encore les cicatrices. {narration_epique}",
        ],
    },
    "frontiere": {
        "annales_royales": [
            "En {annee}, les gardes de {region} signalèrent {nom}. {narration_officielle}",
            "Les annales de {annee} mentionnent {nom} aux marches de {region}. {narration_officielle}",
        ],
        "journal_paysan": [
            "En {annee}, on a vu {nom} à la frontière de {region}. {narration_concrete}",
            "Cette année-là ({annee}), {nom} a inquiété les gens de {region}. {narration_concrete}",
        ],
    },
    "peage": {
        "annales_royales": [
            "En {annee}, le péage de {region} fut le lieu de {nom}. {narration_officielle}",
            "Les registres de {annee} mentionnent {nom} au péage de {region}. {narration_officielle}",
        ],
        "lettre_marchand": [
            "Cher ami, je vous écris de {region} en cette année {annee}. {nom} a perturbé le commerce. {narration_pratique}",
            "En {annee}, les affaires à {region} furent compliquées par {nom}. {narration_pratique}",
        ],
    },
    "capitale_proche": {
        "annales_royales": [
            "En l'an de grâce {annee}, la cour de {region} fut animée par {nom}. {narration_epique}",
            "Les chroniqueurs de {region} rapportent qu'en {annee}, {nom} marqua la vie de la cour. {narration_epique}",
        ],
        "chant_barde": [
            "Ô {region} ! En {annee}, tes salles résonnèrent de {nom} ! {narration_epique}",
            "Que les bardes chantent {nom} en {annee} à {region} ! {narration_epique}",
        ],
    },
    "interieur_royaume": {
        "annales_royales": [
            "En {annee}, les campagnes de {region} connurent {nom}. {narration_officielle}",
            "Les annales de {annee} mentionnent {nom} dans les terres de {region}. {narration_officielle}",
        ],
        "journal_paysan": [
            "Cette année {annee}, à {region}, on a eu {nom}. {narration_concrete}",
            "En {annee}, {nom} a touché nos terres à {region}. {narration_concrete}",
        ],
    },
}

# ===========================================================================
# 2) NARRATIONS PAR TYPE D'ÉVÉNEMENT
# ===========================================================================
NARRATIONS = {
    "Bataille sanglante": {
        "epique": "Les lames chantèrent et le sang coula à flots, mais l'honneur fut sauf.",
        "concrete": "Les gars du village ont dû cacher le bétail et les femmes ont prié toute la nuit.",
        "officielle": "Les pertes furent nombreuses, mais la victoire revint aux braves défenseurs.",
        "pratique": "Les routes furent bloquées pendant trois jours, causant des retards considérables.",
    },
    "Siège de forteresse": {
        "epique": "Les murailles résistèrent aux assauts répétés, et les assiégés tinrent bon jusqu'à l'aube.",
        "concrete": "On a vu les soldats ennemis camper dans la plaine pendant des semaines.",
        "officielle": "La forteresse, vaillamment défendue, ne tomba point aux mains de l'assaillant.",
        "pratique": "Le commerce fut interrompu pendant la durée du siège, affectant les marchands locaux.",
    },
    "Récolte abondante": {
        "epique": "Les champs dorés pliaient sous le poids du grain, et les greniers débordaient.",
        "concrete": "On a jamais vu une telle récolte ! Les charrettes plient sous le blé.",
        "officielle": "L'abondance fut telle que les réserves permirent de traverser l'hiver sans encombre.",
        "pratique": "Les prix des céréales chutèrent, permettant aux plus pauvres de se nourrir.",
    },
    "Épidémie locale": {
        "epique": "Une ombre s'abattit sur le pays, et la faux du destin moissonna sans pitié.",
        "concrete": "La maladie a frappé fort, on a perdu des voisins et des amis.",
        "officielle": "L'épidémie, bien que sévère, fut contenue grâce aux mesures des autorités.",
        "pratique": "Les activités commerciales ralentirent considérablement pendant cette période.",
    },
    "Tournoi royal": {
        "epique": "Les chevaliers s'affrontèrent dans un tourbillon de lances et d'écus blasonnés.",
        "concrete": "Tout le monde est venu voir les chevaliers, même les enfants des fermes voisines.",
        "officielle": "Le tournoi se déroula dans la liesse générale, honorant la bravoure des participants.",
        "pratique": "Les auberges firent le plein et les marchands vendirent fort bien.",
    },
    "Incursion de bandits": {
        "epique": "Les loups des grands chemins fondirent sur les voyageurs imprudents.",
        "concrete": "Des voleurs ont attaqué une charrette sur la route, on a perdu deux moutons.",
        "officielle": "Une incursion fut repoussée grâce à la vigilance des gardes-frontières.",
        "pratique": "Les caravanes durent désormais voyager en groupe pour plus de sécurité.",
    },
}

# Narrations par défaut si l'événement n'est pas dans le dictionnaire
NARRATIONS_DEFAUT = {
    "epique": "Les bardes chanteront longtemps cet événement dans les salles des seigneurs.",
    "concrete": "Les gens du pays en parlent encore aux veillées.",
    "officielle": "Cet événement fut consigné dans les registres officiels du royaume.",
    "pratique": "Les conséquences se firent sentir pendant plusieurs mois.",
}

# ===========================================================================
# 3) GÉNÉRATION D'ENTRÉE DE CHRONIQUE
# ===========================================================================
def generer_entree_chronique(evenement, style="annales_royales", seed=42):
    """
    Génère une entrée de chronique pour un événement.
    
    PARAMÈTRES :
      evenement : dict avec annee, region_nom, contexte, nom, narration
      style : "annales_royales", "journal_paysan", "chant_barde", "lettre_marchand"
      seed : seed pour reproductibilité
    
    RETOURNE : str (texte narratif)
    """
    rng = random.Random(seed + evenement.get("annee", 0) * 100 + hash(evenement.get("nom", "")))
    
    contexte = evenement.get("contexte", "interieur_royaume")
    nom_evt = evenement.get("nom", "événement")
    
    # Récupérer les templates pour ce contexte et ce style
    templates_contexte = TEMPLATES_EVENEMENTS.get(contexte, TEMPLATES_EVENEMENTS["interieur_royaume"])
    templates_style = templates_contexte.get(style, templates_contexte.get("annales_royales", []))
    
    if not templates_style:
        templates_style = ["En {annee}, {nom} eut lieu à {region}."]
    
    template = rng.choice(templates_style)
    
    # Récupérer la narration appropriée
    narrations_evt = NARRATIONS.get(nom_evt, NARRATIONS_DEFAUT)
    
    # Mapper le style vers le type de narration
    style_to_narration = {
        "annales_royales": "officielle",
        "journal_paysan": "concrete",
        "chant_barde": "epique",
        "lettre_marchand": "pratique",
    }
    narration_type = style_to_narration.get(style, "officielle")
    narration = narrations_evt.get(narration_type, narrations_evt.get("officielle", ""))
    
    # Formater le template
    texte = template.format(
        annee=evenement.get("annee", "?"),
        region=evenement.get("region_nom", "cette terre"),
        nom=nom_evt,
        narration_epique=narration,
        narration_concrete=narration,
        narration_officielle=narration,
        narration_pratique=narration,
    )
    
    return texte

# ===========================================================================
# 4) GÉNÉRATION DE RÉCIT DE BATAILLE
# ===========================================================================
def generer_recit_bataille(region1_nom, region2_nom, annee, seed=42):
    """
    Génère un récit détaillé d'une bataille entre deux régions.
    """
    rng = random.Random(seed + annee)
    
    introductions = [
        f"En l'an {annee}, les destins de {region1_nom} et {region2_nom} s'entrecroisèrent dans le sang.",
        f"L'année {annee} vit s'affronter les armées de {region1_nom} et celles de {region2_nom}.",
        f"Les chroniqueurs se souviennent de {annee} comme l'année où {region1_nom} et {region2_nom} entrèrent en guerre.",
    ]
    
    developpements = [
        "Les troupes se massèrent aux frontières, et les paysans prièrent pour la paix.",
        "Les bannières furent déployées, et les chevaliers jurèrent fidélité à leur seigneur.",
        "Les espions circulèrent entre les camps, portant messages et menaces.",
    ]
    
    conclusions = [
        "La bataille fut longue et cruelle, mais l'honneur fut sauf.",
        "Les pertes furent lourdes des deux côtés, et le deuil s'installa dans les chaumières.",
        "La victoire revint aux plus braves, mais le prix fut élevé.",
    ]
    
    texte = rng.choice(introductions) + " "
    texte += rng.choice(developpements) + " "
    texte += rng.choice(conclusions)
    
    return texte

# ===========================================================================
# 5) GÉNÉRATION DE CHRONIQUE DE RÉGION
# ===========================================================================
def generer_chronique_region(region_nom, evenements, style="annales_royales", seed=42):
    """
    Génère une chronique complète pour une région sur plusieurs années.
    
    PARAMÈTRES :
      region_nom : nom de la région
      evenements : liste d'événements (dicts avec annee, nom, contexte, etc.)
      style : style narratif
      seed : seed pour reproductibilité
    
    RETOURNE : str (texte narratif complet)
    """
    rng = random.Random(seed + hash(region_nom))
    
    lignes = []
    lignes.append(f"📜 CHRONIQUE DE {region_nom.upper()}")
    lignes.append("=" * 60)
    lignes.append("")
    
    # Grouper les événements par année
    evenements_par_annee = {}
    for evt in evenements:
        annee = evt.get("annee", 0)
        if annee not in evenements_par_annee:
            evenements_par_annee[annee] = []
        evenements_par_annee[annee].append(evt)
    
    # Générer les entrées pour chaque année
    for annee in sorted(evenements_par_annee.keys()):
        lignes.append(f"📆 Année {annee}")
        lignes.append("-" * 60)
        
        for evt in evenements_par_annee[annee]:
            texte = generer_entree_chronique(evt, style=style, seed=seed)
            lignes.append(f"   {texte}")
            lignes.append("")
    
    return "\n".join(lignes)

# ===========================================================================
# 6) GÉNÉRATION DE CHRONIQUE DE ROYAUME
# ===========================================================================
def generer_chronique_reyaume(royaume_nom, regions_evenements, style="annales_royales", seed=42):
    """
    Génère une chronique pour un royaume (plusieurs régions).
    
    PARAMÈTRES :
      royaume_nom : nom du royaume
      regions_evenements : dict {region_nom: [evenements]}
      style : style narratif
      seed : seed pour reproductibilité
    
    RETOURNE : str (texte narratif complet)
    """
    rng = random.Random(seed + hash(royaume_nom))
    
    lignes = []
    lignes.append(f"👑 CHRONIQUE DU ROYAUME DE {royaume_nom.upper()}")
    lignes.append("=" * 60)
    lignes.append("")
    
    # Introduction
    introductions = [
        f"Les annales du royaume de {royaume_nom} rapportent les événements marquants de ces dernières années.",
        f"Que les bardes chantent l'histoire du royaume de {royaume_nom} et de ses vaillants sujets !",
        f"En ces temps troublés, le royaume de {royaume_nom} connut bien des péripéties.",
    ]
    lignes.append(rng.choice(introductions))
    lignes.append("")
    
    # Chronique de chaque région
    for region_nom, evenements in regions_evenements.items():
        if evenements:
            lignes.append(f"\n📍 {region_nom}")
            lignes.append("-" * 60)
            
            for evt in evenements[:5]:  # Limiter à 5 événements par région
                texte = generer_entree_chronique(evt, style=style, seed=seed)
                lignes.append(f"   {texte}")
            
            lignes.append("")
    
    return "\n".join(lignes)

# ===========================================================================
# 7) GÉNÉRATION DE CHRONIQUE DE CONTINENT
# ===========================================================================
def generer_chronique_continent(continent_nom, royaumes_evenements, style="annales_royales", seed=42):
    """
    Génère une chronique pour un continent (plusieurs royaumes).
    
    PARAMÈTRES :
      continent_nom : nom du continent
      royaumes_evenements : dict {royaume_nom: {region_nom: [evenements]}}
      style : style narratif
      seed : seed pour reproductibilité
    
    RETOURNE : str (texte narratif complet)
    """
    rng = random.Random(seed + hash(continent_nom))
    
    lignes = []
    lignes.append(f"🌍 CHRONIQUE DU CONTINENT DE {continent_nom.upper()}")
    lignes.append("=" * 70)
    lignes.append("")
    
    # Introduction épique
    introductions = [
        f"Les sages ont consigné dans ces pages l'histoire du grand continent de {continent_nom}, terre de légendes et de conflits.",
        f"Que les générations futures lisent ces lignes et se souviennent des héros et des tragédies de {continent_nom}.",
        f"En ces temps anciens, le continent de {continent_nom} fut le théâtre de bien des événements.",
    ]
    lignes.append(rng.choice(introductions))
    lignes.append("")
    
    # Chronique de chaque royaume
    for royaume_nom, regions_evenements in royaumes_evenements.items():
        lignes.append(f"\n{'='*70}")
        lignes.append(f"👑 ROYAUME DE {royaume_nom.upper()}")
        lignes.append(f"{'='*70}")
        
        for region_nom, evenements in regions_evenements.items():
            if evenements:
                lignes.append(f"\n📍 {region_nom}")
                lignes.append("-" * 60)
                
                for evt in evenements[:3]:  # Limiter à 3 événements par région
                    texte = generer_entree_chronique(evt, style=style, seed=seed)
                    lignes.append(f"   {texte}")
        
        lignes.append("")
    
    return "\n".join(lignes)

# ===========================================================================
# 8) GÉNÉRATION D'ENTRÉE DE JOURNAL
# ===========================================================================
def generer_entree_journal(personnage_nom, personnage_role, evenement, seed=42):
    """
    Génère une entrée de journal intime d'un personnage.
    
    PARAMÈTRES :
      personnage_nom : nom du personnage
      personnage_role : "paysan", "chevalier", "marchand", "noble", "pretre"
      evenement : dict avec annee, region_nom, contexte, nom
      seed : seed pour reproductibilité
    
    RETOURNE : str (texte narratif)
    """
    rng = random.Random(seed + hash(personnage_nom) + evenement.get("annee", 0))
    
    annee = evenement.get("annee", "?")
    region = evenement.get("region_nom", "ce pays")
    nom_evt = evenement.get("nom", "cet événement")
    
    # Templates par rôle
    templates = {
        "paysan": [
            f"Jour du seigneur, an {annee}. Aujourd'hui, à {region}, {nom_evt}. Je n'ose imaginer ce que l'avenir nous réserve.",
            f"An {annee}. On parle de {nom_evt} à {region}. Les vieux disent que c'est un signe des temps.",
        ],
        "chevalier": [
            f"An {annee}. En cette année de {nom_evt} à {region}, mon épée restera fidèle à mon seigneur.",
            f"Jour {annee}. {nom_evt} a frappé {region}. Je jure sur mon honneur de protéger les innocents.",
        ],
        "marchand": [
            f"An {annee}. Les affaires sont difficiles depuis {nom_evt} à {region}. Les routes sont dangereuses.",
            f"En cette année {annee}, {nom_evt} à {region} a perturbé le commerce. Puissent les dieux nous protéger.",
        ],
        "noble": [
            f"An de grâce {annee}. {nom_evt} à {region} nous rappelle la fragilité de notre pouvoir.",
            f"En cette année {annee}, les événements de {region} ({nom_evt}) nous obligent à la prudence.",
        ],
        "pretre": [
            f"An {annee}. {nom_evt} à {region}. Que les dieux aient pitié de nos âmes.",
            f"En l'an {annee}, {nom_evt} frappa {region}. Prions pour le salut de nos frères.",
        ],
    }
    
    role_templates = templates.get(personnage_role, templates["paysan"])
    texte = rng.choice(role_templates)
    
    return texte

# ===========================================================================
# 9) SAUVEGARDE ET CHARGEMENT
# ===========================================================================
def sauvegarder_chronique(texte, path):
    """Sauvegarde une chronique dans un fichier texte."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(texte)
    return path

def charger_chronique(path):
    """Charge une chronique depuis un fichier texte."""
    path = Path(path)
    if not path.exists():
        return None
    with open(path, "r", encoding="utf-8") as f:
        return f.read()

# ===========================================================================
# 10) CLI DE TEST
# ===========================================================================
if __name__ == "__main__":
    import argparse
    import sys
    
    ap = argparse.ArgumentParser(description="Chronique hexagonale narrative (v1.0)")
    ap.add_argument("--test", action="store_true", help="Test de génération")
    ap.add_argument("--seed", type=int, default=42, help="Seed de test")
    a = ap.parse_args()
    
    if a.test:
        print("Test de chronique hexagonale narrative (v1.0)")
        print("=" * 70)
        
        # Événements de test
        evenements_test = [
            {
                "annee": 1,
                "region_nom": "Cendrelune",
                "contexte": "zone_guerre",
                "nom": "Bataille sanglante",
                "narration": "Les armées s'affrontent dans un bain de sang",
            },
            {
                "annee": 2,
                "region_nom": "Cendrelune",
                "contexte": "interieur_royaume",
                "nom": "Récolte abondante",
                "narration": "Les paysans célèbrent une récolte exceptionnelle",
            },
            {
                "annee": 3,
                "region_nom": "Nordchamp",
                "contexte": "frontiere",
                "nom": "Incursion de bandits",
                "narration": "Les gardes-frontières signalent une activité suspecte",
            },
            {
                "annee": 4,
                "region_nom": "Valbois",
                "contexte": "capitale_proche",
                "nom": "Tournoi royal",
                "narration": "Les nobles se rassemblent pour le grand tournoi",
            },
        ]
        
        # 1. Test des différents styles
        print("\n📜 TEST DES STYLES NARRATIFS")
        print("-" * 70)
        
        styles = ["annales_royales", "journal_paysan", "chant_barde", "lettre_marchand"]
        for style in styles:
            print(f"\n   Style : {style}")
            for evt in evenements_test[:2]:
                texte = generer_entree_chronique(evt, style=style, seed=a.seed)
                print(f"      {texte}")
        
        # 2. Test de récit de bataille
        print("\n⚔️  RÉCIT DE BATAILLE")
        print("-" * 70)
        recit = generer_recit_bataille("Cendrelune", "Nordchamp", 1, seed=a.seed)
        print(f"   {recit}")
        
        # 3. Test de chronique de région
        print("\n📍 CHRONIQUE DE RÉGION")
        print("-" * 70)
        evenements_cendrelune = [e for e in evenements_test if e["region_nom"] == "Cendrelune"]
        chronique = generer_chronique_region("Cendrelune", evenements_cendrelune, seed=a.seed)
        print(chronique)
        
        # 4. Test de chronique de royaume
        print("\n👑 CHRONIQUE DE ROYAUME")
        print("-" * 70)
        regions_evenements = {
            "Cendrelune": [e for e in evenements_test if e["region_nom"] == "Cendrelune"],
            "Nordchamp": [e for e in evenements_test if e["region_nom"] == "Nordchamp"],
        }
        chronique = generer_chronique_reyaume("Royaume du Nord", regions_evenements, seed=a.seed)
        print(chronique)
        
        # 5. Test de chronique de continent
        print("\n🌍 CHRONIQUE DE CONTINENT")
        print("-" * 70)
        royaumes_evenements = {
            "Royaume du Nord": regions_evenements,
            "Royaume du Sud": {"Valbois": [e for e in evenements_test if e["region_nom"] == "Valbois"]},
        }
        chronique = generer_chronique_continent("Nordheim", royaumes_evenements, seed=a.seed)
        print(chronique)
        
        # 6. Test d'entrée de journal
        print("\n📔 ENTRÉES DE JOURNAL")
        print("-" * 70)
        roles = ["paysan", "chevalier", "marchand", "noble", "pretre"]
        for role in roles:
            texte = generer_entree_journal(f"Jean le {role.capitalize()}", role, evenements_test[0], seed=a.seed)
            print(f"   {role:10s} : {texte}")
        
        # 7. Sauvegarde
        print("\n💾 SAUVEGARDE")
        print("-" * 70)
        path_save = Path("/tmp/test_chronique_hex.txt")
        sauvegarder_chronique(chronique, path_save)
        print(f"   ✅ Chronique sauvegardée : {path_save}")
        print(f"   Taille : {path_save.stat().st_size} octets")
        
        print("\n✓ Test passé")
        sys.exit(0)
    
    ap.print_help()
