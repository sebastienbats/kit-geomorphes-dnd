#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
ORCHESTRATEUR D'ÉVÉNEMENTS MJ (v1.0)
=====================================
Déclenche des événements narratifs et gameplay dans le monde dynamique.

CARACTÉRISTIQUES :
  * 6 catégories × 5 sous-types = 30 événements uniques
  * Chaînes narratives simples (2-3 actes) avec mémoire d'état
  * Déclenchement semi-automatique (1/an) + manuel via API
  * Intègre météo, combats, donjons selon le type d'événement
  * Narration détaillée via chronique_hex.py
  * Génère des quêtes liées via quetes_hex.py

ARCHITECTURE :
  - CATEGORIES : 6 catégories d'événements
  - EVENEMENTS : catalogue de 30 événements
  - CHAINES : templates de chaînes narratives
  - generer_evenement() : génère un événement spécifique
  - declencher_evenement_automatique() : événement annuel auto
  - appliquer_consequences() : impact sur le monde
  - generer_quetes_evenement() : quêtes liées
  - generer_recit_evenement() : narration
  - get_chaine_evenements() : historique d'une chaîne
  - sauvegarder/charger : persistance JSON
"""
import random
import json
from pathlib import Path
from collections import defaultdict

import chronique_hex as CH
import pnj_hex as PH_PNJ

# ===========================================================================
# 1) CATÉGORIES D'ÉVÉNEMENTS
# ===========================================================================
CATEGORIES = {
    "crise": {
        "icon": "💀",
        "description": "Événements menaçant la stabilité du monde",
        "probabilite": 0.15,
    },
    "opportunite": {
        "icon": "✨",
        "description": "Événements favorables aux aventuriers",
        "probabilite": 0.20,
    },
    "mystere": {
        "icon": "🔮",
        "description": "Événements étranges et surnaturels",
        "probabilite": 0.15,
    },
    "social": {
        "icon": "👑",
        "description": "Événements liés à la vie de cour et au peuple",
        "probabilite": 0.20,
    },
    "naturel": {
        "icon": "🌋",
        "description": "Catastrophes et phénomènes naturels",
        "probabilite": 0.15,
    },
    "magique": {
        "icon": "🌀",
        "description": "Événements liés à la magie et au surnaturel",
        "probabilite": 0.15,
    },
}

# ===========================================================================
# 2) CATALOGUE D'ÉVÉNEMENTS (30 événements)
# ===========================================================================
EVENEMENTS = {
    # --- CRISES ---
    "invasion_barbare": {
        "categorie": "crise",
        "intensite": "majeure",
        "icon": "⚔️",
        "description": "Des hordes barbares envahissent les frontières",
        "narrations": [
            "Des hordes sauvages ont franchi les frontières, semant la terreur sur leur passage.",
            "Les tambours de guerre résonnent : les barbares marchent sur le royaume.",
            "Les éclaireurs rapportent une invasion massive aux frontières.",
        ],
        "consequences": {
            "tension": +0.15,
            "moral": -0.10,
            "population": -0.03,
            "richesse": -0.05,
        },
        "declenche_combat": True,
        "chaines_possibles": ["invasion_reousse", "invasion_persistante"],
    },
    "epidemie": {
        "categorie": "crise",
        "intensite": "majeure",
        "icon": "☠️",
        "description": "Une maladie mystérieuse se propage",
        "narrations": [
            "Une peste étrange s'abat sur le royaume, épargnant nul.",
            "Les médecins sont débordés face à cette maladie inconnue.",
            "Les cloches des églises sonnent sans cesse pour les défunts.",
        ],
        "consequences": {
            "population": -0.08,
            "moral": -0.15,
            "richesse": -0.10,
            "tension": +0.05,
        },
        "chaines_possibles": ["quete_remede"],
    },
    "famine": {
        "categorie": "crise",
        "intensite": "moyenne",
        "icon": "🌾",
        "description": "Les récoltes ont été détruites, la famine menace",
        "narrations": [
            "Les greniers sont vides, le peuple affamé se tourne vers le désespoir.",
            "La sécheresse a ruiné les récoltes, la famine s'installe.",
            "Les prix des denrées ont triplé, les plus pauvres souffrent.",
        ],
        "consequences": {
            "population": -0.05,
            "moral": -0.12,
            "richesse": -0.15,
            "tension": +0.08,
        },
        "declenche_meteo": "secheresse",
    },
    "rebellion": {
        "categorie": "crise",
        "intensite": "moyenne",
        "icon": "🔥",
        "description": "Le peuple se soulève contre l'autorité",
        "narrations": [
            "Les paysans se sont armés et marchent sur la capitale.",
            "Des émeutes éclatent dans les villes, le peuple exige justice.",
            "La rébellion gronde, les nobles tremblent dans leurs châteaux.",
        ],
        "consequences": {
            "tension": +0.20,
            "moral": -0.08,
            "richesse": -0.05,
        },
        "declenche_combat": True,
    },
    "catastrophe_naturelle": {
        "categorie": "crise",
        "intensite": "majeure",
        "icon": "💥",
        "description": "Une catastrophe frappe sans prévenir",
        "narrations": [
            "Un tremblement de terre a rasé des villages entiers.",
            "Les flots ont englouti les ports, laissant derrière eux la désolation.",
            "Le feu a dévoré la forêt, ne laissant que cendres et ruines.",
        ],
        "consequences": {
            "population": -0.10,
            "richesse": -0.20,
            "moral": -0.15,
            "tension": +0.10,
        },
    },
    
    # --- OPPORTUNITÉS ---
    "decouverte_tresor": {
        "categorie": "opportunite",
        "intensite": "mineure",
        "icon": "💰",
        "description": "Un trésor ancien a été découvert",
        "narrations": [
            "Des explorateurs ont mis au jour un trésor oublié depuis des siècles.",
            "Une cache de pièces d'or a été trouvée dans les ruines.",
            "Les mineurs sont tombés sur un filon de pierres précieuses.",
        ],
        "consequences": {
            "richesse": +0.15,
            "moral": +0.05,
        },
        "genere_donjon": True,
    },
    "alliance_proposee": {
        "categorie": "opportunite",
        "intensite": "mineure",
        "icon": "🤝",
        "description": "Une alliance est proposée entre régions",
        "narrations": [
            "Les ambassadeurs ont scellé une alliance prometteuse.",
            "Un traité de paix et de commerce a été signé.",
            "Les seigneurs voisins proposent une union stratégique.",
        ],
        "consequences": {
            "tension": -0.10,
            "moral": +0.08,
            "richesse": +0.05,
        },
        "transforme_rivalite_en_alliance": True,
    },
    "quete_heroique": {
        "categorie": "opportunite",
        "intensite": "mineure",
        "icon": "🗡️",
        "description": "Une quête héroïque se présente",
        "narrations": [
            "Un héraut proclame une quête digne des plus braves.",
            "Le roi offre une récompense pour une mission périlleuse.",
            "Une occasion de gloire se présente aux aventuriers.",
        ],
        "consequences": {
            "moral": +0.05,
        },
        "genere_quetes": 3,
    },
    "marchand_rare": {
        "categorie": "opportunite",
        "intensite": "mineure",
        "icon": "🧳",
        "description": "Un marchand exotique arrive avec des marchandises rares",
        "narrations": [
            "Un marchand des terres lointaines propose des objets extraordinaires.",
            "Une caravane rare apporte des épices et des soies précieuses.",
            "Un collectionneur met en vente des artefacts uniques.",
        ],
        "consequences": {
            "richesse": +0.08,
            "moral": +0.03,
        },
    },
    "artefact_magique": {
        "categorie": "opportunite",
        "intensite": "moyenne",
        "icon": "🔮",
        "description": "Un artefact magique refait surface",
        "narrations": [
            "Une relique enchantée a été retrouvée dans un temple oublié.",
            "Les mages parlent d'un artefact puissant récemment découvert.",
            "Un objet d'un autre monde a été mis au jour.",
        ],
        "consequences": {
            "moral": +0.10,
            "tension": +0.05,
        },
        "genere_donjon": True,
    },
    
    # --- MYSTÈRES ---
    "disparition_etrang": {
        "categorie": "mystere",
        "intensite": "mineure",
        "icon": "👻",
        "description": "Des personnes disparaissent mystérieusement",
        "narrations": [
            "Des voyageurs disparaissent sans laisser de trace sur la route.",
            "Plusieurs habitants ont été retrouvés sans mémoire.",
            "Des ombres étranges rôdent la nuit près du village.",
        ],
        "consequences": {
            "moral": -0.05,
            "tension": +0.08,
        },
        "genere_quetes": 2,
    },
    "phenomene_surnaturel": {
        "categorie": "mystere",
        "intensite": "moyenne",
        "icon": "🌌",
        "description": "Un phénomène surnaturel se produit",
        "narrations": [
            "Le ciel s'est illuminé d'étranges lumières pendant la nuit.",
            "Une brume magique enveloppe la région depuis plusieurs jours.",
            "Les animaux se comportent étrangement, comme guidés par une force invisible.",
        ],
        "consequences": {
            "moral": -0.03,
            "tension": +0.05,
        },
        "declenche_meteo": "tempete_magique",
    },
    "prophetie": {
        "categorie": "mystere",
        "intensite": "moyenne",
        "icon": "📜",
        "description": "Une prophétie est dévoilée",
        "narrations": [
            "Un oracle a prononcé des paroles mystérieuses sur l'avenir du royaume.",
            "Des signes dans les étoiles annoncent des temps troublés.",
            "Un vieux grimoire révèle une prophétie oubliée.",
        ],
        "consequences": {
            "tension": +0.10,
            "moral": -0.02,
        },
        "chaines_possibles": ["prophetie_accomplie"],
        "genere_quetes": 2,
    },
    "ruines_decouvertes": {
        "categorie": "mystere",
        "intensite": "mineure",
        "icon": "🏛️",
        "description": "Des ruines anciennes sont découvertes",
        "narrations": [
            "Des explorateurs ont trouvé les ruines d'une civilisation oubliée.",
            "Les fondations d'un ancien temple émergent de la terre.",
            "Une cité perdue a été localisée dans la jungle.",
        ],
        "consequences": {
            "moral": +0.03,
        },
        "genere_donjon": True,
    },
    "creature_legendaire": {
        "categorie": "mystere",
        "intensite": "moyenne",
        "icon": "🐉",
        "description": "Une créature légendaire apparaît",
        "narrations": [
            "Un dragon a été aperçu survolant les montagnes.",
            "Les pêcheurs parlent d'une bête immense dans les profondeurs.",
            "Une créature des anciens temps rôde dans les forêts.",
        ],
        "consequences": {
            "tension": +0.12,
            "moral": -0.05,
        },
        "genere_quetes": 3,
    },
    
    # --- SOCIAUX ---
    "mariage_royal": {
        "categorie": "social",
        "intensite": "mineure",
        "icon": "💒",
        "description": "Un mariage royal unit deux maisons",
        "narrations": [
            "Les cloches carillonnent pour célébrer l'union des deux maisons.",
            "Un mariage royal renforce les alliances du royaume.",
            "La noblesse entière s'est réunie pour les noces princières.",
        ],
        "consequences": {
            "moral": +0.12,
            "tension": -0.08,
            "richesse": +0.03,
        },
        "transforme_rivalite_en_alliance": True,
    },
    "tournoi": {
        "categorie": "social",
        "intensite": "mineure",
        "icon": "🏆",
        "description": "Un grand tournoi rassemble les chevaliers",
        "narrations": [
            "Les chevaliers de tout le royaume s'affrontent dans un tournoi mémorable.",
            "Le grand tournoi annuel attire foule et noblesse.",
            "Les joutes enflammèrent les cœurs et les esprits.",
        ],
        "consequences": {
            "moral": +0.08,
            "richesse": +0.05,
        },
    },
    "festival": {
        "categorie": "social",
        "intensite": "mineure",
        "icon": "🎉",
        "description": "Un festival populaire anime la région",
        "narrations": [
            "Les rues résonnent de musique et de rires lors du festival.",
            "Un grand festival rassemble le peuple dans la liesse.",
            "Les tavernes sont pleines, les cœurs légers lors des festivités.",
        ],
        "consequences": {
            "moral": +0.10,
            "richesse": +0.03,
        },
    },
    "proces": {
        "categorie": "social",
        "intensite": "mineure",
        "icon": "⚖️",
        "description": "Un procès retentissant agite la cour",
        "narrations": [
            "Un noble est accusé de trahison, le procès agite la cour.",
            "Une affaire scandaleuse divise la noblesse.",
            "La justice royale s'abat sur un coupable de haute naissance.",
        ],
        "consequences": {
            "tension": +0.08,
            "moral": -0.03,
        },
    },
    "couronnement": {
        "categorie": "social",
        "intensite": "moyenne",
        "icon": "👑",
        "description": "Un nouveau souverain est couronné",
        "narrations":
        [
            "Un nouveau roi ceint la couronne dans une cérémonie fastueuse.",
            "Le couronnement marque le début d'une nouvelle ère.",
            "Les seigneurs prêtent allégeance au nouveau souverain.",
        ],
        "consequences": {
            "moral": +0.15,
            "tension": -0.05,
        },
        "genere_pnj_souverain": True,
    },
    
    # --- NATURELS ---
    "seisme": {
        "categorie": "naturel",
        "intensite": "majeure",
        "icon": "🌍",
        "description": "Un tremblement de terre dévaste la région",
        "narrations": [
            "La terre a tremblé, laissant derrière elle ruines et désolation.",
            "Un séisme violent a secoué le royaume pendant plusieurs minutes.",
            "Les montagnes elles-mêmes ont semblé vouloir s'effondrer.",
        ],
        "consequences": {
            "population": -0.08,
            "richesse": -0.15,
            "moral": -0.10,
            "tension": +0.05,
        },
    },
    "eruption": {
        "categorie": "naturel",
        "intensite": "majeure",
        "icon": "🌋",
        "description": "Un volcan entre en éruption",
        "narrations": [
            "Le volcan s'est réveillé, crachant feu et cendres sur la contrée.",
            "Des rivières de lave dévalent les pentes, détruisant tout sur leur passage.",
            "Le ciel s'est assombri sous les cendres du volcan.",
        ],
        "consequences": {
            "population": -0.12,
            "richesse": -0.20,
            "moral": -0.15,
        },
        "declenche_meteo": "canicule",
    },
    "inondation": {
        "categorie": "naturel",
        "intensite": "moyenne",
        "icon": "🌊",
        "description": "Des inondations dévastent les terres basses",
        "narrations": [
            "Les rivières ont débordé, noyant les champs et les villages.",
            "Les eaux montent, emportant tout sur leur passage.",
            "La pluie incessante a transformé les plaines en marécages.",
        ],
        "consequences": {
            "population": -0.05,
            "richesse": -0.10,
            "moral": -0.08,
        },
        "declenche_meteo": "averse",
    },
    "eclipse": {
        "categorie": "naturel",
        "intensite": "mineure",
        "icon": "🌑",
        "description": "Une éclipse plonge le monde dans l'obscurité",
        "narrations": [
            "Le soleil s'est voilé, et les oiseaux se sont tus.",
            "Une éclipse terrifiante a frappé le royaume.",
            "Les anciens racontent que le ciel s'est assombri en plein jour.",
        ],
        "consequences": {
            "moral": -0.05,
            "tension": +0.03,
        },
        "declenche_meteo": "eclipse_solaire",
    },
    "tempete_exceptionnelle": {
        "categorie": "naturel",
        "intensite": "moyenne",
        "icon": "⛈️",
        "description": "Une tempête d'une violence rare s'abat sur la région",
        "narrations": [
            "Les vents hurlent, les éclairs déchirent le ciel sans répit.",
            "Une tempête sans précédent s'acharne sur les côtes.",
            "Les marins racontent avoir vu des vagues hautes comme des montagnes.",
        ],
        "consequences": {
            "population": -0.03,
            "richesse": -0.08,
            "moral": -0.05,
        },
        "declenche_meteo": "tempete",
    },
    
    # --- MAGIQUES ---
    "portail_dimensionnel": {
        "categorie": "magique",
        "intensite": "majeure",
        "icon": "🌀",
        "description": "Un portail vers un autre plan s'ouvre",
        "narrations": [
            "Une faille dans la réalité s'est ouverte, laissant passer des créatures d'outre-monde.",
            "Les mages ont détecté l'ouverture d'un portail dimensionnel.",
            "Des énergies étranges émanent d'un lieu maudit.",
        ],
        "consequences": {
            "tension": +0.15,
            "moral": -0.08,
        },
        "genere_donjon": True,
        "genere_quetes": 3,
    },
    "malediction": {
        "categorie": "magique",
        "intensite": "moyenne",
        "icon": "☠️",
        "description": "Une malédiction frappe la région",
        "narrations": [
            "Une malédiction ancienne s'est réveillée, apportant malheur et désolation.",
            "Les récoltes pourrissent, le bétail tombe malade, une malédiction plane.",
            "Les villageois murmurent qu'un sort a été jeté sur leurs terres.",
        ],
        "consequences": {
            "population": -0.05,
            "moral": -0.12,
            "richesse": -0.08,
            "tension": +0.10,
        },
        "genere_quetes": 2,
    },
    "benediction": {
        "categorie": "magique",
        "intensite": "mineure",
        "icon": "✨",
        "description": "Une bénédiction divine touche la région",
        "narrations": [
            "Les prêtres proclament une bénédiction des dieux sur le royaume.",
            "Une lumière divine a baigné la région, apportant guérison et espoir.",
            "Les temples débordent de fidèles venus remercier les dieux.",
        ],
        "consequences": {
            "moral": +0.15,
            "population": +0.03,
            "tension": -0.05,
        },
    },
    "resurrection": {
        "categorie": "magique",
        "intensite": "majeure",
        "icon": "💀",
        "description": "Un mort revient à la vie",
        "narrations": [
            "Un héros tombé au combat est revenu d'entre les morts.",
            "Les nécromanciens ont accompli l'impensable : ressusciter un ancien roi.",
            "Une âme errante a retrouvé son corps, semant la terreur et l'espoir.",
        ],
        "consequences": {
            "moral": +0.05,
            "tension": +0.15,
        },
        "genere_pnj_resuscite": True,
        "genere_quetes": 2,
    },
    "sort_egare": {
        "categorie": "magique",
        "intensite": "mineure",
        "icon": "🔮",
        "description": "Un sort magique tourne mal",
        "narrations": [
            "Un mage a perdu le contrôle d'un sort, causant des dégâts imprévus.",
            "Les effets d'un ancien sort se manifestent à nouveau.",
            "Des phénomènes magiques perturbent la vie quotidienne.",
        ],
        "consequences": {
            "tension": +0.08,
            "moral": -0.03,
        },
    },
}

# ===========================================================================
# 3) CHAÎNES D'ÉVÉNEMENTS (scénarios en 2-3 actes)
# ===========================================================================
CHAINES = {
    "invasion_reousse": {
        "nom": "L'invasion repoussée",
        "actes": [
            {"type": "invasion_barbare", "description": "Des hordes barbares envahissent les frontières"},
            {"type": "quete_heroique", "description": "Des héros se lèvent pour défendre le royaume"},
            {"type": "mariage_royal", "description": "La paix est scellée par une union royale"},
        ],
    },
    "quete_remede": {
        "nom": "La quête du remède",
        "actes": [
            {"type": "epidemie", "description": "Une maladie mystérieuse se propage"},
            {"type": "quete_heroique", "description": "Des aventuriers partent chercher le remède"},
            {"type": "benediction", "description": "Le remède est trouvé, la région est sauvée"},
        ],
    },
    "prophetie_accomplie": {
        "nom": "L'accomplissement de la prophétie",
        "actes": [
            {"type": "prophetie", "description": "Une prophétie est dévoilée"},
            {"type": "quete_heroique", "description": "Des héros partent accomplir la prophétie"},
            {"type": "couronnement", "description": "La prophétie s'accomplit, un nouveau roi est couronné"},
        ],
    },
    "invasion_persistante": {
        "nom": "L'invasion persistante",
        "actes": [
            {"type": "invasion_barbare", "description": "Les barbares envahissent le royaume"},
            {"type": "rebellion", "description": "Le peuple se soulève contre l'incapacité du pouvoir"},
            {"type": "catastrophe_naturelle", "description": "La nature elle-même semble se déchaîner"},
        ],
    },
}

# ===========================================================================
# 4) GÉNÉRATION D'UN ÉVÉNEMENT
# ===========================================================================
def generer_evenement(type_evenement, monde_dynamique, region_id=None,
                      intensite=None, seed=42, chaine_id=None, etape_chaine=0):
    """
    Génère un événement spécifique.
    
    PARAMÈTRES :
      type_evenement : clé dans EVENEMENTS (ex: "invasion_barbare")
      monde_dynamique : monde dynamique
      region_id : région ciblée (None = aléatoire)
      intensite : override l'intensité par défaut
      seed : seed pour reproductibilité
      chaine_id : ID de la chaîne narrative (si événement chaîné)
      etape_chaine : étape dans la chaîne (0, 1, 2)
    
    RETOURNE : dict événement complet
    """
    rng = random.Random(seed)
    
    if type_evenement not in EVENEMENTS:
        return {"erreur": f"Événement inconnu : {type_evenement}"}
    
    data = EVENEMENTS[type_evenement]
    
    # Sélection de la région
    regions = monde_dynamique.get("regions", {})
    if region_id is None:
        region_id = rng.choice(list(regions.keys()))
    
    region = regions.get(region_id)
    if not region:
        return {"erreur": f"Région {region_id} introuvable"}
    
    # Sélection de la narration
    narration = rng.choice(data["narrations"])
    
    # Génération de PNJ impliqués
    pnj_impliques = _generer_pnj_evenement(data, monde_dynamique, region_id, seed)
    
    # Construction de l'événement
    evenement = {
        "id": f"evt_{seed}_{type_evenement}",
        "type": type_evenement,
        "categorie": data["categorie"],
        "intensite": intensite or data["intensite"],
        "icon": data["icon"],
        "description": data["description"],
        "narration": narration,
        "annee": monde_dynamique.get("annee", 0),
        "region_id": region_id,
        "region_nom": region.get("nom", "?"),
        "consequences": data["consequences"],
        "pnj_impliques": pnj_impliques,
        "quetes_generees": [],
        "chaine_id": chaine_id,
        "etape_chaine": etape_chaine,
        "declenche_combat": data.get("declenche_combat", False),
        "declenche_meteo": data.get("declenche_meteo"),
        "genere_donjon": data.get("genere_donjon", False),
        "genere_quetes": data.get("genere_quetes", 0),
    }
    
    # Générer le texte narratif complet
    evenement["texte_narratif"] = generer_recit_evenement(evenement, style="annales_royales")
    
    return evenement

def _generer_pnj_evenement(data, monde_dynamique, region_id, seed):
    """Génère des PNJ impliqués dans l'événement."""
    rng = random.Random(seed + hash(data.get("description", "")))
    pnj_liste = []
    
    # Selon la catégorie, générer des PNJ appropriés
    categorie = data.get("categorie", "social")
    
    roles_par_categorie = {
        "crise": ["chevalier", "chef_clan", "pretre"],
        "opportunite": ["marchand", "chevalier", "mage"],
        "mystere": ["mage", "pretre", "druide"],
        "social": ["noble", "chevalier", "pretre"],
        "naturel": ["druide", "chef_clan", "pretre"],
        "magique": ["mage", "pretre", "druide"],
    }
    
    roles = roles_par_categorie.get(categorie, ["chevalier"])
    
    # Générer 1-3 PNJ
    nb_pnj = rng.randint(1, 3)
    for i in range(nb_pnj):
        role = rng.choice(roles)
        try:
            pnj = PH_PNJ.generer_pnj_specialise(
                role_specialise=role,
                monde_dynamique=monde_dynamique,
                region_id=region_id,
                seed=seed + i * 100
            )
            if pnj:
                pnj["role_evenement"] = role
                pnj_liste.append(pnj)
        except Exception as e:
            print(f"[WARN] Génération PNJ échouée : {e}")
    
    return pnj_liste

