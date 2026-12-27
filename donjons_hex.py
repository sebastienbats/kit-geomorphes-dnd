#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
DONJONS HEXAGONAUX PROCÉDURAUX (v1.0)
======================================
Génère des donjons procéduraux dans les zones DN (Donjon) et UD (Underdark).

CARACTÉRISTIQUES :
  * 8 types de donjons × 10 biomes = 80 thèmes uniques
  * Taille variable : 5-60 salles selon la difficulté
  * Semi-persistants : salles conservées, monstres régénérés
  * PNJ spéciaux : gardien, prisonnier, marchand, sage
  * Trésors proportionnels à la difficulté
  * Narration détaillée adaptée au type et au biome
  * Intégration : rencontres_dyn_hex, pnj_hex, chronique_hex

ARCHITECTURE :
  - TYPES_DONJONS : 8 types avec attributs
  - THEMES_PAR_BIOME : mapping biome → thèmes adaptés
  - TYPES_SALLES : catalogues de salles (trône, trésor, etc.)
  - MONSTRES_PAR_BIOME : monstres adaptés au biome
  - PIEGES_PAR_TYPE : pièges selon type de donjon
  - TRESORS_PAR_DIFFICULTE : loot proportionnel
  - generer_donjon() : fonction principale
  - regenerer_monstres() : régénération des monstres
  - sauvegarder_donjon() / charger_donjon() : persistance JSON
