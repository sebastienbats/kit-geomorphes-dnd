#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
PNJ HEXAGONAUX POLITIQUES HIÉRARCHIQUES (v1.2)
===============================================
Génère des PNJ politiques cohérents avec l'écosystème hexagonal.

NOUVEAUTÉS v1.2 :
  * FIX : Ajout explicite du type "marchand" (générique) dans DONNEURS_PAR_CONTEXTE.
  * FIX : Fallback robuste avec logging quand un type de donneur est inconnu.
  * FIX : Dialogues dédiés pour le type "marchand" dans _generer_dialogue_quete().
  * Plus aucun warning "[WARN] Génération PNJ échouée : 'marchand'".

NOUVEAUTÉS v1.1 :
  * PNJ donneurs de quêtes : génère un PNJ cohérent pour chaque quête,
    avec un dialogue personnalisé qui présente la quête au joueur.
  * Cours royales complètes : génère et sauvegarde les cours de tous
    les royaumes d'un monde dans cours_royales.json.

Architecture :
  - RACES : banques de noms/prénoms par race
  - AFFINITES_RACE_BIOME : préférences biomes par race
  - ROLES_HIERARCHIE : mapping niveau → rôle politique
  - ROLES_SPECIALISES : rôles non-hiérarchiques avec contraintes
  - DONNEURS_PAR_CONTEXTE : mapping types de donneurs → rôles (v1.1, enrichi v1.2)
  - generer_pnj_politique() : souverain hiérarchique
  - generer_pnj_specialise() : rôle spécialisé
  - generer_pnj_donneur_quete() : PNJ donneur de quête (v1.1, robustifié v1.2)
  - generer_cour_royale() : cour complète autour d'un souverain
  - generer_conseil_duche() : conseil autour d'un duc
  - generer_cours_royales_monde() : toutes les cours d'un monde (v1.1)
  - sauvegarder_cours_royales() / charger_cours_royales() (v1.1)