# ===========================================================================
# 5) DÉCLENCHEMENT AUTOMATIQUE ANNUEL
# ===========================================================================
def declencher_evenement_automatique(monde_dynamique, annee, seed):
    """
    Déclenche un événement automatique selon les probabilités annuelles.
    Retourne l'événement généré ou None si aucun événement.
    """
    rng = random.Random(seed + annee * 10000)
    
    # 30% de chance qu'un événement se produise cette année
    if rng.random() > 0.30:
        return None
    
    # Vérifier d'abord les chaînes en cours
    chaines_actives = monde_dynamique.get("chaines_actives", {})
    for chaine_id, etat in chaines_actives.items():
        if etat.get("annee_prochaine", 0) <= annee:
            # Continuer la chaîne
            return _continuer_chaine(chaine_id, monde_dynamique, annee, seed)
    
    # Sélectionner une catégorie selon les probabilités
    categories_poids = [(cat, data["probabilite"]) for cat, data in CATEGORIES.items()]
    categorie = _choix_pondere(categories_poids, rng)
    
    # Sélectionner un événement dans cette catégorie
    evenements_categorie = [
        (type_evt, data) 
        for type_evt, data in EVENEMENTS.items() 
        if data["categorie"] == categorie
    ]
    
    if not evenements_categorie:
        return None
    
    type_evenement, data = rng.choice(evenements_categorie)
    
    # Générer l'événement
    evenement = generer_evenement(
        type_evenement, monde_dynamique,
        seed=seed + annee * 10000 + hash(type_evenement)
    )
    
    # Vérifier si cet événement démarre une chaîne
    chaines_possibles = data.get("chaines_possibles", [])
    if chaines_possibles and rng.random() < 0.3:
        chaine_id = rng.choice(chaines_possibles)
        evenement["chaine_id"] = chaine_id
        evenement["etape_chaine"] = 0
        
        # Initialiser la chaîne dans le monde
        if "chaines_actives" not in monde_dynamique:
            monde_dynamique["chaines_actives"] = {}
        monde_dynamique["chaines_actives"][chaine_id] = {
            "nom": CHAINES[chaine_id]["nom"],
            "etape_courante": 0,
            "annee_prochaine": annee + 1,
            "evenements": [evenement["id"]],
        }
    
    return evenement