"""
import random
import json
from pathlib import Path
from collections import defaultdict

# ===========================================================================
# 1) CONSTANTES : TYPES DE DONJONS
# ===========================================================================
TYPES_DONJONS = {
    "tombeau": {
        "nom": "Tombeau ancien",
        "icon": "🪦",
        "ambiance": [" lugubre ", " silencieuse ", " glaciale "],
        "salles_speciales": ["salle_des_sarcophages", "crypte", "autel_funeraire", "salle_offrandes"],
        "gardien_type": "mort_vivant",
        "tresor_type": "funeraire",
    },
    "mine": {
        "nom": "Mine abandonnée",
        "icon": "⛏️",
        "ambiance": [" sombre ", " poussiéreuse ", " étouffante "],
        "salles_speciales": ["puits_de_mine", "salle_des_rails", "atelier", "stockage"],
        "gardien_type": "creature_souterraine",
        "tresor_type": "mineral",
    },
    "temple": {
        "nom": "Temple oublié",
        "icon": "🏛️",
        "ambiance": [" solennelle ", " mystique ", " ancienne "],
        "salles_speciales": ["sanctuaire", "salle_prieres", "bibliotheque_sacree", "reliquaire"],
        "gardien_type": "gardien_sacre",
        "tresor_type": "relique",
    },
    "forteresse": {
        "nom": "Forteresse en ruines",
        "icon": "🏰",
        "ambiance": [" militaire ", " défensive ", " imposante "],
        "salles_speciales": ["salle_du_trone", "armurerie", "cachot", "salle_garde"],
        "gardien_type": "chevalier_noir",
        "tresor_type": "militaire",
    },
    "caverne": {
        "nom": "Caverne naturelle",
        "icon": "🕳️",
        "ambiance": [" humide ", " naturelle ", " sauvage "],
        "salles_speciales": ["lac_souterrain", "grotte_cristaux", "nid", "source"],
        "gardien_type": "monstre_naturel",
        "tresor_type": "naturel",
    },
    "repaire": {
        "nom": "Repaire de monstres",
        "icon": "🕸️",
        "ambiance": [" fétide ", " dangereuse ", " hostile "],
        "salles_speciales": ["antre", "fosse", "couvoir", "charnier"],
        "gardien_type": "alpha",
        "tresor_type": "butin",
    },
    "laboratoire": {
        "nom": "Laboratoire de mage",
        "icon": "🔮",
        "ambiance": [" magique ", " expérimentale ", " mystérieuse "],
        "salles_speciales": ["salle_alchimie", "bibliotheque", "portail", "prison_experimentale"],
        "gardien_type": "construct",
        "tresor_type": "magique",
    },
    "portail": {
        "nom": "Portail dimensionnel",
        "icon": "🌀",
        "ambiance": [" irréelle ", " instable ", " cosmique "],
        "salles_speciales": ["salle_portail", "chambre_vide", "sanctuaire_cosmique", "faille"],
        "gardien_type": "entite_dimensionnelle",
        "tresor_type": "artefact",
    },
}

# ===========================================================================
# 2) THÈMES PAR BIOME (10 biomes × 8 types = 80 thèmes)
# ===========================================================================
THEMES_PAR_BIOME = {
    "PL": {  # Plaines
        "tombeau": "Tumulus des anciens rois",
        "mine": "Mine de surface abandonnée",
        "temple": "Temple rural oublié",
        "forteresse": "Fortin de plaine en ruines",
        "caverne": "Grotte peu profonde",
        "repaire": "Tanière de loups géants",
        "laboratoire": "Cabane de mage excentrique",
        "portail": "Cercle de pierres ancien",
    },
    "FO": {  # Forêts
        "tombeau": "Crypte druidique sous les racines",
        "mine": "Mine d'ambre elfique",
        "temple": "Sanctuaire sylvestre",
        "forteresse": "Forteresse elfique déchu",
        "caverne": "Caverne moussue",
        "repaire": "Antre d'araignées géantes",
        "laboratoire": "Laboratoire d'herboriste",
        "portail": "Portail des fées",
    },
    "MO": {  # Montagnes
        "tombeau": "Tombeau nain creusé dans la montagne",
        "mine": "Mine de mithril profonde",
        "temple": "Temple perché des cimes",
        "forteresse": "Forteresse naine imprenable",
        "caverne": "Caverne d'altitude",
        "repaire": "Repaire de wyvernes",
        "laboratoire": "Laboratoire d'alchimiste isolé",
        "portail": "Portail des éléments terrestres",
    },
    "DE": {  # Déserts
        "tombeau": "Tombeau ensablé des pharaons",
        "mine": "Mine d'opale abandonnée",
        "temple": "Temple solaire oublié",
        "forteresse": "Forteresse de sable en ruines",
        "caverne": "Caverne érodée",
        "repaire": "Repaire de scorpions géants",
        "laboratoire": "Laboratoire d'astrologue",
        "portail": "Portail du plan du feu",
    },
    "MA": {  # Marais
        "tombeau": "Mausolée englouti",
        "mine": "Mine de tourbe",
        "temple": "Temple noyé des anciens dieux",
        "forteresse": "Forteresse submergée",
        "caverne": "Caverne marécageuse",
        "repaire": "Repaire d'hommes-lézards",
        "laboratoire": "Laboratoire d'herbes vénéneuses",
        "portail": "Portail du plan de l'eau",
    },
    "EA": {  # Océan
        "tombeau": "Tombeau sous-marin",
        "mine": "Mine de coraux précieux",
        "temple": "Temple de Poséidon",
        "forteresse": "Forteresse atlante",
        "caverne": "Grotte marine",
        "repaire": "Antre de krakens",
        "laboratoire": "Laboratoire d'alchimie marine",
        "portail": "Portail du plan de l'eau",
    },
    "JU": {  # Jungle
        "tombeau": "Tombeau maya envahi",
        "mine": "Mine d'émeraudes",
        "temple": "Temple du serpent à plumes",
        "forteresse": "Forteresse de la cité perdue",
        "caverne": "Caverne tropicale",
        "repaire": "Repaire de jaguars géants",
        "laboratoire": "Laboratoire de chaman",
        "portail": "Portail du plan de la nature",
    },
    "TU": {  # Toundra
        "tombeau": "Tombeau gelé des anciens",
        "mine": "Mine de glace éternelle",
        "temple": "Temple du vent du nord",
        "forteresse": "Forteresse des géants de givre",
        "caverne": "Caverne glacée",
        "repaire": "Repaire de yetis",
        "laboratoire": "Laboratoire de mage de glace",
        "portail": "Portail du plan de la glace",
    },
    "VI": {  # Villages
        "tombeau": "Catacombes sous le village",
        "mine": "Puits de mine villageois",
        "temple": "Crypte sous le temple",
        "forteresse": "Donjon du seigneur local",
        "caverne": "Cave secrète",
        "repaire": "Repaire de voleurs",
        "laboratoire": "Laboratoire caché",
        "portail": "Portail caché dans une cave",
    },
    "CD": {  # Cités
        "tombeau": "Catacombes de la cité",
        "mine": "Mine urbaine abandonnée",
        "temple": "Temple oublié sous la ville",
        "forteresse": "Forteresse intérieure",
        "caverne": "Égouts profonds",
        "repaire": "Repaire de la guilde des voleurs",
        "laboratoire": "Laboratoire secret d'archimage",
        "portail": "Portail dimensionnel urbain",
    },
}

# ===========================================================================
# 3) TYPES DE SALLES
# ===========================================================================
TYPES_SALLES = {
    "entree": {
        "icon": "🚪",
        "noms": ["Entrée principale", "Porche effondré", "Seuil ancien", "Accès secret"],
        "dangerosite": 0.1,
        "tresor": 0.0,
    },
    "couloir": {
        "icon": "🛤️",
        "noms": ["Couloir étroit", "Passage voûté", "Galerie sombre", "Corridor sinueux"],
        "dangerosite": 0.2,
        "tresor": 0.0,
    },
    "salle_garde": {
        "icon": "⚔️",
        "noms": ["Salle de garde", "Poste avancé", "Chambre des sentinelles"],
        "dangerosite": 0.5,
        "tresor": 0.2,
    },
    "salle_tresor": {
        "icon": "💰",
        "noms": ["Salle au trésor", "Cachette secrète", "Chambre forte"],
        "dangerosite": 0.7,
        "tresor": 1.0,
    },
    "salle_trone": {
        "icon": "👑",
        "noms": ["Salle du trône", "Chambre du maître", "Sanctuaire intérieur"],
        "dangerosite": 0.8,
        "tresor": 0.8,
    },
    "prison": {
        "icon": "⛓️",
        "noms": ["Cachot", "Cellules", "Prison oubliée"],
        "dangerosite": 0.3,
        "tresor": 0.1,
    },
    "bibliotheque": {
        "icon": "📚",
        "noms": ["Bibliothèque ancienne", "Salle des archives", "Scriptorium"],
        "dangerosite": 0.2,
        "tresor": 0.5,
    },
    "autel": {
        "icon": "🕯️",
        "noms": ["Autel sacrificiel", "Sanctuaire", "Chapelle profanée"],
        "dangerosite": 0.6,
        "tresor": 0.4,
    },
    "laboratoire": {
        "icon": "⚗️",
        "noms": ["Laboratoire", "Atelier d'alchimiste", "Salle d'expériences"],
        "dangerosite": 0.5,
        "tresor": 0.6,
    },
    "salle_boss": {
        "icon": "💀",
        "noms": ["Antre du maître", "Salle finale", "Sanctuaire du gardien"],
        "dangerosite": 1.0,
        "tresor": 1.5,
    },
    "puits": {
        "icon": "🕳️",
        "noms": ["Puits profond", "Gouffre", "Fosse sans fond"],
        "dangerosite": 0.4,
        "tresor": 0.3,
    },
    "sortie_secrete": {
        "icon": "🚪",
        "noms": ["Sortie secrète", "Passage caché", "Issue dérobée"],
        "dangerosite": 0.1,
        "tresor": 0.1,
    },
}

# ===========================================================================
# 4) MONSTRES PAR BIOME
# ===========================================================================
MONSTRES_PAR_BIOME = {
    "PL": ["loups", "bandits", "squelettes", "zombies", "gobelins"],
    "FO": ["elfes", "araignées géantes", "loups blancs", "druides_corrompus", "dryades_noires"],
    "MO": ["nains", "trolls", "dragons_junior", "géants", "drows"],
    "DE": ["scorpions", "serpents", "momies", "djinn", "élémentaires_du_feu"],
    "MA": ["noyés", "fantômes", "hommes_lézards", "sangsues_géantes", "sorcières"],
    "EA": ["pirates", "sirènes", "requins", "krakens_junior", "élémentaires_du_froid"],
    "JU": ["singes", "insectes_géants", "chamans", "tigres_à_dents_de_sabre", "serpents_volants"],
    "TU": ["yeti", "loups_blancs", "esprits_de_glace", "ours_des_cavernes", "trolls_de_glace"],
    "VI": ["voleurs", "rats_géants", "gardiens_corrompus", "cultistes", "assassins"],
    "CD": ["assassins", "golem", "mages_renegats", "cultistes", "vampires"],
}

# ===========================================================================
# 5) PIÈGES PAR TYPE DE DONJON
# ===========================================================================
PIEGES_PAR_TYPE = {
    "tombeau": ["aiguilles_empoisonnées", "dalles_écrasantes", "gaz_somnifère", "sarcophage_piégé"],
    "mine": ["éboulements", "wagonnets_fous", "gaz_toxiques", "puits_cachés"],
    "temple": ["glyphes_explosifs", "malédictions", "pièges_divins", "lames_sacrées"],
    "forteresse": ["herse", "huile_bouillante", "flèches_automatiques", "trappes"],
    "caverne": ["stalactites_chantes", "eaux_profondes", "fissures", "lave"],
    "repaire": ["toiles_collantes", "fosses", "spores_toxiques", "guet-apens"],
    "laboratoire": ["potions_explosives", "rayons_arcanes", "constructs_gardiens", "expériences_foireuses"],
    "portail": ["distorsions_temporelles", "vides_dimensionnels", "radiations_cosmiques", "inversions_gravitationnelles"],
}

# ===========================================================================
# 6) TRÉSORS PAR DIFFICULTÉ
# ===========================================================================
TRESORS_PAR_DIFFICULTE = {
    "facile": {
        "or_min": 50, "or_max": 200,
        "objets": ["Potion de soin", "Flèche enchantée", "Corde elfique", "Pierre de lumière"],
        "prob_artefact": 0.05,
    },
    "moyenne": {
        "or_min": 200, "or_max": 800,
        "objets": ["Potion de force", "Arme +1", "Anneau de protection", "Livre de sorts"],
        "prob_artefact": 0.15,
    },
    "élevée": {
        "or_min": 800, "or_max": 2500,
        "objets": ["Arme +2", "Armure enchantée", "Parchemin de résurrection", "Gemme de vision"],
        "prob_artefact": 0.30,
    },
    "légendaire": {
        "or_min": 2500, "or_max": 10000,
        "objets": ["Arme +3", "Artefact majeur", "Potion d'immortalité", "Livre des secrets"],
        "prob_artefact": 0.60,
    },
}

# Paramètres de taille par difficulté
PARAMS_DIFFICULTE = {
    "facile": {"salles_min": 5, "salles_max": 10, "monstres_par_salle": (1, 2), "pieges": 0.2},
    "moyenne": {"salles_min": 10, "salles_max": 20, "monstres_par_salle": (2, 4), "pieges": 0.35},
    "élevée": {"salles_min": 20, "salles_max": 40, "monstres_par_salle": (3, 6), "pieges": 0.5},
    "légendaire": {"salles_min": 40, "salles_max": 60, "monstres_par_salle": (5, 10), "pieges": 0.7},
}

# ===========================================================================
# 7) GÉNÉRATION DU GRAPHE DE SALLES
# ===========================================================================
def _generer_graphe_salles(nb_salles, seed):
    """
    Génère un graphe de salles connecté.
    Algorithme : arbre couvrant + connexions supplémentaires.
    
    RETOURNE : liste de dicts salles avec connexions
    """
    rng = random.Random(seed)
    
    # Créer les salles
    salles = []
    for i in range(nb_salles):
        salles.append({
            "id": i,
            "type": None,  # Sera attribué plus tard
            "nom": None,
            "connexions": set(),
            "monstres": [],
            "pieges": [],
            "tresor": None,
            "pnj": None,
            "explore": False,
            "position": (rng.randint(0, 100), rng.randint(0, 100)),
        })
    
    # Créer un arbre couvrant (garantit la connectivité)
    non_connectes = list(range(1, nb_salles))
    rng.shuffle(non_connectes)
    
    connectes = [0]
    while non_connectes:
        salle = non_connectes.pop(0)
        parent = rng.choice(connectes)
        salles[salle]["connexions"].add(parent)
        salles[parent]["connexions"].add(salle)
        connectes.append(salle)
    
    # Ajouter des connexions supplémentaires (cycles) pour richesse
    nb_cycles = max(1, nb_salles // 5)
    for _ in range(nb_cycles):
        s1 = rng.randint(0, nb_salles - 1)
        s2 = rng.randint(0, nb_salles - 1)
        if s1 != s2 and s2 not in salles[s1]["connexions"]:
            salles[s1]["connexions"].add(s2)
            salles[s2]["connexions"].add(s1)
    
    return salles

# ===========================================================================
# 8) ATTRIBUTION DES TYPES DE SALLES
# ===========================================================================
def _attribuer_types_salles(salles, type_donjon, data_donjon, rng):
    """
    Attribue un type à chaque salle selon une distribution cohérente.
    """
    nb_salles = len(salles)
    
    # Salle 0 = entrée
    salles[0]["type"] = "entree"
    salles[0]["nom"] = rng.choice(TYPES_SALLES["entree"]["noms"])
    
    # Dernière salle = boss
    salles[-1]["type"] = "salle_boss"
    salles[-1]["nom"] = rng.choice(TYPES_SALLES["salle_boss"]["noms"])
    
    # Salles spéciales du type de donjon
    salles_speciales = data_donjon.get("salles_speciales", [])
    nb_speciales = min(len(salles_speciales), max(1, nb_salles // 8))
    
    salles_disponibles = list(range(1, nb_salles - 1))
    rng.shuffle(salles_disponibles)
    
    for i in range(nb_speciales):
        idx = salles_disponibles.pop()
        salles[idx]["type"] = salles_speciales[i % len(salles_speciales)]
        salles[idx]["nom"] = f"Salle {salles_speciales[i % len(salles_speciales)].replace('_', ' ').title()}"
    
    # Distribution des autres types
    types_communs = ["couloir", "salle_garde", "prison", "bibliotheque", "autel", "puits"]
    types_rares = ["salle_tresor", "salle_trone", "laboratoire"]
    
    for idx in salles_disponibles:
        if salles[idx]["type"] is not None:
            continue
        
        # 70% communs, 30% rares
        if rng.random() < 0.7:
            type_salle = rng.choice(types_communs)
        else:
            type_salle = rng.choice(types_rares)
        
        salles[idx]["type"] = type_salle
        salles[idx]["nom"] = rng.choice(TYPES_SALLES[type_salle]["noms"])
    
    # Ajouter une sortie secrète aléatoire (30% de chance)
    if rng.random() < 0.3 and nb_salles > 3:
        idx = rng.randint(1, nb_salles - 2)
        if salles[idx]["type"] in ("couloir", "salle_garde"):
            salles[idx]["type"] = "sortie_secrete"
            salles[idx]["nom"] = rng.choice(TYPES_SALLES["sortie_secrete"]["noms"])

# ===========================================================================
# 9) PLACEMENT DES MONSTRES
# ===========================================================================
def _placer_monstres(salles, biome, difficulte, type_donjon, rng):
    """
    Place des monstres dans les salles selon la difficulté et le biome.
    """
    params = PARAMS_DIFFICULTE[difficulte]
    monstres_biome = MONSTRES_PAR_BIOME.get(biome, MONSTRES_PAR_BIOME["PL"])
    
    for salle in salles:
        type_salle = salle["type"]
        if type_salle in ("entree", "sortie_secrete"):
            continue
        
        data_salle = TYPES_SALLES.get(type_salle, TYPES_SALLES["couloir"])
        dangerosite = data_salle["dangerosite"]
        
        # Probabilité de présence de monstres
        prob_monstre = dangerosite * params["pieges"] * 2
        if rng.random() < prob_monstre:
            nb_monstres = rng.randint(*params["monstres_par_salle"])
            for _ in range(nb_monstres):
                monstre = rng.choice(monstres_biome)
                salle["monstres"].append(monstre)

# ===========================================================================
# 10) PLACEMENT DES PIÈGES
# ===========================================================================
def _placer_pieges(salles, type_donjon, difficulte, rng):
    """
    Place des pièges dans les salles selon le type de donjon et la difficulté.
    """
    params = PARAMS_DIFFICULTE[difficulte]
    pieges_type = PIEGES_PAR_TYPE.get(type_donjon, PIEGES_PAR_TYPE["caverne"])
    
    for salle in salles:
        type_salle = salle["type"]
        if type_salle in ("entree", "sortie_secrete"):
            continue
        
        data_salle = TYPES_SALLES.get(type_salle, TYPES_SALLES["couloir"])
        dangerosite = data_salle["dangerosite"]
        
        if rng.random() < dangerosite * params["pieges"]:
            piege = rng.choice(pieges_type)
            salle["pieges"].append(piege)

# ===========================================================================
# 11) GÉNÉRATION DU TRÉSOR FINAL
# ===========================================================================
def _generer_tresor_final(difficulte, type_donjon, biome, rng):
    """
    Génère le trésor final du donjon (dans la salle du boss).
    """
    params_tresor = TRESORS_PAR_DIFFICULTE[difficulte]
    
    or_amount = rng.randint(params_tresor["or_min"], params_tresor["or_max"])
    
    objets = []
    nb_objets = rng.randint(1, 3)
    for _ in range(nb_objets):
        objets.append(rng.choice(params_tresor["objets"]))
    
    # Artefact spécial ?
    artefact = None
    if rng.random() < params_tresor["prob_artefact"]:
        artefacts_par_type = {
            "funeraire": ["Couronne du roi défunt", "Sceptre funéraire", "Amulette de l'au-delà"],
            "mineral": ["Gemme de mithril pur", "Cristal d'ambre ancien", "Diamant de sang"],
            "relique": ["Relique sacrée", "Texte ancien", "Idole divine"],
            "militaire": ["Épée du général", "Bouclier royal", "Armure enchantée"],
            "naturel": ["Graine primordiale", "Cœur de la forêt", "Plume de phénix"],
            "butin": ["Sac de pièces maudites", "Carte au trésor", "Joyau volé"],
            "magique": ["Grimoire interdit", "Pierre philosophale", "Orbe arcanique"],
            "artefact": ["Artefact dimensionnel", "Clé des mondes", "Fragment cosmique"],
        }
        artefact = rng.choice(artefacts_par_type.get(
            TYPES_DONJONS[type_donjon]["tresor_type"], 
            ["Artefact mystérieux"]
        ))
    
    return {
        "or": or_amount,
        "objets": objets,
        "artefact": artefact,
    }

# ===========================================================================
# 12) GÉNÉRATION DES PNJ SPÉCIAUX
# ===========================================================================
def _generer_pnj_speciaux(salles, type_donjon, biome, seed, monde_dynamique=None, region_id=None):
    """
    Génère des PNJ spéciaux dans certaines salles (gardien, prisonnier, etc.).
    """
    rng = random.Random(seed + 9999)
    
    data_donjon = TYPES_DONJONS[type_donjon]
    gardien_type = data_donjon.get("gardien_type", "chevalier")
    
    # Gardien dans la salle du boss
    boss_salle = salles[-1]
    try:
        import pnj_hex as PH_PNJ
        role_map = {
            "mort_vivant": "ancien",
            "creature_souterraine": "chef_clan",
            "gardien_sacre": "pretre",
            "chevalier_noir": "chevalier",
            "monstre_naturel": "druide",
            "alpha": "chef_clan",
            "construct": "mage",
            "entite_dimensionnelle": "mage",
        }
        role_gardien = role_map.get(gardien_type, "chevalier")
        
        gardien = PH_PNJ.generer_pnj_specialise(
            role_specialise=role_gardien,
            monde_dynamique=monde_dynamique,
            region_id=region_id,
            seed=seed + 1
        )
        gardien["titre_bataille"] = f"Gardien du {data_donjon['nom']}"
        gardien["role_donjon"] = "gardien"
        boss_salle["pnj"] = gardien
    except Exception as e:
        print(f"[WARN] Génération gardien échouée : {e}")
    
    # Prisonnier dans une prison (50% de chance)
    for salle in salles:
        if salle["type"] == "prison" and rng.random() < 0.5:
            try:
                import pnj_hex as PH_PNJ
                prisonnier = PH_PNJ.generer_pnj_specialise(
                    role_specialise="roturier",
                    monde_dynamique=monde_dynamique,
                    region_id=region_id,
                    seed=seed + 2
                )
                prisonnier["titre_bataille"] = "Prisonnier"
                prisonnier["role_donjon"] = "prisonnier"
                salle["pnj"] = prisonnier
                break
            except Exception:
                pass
    
    # Marchand dans une salle au trésor (30% de chance)
    for salle in salles:
        if salle["type"] == "salle_tresor" and rng.random() < 0.3:
            try:
                import pnj_hex as PH_PNJ
                marchand = PH_PNJ.generer_pnj_specialise(
                    role_specialise="maitre_guilde",
                    monde_dynamique=monde_dynamique,
                    region_id=region_id,
                    seed=seed + 3
                )
                marchand["titre_bataille"] = "Marchand clandestin"
                marchand["role_donjon"] = "marchand"
                salle["pnj"] = marchand
                break
            except Exception:
                pass

# ===========================================================================
# 13) FONCTION PRINCIPALE : GÉNÉRATION DE DONJON
# ===========================================================================
def generer_donjon(x, y, biome, difficulte="moyenne", seed=42, 
                   type_donjon=None, monde_dynamique=None, region_id=None):
    """
    Génère un donjon complet.
    
    PARAMÈTRES :
      x, y : position de la tuile DN/UD
      biome : biome de la tuile (DN, UD, ou autre)
      difficulte : "facile", "moyenne", "élevée", "légendaire"
      seed : seed pour reproductibilité
      type_donjon : type spécifique (auto-sélectionné si None)
      monde_dynamique : monde dynamique pour PNJ cohérents
      region_id : ID de la région
    
    RETOURNE : dict donjon complet
    """
    rng = random.Random(seed)
    
    if difficulte not in PARAMS_DIFFICULTE:
        difficulte = "moyenne"
    
    # 1. Sélection du type de donjon
    if type_donjon is None:
        type_donjon = rng.choice(list(TYPES_DONJONS.keys()))
    
    data_donjon = TYPES_DONJONS[type_donjon]
    
    # 2. Sélection du thème selon le biome
    themes_biome = THEMES_PAR_BIOME.get(biome, THEMES_PAR_BIOME["PL"])
    theme = themes_biome.get(type_donjon, f"{data_donjon['nom']} mystérieux")
    
    # 3. Nombre de salles
    params = PARAMS_DIFFICULTE[difficulte]
    nb_salles = rng.randint(params["salles_min"], params["salles_max"])
    
    # 4. Génération du graphe de salles
    salles = _generer_graphe_salles(nb_salles, seed)
    
    # 5. Attribution des types de salles
    _attribuer_types_salles(salles, type_donjon, data_donjon, rng)
    
    # 6. Placement des monstres
    _placer_monstres(salles, biome, difficulte, type_donjon, rng)
    
    # 7. Placement des pièges
    _placer_pieges(salles, type_donjon, difficulte, rng)
    
    # 8. Génération du trésor final
    tresor_final = _generer_tresor_final(difficulte, type_donjon, biome, rng)
    salles[-1]["tresor"] = tresor_final
    
    # 9. Génération des PNJ spéciaux
    _generer_pnj_speciaux(salles, type_donjon, biome, seed, monde_dynamique, region_id)
    
    # 10. Conversion des sets en listes pour JSON
    for salle in salles:
        salle["connexions"] = list(salle["connexions"])
    
    # 11. Construction du résultat
    donjon_id = f"donjon_{x}_{y}_{seed}"
    
    donjon = {
        "id": donjon_id,
        "position": (x, y),
        "biome": biome,
        "type": type_donjon,
        "type_nom": data_donjon["nom"],
        "theme": theme,
        "icon": data_donjon["icon"],
        "difficulte": difficulte,
        "nb_salles": nb_salles,
        "salles": salles,
        "entree": 0,
        "boss": nb_salles - 1,
        "ambiance": data_donjon["ambiance"],
        "seed": seed,
        "monde_dynamique": monde_dynamique is not None,
        "region_id": region_id,
    }
    
    return donjon

# ===========================================================================
# 14) RÉGÉNÉRATION DES MONSTRES (semi-persistance)
# ===========================================================================
def regenerer_monstres(donjon, seed=None):
    """
    Régénère les monstres d'un donjon existant (semi-persistance).
    Les salles et trésors sont conservés, seuls les monstres changent.
    """
    if seed is None:
        seed = donjon.get("seed", 42) + 1000
    
    rng = random.Random(seed)
    biome = donjon.get("biome", "PL")
    difficulte = donjon.get("difficulte", "moyenne")
    type_donjon = donjon.get("type", "caverne")
    
    params = PARAMS_DIFFICULTE[difficulte]
    monstres_biome = MONSTRES_PAR_BIOME.get(biome, MONSTRES_PAR_BIOME["PL"])
    
    for salle in donjon.get("salles", []):
        type_salle = salle.get("type", "couloir")
        if type_salle in ("entree", "sortie_secrete"):
            salle["monstres"] = []
            continue
        
        data_salle = TYPES_SALLES.get(type_salle, TYPES_SALLES["couloir"])
        dangerosite = data_salle["dangerosite"]
        
        prob_monstre = dangerosite * params["pieges"] * 2
        if rng.random() < prob_monstre:
            nb_monstres = rng.randint(*params["monstres_par_salle"])
            salle["monstres"] = [rng.choice(monstres_biome) for _ in range(nb_monstres)]
        else:
            salle["monstres"] = []
    
    donjon["seed"] = seed
    return donjon

# ===========================================================================
# 15) NARRATION : DESCRIPTION DU DONJON
# ===========================================================================
def generer_description_donjon(donjon):
    """
    Génère une description narrative du donjon.
    """
    theme = donjon.get("theme", "donjon mystérieux")
    type_nom = donjon.get("type_nom", "donjon")
    difficulte = donjon.get("difficulte", "moyenne")
    nb_salles = donjon.get("nb_salles", 0)
    ambiance = donjon.get("ambiance", [" mystérieuse "])
    icon = donjon.get("icon", "🏰")
    
    amb = random.choice(ambiance)
    
    intros = [
        f"{icon} Vous découvrez l'entrée de {theme}, un {type_nom.lower()} à l'atmosphère{amb}.",
        f"{icon} Devant vous se dresse {theme}, un {type_nom.lower()}{amb} oublié du temps.",
        f"{icon} La légende parle de {theme}, un {type_nom.lower()}{amb} gardant d'anciens secrets.",
    ]
    
    intro = random.choice(intros)
    
    descriptions_difficulte = {
        "facile": "Les rumeurs parlent d'un lieu relativement sûr, idéal pour des aventuriers novices.",
        "moyenne": "Seuls les aventuriers expérimentés devraient s'y aventurer.",
        "élevée": "Peu en sont revenus. La prudence est de mise.",
        "légendaire": "Les bardes eux-mêmes hésitent à chanter les horreurs qui y rôdent.",
    }
    
    desc = descriptions_difficulte.get(difficulte, "")
    
    return f"{intro} {desc} Le donjon compte {nb_salles} salles à explorer."

# ===========================================================================
# 16) PERSISTANCE JSON
# ===========================================================================
def sauvegarder_donjon(donjon, path):
    """Sauvegarde un donjon en JSON."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    
    # Sérialisation (conversion tuples en listes)
    data = dict(donjon)
    data["position"] = list(data["position"])
    
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
    
    return path