"""
import random
import json
import sys
from pathlib import Path

import heraldique_hex as HH
import dynamique_hex as DH
import quetes_hex as QH

# ===========================================================================
# 1) RACES : Banques de noms/prénoms
# ===========================================================================
RACES = {
    "humain": {
        "prenoms_masculins": [
            "Aldric", "Baudouin", "Cédric", "Edmond", "Gauthier", "Henri",
            "Lothaire", "Odon", "Renaud", "Thibault", "Arnaud", "Guillaume",
            "Hugues", "Philippe", "Raoul", "Simon", "Étienne", "François",
        ],
        "prenoms_feminins": [
            "Adélaïde", "Berthe", "Clémence", "Eleanor", "Gertrude", "Héloïse",
            "Isabeau", "Jeanne", "Marguerite", "Mathilde", "Alix", "Blanche",
            "Catherine", "Élisabeth", "Yolande", "Agnès", "Aliénor", "Sybille",
        ],
        "noms_famille": [
            "de Montfort", "de Valois", "de Bourgogne", "de Lorraine",
            "de Champagne", "de Normandie", "de Bretagne", "d'Aquitaine",
            "de Flandre", "de Savoie", "de Provence", "d'Artois",
        ],
        "traits_culturels": ["Chevaleresque", "Diplomate", "Pieuse", "Marchande"],
    },
    "nain": {
        "prenoms_masculins": [
            "Thorin", "Balin", "Dwalin", "Gimli", "Durin", "Thrain",
            "Gloin", "Oin", "Bofur", "Bombur", "Dori", "Nori",
            "Ori", "Fundin", "Gror", "Nain", "Frerin", "Farin",
        ],
        "prenoms_feminins": [
            "Disa", "Dora", "Gertrude", "Helga", "Ingrid", "Kara",
            "Sigrid", "Thora", "Brunhild", "Hilda", "Astrid", "Freya",
            "Gerta", "Inga", "Magna", "Olga", "Runa", "Ylva",
        ],
        "noms_famille": [
            "Barbe-de-Fer", "Marteau-d'Argent", "Cœur-de-Pierre",
            "Main-d'Or", "Forge-Rouge", "Bouclier-d'Acier",
            "Hache-Noire", "Filon-Profond", "Rune-Ancienne",
            "Courbe-de-Bronze", "Pioche-d'Or", "Souffle-de-Forge",
        ],
        "traits_culturels": ["Forgeron", "Mineur", "Guerrier", "Artisan"],
    },
    "elfe": {
        "prenoms_masculins": [
            "Aelindor", "Caelith", "Elandorr", "Faelar", "Gaelin",
            "Iellon", "Laucian", "Mirthal", "Paelias", "Quarion",
            "Riardon", "Soveliss", "Thamion", "Uthoril", "Vaeril",
            "Aramil", "Berrian", "Carric", "Dayerreth", "Enialis",
        ],
        "prenoms_feminins": [
            "Adrie", "Althaea", "Anastrianna", "Andraste", "Antinua",
            "Bethrynna", "Birel", "Caelynn", "Drusilia", "Enna",
            "Felosial", "Ielenia", "Jelenneth", "Keyleth", "Leshanna",
            "Lia", "Meriele", "Mialee", "Naivara", "Quelenna",
        ],
        "noms_famille": [
            "Amakiir", "Amastacia", "Galanodel", "Holimion", "Ilphelkiir",
            "Liadon", "Meliamne", "Naïlo", "Siannodel", "Xiloscient",
            "Feathermaneuver", "Moonflower", "Starglory", "Silverfrond",
            "Windrivver", "Nightbreeze", "Sunshadow", "Dawnmeadow",
        ],
        "traits_culturels": ["Sage", "Archère", "Magicienne", "Diplomate"],
    },
    "hobbit": {
        "prenoms_masculins": [
            "Bilbo", "Frodon", "Sam", "Pippin", "Merry", "Lotho",
            "Otho", "Odo", "Drogo", "Dudo", "Milo", "Bosco",
            "Tolman", "Will", "Hamfast", "Cotman", "Robin", "Carl",
        ],
        "prenoms_feminins": [
            "Bella", "Laura", "Lily", "Rosie", "Ruby", "Goldilocks",
            "Primrose", "Pansy", "Peony", "Poppy", "Daisy", "Violet",
            "Myrtle", "Amaranth", "Celandine", "Marigold", "Rowan", "Holly",
        ],
        "noms_famille": [
            "Sacquet", "Gamegie", "Touque", "Brandebouc", "Bolger",
            "Bourneville", "Carcoussin", "Deuxchapel", "Fouquet",
            "Grandsoreils", "Havregut", "Marron", "Noisette", "Pimpimpim",
            "Sackville", "Verdeler", "Roulinet", "Coudedru",
        ],
        "traits_culturels": ["Hospitable", "Gourmand", "Jardinier", "Pipeur"],
    },
}

# ===========================================================================
# 2) AFFINITÉS RACE ↔ BIOME
# ===========================================================================
AFFINITES_RACE_BIOME = {
    "humain": {
        "principal": ["PL", "VI", "CD"],
        "secondaire": ["FO", "DE", "MA"],
        "rare": ["MO", "EA", "TU", "JU", "UD", "DN"],
    },
    "nain": {
        "principal": ["MO", "DN", "UD"],
        "secondaire": ["VI", "DE"],
        "rare": ["PL", "FO", "EA", "TU", "JU", "MA", "CD"],
    },
    "elfe": {
        "principal": ["FO", "JU"],
        "secondaire": ["PL", "MA"],
        "rare": ["MO", "DE", "EA", "TU", "VI", "CD", "UD", "DN"],
    },
    "hobbit": {
        "principal": ["PL", "VI"],
        "secondaire": ["FO"],
        "rare": ["MO", "DE", "EA", "TU", "JU", "MA", "CD", "UD", "DN"],
    },
}

# ===========================================================================
# 3) HIÉRARCHIE DES RÔLES POLITIQUES
# ===========================================================================
ROLES_HIERARCHIE = {
    "continent": {"masculin": "Empereur", "feminin": "Impératrice", "titre": "Empire", "niveau": 5},
    "royaume": {"masculin": "Roi", "feminin": "Reine", "titre": "Royaume", "niveau": 4},
    "duche": {"masculin": "Duc", "feminin": "Duchesse", "titre": "Duché", "niveau": 3},
    "baronnie": {"masculin": "Baron", "feminin": "Baronne", "titre": "Baronnie", "niveau": 2},
}

# ===========================================================================
# 4) RÔLES SPÉCIALISÉS
# ===========================================================================
ROLES_SPECIALISES = {
    "chevalier": {
        "niveaux_hierarchiques": ["royaume", "duche", "baronnie"],
        "races": ["humain", "elfe"],
        "biomes_affinitaires": ["PL", "VI", "CD", "FO"],
        "traits": ["Brave", "Loyal", "Honoré", "Protecteur"],
    },
    "noble": {
        "niveaux_hierarchiques": ["royaume", "duche", "baronnie"],
        "races": ["humain", "elfe", "nain"],
        "biomes_affinitaires": ["VI", "CD", "PL"],
        "traits": ["Cultivé", "Diplomate", "Riche", "Influent"],
    },
    "pretre": {
        "niveaux_hierarchiques": ["royaume", "duche", "baronnie"],
        "races": ["humain", "nain", "hobbit", "elfe"],
        "biomes_affinitaires": ["VI", "CD", "PL", "FO"],
        "traits": ["Sage", "Pieuse", "Bienveillant", "Érudit"],
    },
    "mage": {
        "niveaux_hierarchiques": ["royaume", "duche"],
        "races": ["humain", "elfe"],
        "biomes_affinitaires": ["CD", "VI", "FO", "MO"],
        "traits": ["Érudit", "Mystérieux", "Puissant", "Solitaire"],
    },
    "maitre_guilde": {
        "niveaux_hierarchiques": ["royaume", "duche", "baronnie"],
        "races": ["humain", "nain", "hobbit"],
        "biomes_affinitaires": ["VI", "CD"],
        "traits": ["Riche", "Rusé", "Influent", "Discret"],
        "sous_types": ["Voleur", "Marchand", "Artisan", "Assassin"],
    },
    "druide": {
        "niveaux_hierarchiques": ["royaume", "duche", "baronnie"],
        "races": ["elfe", "hobbit", "humain"],
        "biomes_affinitaires": ["FO", "JU", "MA", "PL"],
        "traits": ["Sage", "Sauvage", "Protecteur", "Mystique"],
    },
    "chef_clan": {
        "niveaux_hierarchiques": ["duche", "baronnie"],
        "races": ["nain", "elfe"],
        "biomes_affinitaires": ["MO", "UD", "FO", "DN"],
        "traits": ["Traditionnel", "Respecté", "Autoritaire", "Sage"],
    },
    "roturier": {
        "niveaux_hierarchiques": ["baronnie"],
        "races": ["humain", "hobbit", "nain", "elfe"],
        "biomes_affinitaires": ["PL", "FO", "MA", "JU"],
        "traits": ["Laborieux", "Honnête", "Modeste", "Hospitalier"],
    },
    "ancien": {
        "niveaux_hierarchiques": ["baronnie", "duche"],
        "races": ["humain", "elfe", "hobbit", "nain"],
        "biomes_affinitaires": ["PL", "FO", "MO", "VI"],
        "traits": ["Sage", "Respecté", "Mémoire-vivante", "Conseiller"],
    },
}

# ===========================================================================
# 5) DONNEURS DE QUÊTES → RÔLES (v1.1, enrichi v1.2 : ajout "marchand")
# ===========================================================================
DONNEURS_PAR_CONTEXTE = {
    "zone_guerre": {
        "general": {"role": "chevalier", "race_pref": ["humain", "nain"], "titre_spec": "Général"},
        "intendant": {"role": "noble", "race_pref": ["humain"], "titre_spec": "Intendant militaire"},
        "medecin_militaire": {"role": "pretre", "race_pref": ["humain", "elfe"], "titre_spec": "Médecin militaire"},
        "espion_double": {"role": "maitre_guilde", "race_pref": ["humain", "elfe"], "titre_spec": "Espion", "sous_type": "Assassin"},
    },
    "frontiere": {
        "capitaine_garde": {"role": "chevalier", "race_pref": ["humain", "nain"], "titre_spec": "Capitaine des gardes"},
        "espion_royal": {"role": "noble", "race_pref": ["humain", "elfe"], "titre_spec": "Espion royal"},
        "marchand_effraye": {"role": "maitre_guilde", "race_pref": ["humain", "hobbit", "nain"], "titre_spec": "Marchand", "sous_type": "Marchand"},
        "refugie": {"role": "roturier", "race_pref": ["humain", "hobbit"], "titre_spec": "Réfugié"},
    },
    "peage": {
        "collecteur_impots": {"role": "noble", "race_pref": ["humain"], "titre_spec": "Collecteur d'impôts"},
        "marchand_royal": {"role": "maitre_guilde", "race_pref": ["humain", "nain"], "titre_spec": "Marchand royal", "sous_type": "Marchand"},
        "capitaine_peage": {"role": "chevalier", "race_pref": ["humain", "nain"], "titre_spec": "Capitaine du péage"},
        "noble_voyageur": {"role": "noble", "race_pref": ["humain", "elfe"], "titre_spec": "Noble voyageur"},
        # FIX v1.2 : "marchand" générique ajouté ici
        "marchand": {"role": "maitre_guilde", "race_pref": ["humain", "nain", "hobbit"], "titre_spec": "Marchand", "sous_type": "Marchand"},
    },
    "capitale_proche": {
        "noble": {"role": "noble", "race_pref": ["humain", "elfe", "nain"], "titre_spec": "Noble de la cour"},
        "ambassadeur": {"role": "noble", "race_pref": ["humain", "elfe"], "titre_spec": "Ambassadeur"},
        "capitaine_garde_royale": {"role": "chevalier", "race_pref": ["humain"], "titre_spec": "Capitaine de la garde royale"},
        "marchand_riche": {"role": "maitre_guilde", "race_pref": ["humain", "nain"], "titre_spec": "Marchand enrichi", "sous_type": "Marchand"},
        "pretre_haut_place": {"role": "pretre", "race_pref": ["humain", "elfe"], "titre_spec": "Grand prêtre"},
    },
    "interieur_royaume": {
        "paysan": {"role": "roturier", "race_pref": ["humain", "hobbit"], "titre_spec": "Paysan"},
        "berger": {"role": "roturier", "race_pref": ["humain", "hobbit"], "titre_spec": "Berger"},
        "marchand_local": {"role": "maitre_guilde", "race_pref": ["humain", "hobbit", "nain"], "titre_spec": "Marchand local", "sous_type": "Marchand"},
        "pretre_village": {"role": "pretre", "race_pref": ["humain", "hobbit", "nain"], "titre_spec": "Prêtre du village"},
        "ancien_sage": {"role": "ancien", "race_pref": ["humain", "elfe", "hobbit", "nain"], "titre_spec": "Ancien du village"},
        # FIX v1.2 : "marchand" générique ajouté ici aussi
        "marchand": {"role": "maitre_guilde", "race_pref": ["humain", "hobbit", "nain"], "titre_spec": "Marchand", "sous_type": "Marchand"},
    },
}

# ===========================================================================
# 6) GÉNÉRATEUR DE PNJ POLITIQUE (SOUDERAIN HIÉRARCHIQUE)
# ===========================================================================
def generer_pnj_politique(niveau_hierarchique, fiche_heraldique, monde_dynamique=None,
                          region_id=None, race=None, sexe=None, seed=42):
    """Génère un souverain hiérarchique (Empereur/Roi/Duc/Baron)."""
    rng = random.Random(seed)
    
    if race is None:
        biome = _get_biome_region(region_id, monde_dynamique) if region_id and monde_dynamique else "PL"
        race = _race_from_biome(biome, rng)
    
    if sexe is None:
        sexe = "masculin" if rng.random() < 0.70 else "feminin"
    
    role_info = ROLES_HIERARCHIE[niveau_hierarchique]
    role = role_info[sexe]
    
    race_data = RACES[race]
    prenom = rng.choice(race_data["prenoms_masculins"] if sexe == "masculin" else race_data["prenoms_feminins"])
    nom_famille = rng.choice(race_data["noms_famille"])
    nom_complet = f"{prenom} {nom_famille}"
    
    etat = _get_etat_dynamique(region_id, monde_dynamique) if monde_dynamique else _etat_par_defaut()
    conseillers = _generer_conseillers(niveau_hierarchique, race, monde_dynamique, region_id, rng)
    humeur, apparence = _determiner_etat_pnj(etat["moral"], etat["tension"], role, rng)
    
    historique = _get_historique_recent(region_id, monde_dynamique) if region_id and monde_dynamique else []
    dialogue_intro = _generer_dialogue_souverain(nom_complet, role, fiche_heraldique.get("nom", ""),
                                                  humeur, historique, rng)
    
    inventaire = _generer_inventaire_souverain(role, etat["richesse"], race, rng)
    opinions = _generer_opinions(region_id, monde_dynamique, rng) if monde_dynamique else {}
    
    return {
        "id": f"pnj_{niveau_hierarchique}_{seed}",
        "nom": nom_complet,
        "prenom": prenom,
        "nom_famille": nom_famille,
        "race": race,
        "sexe": sexe,
        "role": role,
        "niveau_hierarchique": niveau_hierarchique,
        "titre_complet": f"{role} {prenom} {nom_famille}",
        "territoire": fiche_heraldique.get("nom", ""),
        "blason": fiche_heraldique.get("blason", {}),
        "devise": fiche_heraldique.get("devise", ""),
        "humeur": humeur,
        "apparence": apparence,
        "etat": etat,
        "conseillers": conseillers,
        "inventaire": inventaire,
        "opinions": opinions,
        "dialogue_intro": dialogue_intro,
        "traits_culturels": rng.sample(race_data["traits_culturels"], k=min(2, len(race_data["traits_culturels"]))),
    }

# ===========================================================================
# 7) GÉNÉRATEUR DE PNJ SPÉCIALISÉ
# ===========================================================================
def generer_pnj_specialise(role_specialise, monde_dynamique=None, region_id=None,
                           race=None, sexe=None, seed=42):
    """Génère un PNJ spécialisé (chevalier, prêtre, mage, etc.)."""
    rng = random.Random(seed)
    role_data = ROLES_SPECIALISES[role_specialise]
    
    if race is None:
        biome = _get_biome_region(region_id, monde_dynamique) if region_id and monde_dynamique else "PL"
        race = _race_from_biome_affinite(biome, role_data["races"], rng)
    
    if sexe is None:
        sexe = "masculin" if rng.random() < 0.60 else "feminin"
    
    race_data = RACES[race]
    prenom = rng.choice(race_data["prenoms_masculins"] if sexe == "masculin" else race_data["prenoms_feminins"])
    nom_famille = rng.choice(race_data["noms_famille"])
    nom_complet = f"{prenom} {nom_famille}"
    
    titre = _titre_role_specialise(role_specialise, sexe, race)
    etat = _get_etat_dynamique(region_id, monde_dynamique) if monde_dynamique else _etat_par_defaut()
    humeur, apparence = _determiner_etat_pnj(etat["moral"], etat["tension"], titre, rng)
    
    traits = rng.sample(role_data["traits"], k=min(2, len(role_data["traits"])))
    inventaire = _generer_inventaire_specialise(role_specialise, etat["richesse"], race, rng)
    
    historique = _get_historique_recent(region_id, monde_dynamique) if region_id and monde_dynamique else []
    dialogue_intro = _generer_dialogue_specialise(nom_complet, titre, role_specialise, humeur, historique, rng)
    
    return {
        "id": f"pnj_{role_specialise}_{seed}",
        "nom": nom_complet,
        "prenom": prenom,
        "nom_famille": nom_famille,
        "race": race,
        "sexe": sexe,
        "role": titre,
        "role_specialise": role_specialise,
        "humeur": humeur,
        "apparence": apparence,
        "etat": etat,
        "traits": traits,
        "inventaire": inventaire,
        "opinions": _generer_opinions(region_id, monde_dynamique, rng) if monde_dynamique else {},
        "dialogue_intro": dialogue_intro,
        "traits_culturels": rng.sample(race_data["traits_culturels"], k=min(2, len(race_data["traits_culturels"]))),
    }

# ===========================================================================
# 8) GÉNÉRATEUR DE PNJ DONNEUR DE QUÊTE (v1.1, robustifié v1.2)
# ===========================================================================
def generer_pnj_donneur_quete(quete, monde_dynamique=None, region_id=None,
                               race=None, sexe=None, seed=42):
    """
    Génère un PNJ donneur de quête cohérent avec le contexte de la quête.
    
    FIX v1.2 :
      - Fallback robuste si le type de donneur est inconnu (plus de KeyError).
      - Logging explicite quand un type inconnu est rencontré.
      - "marchand" est maintenant un type valide dans DONNEURS_PAR_CONTEXTE.
    
    PARAMÈTRES :
      quete : dict de quête issu de quetes_hex.py
      monde_dynamique : monde dynamique (optionnel)
      region_id : ID de la région (optionnel)
      race : race forcée (optionnel)
      sexe : sexe forcé (optionnel)
      seed : seed pour reproductibilité
    
    RETOURNE : dict PNJ avec champ 'quete_associee' et 'dialogue_quete'
    """
    rng = random.Random(seed)
    
    contexte = quete.get("type_contexte", "interieur_royaume")
    type_donneur = quete.get("donneur", "paysan")
    
    # 1. Récupérer le mapping du donneur
    donneurs_contexte = DONNEURS_PAR_CONTEXTE.get(contexte, DONNEURS_PAR_CONTEXTE["interieur_royaume"])
    donneur_info = donneurs_contexte.get(type_donneur)
    
    if donneur_info is None:
        # Fallback 1 : chercher dans tous les contextes
        for ctx, donneurs in DONNEURS_PAR_CONTEXTE.items():
            if type_donneur in donneurs:
                donneur_info = donneurs[type_donneur]
                break
        
        # Fallback 2 : si toujours introuvable, créer une config par défaut
        if donneur_info is None:
            print(f"[pnj_hex] ⚠️  Type de donneur inconnu '{type_donneur}' "
                  f"(contexte='{contexte}'), fallback sur 'roturier'", file=sys.stderr)
            donneur_info = {
                "role": "roturier",
                "race_pref": ["humain"],
                "titre_spec": type_donneur.replace("_", " ").capitalize(),
            }
    
    role_specialise = donneur_info["role"]
    titre_spec = donneur_info.get("titre_spec", type_donneur.replace("_", " ").capitalize())
    
    # 2. Déterminer la race
    if race is None:
        biome = _get_biome_region(region_id, monde_dynamique) if region_id and monde_dynamique else "PL"
        races_pref = donneur_info.get("race_pref", ["humain"])
        race = _race_from_biome_affinite(biome, races_pref, rng)
    
    # 3. Déterminer le sexe
    if sexe is None:
        sexe = "masculin" if rng.random() < 0.55 else "feminin"
    
    # 4. Générer le PNJ de base
    pnj = generer_pnj_specialise(
        role_specialise, monde_dynamique, region_id,
        race=race, sexe=sexe, seed=seed
    )
    
    # 5. Remplacer le titre par le titre spécifique du donneur
    pnj["titre_donneur"] = titre_spec
    pnj["titre"] = titre_spec
    pnj["type_donneur"] = type_donneur
    pnj["contexte_quete"] = contexte
    
    # 6. Ajouter la quête associée
    pnj["quete_associee"] = {
        "id": quete.get("id"),
        "nom": quete.get("nom"),
        "objectif": quete.get("objectif"),
        "difficulte": quete.get("difficulte"),
        "recompense": quete.get("recompense"),
        "description": quete.get("description"),
    }
    
    # 7. Générer le dialogue de présentation de la quête
    pnj["dialogue_quete"] = _generer_dialogue_quete(
        pnj, quete, contexte, type_donneur, rng
    )
    
    # 8. Adapter l'humeur au contexte de la quête
    if contexte == "zone_guerre":
        pnj["humeur"] = rng.choice(["Inquiet", "Déterminé", "Urgent", "Blessé"])
    elif contexte == "frontiere":
        pnj["humeur"] = rng.choice(["Méfiant", "Effrayé", "Pressé", "Vigilant"])
    elif contexte == "interieur_royaume":
        pnj["humeur"] = rng.choice(["Humble", "Reconnaissant", "Inquiet", "Espoir"])
    
    return pnj

def _generer_dialogue_quete(pnj, quete, contexte, type_donneur, rng):
    """
    Génère un dialogue de présentation de quête adapté au donneur et au contexte.
    
    FIX v1.2 : Ajout des dialogues pour le type "marchand" générique.
    """
    nom_pnj = pnj["prenom"]
    titre = pnj["titre_donneur"]
    nom_quete = quete.get("nom", "une mission")
    objectif = quete.get("objectif", "accomplir une tâche")
    recompense = quete.get("recompense", 50)
    difficulte = quete.get("difficulte", "moyenne")
    
    # Introductions selon le type de donneur
    intros_par_type = {
        "general": [
            f"Soldat ! J'ai une mission cruciale pour vous. {nom_quete.capitalize()}.",
            f"Approchez. L'armée a besoin de bras courageux. Il s'agit de {objectif}.",
        ],
        "capitaine_garde": [
            f"Halte ! Je suis {nom_pnj}, {titre}. J'ai besoin d'une âme brave pour {objectif}.",
            f"Voyageur, vous avez l'air capable. J'ai une affaire à vous confier.",
        ],
        "espion_royal": [
            f"Chut... Approchez. Je ne dois pas être vu. J'ai une mission discrète : {objectif}.",
            f"Vous n'avez pas l'air d'un imbécile. J'ai besoin de quelqu'un de... discret.",
        ],
        "marchand_effraye": [
            f"De grâce, aidez-moi ! Les bandits m'ont tout pris. Si vous pouviez {objectif}...",
            f"Voyageur, je vous en supplie ! J'offre une récompense pour {objectif}.",
        ],
        "refugie": [
            f"Nous avons tout perdu... Ma famille, mon village. Pourriez-vous {objectif} ?",
            f"Pitié, brave âme. Nous fuyons la guerre. Si vous pouviez {objectif}...",
        ],
        "paysan": [
            f"Bonsoir, voyageur. Je suis {nom_pnj}, simple {titre}. J'aurais besoin d'aide pour {objectif}.",
            f"Les temps sont durs, mais j'ai encore quelques économies. Si vous pouviez {objectif}...",
        ],
        "berger": [
            f"Mes bêtes sont en danger ! Pourriez-vous {objectif} ? Je vous récompenserai.",
            f"Voyageur, arrêtez-vous un instant. J'ai un problème avec mes moutons.",
        ],
        "pretre_village": [
            f"Que les dieux vous gardent, voyageur. J'ai une requête sacrée : {objectif}.",
            f"Mon enfant, le destin vous a mené jusqu'à moi. J'ai besoin de votre aide.",
        ],
        "ancien_sage": [
            f"Approche, jeune âme. Les anciens m'ont envoyé vous chercher. Il s'agit de {objectif}.",
            f"Les étoiles m'ont parlé de votre venue. Écoutez attentivement...",
        ],
        "noble": [
            f"Vous avez l'air capable. J'ai une mission d'importance pour {objectif}.",
            f"Par mon rang, je vous ordonne... non, je vous prie d'accepter cette mission.",
        ],
        "ambassadeur": [
            f"Au nom de mon souverain, je vous confie une délicate mission : {objectif}.",
            f"Les relations entre nos peuples dépendent de cette affaire. Pouvez-vous {objectif} ?",
        ],
        "medecin_militaire": [
            f"Les blessés s'entassent. J'ai désespérément besoin d'aide pour {objectif}.",
            f"Par pitié, voyageur. Mes fournitures sont épuisées. Pourriez-vous {objectif} ?",
        ],
        "intendant": [
            f"Le ravitaillement est critique. J'ai besoin de quelqu'un pour {objectif}.",
            f"L'armée ne peut se passer de cela. Accepteriez-vous de {objectif} ?",
        ],
        "espion_double": [
            f"Je... je ne devrais pas vous parler. Mais j'ai des informations cruciales.",
            f"Écoutez bien. Je joue un jeu dangereux. Pouvez-vous {objectif} ?",
        ],
        "collecteur_impots": [
            f"Au nom du roi, je dois collecter les taxes. Mais j'ai un problème : {objectif}.",
            f"Les marchands refusent de payer. J'ai besoin d'aide pour {objectif}.",
        ],
        "marchand_royal": [
            f"Les affaires sont florissantes, mais j'ai besoin d'un partenaire de confiance.",
            f"Voyageur, j'ai une proposition lucrative. Il s'agit de {objectif}.",
        ],
        "capitaine_peage": [
            f"Le péage est sous ma responsabilité. J'ai besoin de renforts pour {objectif}.",
            f"Les brigands attaquent régulièrement. Pouvez-vous {objectif} ?",
        ],
        "noble_voyageur": [
            f"Je suis en voyage d'affaires, mais j'ai rencontré un problème inattendu.",
            f"Vous avez l'air d'une personne de confiance. J'ai besoin d'aide pour {objectif}.",
        ],
        "capitaine_garde_royale": [
            f"Au nom de la garde royale, j'ai une mission pour vous : {objectif}.",
            f"Le roi lui-même a besoin de services. Acceptez-vous cette charge ?",
        ],
        "marchand_riche": [
            f"Mon or peut vous être utile, si vous m'aidez en retour.",
            f"Les affaires sont les affaires. J'ai une proposition : {objectif}.",
        ],
        "pretre_haut_place": [
            f"Les dieux m'ont révélé votre venue. J'ai une mission sacrée pour vous.",
            f"La foi guide mes pas, et aujourd'hui elle me guide vers vous.",
        ],
        "marchand_local": [
            f"Bonjour, voyageur ! Mon commerce a besoin d'un coup de main.",
            f"Si vous pouviez m'aider, je vous récompenserai généreusement.",
        ],
        # FIX v1.2 : Dialogues pour le type "marchand" générique
        "marchand": [
            f"Bonjour, voyageur ! Je suis {nom_pnj}, {titre}. J'ai une affaire à vous proposer.",
            f"Ah, un aventurier ! Parfait timing. J'ai besoin de quelqu'un pour {objectif}.",
            f"Les bonnes affaires ne courent pas les rues, mais j'ai une opportunité pour vous.",
            f"Je suis {nom_pnj}, marchand de passage. Mon commerce nécessite un coup de main : {objectif}.",
        ],
    }
    
    # Sélection de l'introduction
    intros = intros_par_type.get(type_donneur, [
        f"Bonjour, voyageur. Je suis {nom_pnj}, {titre}. J'aurais besoin d'aide.",
        f"Vous tombez bien. J'ai une requête à vous formuler.",
    ])
    intro = rng.choice(intros)
    
    # Corps du dialogue selon la difficulté
    corps_par_difficulte = {
        "facile": [
            f"La tâche n'est pas dangereuse, mais elle est importante pour notre communauté. {objectif.capitalize()}.",
            f"Ce n'est qu'une petite affaire, mais elle me tient à cœur. {objectif.capitalize()}.",
        ],
        "moyenne": [
            f"La mission présente quelques risques, mais la récompense en vaut la peine : {recompense} pièces d'or. {objectif.capitalize()}.",
            f"Ce ne sera pas de tout repos, mais je peux offrir {recompense} pièces d'or pour votre peine.",
        ],
        "élevée": [
            f"La tâche est périlleuse, mais cruciale. Je peux offrir {recompense} pièces d'or. {objectif.capitalize()}.",
            f"Seul un aventurier de votre trempe peut réussir. La récompense est à la hauteur : {recompense} pièces d'or.",
        ],
        "très_élevée": [
            f"C'est une mission suicidaire, mais le royaume en dépend. {recompense} pièces d'or et la gloire éternelle vous attendent.",
            f"Peu en sont revenus. Mais si vous réussissez, votre nom sera chanté par les bardes. {recompense} pièces d'or, et bien plus encore.",
        ],
    }
    
    corps = rng.choice(corps_par_difficulte.get(difficulte, corps_par_difficulte["moyenne"]))
    
    # Conclusion selon l'humeur
    conclusions = {
        "Inquiet": "Hâtez-vous, le temps presse.",
        "Déterminé": "Je sais que vous êtes l'homme/qu'il nous faut.",
        "Urgent": "Chaque minute compte. Acceptez-vous ?",
        "Blessé": "Je ne peux plus continuer seul. Aidez-moi.",
        "Méfiant": "Ne parlez de cette mission à personne.",
        "Effrayé": "Je vous en supplie, personne d'autre ne peut m'aider.",
        "Pressé": "Décidez-vous vite, l'ennemi approche.",
        "Vigilant": "Restez sur vos gardes en chemin.",
        "Humble": "Je ne peux offrir que ma gratitude et cette modeste somme.",
        "Reconnaissant": "Les dieux vous béniront pour cette bonne action.",
        "Espoir": "Vous êtes mon dernier espoir.",
        "Accueillant": "Soyez le bienvenu dans notre modeste demeure.",
        "Pragmatique": "Les affaires sont les affaires. Qu'en dites-vous ?",
    }
    conclusion = conclusions.get(pnj.get("humeur", "Pragmatique"), "Qu'en dites-vous ?")
    
    return f"{intro} {corps} {conclusion}"

# ===========================================================================
# 9) GÉNÉRATEUR DE COUR ROYALE
# ===========================================================================
def generer_cour_royale(fiche_royaume, monde_dynamique=None, region_id=None, seed=42):
    """Génère une cour complète autour d'un roi/reine."""
    rng = random.Random(seed)
    
    souverain = generer_pnj_politique("royaume", fiche_royaume, monde_dynamique, region_id, seed=seed)
    
    conseillers = {
        "marechal": generer_pnj_specialise("chevalier", monde_dynamique, region_id, seed=seed+1),
        "tresorier": generer_pnj_specialise("maitre_guilde", monde_dynamique, region_id, seed=seed+2),
        "conseiller_magique": generer_pnj_specialise("mage", monde_dynamique, region_id, seed=seed+3),
        "grand_pretre": generer_pnj_specialise("pretre", monde_dynamique, region_id, seed=seed+4),
    }
    
    nobles_cour = [
        generer_pnj_specialise("noble", monde_dynamique, region_id, seed=seed+10+i)
        for i in range(3)
    ]
    
    return {
        "souverain": souverain,
        "conseillers": conseillers,
        "nobles_cour": nobles_cour,
        "territoire": fiche_royaume.get("nom", ""),
    }