def _choix_pondere(items_poids, rng):
    """Choisit un élément selon des poids."""
    total = sum(p for _, p in items_poids)
    roll = rng.uniform(0, total)
    cumul = 0
    for item, poids in items_poids:
        cumul += poids
        if roll < cumul:
            return item
    return items_poids[-1][0]

def _continuer_chaine(chaine_id, monde_dynamique, annee, seed):
    """Continue une chaîne d'événements."""
    if chaine_id not in CHAINES:
        return None
    
    chaine = CHAINES[chaine_id]
    etat = monde_dynamique.get("chaines_actives", {}).get(chaine_id)
    if not etat:
        return None
    
    etape = etat.get("etape_courante", 0) + 1
    if etape >= len(chaine["actes"]):
        # Chaîne terminée
        del monde_dynamique["chaines_actives"][chaine_id]
        return None
    
    acte = chaine["actes"][etape]
    type_evenement = acte["type"]
    
    evenement = generer_evenement(
        type_evenement, monde_dynamique,
        seed=seed + annee * 10000 + hash(chaine_id),
        chaine_id=chaine_id,
        etape_chaine=etape
    )
    
    # Mettre à jour l'état de la chaîne
    etat["etape_courante"] = etape
    etat["annee_prochaine"] = annee + 1
    etat["evenements"].append(evenement["id"])
    
    return evenement