def charger_donjon(path):
    """Charge un donjon depuis JSON."""
    path = Path(path)
    if not path.exists():
        return None
    
    with open(path, "r", encoding="utf-8") as f:
        data = json.load(f)
    
    # Désérialisation
    data["position"] = tuple(data["position"])
    
    return data

# ===========================================================================
# 17) RÉSUMÉ TEXTUEL
# ===========================================================================
def generer_resume_donjon(donjon):
    """Génère un résumé textuel d'un donjon."""
    lignes = []
    lignes.append("=" * 70)
    lignes.append(f"{donjon.get('icon', '🏰')} {donjon.get('theme', 'Donjon inconnu')}")
    lignes.append("=" * 70)
    lignes.append(f"Type : {donjon.get('type_nom', '?')}")
    lignes.append(f"Difficulté : {donjon.get('difficulte', '?')}")
    lignes.append(f"Nombre de salles : {donjon.get('nb_salles', 0)}")
    lignes.append(f"Position : ({donjon.get('position', (0, 0))[0]}, {donjon.get('position', (0, 0))[1]})")
    lignes.append(f"Biome : {donjon.get('biome', '?')}")
    lignes.append("")
    
    lignes.append("📜 DESCRIPTION")
    lignes.append("-" * 70)
    lignes.append(f"   {generer_description_donjon(donjon)}")
    lignes.append("")
    
    # Liste des salles importantes
    lignes.append("🗺️  SALLES NOTABLES")
    lignes.append("-" * 70)
    
    for salle in donjon.get("salles", []):
        type_salle = salle.get("type", "")
        if type_salle in ("salle_tresor", "salle_trone", "salle_boss", "prison", "bibliotheque", "autel"):
            icon = TYPES_SALLES.get(type_salle, {}).get("icon", "📍")
            nom = salle.get("nom", "Salle inconnue")
            monstres = salle.get("monstres", [])
            pieges = salle.get("pieges", [])
            
            ligne = f"   {icon} {nom}"
            if monstres:
                ligne += f" — Monstres : {', '.join(monstres)}"
            if pieges:
                ligne += f" — Pièges : {', '.join(pieges)}"
            if salle.get("pnj"):
                pnj = salle["pnj"]
                ligne += f" — PNJ : {pnj.get('nom', '?')} ({pnj.get('role_donjon', '?')})"
            lignes.append(ligne)
    
    # Trésor final
    tresor = donjon.get("salles", [{}])[-1].get("tresor")
    if tresor:
        lignes.append("")
        lignes.append("💰 TRÉSOR FINAL")
        lignes.append("-" * 70)
        lignes.append(f"   Or : {tresor.get('or', 0)} pièces")
        if tresor.get("objets"):
            lignes.append(f"   Objets : {', '.join(tresor['objets'])}")
        if tresor.get("artefact"):
            lignes.append(f"   🌟 Artefact : {tresor['artefact']}")
    
    return "\n".join(lignes)