# ===========================================================================
# 10) GÉNÉRATEUR DE CONSEIL DUCAL
# ===========================================================================
def generer_conseil_duche(fiche_duche, monde_dynamique=None, region_id=None, seed=42):
    """Génère un conseil autour d'un duc/duchesse."""
    rng = random.Random(seed)
    
    souverain = generer_pnj_politique("duche", fiche_duche, monde_dynamique, region_id, seed=seed)
    
    conseillers = {
        "capitaine_garde": generer_pnj_specialise("chevalier", monde_dynamique, region_id, seed=seed+1),
        "intendant": generer_pnj_specialise("maitre_guilde", monde_dynamique, region_id, seed=seed+2),
        "chapelain": generer_pnj_specialise("pretre", monde_dynamique, region_id, seed=seed+3),
    }
    
    biome = _get_biome_region(region_id, monde_dynamique) if monde_dynamique else "PL"
    if biome in ["FO", "JU", "MA"]:
        conseillers["druide"] = generer_pnj_specialise("druide", monde_dynamique, region_id, seed=seed+4)
    if biome in ["MO", "DN", "UD"]:
        conseillers["chef_clan"] = generer_pnj_specialise("chef_clan", monde_dynamique, region_id, seed=seed+5)
    
    return {
        "souverain": souverain,
        "conseillers": conseillers,
        "territoire": fiche_duche.get("nom", ""),
    }