# ===========================================================================
# 6) APPLICATION DES CONSÉQUENCES
# ===========================================================================
def appliquer_consequences_evenement(evenement, monde_dynamique):
    """
    Applique les conséquences d'un événement sur le monde dynamique.
    """
    if "erreur" in evenement:
        return
    
    regions = monde_dynamique.get("regions", {})
    region = regions.get(evenement.get("region_id"))
    if not region:
        return
    
    consequences = evenement.get("consequences", {})
    
    # Appliquer les impacts sur la région
    for cle, valeur in consequences.items():
        if cle in region:
            if cle in ("population", "richesse"):
                # Impact multiplicatif
                region[cle] = max(0 if cle == "richesse" else 100,
                                  int(region[cle] * (1 + valeur)))
            elif cle in ("moral", "tension"):
                # Impact additif borné
                region[cle] = max(0.0, min(1.0, region[cle] + valeur))
    
    # Ajouter l'événement à l'historique de la région
    if "evenements" not in region:
        region["evenements"] = []
    region["evenements"].append(evenement)
    
    # Ajouter à l'historique global
    if "evenements_globaux" not in monde_dynamique:
        monde_dynamique["evenements_globaux"] = []
    monde_dynamique["evenements_globaux"].append(evenement)
    
    # Transformations spéciales
    if evenement.get("transforme_rivalite_en_alliance"):
        _transformer_rivalite_en_alliance(monde_dynamique, evenement["region_id"])