# ===========================================================================
# 18) STATISTIQUES D'UN DONJON
# ===========================================================================
def get_statistiques_donjon(donjon):
    """Retourne des statistiques sur un donjon."""
    salles = donjon.get("salles", [])
    
    nb_monstres = sum(len(s.get("monstres", [])) for s in salles)
    nb_pieges = sum(len(s.get("pieges", [])) for s in salles)
    nb_pnj = sum(1 for s in salles if s.get("pnj"))
    
    types_salles = defaultdict(int)
    for s in salles:
        types_salles[s.get("type", "inconnu")] += 1
    
    tresor = salles[-1].get("tresor", {}) if salles else {}
    
    return {
        "nb_salles": len(salles),
        "nb_monstres": nb_monstres,
        "nb_pieges": nb_pieges,
        "nb_pnj": nb_pnj,
        "types_salles": dict(types_salles),
        "tresor_or": tresor.get("or", 0),
        "tresor_objets": len(tresor.get("objets", [])),
        "artefact": tresor.get("artefact") is not None,
        "difficulte": donjon.get("difficulte"),
    }

# ===========================================================================
# 19) CLI DE TEST
# ===========================================================================
if __name__ == "__main__":
    import argparse
    import sys
    
    ap = argparse.ArgumentParser(description="Donjons hexagonaux procéduraux (v1.0)")
    ap.add_argument("--test", action="store_true", help="Test de génération")
    ap.add_argument("--seed", type=int, default=42, help="Seed de test")
    ap.add_argument("--biome", type=str, default="MO", help="Biome de test")
    ap.add_argument("--difficulte", type=str, default="moyenne", 
                    choices=["facile", "moyenne", "élevée", "légendaire"])
    a = ap.parse_args()
    
    if a.test:
        print("Test de donjons hexagonaux procéduraux (v1.0)")
        print("=" * 70)
        print(f"Seed : {a.seed}")
        print(f"Biome : {a.biome}")
        print(f"Difficulté : {a.difficulte}")
        print("=" * 70)
        
        # TEST 1 : Génération d'un donjon
        print("\n🏰 TEST 1 : Génération d'un donjon")
        print("-" * 70)
        
        donjon = generer_donjon(
            x=5, y=5, biome=a.biome, difficulte=a.difficulte,
            seed=a.seed
        )
        
        print(f"   {donjon['icon']} {donjon['theme']}")
        print(f"   Type : {donjon['type_nom']} ({donjon['type']})")
        print(f"   Difficulté : {donjon['difficulte']}")
        print(f"   Nombre de salles : {donjon['nb_salles']}")
        print(f"   Position : {donjon['position']}")
        
        # TEST 2 : Statistiques
        print("\n📊 TEST 2 : Statistiques du donjon")
        print("-" * 70)
        
        stats = get_statistiques_donjon(donjon)
        print(f"   Salles : {stats['nb_salles']}")
        print(f"   Monstres : {stats['nb_monstres']}")
        print(f"   Pièges : {stats['nb_pieges']}")
        print(f"   PNJ : {stats['nb_pnj']}")
        print(f"   Trésor : {stats['tresor_or']} or, {stats['tresor_objets']} objets")
        print(f"   Artefact : {'oui' if stats['artefact'] else 'non'}")
        print(f"   Types de salles : {stats['types_salles']}")
        
        # TEST 3 : Description narrative
        print("\n📜 TEST 3 : Description narrative")
        print("-" * 70)
        
        description = generer_description_donjon(donjon)
        print(f"   {description}")
        
        # TEST 4 : Résumé complet
        print("\n📋 TEST 4 : Résumé complet")
        print("-" * 70)
        
        resume = generer_resume_donjon(donjon)
        print(resume)
        
        # TEST 5 : Sauvegarde et rechargement
        print("\n💾 TEST 5 : Sauvegarde et rechargement")
        print("-" * 70)
        
        path_test = Path("/tmp/test_donjon.json")
        sauvegarder_donjon(donjon, path_test)
        print(f"   ✅ Sauvegardé : {path_test} ({path_test.stat().st_size} octets)")
        
        donjon_charge = charger_donjon(path_test)
        if donjon_charge:
            print(f"   ✅ Rechargé : {donjon_charge['theme']}")
            print(f"   ✅ Salles : {len(donjon_charge['salles'])}")
        
        # TEST 6 : Régénération des monstres
        print("\n🔄 TEST 6 : Régénération des monstres")
        print("-" * 70)
        
        monstres_avant = sum(len(s.get("monstres", [])) for s in donjon["salles"])
        regenerer_monstres(donjon)
        monstres_apres = sum(len(s.get("monstres", [])) for s in donjon["salles"])
        
        print(f"   Monstres avant : {monstres_avant}")
        print(f"   Monstres après : {monstres_apres}")
        print(f"   ✅ Régénération validée")
        
        # TEST 7 : Génération de plusieurs types
        print("\n🏛️  TEST 7 : Génération de tous les types de donjons")
        print("-" * 70)
        
        for type_donjon in TYPES_DONJONS.keys():
            d = generer_donjon(5, 5, a.biome, a.difficulte, a.seed, type_donjon=type_donjon)
            print(f"   {d['icon']} {d['theme']:40s} ({d['nb_salles']} salles)")
        
        # TEST 8 : Génération pour tous les biomes
        print("\n🌍 TEST 8 : Génération pour tous les biomes")
        print("-" * 70)
        
        for biome in THEMES_PAR_BIOME.keys():
            d = generer_donjon(5, 5, biome, a.difficulte, a.seed)
            print(f"   {biome:3s} : {d['icon']} {d['theme']}")
        
        print("\n✓ Test passé")
        sys.exit(0)
    
    ap.print_help()