# ===========================================================================
# 11) GÉNÉRATEUR DE COURS ROYALES COMPLÈTES (v1.1)
# ===========================================================================
def generer_cours_royales_monde(fiches_heraldique, monde_dynamique=None, seed=42):
    """
    Génère les cours de tous les royaumes d'un monde.
    
    PARAMÈTRES :
      fiches_heraldique : dict avec royaumes, duches, baronnies
      monde_dynamique : monde dynamique (optionnel)
      seed : seed pour reproductibilité
    
    RETOURNE : dict avec toutes les cours générées
    """
    rng = random.Random(seed)
    
    cours_royales = {
        "meta": {
            "seed": seed,
            "nb_royaumes": 0,
            "nb_duches": 0,
            "nb_baronnies": 0,
        },
        "royaumes": {},
        "duches": {},
        "baronnies": {},
    }
    
    # 1. Cours royales
    royaumes = fiches_heraldique.get("royaumes", [])
    for i, fiche_royaume in enumerate(royaumes):
        nom_royaume = fiche_royaume.get("nom", f"Royaume {i+1}")
        region_id = _trouver_region_id(nom_royaume, monde_dynamique)
        
        cour = generer_cour_royale(
            fiche_royaume, monde_dynamique, region_id, seed=seed + i * 100
        )
        cours_royales["royaumes"][nom_royaume] = cour
    
    cours_royales["meta"]["nb_royaumes"] = len(cours_royales["royaumes"])
    
    # 2. Conseils ducaux
    duches = fiches_heraldique.get("duches", [])
    for i, fiche_duche in enumerate(duches):
        nom_duche = fiche_duche.get("nom", f"Duché {i+1}")
        region_id = _trouver_region_id(nom_duche, monde_dynamique)
        
        conseil = generer_conseil_duche(
            fiche_duche, monde_dynamique, region_id, seed=seed + 1000 + i * 100
        )
        cours_royales["duches"][nom_duche] = conseil
    
    cours_royales["meta"]["nb_duches"] = len(cours_royales["duches"])
    
    # 3. Baronnie (simplifiée : juste le baron + 1-2 conseillers)
    baronnies = fiches_heraldique.get("baronnies", [])
    for i, fiche_baronnie in enumerate(baronnies):
        nom_baronnie = fiche_baronnie.get("nom", f"Baronnie {i+1}")
        region_id = _trouver_region_id(nom_baronnie, monde_dynamique)
        
        baron = generer_pnj_politique(
            "baronnie", fiche_baronnie, monde_dynamique, region_id,
            seed=seed + 2000 + i * 100
        )
        
        biome = _get_biome_region(region_id, monde_dynamique) if monde_dynamique else "PL"
        conseillers = {
            "capitaine": generer_pnj_specialise("chevalier", monde_dynamique, region_id, seed=seed+2001+i*100),
        }
        if biome in ["FO", "JU", "PL"]:
            conseillers["druide"] = generer_pnj_specialise("druide", monde_dynamique, region_id, seed=seed+2002+i*100)
        elif biome in ["MO", "DN"]:
            conseillers["chef_clan"] = generer_pnj_specialise("chef_clan", monde_dynamique, region_id, seed=seed+2003+i*100)
        
        cours_royales["baronnies"][nom_baronnie] = {
            "souverain": baron,
            "conseillers": conseillers,
            "territoire": nom_baronnie,
        }
    
    cours_royales["meta"]["nb_baronnies"] = len(cours_royales["baronnies"])
    
    return cours_royales