def _transformer_rivalite_en_alliance(monde_dynamique, region_id):
    """Transforme une rivalité de la région en alliance."""
    relations = monde_dynamique.get("relations", {})
    for (r1, r2), rel in relations.items():
        if (r1 == region_id or r2 == region_id) and rel.get("type") == "rivalite":
            rel["type"] = "alliance"
            rel["force"] = 0.75
            break

# ===========================================================================
# 7) GÉNÉRATION DE QUÊTES LIÉES
# ===========================================================================
def generer_quetes_evenement(evenement, monde_dynamique, seed=42):
    """
    Génère des quêtes liées à un événement.
    Retourne une liste de quêtes (structure simplifiée).
    """
    if "erreur" in evenement:
        return []
    
    nb_quetes = evenement.get("genere_quetes", 0)
    if nb_quetes <= 0:
        return []
    
    rng = random.Random(seed + hash(evenement["id"]))
    quetes = []
    
    type_evenement = evenement.get("type")
    categorie = evenement.get("categorie")
    region_id = evenement.get("region_id")
    
    # Templates de quêtes par type d'événement
    templates_quetes = {
        "invasion_barbare": [
            {"titre": "Repousser l'invasion", "difficulte": "élevée", "type_contexte": "zone_guerre"},
            {"titre": "Évacuer les villageois", "difficulte": "moyenne", "type_contexte": "frontiere"},
            {"titre": "Récupérer les prisonniers", "difficulte": "élevée", "type_contexte": "zone_guerre"},
        ],
        "epidemie": [
            {"titre": "Trouver le remède", "difficulte": "élevée", "type_contexte": "interieur_royaume"},
            {"titre": "Protéger les malades", "difficulte": "moyenne", "type_contexte": "interieur_royaume"},
            {"titre": "Identifier la source", "difficulte": "élevée", "type_contexte": "interieur_royaume"},
        ],
        "disparition_etrang": [
            {"titre": "Enquêter sur les disparitions", "difficulte": "moyenne", "type_contexte": "interieur_royaume"},
            {"titre": "Retrouver les disparus", "difficulte": "élevée", "type_contexte": "interieur_royaume"},
        ],
        "creature_legendaire": [
            {"titre": "Chasser la créature", "difficulte": "légendaire", "type_contexte": "frontiere"},
            {"titre": "Étudier la créature", "difficulte": "moyenne", "type_contexte": "interieur_royaume"},
        ],
        "prophetie": [
            {"titre": "Accomplir la prophétie", "difficulte": "légendaire", "type_contexte": "interieur_royaume"},
            {"titre": "Décoder la prophétie", "difficulte": "moyenne", "type_contexte": "interieur_royaume"},
        ],
        "portail_dimensionnel": [
            {"titre": "Fermer le portail", "difficulte": "légendaire", "type_contexte": "zone_guerre"},
            {"titre": "Explorer l'autre côté", "difficulte": "élevée", "type_contexte": "frontiere"},
        ],
        "malediction": [
            {"titre": "Briser la malédiction", "difficulte": "élevée", "type_contexte": "interieur_royaume"},
            {"titre": "Trouver l'origine", "difficulte": "moyenne", "type_contexte": "interieur_royaume"},
        ],
    }
    
    # Templates génériques par catégorie
    templates_generiques = {
        "crise": [
            {"titre": "Résoudre la crise", "difficulte": "élevée", "type_contexte": "zone_guerre"},
            {"titre": "Protéger les innocents", "difficulte": "moyenne", "type_contexte": "interieur_royaume"},
        ],
        "opportunite": [
            {"titre": "Saisir l'opportunité", "difficulte": "moyenne", "type_contexte": "interieur_royaume"},
            {"titre": "Explorer les lieux", "difficulte": "facile", "type_contexte": "frontiere"},
        ],
        "mystere": [
            {"titre": "Élucider le mystère", "difficulte": "élevée", "type_contexte": "interieur_royaume"},
            {"titre": "Enquêter discrètement", "difficulte": "moyenne", "type_contexte": "capitale_proche"},
        ],
        "social": [
            {"titre": "Représenter la cour", "difficulte": "moyenne", "type_contexte": "capitale_proche"},
        ],
        "naturel": [
            {"titre": "Porter secours", "difficulte": "moyenne", "type_contexte": "interieur_royaume"},
            {"titre": "Reconstruire", "difficulte": "facile", "type_contexte": "interieur_royaume"},
        ],
        "magique": [
            {"titre": "Maîtriser la magie", "difficulte": "élevée", "type_contexte": "interieur_royaume"},
        ],
    }
    
    # Sélectionner les templates
    templates = templates_quetes.get(type_evenement, templates_generiques.get(categorie, []))
    
    if not templates:
        return []
    
    # Générer les quêtes
    for i in range(min(nb_quetes, len(templates))):
        template = templates[i]
        quete = {
            "id": f"quete_{evenement['id']}_{i}",
            "titre": template["titre"],
            "description": f"Quête liée à l'événement : {evenement['description']}",
            "difficulte": template["difficulte"],
            "type_contexte": template["type_contexte"],
            "region_id": region_id,
            "statut": "active",
            "evenement_source": evenement["id"],
        }
        quetes.append(quete)
    
    evenement["quetes_generees"] = [q["id"] for q in quetes]
    
    return quetes

# ===========================================================================
# 8) NARRATION : RÉCIT D'ÉVÉNEMENT
# ===========================================================================
def generer_recit_evenement(evenement, style="annales_royales"):
    """
    Génère un récit narratif détaillé de l'événement.
    """
    if "erreur" in evenement:
        return ""
    
    annee = evenement.get("annee", "?")
    type_evt = evenement.get("type", "événement")
    region_nom = evenement.get("region_nom", "cette terre")
    narration = evenement.get("narration", "")
    categorie = evenement.get("categorie", "")
    chaine_id = evenement.get("chaine_id")
    etape = evenement.get("etape_chaine", 0)
    
    # Templates par style
    if style == "annales_royales":
        intro = f"En l'An {annee}, {region_nom} fut le théâtre d'un événement marquant."
        corps = narration
        if chaine_id and chaine_id in CHAINES:
            chaine_nom = CHAINES[chaine_id]["nom"]
            corps = f"Dans le cadre de {chaine_nom} (acte {etape + 1}), {narration}"
        return f"{intro} {corps}"
    
    elif style == "journal_paysan":
        return f"En l'An {annee}, on a eu {type_evt.replace('_', ' ')} à {region_nom}. {narration}"
    
    elif style == "chant_barde":
        return f"Chantez, muses, les événements de l'An {annee} ! À {region_nom}, {narration}"
    
    elif style == "lettre_marchand":
        return f"Cher ami, je vous écris en l'An {annee}. {type_evt.replace('_', ' ').title()} a frappé {region_nom}. {narration}"
    
    else:
        return f"En l'An {annee}, {narration}"