def _trouver_region_id(nom_territoire, monde_dynamique):
    """Trouve l'ID de région correspondant à un nom de territoire."""
    if not monde_dynamique:
        return None
    for rid, region in monde_dynamique.get("regions", {}).items():
        if region.get("nom") == nom_territoire:
            return rid
    return None

def sauvegarder_cours_royales(cours_royales, path):
    """Sauvegarde les cours royales en JSON."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(cours_royales, f, indent=2, ensure_ascii=False)
    return path

def charger_cours_royales(path):
    """Charge les cours royales depuis JSON."""
    path = Path(path)
    if not path.exists():
        return None
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)

def generer_resume_cours(cours_royales):
    """Génère un résumé textuel des cours royales."""
    lignes = []
    lignes.append("=" * 70)
    lignes.append("COURS ROYALES DU MONDE")
    lignes.append("=" * 70)
    lignes.append(f"Royaumes : {cours_royales['meta']['nb_royaumes']}")
    lignes.append(f"Duchés : {cours_royales['meta']['nb_duches']}")
    lignes.append(f"Baronnies : {cours_royales['meta']['nb_baronnies']}")
    lignes.append("")
    
    for nom_royaume, cour in cours_royales["royaumes"].items():
        lignes.append(f"👑 ROYAUME DE {nom_royaume.upper()}")
        lignes.append("-" * 70)
        souverain = cour["souverain"]
        lignes.append(f"   Souverain : {souverain['titre_complet']} ({souverain['race']}, {souverain['sexe']})")
        lignes.append(f"   Humeur : {souverain['humeur']} | Devise : \"{souverain.get('devise', '')}\"")
        lignes.append(f"   Conseillers :")
        for role, conseiller in cour["conseillers"].items():
            lignes.append(f"      • {role:20s} : {conseiller['nom']} ({conseiller['race']}, {conseiller['role']})")
        lignes.append(f"   Nobles de la cour :")
        for noble in cour["nobles_cour"]:
            lignes.append(f"      • {noble['nom']} ({noble['race']}, {noble['role']})")
        lignes.append("")
    
    for nom_duche, conseil in cours_royales["duches"].items():
        lignes.append(f"🏰 DUCHÉ DE {nom_duche.upper()}")
        lignes.append("-" * 70)
        souverain = conseil["souverain"]
        lignes.append(f"   Souverain : {souverain['titre_complet']} ({souverain['race']}, {souverain['sexe']})")
        lignes.append(f"   Conseillers :")
        for role, conseiller in conseil["conseillers"].items():
            lignes.append(f"      • {role:20s} : {conseiller['nom']} ({conseiller['race']}, {conseiller['role']})")
        lignes.append("")
    
    nb_baronnies = len(cours_royales["baronnies"])
    lignes.append(f"🏘️  {nb_baronnies} BARONNIES (aperçu des 3 premières)")
    lignes.append("-" * 70)
    for i, (nom_baronnie, baronnie) in enumerate(cours_royales["baronnies"].items()):
        if i >= 3:
            lignes.append(f"   ... et {nb_baronnies - 3} autres baronnies")
            break
        souverain = baronnie["souverain"]
        lignes.append(f"   • {nom_baronnie} : {souverain['titre_complet']} ({souverain['race']})")
    
    return "\n".join(lignes)

# ===========================================================================
# 12) HELPERS
# ===========================================================================
def _get_biome_region(region_id, monde_dynamique):
    if not monde_dynamique or region_id not in monde_dynamique.get("regions", {}):
        return "PL"
    return monde_dynamique["regions"][region_id].get("biome_dominant", "PL")

def _race_from_biome(biome, rng):
    for race, affinites in AFFINITES_RACE_BIOME.items():
        if biome in affinites["principal"]:
            return race
    races_possibles = []
    for race, affinites in AFFINITES_RACE_BIOME.items():
        if biome in affinites["secondaire"]:
            races_possibles.extend([race] * 2)
        elif biome in affinites["rare"]:
            races_possibles.append(race)
    return rng.choice(races_possibles) if races_possibles else "humain"

def _race_from_biome_affinite(biome, races_autorisees, rng):
    races_ponderees = []
    for race in races_autorisees:
        affinites = AFFINITES_RACE_BIOME[race]
        if biome in affinites["principal"]:
            races_ponderees.extend([race] * 5)
        elif biome in affinites["secondaire"]:
            races_ponderees.extend([race] * 2)
        elif biome in affinites["rare"]:
            races_ponderees.append(race)
    return rng.choice(races_ponderees) if races_ponderees else rng.choice(races_autorisees)

def _get_etat_dynamique(region_id, monde_dynamique):
    if not monde_dynamique or region_id not in monde_dynamique.get("regions", {}):
        return _etat_par_defaut()
    region = monde_dynamique["regions"][region_id]
    return {
        "moral": region.get("moral", 0.5),
        "tension": region.get("tension", 0.5),
        "richesse": region.get("richesse", 500),
        "population": region.get("population", 5000),
        "region_nom": region.get("nom", ""),
    }

def _etat_par_defaut():
    return {"moral": 0.65, "tension": 0.20, "richesse": 500, "population": 5000, "region_nom": ""}

def _determiner_etat_pnj(moral, tension, role, rng):
    if tension > 0.70:
        humeurs = ["Paranoïaque", "Agressif", "Méfiant", "Épuisé"]
        humeur = rng.choice(humeurs)
        apparence = "Nerveux, regard fuyant, armes à portée de main"
    elif moral < 0.40:
        humeurs = ["Déprimé", "Résigné", "Cynique", "Désespéré"]
        humeur = rng.choice(humeurs)
        apparence = "Vêtements usés, posture voûtée, regard vide"
    elif moral > 0.75 and tension < 0.30:
        humeurs = ["Accueillant", "Fier", "Optimiste", "Bienveillant"]
        humeur = rng.choice(humeurs)
        apparence = "Bien nourri, vêtements riches, posture droite"
    else:
        humeurs = ["Pragmatique", "Réservé", "Affairé", "Réfléchi"]
        humeur = rng.choice(humeurs)
        apparence = "Apparence soignée, adaptée à son rang"
    return humeur, apparence

def _generer_conseillers(niveau_hierarchique, race_souverain, monde_dynamique, region_id, rng):
    conseillers = []
    roles_possibles = ["chevalier", "noble", "pretre", "mage", "maitre_guilde"]
    if race_souverain == "nain":
        roles_possibles.extend(["chef_clan"])
    elif race_souverain == "elfe":
        roles_possibles.extend(["druide"])
    elif race_souverain == "hobbit":
        roles_possibles = ["noble", "pretre", "maitre_guilde"]
    
    nb_conseillers = {"continent": 6, "royaume": 4, "duche": 3, "baronnie": 2}.get(niveau_hierarchique, 2)
    for i in range(nb_conseillers):
        role = rng.choice(roles_possibles)
        conseillers.append({"role": role, "seed": rng.randint(0, 10000)})
    return conseillers

def _titre_role_specialise(role_specialise, sexe, race):
    titres = {
        "chevalier": "Chevalier" if sexe == "masculin" else "Chevalière",
        "noble": "Seigneur" if sexe == "masculin" else "Dame",
        "pretre": "Prêtre" if sexe == "masculin" else "Prêtresse",
        "mage": "Mage" if sexe == "masculin" else "Mage",
        "maitre_guilde": "Maître de guilde" if sexe == "masculin" else "Maîtresse de guilde",
        "druide": "Druide" if sexe == "masculin" else "Druidesse",
        "chef_clan": "Chef de clan" if sexe == "masculin" else "Cheffe de clan",
        "roturier": "Roturier" if sexe == "masculin" else "Roturière",
        "ancien": "Ancien" if sexe == "masculin" else "Ancienne",
    }
    return titres.get(role_specialise, role_specialise)

def _generer_inventaire_souverain(role, richesse, race, rng):
    inventaire = []
    or_disponible = max(10, int(richesse / 10))
    inventaire.append(f"{or_disponible} pièces d'or")
    objets_race = {
        "humain": ["Épée de famille", "Sceau royal", "Couronne ornée", "Décret scellé"],
        "nain": ["Marteau runique", "Lingot d'or nain", "Armure de mithril", "Bière de forge"],
        "elfe": ["Arc en bois ancien", "Cristal de mémoire", "Robe tissée d'étoiles", "Potion de sève"],
        "hobbit": ["Pipe en argenterie", "Livre de recettes", "Herbe à pipe de qualité", "Pain doré"],
    }
    objets = objets_race.get(race, objets_race["humain"])
    inventaire.extend(rng.sample(objets, k=min(2, len(objets))))
    if role in ["Empereur", "Impératrice", "Roi", "Reine"]:
        inventaire.append(rng.choice(["Couronne royale", "Sceptre de commandement", "Trône portatif"]))
    return inventaire

def _generer_inventaire_specialise(role_specialise, richesse, race, rng):
    inventaire = []
    argent = max(1, int(richesse / 50))
    inventaire.append(f"{argent} pièces d'argent")
    objets_par_role = {
        "chevalier": ["Épée bien entretenue", "Armure polie", "Lettre de créance", "Écu aux armes"],
        "noble": ["Vêtements fins", "Bijou de famille", "Invitation scellée", "Vin de qualité"],
        "pretre": ["Livre saint", "Symbole sacré", "Eau bénite", "Herbes médicinales"],
        "mage": ["Grimoire ancien", "Composants arcaniques", "Bâton de bois noble", "Cristal focal"],
        "maitre_guilde": ["Registres commerciaux", "Bourse bien remplie", "Clé de coffre", "Lettre de crédit"],
        "druide": ["Bâton de bois vivant", "Herbes rares", "Graines sacrées", "Peau de bête"],
        "chef_clan": ["Marteau ancestral", "Torque de clan", "Carte des mines", "Bière de tradition"],
        "roturier": ["Outil de travail", "Pain rassis", "Petite bourse", "Vêtement usé"],
        "ancien": ["Bâton de marche", "Livre de mémoires", "Herbes médicinales", "Amulette ancienne"],
    }
    objets = objets_par_role.get(role_specialise, ["Outil de travail"])
    inventaire.extend(rng.sample(objets, k=min(2, len(objets))))
    return inventaire

def _generer_opinions(region_id, monde_dynamique, rng):
    if not monde_dynamique or region_id is None:
        return {}
    opinions = {}
    for (r1, r2), relation in monde_dynamique.get("relations", {}).items():
        if r1 == region_id or r2 == region_id:
            autre_id = r2 if r1 == region_id else r1
            if autre_id in monde_dynamique.get("regions", {}):
                autre_nom = monde_dynamique["regions"][autre_id]["nom"]
                if relation["type"] == "alliance":
                    opinions[autre_nom] = rng.randint(60, 90)
                elif relation["type"] == "guerre":
                    opinions[autre_nom] = rng.randint(-90, -40)
                elif relation["type"] == "rivalite":
                    opinions[autre_nom] = rng.randint(-50, -10)
                else:
                    opinions[autre_nom] = rng.randint(-20, 20) + rng.randint(-10, 10)
    return opinions

def _get_historique_recent(region_id, monde_dynamique, nb=2):
    if not monde_dynamique or region_id is None:
        return []
    region_nom = monde_dynamique["regions"].get(region_id, {}).get("nom", "")
    evenements = []
    for entree in reversed(monde_dynamique.get("chronique", [])):
        for evt in entree.get("evenements", []):
            if evt.get("region_id") == region_id or evt.get("region_nom") == region_nom:
                evenements.append(evt)
                if len(evenements) >= nb:
                    return evenements
    return evenements

def _generer_dialogue_souverain(nom, role, territoire, humeur, historique, rng):
    intros = [
        f"Je suis {nom}, {role} de {territoire}. ",
        f"Vous vous tenez devant {nom}, {role} de {territoire}. ",
        f"Par la grâce des dieux, je suis {nom}, {role} de {territoire}. ",
    ]
    milieux = []
    if historique:
        dernier = historique[0]["nom"].lower()
        if "guerre" in dernier or "bataille" in dernier:
            milieux.append(f"Mon royaume saigne encore de la {dernier}. ")
        elif "famine" in dernier or "peste" in dernier:
            milieux.append(f"La {dernier} a frappé mon peuple durement. ")
        elif "mariage" in dernier or "fete" in dernier:
            milieux.append(f"Les festivités de la {dernier} réchauffent encore nos cœurs. ")
        else:
            milieux.append(f"Les temps sont mouvementés depuis la {dernier}. ")
    else:
        milieux.append("Mon règne se déroule sans encombre majeur. ")
    finales = {
        "Paranoïaque": "Parlez vite, et prouvez que vous n'êtes pas un espion.",
        "Accueillant": "Soyez le bienvenu en mes terres, voyageur.",
        "Déprimé": "Que pouvez-vous faire pour mon peuple accablé ?",
        "Fier": "Inclinez-vous devant ma couronne et exposez votre requête.",
        "Pragmatique": "Le temps est précieux. Que me voulez-vous ?",
    }
    finale = finales.get(humeur, finales["Pragmatique"])
    return rng.choice(intros) + rng.choice(milieux) + finale

def _generer_dialogue_specialise(nom, titre, role, humeur, historique, rng):
    intros = [
        f"Je suis {nom}, {titre}. ",
        f"On m'appelle {nom}. J'occupe la charge de {titre}. ",
    ]
    milieux_role = {
        "chevalier": "Mon épée est au service de la justice. ",
        "pretre": "Que les dieux vous gardent, voyageur. ",
        "mage": "Les arcanes m'ont révélé votre venue. ",
        "noble": "Les affaires de la cour m'occupent fort. ",
        "maitre_guilde": "Le commerce ne dort jamais. ",
        "druide": "La nature m'a appris à écouter. ",
        "chef_clan": "L'honneur de mon clan repose sur mes épaules. ",
        "roturier": "Je ne suis qu'un humble travailleur. ",
        "ancien": "Les années m'ont appris la sagesse. ",
    }
    milieu = milieux_role.get(role, "Je vaque à mes occupations. ")
    finales = {
        "Accueillant": "Que puis-je pour vous ?",
        "Méfiant": "Qui vous envoie à moi ?",
        "Réfléchi": "Prenez le temps de m'exposer votre affaire.",
        "Affairé": "Faites court, j'ai peu de temps.",
    }
    finale = finales.get(humeur, finales["Réfléchi"])
    return rng.choice(intros) + milieu + finale

# ===========================================================================
# 13) CLI DE TEST (enrichi v1.2 : test explicite du type "marchand")
# ===========================================================================
if __name__ == "__main__":
    import argparse
    
    ap = argparse.ArgumentParser(description="PNJ hexagonaux politiques (v1.2)")
    ap.add_argument("--test", action="store_true", help="Test de génération")
    ap.add_argument("--seed", type=int, default=42, help="Seed de test")
    a = ap.parse_args()
    
    if a.test:
        print("Test de génération de PNJ politiques hiérarchiques (v1.2)")
        print("=" * 70)
        
        # Mock d'un monde dynamique
        monde_mock = {
            "regions": {
                0: {"nom": "Cendrelune", "moral": 0.65, "tension": 0.25, "richesse": 800,
                    "biome_dominant": "MO", "population": 15000},
                1: {"nom": "Nordchamp", "moral": 0.75, "tension": 0.15, "richesse": 1200,
                    "biome_dominant": "PL", "population": 20000},
                2: {"nom": "Valbois", "moral": 0.70, "tension": 0.20, "richesse": 600,
                    "biome_dominant": "FO", "population": 8000},
                3: {"nom": "Zéphir", "moral": 0.55, "tension": 0.35, "richesse": 900,
                    "biome_dominant": "VI", "population": 25000},
            },
            "relations": {
                (0, 1): {"type": "rivalite", "force": 0.50},
                (0, 2): {"type": "alliance", "force": 0.80},
                (1, 3): {"type": "neutre", "force": 0.50},
                (2, 3): {"type": "alliance", "force": 0.75},
            },
            "chronique": [
                {"annee": 1, "evenements": [
                    {"region_id": 0, "region_nom": "Cendrelune", "nom": "Récolte abondante"}
                ]},
            ],
        }
        
        fiches_mock = {
            "royaumes": [
                {"nom": "Cendrelune", "blason": {"description": "Écartelé d'argent et de sable, à aigle"}, "devise": "Vigilance éternelle"},
                {"nom": "Nordchamp", "blason": {"description": "Parti d'or et de sinople, à charrue"}, "devise": "Paix et prospérité"},
                {"nom": "Valbois", "blason": {"description": "De sinople, à arbre d'or"}, "devise": "Racines profondes"},
                {"nom": "Zéphir", "blason": {"description": "D'azur, à vent d'argent"}, "devise": "Gloire et honneur"},
            ],
            "duches": [
                {"nom": "la Rivière d'Argent", "blason": {}, "devise": "Flux constant"},
                {"nom": "la Montagne de Fer", "blason": {}, "devise": "Solide comme le roc"},
            ],
            "baronnies": [
                {"nom": "Château-Gué", "blason": {}, "devise": "Passage sûr"},
                {"nom": "Val-Fort", "blason": {}, "devise": "Défense éternelle"},
            ],
        }
        
        # ===========================================================================
        # TEST 1 : PNJ MARCHAND (FIX v1.2 - le bug précédent)
        # ===========================================================================
        print("\n🎭 TEST 1 : PNJ MARCHAND (FIX v1.2)")
        print("-" * 70)
        
        quete_marchand = {
            "id": "quete_marchand_001",
            "nom": "Livraison de marchandises rares",
            "type_contexte": "interieur_royaume",
            "donneur": "marchand",  # ← C'est ce type qui causait le warning
            "objectif": "escorter un convoi de marchandises précieuses",
            "difficulte": "moyenne",
            "recompense": 150,
            "description": "Un marchand vous approche avec une proposition.",
        }
        
        pnj_marchand = generer_pnj_donneur_quete(quete_marchand, monde_mock, region_id=1, seed=a.seed)
        print(f"Quête : {quete_marchand['nom']}")
        print(f"Donneur : {pnj_marchand['titre_donneur']} (type='{pnj_marchand['type_donneur']}')")
        print(f"PNJ : {pnj_marchand['nom']} ({pnj_marchand['race']}, {pnj_marchand['sexe']})")
        print(f"Humeur : {pnj_marchand['humeur']}")
        print(f"💬 Dialogue :")
        print(f"   \"{pnj_marchand['dialogue_quete']}\"")
        assert pnj_marchand['titre_donneur'] == "Marchand", "Le titre doit être 'Marchand'"
        print(f"   ✅ PNJ marchand généré avec succès !")
        
        # ===========================================================================
        # TEST 2 : FALLBACK ROBUSTE (type inconnu)
        # ===========================================================================
        print("\n" + "=" * 70)
        print("🎭 TEST 2 : FALLBACK ROBUSTE (type inconnu)")
        print("=" * 70)
        
        quete_inconnue = {
            "id": "quete_inconnue_001",
            "nom": "Mission mystérieuse",
            "type_contexte": "interieur_royaume",
            "donneur": "type_bizarre_inexistant",  # Type qui n'existe pas
            "objectif": "accomplir une tâche étrange",
            "difficulte": "facile",
            "recompense": 25,
        }
        
        pnj_inconnu = generer_pnj_donneur_quete(quete_inconnue, monde_mock, region_id=1, seed=a.seed+1)
        print(f"Donneur : {pnj_inconnu['titre_donneur']} (type='{pnj_inconnu['type_donneur']}')")
        print(f"PNJ : {pnj_inconnu['nom']} ({pnj_inconnu['race']})")
        print(f"   ✅ Fallback robuste : pas de crash, pas de KeyError")
        
        # ===========================================================================
        # TEST 3 : COMPATIBILITÉ AVEC QUETES_HEX.PY (tous les contextes)
        # ===========================================================================
        print("\n" + "=" * 70)
        print("🎭 TEST 3 : COMPATIBILITÉ AVEC QUETES_HEX.PY")
        print("=" * 70)
        
        contextes_test = ["zone_guerre", "frontiere", "peage", "capitale_proche", "interieur_royaume"]
        for contexte in contextes_test:
            catalogue = QH.TYPES_QUETES[contexte]
            type_donneur = catalogue["donneurs"][0]
            quete_test = {
                "id": f"quete_test_{contexte}",
                "nom": catalogue["noms"][0],
                "type_contexte": contexte,
                "donneur": type_donneur,
                "objectif": catalogue["objectifs"][0],
                "difficulte": catalogue["difficulte"],
                "recompense": catalogue["recompenses_base"][0],
            }
            pnj_test = generer_pnj_donneur_quete(quete_test, monde_mock, region_id=0, seed=a.seed+100)
            print(f"\n   {contexte:20s} → {pnj_test['titre_donneur']:25s} ({pnj_test['race']})")
            print(f"      💬 \"{pnj_test['dialogue_quete'][:80]}...\"")
        
        # ===========================================================================
        # TEST 4 : COURS ROYALES COMPLÈTES
        # ===========================================================================
        print("\n" + "=" * 70)
        print("🏰 TEST 4 : COURS ROYALES COMPLÈTES")
        print("=" * 70)
        
        cours = generer_cours_royales_monde(fiches_mock, monde_mock, seed=a.seed)
        print(f"\n✅ Cours générées :")
        print(f"   Royaumes : {cours['meta']['nb_royaumes']}")
        print(f"   Duchés : {cours['meta']['nb_duches']}")
        print(f"   Baronnie : {cours['meta']['nb_baronnies']}")
        
        print("\n" + generer_resume_cours(cours))
        
        path_cours = Path("/tmp/cours_royales.json")
        sauvegarder_cours_royales(cours, path_cours)
        print(f"\n💾 Cours sauvegardées : {path_cours}")
        print(f"   Taille : {path_cours.stat().st_size} octets")
        
        cours_chargees = charger_cours_royales(path_cours)
        if cours_chargees:
            print(f"✅ Cours rechargées : {cours_chargees['meta']['nb_royaumes']} royaumes")
        else:
            print(f"❌ Échec du rechargement")
        
        print("\n" + "=" * 70)
        print("✓ Tous les tests PNJ v1.2 sont passés !")
        sys.exit(0)
    
    ap.print_help()