# ===========================================================================
# 9) HISTORIQUE ET CHAÎNES
# ===========================================================================
def get_evenements_par_categorie(monde_dynamique, categorie=None):
    """Retourne les événements, éventuellement filtrés par catégorie."""
    evenements = monde_dynamique.get("evenements_globaux", [])
    if categorie:
        return [e for e in evenements if e.get("categorie") == categorie]
    return evenements

def get_evenements_par_region(monde_dynamique, region_id):
    """Retourne les événements d'une région spécifique."""
    evenements = monde_dynamique.get("evenements_globaux", [])
    return [e for e in evenements if e.get("region_id") == region_id]

def get_chaine_evenements(monde_dynamique, chaine_id):
    """Retourne l'historique complet d'une chaîne d'événements."""
    if chaine_id not in CHAINES:
        return None
    
    chaine = CHAINES[chaine_id]
    etat = monde_dynamique.get("chaines_actives", {}).get(chaine_id)
    
    evenements_chaine = []
    if etat:
        evt_ids = etat.get("evenements", [])
        for evt in monde_dynamique.get("evenements_globaux", []):
            if evt.get("id") in evt_ids:
                evenements_chaine.append(evt)
    
    return {
        "chaine_id": chaine_id,
        "nom": chaine["nom"],
        "actes_prevus": len(chaine["actes"]),
        "actes_joues": len(evenements_chaine),
        "statut": "active" if etat else "terminee",
        "evenements": evenements_chaine,
    }

def get_chaines_actives(monde_dynamique):
    """Retourne toutes les chaînes actives."""
    chaines = monde_dynamique.get("chaines_actives", {})
    result = []
    for chaine_id, etat in chaines.items():
        info = get_chaine_evenements(monde_dynamique, chaine_id)
        if info:
            result.append(info)
    return result

# ===========================================================================
# 10) STATISTIQUES
# ===========================================================================
def get_statistiques_evenements(monde_dynamique):
    """Retourne des statistiques globales sur les événements."""
    evenements = monde_dynamique.get("evenements_globaux", [])
    
    if not evenements:
        return {
            "total": 0,
            "par_categorie": {},
            "par_intensite": {},
            "par_region": {},
            "chaines_actives": 0,
        }
    
    par_categorie = defaultdict(int)
    par_intensite = defaultdict(int)
    par_region = defaultdict(int)
    
    for evt in evenements:
        par_categorie[evt.get("categorie", "inconnu")] += 1
        par_intensite[evt.get("intensite", "inconnu")] += 1
        par_region[evt.get("region_nom", "?")] += 1
    
    return {
        "total": len(evenements),
        "par_categorie": dict(par_categorie),
        "par_intensite": dict(par_intensite),
        "par_region": dict(par_region),
        "chaines_actives": len(monde_dynamique.get("chaines_actives", {})),
    }

# ===========================================================================
# 11) BULLETIN TEXTUEL
# ===========================================================================
def generer_bulletin_evenements(monde_dynamique, max_evenements=10):
    """Génère un bulletin textuel des derniers événements."""
    evenements = monde_dynamique.get("evenements_globaux", [])
    
    lignes = []
    lignes.append("=" * 70)
    lignes.append("BULLETIN DES ÉVÉNEMENTS DU MONDE")
    lignes.append("=" * 70)
    
    stats = get_statistiques_evenements(monde_dynamique)
    lignes.append(f"\n📊 Statistiques globales :")
    lignes.append(f"   Total événements : {stats['total']}")
    lignes.append(f"   Chaînes actives : {stats['chaines_actives']}")
    
    if stats["par_categorie"]:
        lignes.append(f"   Par catégorie : {stats['par_categorie']}")
    
    lignes.append(f"\n📜 Derniers événements :")
    lignes.append("-" * 70)
    
    for evt in evenements[-max_evenements:]:
        icon = evt.get("icon", "📌")
        annee = evt.get("annee", "?")
        region = evt.get("region_nom", "?")
        desc = evt.get("description", "")
        chaine = evt.get("chaine_id")
        
        ligne = f"   An {annee} {icon} {region} : {desc}"
        if chaine:
            ligne += f" [Chaîne: {CHAINES.get(chaine, {}).get('nom', '?')}]"
        lignes.append(ligne)
    
    # Chaînes actives
    chaines_actives = get_chaines_actives(monde_dynamique)
    if chaines_actives:
        lignes.append(f"\n🔗 Chaînes narratives en cours :")
        lignes.append("-" * 70)
        for chaine in chaines_actives:
            lignes.append(f"   📖 {chaine['nom']} : acte {chaine['actes_joues']}/{chaine['actes_prevus']}")
    
    return "\n".join(lignes)

# ===========================================================================
# 12) PERSISTANCE JSON
# ===========================================================================
def sauvegarder_evenements(monde_dynamique, path):
    """Sauvegarde les événements en JSON."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    
    data = {
        "evenements_globaux": monde_dynamique.get("evenements_globaux", []),
        "chaines_actives": monde_dynamique.get("chaines_actives", {}),
    }
    
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
    
    return path

def charger_evenements(path):
    """Charge les événements depuis JSON."""
    path = Path(path)
    if not path.exists():
        return None
    
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)

# ===========================================================================
# 13) CLI DE TEST
# ===========================================================================
if __name__ == "__main__":
    import argparse
    import sys
    
    ap = argparse.ArgumentParser(description="Orchestrateur d'événements MJ (v1.0)")
    ap.add_argument("--test", action="store_true", help="Test de génération")
    ap.add_argument("--seed", type=int, default=42, help="Seed de test")
    ap.add_argument("--annees", type=int, default=10, help="Nombre d'années à simuler")
    a = ap.parse_args()
    
    if a.test:
        print("Test de l'orchestrateur d'événements MJ (v1.0)")
        print("=" * 70)
        
        # Mock d'un monde dynamique
        monde_mock = {
            "regions": {
                0: {"id": 0, "nom": "Cendrelune", "moral": 0.75, "tension": 0.30,
                    "richesse": 800, "population": 15000, "evenements": []},
                1: {"id": 1, "nom": "Nordchamp", "moral": 0.65, "tension": 0.35,
                    "richesse": 1200, "population": 20000, "evenements": []},
                2: {"id": 2, "nom": "Valbois", "moral": 0.70, "tension": 0.25,
                    "richesse": 600, "population": 8000, "evenements": []},
            },
            "relations": {
                (0, 1): {"type": "rivalite", "force": 0.50},
                (1, 2): {"type": "alliance", "force": 0.80},
            },
            "annee": 0,
            "evenements_globaux": [],
            "chaines_actives": {},
        }
        
        # TEST 1 : Génération d'événements manuels
        print("\n🎲 TEST 1 : Génération d'événements manuels")
        print("-" * 70)
        
        for categorie in CATEGORIES.keys():
            evts_categorie = [k for k, v in EVENEMENTS.items() if v["categorie"] == categorie]
            if evts_categorie:
                type_evt = evts_categorie[0]
                evt = generer_evenement(type_evt, monde_mock, seed=a.seed)
                if "erreur" not in evt:
                    print(f"   {evt['icon']} [{categorie}] {evt['description']}")
                    print(f"      Région : {evt['region_nom']}")
                    print(f"      Narration : {evt['narration'][:80]}...")
        
        # TEST 2 : Simulation automatique sur plusieurs années
        print("\n📅 TEST 2 : Simulation automatique sur plusieurs années")
        print("-" * 70)
        
        for annee in range(1, a.annees + 1):
            monde_mock["annee"] = annee
            evt = declencher_evenement_automatique(monde_mock, annee, a.seed)
            if evt and "erreur" not in evt:
                appliquer_consequences_evenement(evt, monde_mock)
                print(f"   An {annee} {evt['icon']} {evt['description']} à {evt['region_nom']}")
                if evt.get("chaine_id"):
                    print(f"      🔗 Début de chaîne : {CHAINES[evt['chaine_id']]['nom']}")
        
        # TEST 3 : Statistiques
        print("\n📊 TEST 3 : Statistiques globales")
        print("-" * 70)
        
        stats = get_statistiques_evenements(monde_mock)
        print(f"   Total événements : {stats['total']}")
        print(f"   Par catégorie : {stats['par_categorie']}")
        print(f"   Par intensité : {stats['par_intensite']}")
        print(f"   Chaînes actives : {stats['chaines_actives']}")
        
        # TEST 4 : Bulletin
        print("\n📰 TEST 4 : Bulletin des événements")
        print("-" * 70)
        bulletin = generer_bulletin_evenements(monde_mock)
        print(bulletin)
        
        # TEST 5 : Narration dans 4 styles
        print("\n📜 TEST 5 : Narration dans 4 styles")
        print("-" * 70)
        
        if monde_mock.get("evenements_globaux"):
            evt_test = monde_mock["evenements_globaux"][0]
            for style in ["annales_royales", "journal_paysan", "chant_barde", "lettre_marchand"]:
                texte = generer_recit_evenement(evt_test, style=style)
                print(f"   📖 {style} :")
                print(f"      {texte[:100]}...")
        
        # TEST 6 : Sauvegarde/chargement
        print("\n💾 TEST 6 : Sauvegarde et chargement")
        print("-" * 70)
        
        path_test = Path("/tmp/test_evenements.json")
        sauvegarder_evenements(monde_mock, path_test)
        print(f"   ✅ Sauvegardé : {path_test} ({path_test.stat().st_size} octets)")
        
        data_charge = charger_evenements(path_test)
        if data_charge:
            print(f"   ✅ Rechargé : {len(data_charge.get('evenements_globaux', []))} événements")
        
        print("\n✓ Test passé")
        sys.exit(0)
    
    ap.print_help()
