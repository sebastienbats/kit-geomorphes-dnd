#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
COMBATS HEXAGONAUX (v1.0)
==========================
Simule des batailles entre régions avec résolution tactique simple.

CARACTÉRISTIQUES :
  * Résolution simple : jet de dés modifié (forces + modificateurs)
  * Échelle mixte : paramétrable selon la taille des régions
  * Occupation temporaire : 3-5 ans puis retour au statu quo
  * PNJ actifs : commandants peuvent être tués/capturés
  * Narration détaillée : récit de bataille via chronique_hex.py
  * Intégration : monde dynamique (dynamique_hex.py)

ARCHITECTURE :
  - TYPES_BATAILLE : catalogues de batailles par contexte
  - MODIFICATEURS_TERRAIN : bonus/malus selon le biome
  - calculer_force_militaire() : évaluation d'une région
  - resoudre_bataille() : résolution tactique complète
  - appliquer_consequences() : impact sur le monde dynamique
  - generer_recit_bataille() : narration détaillée
  - generer_batailles_automatiques() : batailles entre régions en guerre
  - sauvegarder/charger : persistance JSON
"""
import random
import json
from pathlib import Path
from collections import defaultdict

import chronique_hex as CH
import pnj_hex as PH_PNJ

# ===========================================================================
# 1) CONSTANTES : TYPES DE BATAILLES
# ===========================================================================
TYPES_BATAILLE = {
    "siege": {
        "noms": ["Siège de forteresse", "Blocus prolongé", "Assaut des murailles"],
        "duree_mois": 3,
        "pertes_attaquant": 0.15,
        "pertes_defenseur": 0.10,
        "prob_capture": 0.30,
        "description": "Les assiégeants encerclent la forteresse, coupant les vivres.",
    },
    "bataille_rang": {
        "noms": ["Bataille rangée", "Choc frontal", "Affrontement décisif"],
        "duree_mois": 1,
        "pertes_attaquant": 0.10,
        "pertes_defenseur": 0.12,
        "prob_capture": 0.15,
        "description": "Les deux armées s'affrontent en rase campagne.",
    },
    "embuscade": {
        "noms": ["Embuscade meurtrière", "Attaque surprise", "Raid éclair"],
        "duree_mois": 0,
        "pertes_attaquant": 0.05,
        "pertes_defenseur": 0.20,
        "prob_capture": 0.40,
        "description": "Une attaque soudaine prend l'ennemi au dépourvu.",
    },
    "assaut_nocturne": {
        "noms": ["Assaut nocturne", "Attaque à l'aube", "Raid dans l'ombre"],
        "duree_mois": 0,
        "pertes_attaquant": 0.08,
        "pertes_defenseur": 0.15,
        "prob_capture": 0.25,
        "description": "Les assaillants profitent de l'obscurité pour frapper.",
    },
    "bataille_naval": {
        "noms": ["Combat naval", "Bataille sur les flots", "Affrontement maritime"],
        "duree_mois": 0,
        "pertes_attaquant": 0.12,
        "pertes_defenseur": 0.12,
        "prob_capture": 0.20,
        "description": "Les navires s'affrontent sur les eaux.",
    },
}

# ===========================================================================
# 2) MODIFICATEURS TACTIQUES PAR BIOME
# ===========================================================================
MODIFICATEURS_TERRAIN = {
    "PL": {"defenseur": 0.0, "attaquant": 0.0, "nom": "plaines ouvertes"},
    "FO": {"defenseur": +0.15, "attaquant": -0.10, "nom": "forêt dense"},
    "MO": {"defenseur": +0.25, "attaquant": -0.15, "nom": "montagnes escarpées"},
    "DE": {"defenseur": -0.05, "attaquant": +0.05, "nom": "désert aride"},
    "MA": {"defenseur": +0.10, "attaquant": -0.10, "nom": "marais impraticables"},
    "EA": {"defenseur": +0.05, "attaquant": -0.05, "nom": "étendues d'eau"},
    "JU": {"defenseur": +0.15, "attaquant": -0.15, "nom": "jungle épaisse"},
    "TU": {"defenseur": +0.10, "attaquant": -0.10, "nom": "toundra gelée"},
    "VI": {"defenseur": +0.20, "attaquant": -0.05, "nom": "village fortifié"},
    "CD": {"defenseur": +0.30, "attaquant": -0.10, "nom": "cité assiégée"},
    "DN": {"defenseur": +0.20, "attaquant": -0.15, "nom": "donjon souterrain"},
    "UD": {"defenseur": +0.25, "attaquant": -0.20, "nom": "underdark ténébreuse"},
}

# ===========================================================================
# 3) CALCUL DES FORCES MILITAIRES
# ===========================================================================
def calculer_force_militaire(region, echelle="mixte"):
    """
    Calcule la force militaire d'une région.
    
    PARAMÈTRES :
      region : dict région du monde dynamique
      echelle : "strategique" (armées), "operationnelle" (compagnies), "mixte"
    
    RETOURNE : force numérique (0-1000)
    """
    population = region.get("population", 1000)
    richesse = region.get("richesse", 500)
    moral = region.get("moral", 0.5)
    tension = region.get("tension", 0.5)
    
    # Formule de base : population × (richesse/100) × moral
    force = (population / 100) * (richesse / 100) * (0.5 + moral)
    
    # La tension réduit légèrement la force (désorganisation)
    force *= (1.0 - tension * 0.3)
    
    # Ajustement selon l'échelle
    if echelle == "strategique":
        force *= 1.5  # Mobilisation totale
    elif echelle == "operationnelle":
        force *= 0.7  # Compagnies professionnelles
    
    return max(10, min(1000, force))

def get_modificateur_terrain(biome, role):
    """
    Retourne le modificateur tactique pour un biome et un rôle.
    
    PARAMÈTRES :
      biome : code biome (PL, FO, MO, etc.)
      role : "attaquant" ou "defenseur"
    
    RETOURNE : modificateur numérique (-0.30 à +0.30)
    """
    mod = MODIFICATEURS_TERRAIN.get(biome, MODIFICATEURS_TERRAIN["PL"])
    return mod.get(role, 0.0)

def get_modificateur_moral(moral_att, moral_def):
    """
    Calcule le modificateur de moral relatif.
    
    RETOURNE : tuple (mod_att, mod_def)
    """
    diff = moral_att - moral_def
    
    if diff > 0.2:
        return (+0.15, -0.10)
    elif diff > 0.1:
        return (+0.08, -0.05)
    elif diff < -0.2:
        return (-0.15, +0.10)
    elif diff < -0.1:
        return (-0.08, +0.05)
    else:
        return (0.0, 0.0)

def get_modificateur_commandant(pnj_commandant):
    """
    Calcule le modificateur apporté par un commandant PNJ.
    
    PARAMÈTRES :
      pnj_commandant : dict PNJ (issu de pnj_hex.py)
    
    RETOURNE : modificateur numérique (-0.20 à +0.30)
    """
    if not pnj_commandant:
        return 0.0
    
    mod = 0.0
    
    # Bonus selon la race
    race = pnj_commandant.get("race", "humain")
    bonus_races = {
        "humain": 0.05,
        "nain": 0.10,  # Ténacité
        "elfe": 0.08,  # Précision
        "hobbit": -0.05,  # Peu belliqueux
    }
    mod += bonus_races.get(race, 0.0)
    
    # Bonus selon le rôle
    role = pnj_commandant.get("role", "")
    if "Chevalier" in role or "Général" in role:
        mod += 0.15
    elif "Capitaine" in role:
        mod += 0.10
    elif "Marchand" in role:
        mod -= 0.10  # Peu expérimenté
    
    # Bonus selon l'humeur
    humeur = pnj_commandant.get("humeur", "")
    humeur_belliqueuse = ["Déterminé", "Fier", "Agressif", "Brave"]
    humeur_defavorable = ["Déprimé", "Effrayé", "Épuisé", "Traumatisé"]
    
    if humeur in humeur_belliqueuse:
        mod += 0.08
    elif humeur in humeur_defavorable:
        mod -= 0.12
    
    return max(-0.20, min(0.30, mod))

# ===========================================================================
# 4) GÉNÉRATION DE COMMANDANTS PNJ
# ===========================================================================
def generer_commandant(region_id, monde_dynamique, camp, seed):
    """
    Génère un commandant PNJ pour une région.
    
    PARAMÈTRES :
      region_id : ID de la région
      monde_dynamique : monde dynamique
      camp : "attaquant" ou "defenseur"
      seed : seed pour reproductibilité
    
    RETOURNE : dict PNJ commandant
    """
    rng = random.Random(seed + hash(camp))
    
    # Déterminer le contexte
    region = monde_dynamique.get("regions", {}).get(region_id)
    if not region:
        return None
    
    # Choisir un type de commandant selon le camp
    if camp == "attaquant":
        types_commandants = ["chevalier", "noble"]
    else:
        types_commandants = ["chevalier", "chef_clan"]
    
    role_specialise = rng.choice(types_commandants)
    
    # Générer le PNJ
    pnj = PH_PNJ.generer_pnj_specialise(
        role_specialise=role_specialise,
        monde_dynamique=monde_dynamique,
        region_id=region_id,
        seed=seed + hash(camp) % 10000
    )
    
    # Adapter le titre
    if camp == "attaquant":
        pnj["titre_bataille"] = f"Commandant de l'armée d'invasion"
        pnj["camp"] = "attaquant"
    else:
        pnj["titre_bataille"] = f"Défenseur de {region.get('nom', 'la région')}"
        pnj["camp"] = "defenseur"
    
    # Statut initial
    pnj["statut_bataille"] = "actif"  # actif, blesse, capture, tue
    
    return pnj

# ===========================================================================
# 5) RÉSOLUTION DE BATAILLE
# ===========================================================================
def resoudre_bataille(region_att_id, region_def_id, monde_dynamique, seed=42,
                      type_bataille=None, echelle="mixte"):
    """
    Résout une bataille entre deux régions.
    
    PARAMÈTRES :
      region_att_id : ID de la région attaquante
      region_def_id : ID de la région défendante
      monde_dynamique : monde dynamique
      seed : seed pour reproductibilité
      type_bataille : type de bataille (auto-sélectionné si None)
      echelle : "strategique", "operationnelle", "mixte"
    
    RETOURNE : dict résultat de bataille complet
    """
    rng = random.Random(seed)
    
    regions = monde_dynamique.get("regions", {})
    region_att = regions.get(region_att_id)
    region_def = regions.get(region_def_id)
    
    if not region_att or not region_def:
        return {"erreur": "Région inconnue"}
    
    # 1. Sélection du type de bataille
    if type_bataille is None:
        biome_def = region_def.get("biome_dominant", "PL")
        # Adaptation au terrain
        if biome_def in ("CD", "VI", "DN"):
            type_bataille = "siege"
        elif biome_def in ("EA", "MA"):
            type_bataille = "bataille_naval" if biome_def == "EA" else "embuscade"
        else:
            type_bataille = rng.choice(["bataille_rang", "embuscade", "assaut_nocturne"])
    
    type_data = TYPES_BATAILLE.get(type_bataille, TYPES_BATAILLE["bataille_rang"])
    
    # 2. Calcul des forces de base
    force_att_base = calculer_force_militaire(region_att, echelle)
    force_def_base = calculer_force_militaire(region_def, echelle)
    
    # 3. Modificateurs tactiques
    biome_def = region_def.get("biome_dominant", "PL")
    mod_terrain_att = get_modificateur_terrain(biome_def, "attaquant")
    mod_terrain_def = get_modificateur_terrain(biome_def, "defenseur")
    
    mod_moral_att, mod_moral_def = get_modificateur_moral(
        region_att.get("moral", 0.5),
        region_def.get("moral", 0.5)
    )
    
    # 4. Génération des commandants
    commandant_att = generer_commandant(region_att_id, monde_dynamique, "attaquant", seed)
    commandant_def = generer_commandant(region_def_id, monde_dynamique, "defenseur", seed)
    
    mod_cmd_att = get_modificateur_commandant(commandant_att)
    mod_cmd_def = get_modificateur_commandant(commandant_def)
    
    # 5. Calcul des forces finales
    force_att = force_att_base * (1.0 + mod_terrain_att + mod_moral_att + mod_cmd_att)
    force_def = force_def_base * (1.0 + mod_terrain_def + mod_moral_def + mod_cmd_def)
    
    # 6. Jet de détermination du vainqueur
    # Formule : rapport de force + jet aléatoire
    rapport = force_att / (force_att + force_def) if (force_att + force_def) > 0 else 0.5
    
    # Jet avec variance (±20%)
    jet = rapport + rng.uniform(-0.20, 0.20)
    jet = max(0.0, min(1.0, jet))
    
    # Détermination du vainqueur
    if jet > 0.55:
        vainqueur = "attaquant"
        score_victoire = (jet - 0.55) / 0.45  # 0.0 à 1.0
    elif jet < 0.45:
        vainqueur = "defenseur"
        score_victoire = (0.45 - jet) / 0.45
    else:
        vainqueur = "nul"
        score_victoire = 0.0
    
    # Victoire décisive si score > 0.7
    victoire_decisive = score_victoire > 0.7
    
    # 7. Sort des commandants
    sort_commandants = _determiner_sort_commandants(
        vainqueur, score_victoire, type_data, commandant_att, commandant_def, rng
    )
    
    # 8. Calcul des pertes
    pertes_att = int(force_att_base * type_data["pertes_attaquant"] * (1.0 + score_victoire * 0.5))
    pertes_def = int(force_def_base * type_data["pertes_defenseur"] * (1.0 + score_victoire * 0.5))
    
    if vainqueur == "attaquant":
        pertes_att *= 0.7  # Moins de pertes pour le vainqueur
        pertes_def *= 1.3
    elif vainqueur == "defenseur":
        pertes_att *= 1.3
        pertes_def *= 0.7
    
    # 9. Construction du résultat
    resultat = {
        "id": f"bataille_{seed}",
        "annee": monde_dynamique.get("annee", 0),
        "type_bataille": type_bataille,
        "type_nom": rng.choice(type_data["noms"]),
        "region_att_id": region_att_id,
        "region_att_nom": region_att.get("nom", "?"),
        "region_def_id": region_def_id,
        "region_def_nom": region_def.get("nom", "?"),
        "biome_def": biome_def,
        "terrain_nom": MODIFICATEURS_TERRAIN.get(biome_def, {}).get("nom", "inconnu"),
        "echelle": echelle,
        "force_att_base": force_att_base,
        "force_def_base": force_def_base,
        "force_att_finale": force_att,
        "force_def_finale": force_def,
        "mod_terrain_att": mod_terrain_att,
        "mod_terrain_def": mod_terrain_def,
        "mod_moral_att": mod_moral_att,
        "mod_moral_def": mod_moral_def,
        "mod_cmd_att": mod_cmd_att,
        "mod_cmd_def": mod_cmd_def,
        "rapport_force": rapport,
        "jet": jet,
        "vainqueur": vainqueur,
        "victoire_decisive": victoire_decisive,
        "score_victoire": score_victoire,
        "pertes_att": pertes_att,
        "pertes_def": pertes_def,
        "commandant_att": _serialiser_commandant(commandant_att, sort_commandants.get("att")),
        "commandant_def": _serialiser_commandant(commandant_def, sort_commandants.get("def")),
        "duree_mois": type_data["duree_mois"],
        "description_type": type_data["description"],
    }
    
    return resultat

def _determiner_sort_commandants(vainqueur, score, type_data, cmd_att, cmd_def, rng):
    """Détermine le sort des commandants (actif, blessé, capturé, tué)."""
    sorts = {"att": "actif", "def": "actif"}
    
    prob_capture = type_data.get("prob_capture", 0.2)
    
    # Le commandant du camp perdant a plus de risques
    if vainqueur == "attaquant" and cmd_def:
        roll = rng.random()
        if score > 0.7 and roll < prob_capture * 1.5:
            sorts["def"] = "capture"
        elif roll < prob_capture * 0.5:
            sorts["def"] = "tue"
        elif roll < prob_capture:
            sorts["def"] = "blesse"
    elif vainqueur == "defenseur" and cmd_att:
        roll = rng.random()
        if score > 0.7 and roll < prob_capture * 1.5:
            sorts["att"] = "capture"
        elif roll < prob_capture * 0.5:
            sorts["att"] = "tue"
        elif roll < prob_capture:
            sorts["att"] = "blesse"
    elif vainqueur == "nul":
        # Les deux camps peuvent avoir des blessés
        if rng.random() < 0.2 and cmd_att:
            sorts["att"] = "blesse"
        if rng.random() < 0.2 and cmd_def:
            sorts["def"] = "blesse"
    
    return sorts

def _serialiser_commandant(pnj, sort):
    """Sérialise un commandant pour le résultat."""
    if not pnj:
        return None
    return {
        "id": pnj.get("id"),
        "nom": pnj.get("nom"),
        "race": pnj.get("race"),
        "role": pnj.get("role"),
        "titre_bataille": pnj.get("titre_bataille"),
        "camp": pnj.get("camp"),
        "statut": sort or pnj.get("statut_bataille", "actif"),
    }

# ===========================================================================
# 6) APPLICATION DES CONSÉQUENCES
# ===========================================================================
def appliquer_consequences_bataille(resultat, monde_dynamique):
    """
    Applique les conséquences de la bataille sur le monde dynamique.
    
    MODIFIE : monde_dynamique (régions, relations, historique)
    """
    regions = monde_dynamique.get("regions", {})
    region_att = regions.get(resultat["region_att_id"])
    region_def = regions.get(resultat["region_def_id"])
    
    if not region_att or not region_def:
        return
    
    vainqueur = resultat["vainqueur"]
    score = resultat["score_victoire"]
    
    # 1. Impacts sur le moral
    if vainqueur == "attaquant":
        region_att["moral"] = min(1.0, region_att["moral"] + 0.05 + score * 0.05)
        region_def["moral"] = max(0.0, region_def["moral"] - 0.08 - score * 0.07)
    elif vainqueur == "defenseur":
        region_att["moral"] = max(0.0, region_att["moral"] - 0.08 - score * 0.07)
        region_def["moral"] = min(1.0, region_def["moral"] + 0.05 + score * 0.05)
    else:  # nul
        region_att["moral"] = max(0.0, region_att["moral"] - 0.03)
        region_def["moral"] = max(0.0, region_def["moral"] - 0.03)
    
    # 2. Impacts sur la richesse (pillages)
    if vainqueur == "attaquant" and resultat["victoire_decisive"]:
        pillage = int(region_def["richesse"] * 0.15)
        region_def["richesse"] = max(0, region_def["richesse"] - pillage)
        region_att["richesse"] += pillage
    elif vainqueur == "defenseur" and resultat["victoire_decisive"]:
        pillage = int(region_att["richesse"] * 0.10)
        region_att["richesse"] = max(0, region_att["richesse"] - pillage)
        region_def["richesse"] += pillage
    
    # 3. Impacts sur la tension
    region_att["tension"] = min(1.0, region_att["tension"] + 0.08)
    region_def["tension"] = min(1.0, region_def["tension"] + 0.10)
    
    # 4. Impacts sur la population (pertes civiles)
    pertes_civiles_att = int(resultat["pertes_att"] * 0.1)
    pertes_civiles_def = int(resultat["pertes_def"] * 0.15 if vainqueur == "attaquant" else 0.05)
    region_att["population"] = max(100, region_att["population"] - pertes_civiles_att)
    region_def["population"] = max(100, region_def["population"] - pertes_civiles_def)
    
    # 5. Occupation temporaire (3-5 ans) si victoire décisive de l'attaquant
    if vainqueur == "attaquant" and resultat["victoire_decisive"]:
        duree_occupation = 3 + (1 if score > 0.7 else 0) + (1 if resultat["type_bataille"] == "siege" else 0)
        region_def["occupation"] = {
            "par_region_id": resultat["region_att_id"],
            "par_region_nom": resultat["region_att_nom"],
            "debut_annee": monde_dynamique.get("annee", 0),
            "duree_ans": duree_occupation,
            "fin_annee": monde_dynamique.get("annee", 0) + duree_occupation,
        }
        # Tension maximale en territoire occupé
        region_def["tension"] = 0.95
        region_def["moral"] = max(0.0, region_def["moral"] - 0.20)
    
    # 6. Mise à jour de la relation entre régions
    r1, r2 = resultat["region_att_id"], resultat["region_def_id"]
    pair = (min(r1, r2), max(r1, r2))
    relations = monde_dynamique.get("relations", {})
    
    if pair in relations:
        # Renforcer l'état de guerre
        relations[pair]["type"] = "guerre"
        relations[pair]["force"] = min(1.0, relations[pair].get("force", 0.5) + 0.15)
    
    # 7. Ajouter à l'historique des batailles
    if "batailles" not in monde_dynamique:
        monde_dynamique["batailles"] = []
    monde_dynamique["batailles"].append(resultat)

# ===========================================================================
# 7) GESTION DES OCCUPATIONS TEMPORAIRES
# ===========================================================================
def mettre_a_jour_occupations(monde_dynamique, annee_courante):
    """
    Met à jour les occupations temporaires à la fin de chaque année.
    Libère les régions dont l'occupation est terminée.
    """
    regions = monde_dynamique.get("regions", {})
    occupations_terminees = []
    
    for rid, region in regions.items():
        occupation = region.get("occupation")
        if occupation and occupation.get("fin_annee", 0) <= annee_courante:
            occupations_terminees.append((rid, occupation))
            del region["occupation"]
            
            # Retour progressif à la normale
            region["tension"] = max(0.2, region["tension"] - 0.30)
            region["moral"] = min(1.0, region["moral"] + 0.10)
    
    # Mettre à jour les relations
    relations = monde_dynamique.get("relations", {})
    for rid, occupation in occupations_terminees:
        r_att = occupation["par_region_id"]
        pair = (min(rid, r_att), max(rid, r_att))
        if pair in relations:
            # Passage de guerre à paix (avec tension résiduelle)
            relations[pair]["type"] = "paix"
            relations[pair]["force"] = 0.5
    
    return occupations_terminees

# ===========================================================================
# 8) GÉNÉRATION AUTOMATIQUE DES BATAILLES
# ===========================================================================
def generer_batailles_automatiques(monde_dynamique, annee, seed):
    """
    Génère automatiquement les batailles entre régions en guerre.
    
    PARAMÈTRES :
      monde_dynamique : monde dynamique
      annee : année courante
      seed : seed pour reproductibilité
    
    RETOURNE : liste des résultats de batailles
    """
    rng = random.Random(seed + annee * 1000)
    batailles = []
    
    # Trouver toutes les paires en guerre
    relations = monde_dynamique.get("relations", {})
    paires_guerre = [(r1, r2) for (r1, r2), rel in relations.items() if rel.get("type") == "guerre"]
    
    if not paires_guerre:
        return batailles
    
    # Probabilité de bataille cette année (30% par paire en guerre)
    for r1, r2 in paires_guerre:
        if rng.random() < 0.30:
            # Déterminer qui attaque (celui avec la tension la plus haute)
            region1 = monde_dynamique["regions"].get(r1)
            region2 = monde_dynamique["regions"].get(r2)
            
            if not region1 or not region2:
                continue
            
            # Région occupée ne peut pas attaquer
            if region1.get("occupation"):
                region_att, region_def = r2, r1
            elif region2.get("occupation"):
                region_att, region_def = r1, r2
            elif region1.get("tension", 0) > region2.get("tension", 0):
                region_att, region_def = r1, r2
            else:
                region_att, region_def = r2, r1
            
            # Résoudre la bataille
            resultat = resoudre_bataille(
                region_att, region_def, monde_dynamique,
                seed=seed + annee * 1000 + r1 * 100 + r2
            )
            
            if "erreur" not in resultat:
                appliquer_consequences_bataille(resultat, monde_dynamique)
                batailles.append(resultat)
    
    return batailles

# ===========================================================================
# 9) GÉNÉRATION DU RÉCIT NARRATIF
# ===========================================================================
def generer_recit_bataille_narratif(resultat, style="annales_royales"):
    """
    Génère un récit narratif détaillé de la bataille.
    
    PARAMÈTRES :
      resultat : dict résultat de bataille
      style : style narratif (annales_royales, journal_paysan, etc.)
    
    RETOURNE : str (texte narratif)
    """
    annee = resultat.get("annee", "?")
    type_nom = resultat.get("type_nom", "Bataille")
    region_att = resultat.get("region_att_nom", "?")
    region_def = resultat.get("region_def_nom", "?")
    vainqueur = resultat.get("vainqueur", "nul")
    decisive = resultat.get("victoire_decisive", False)
    terrain = resultat.get("terrain_nom", "terre inconnue")
    
    cmd_att = resultat.get("commandant_att")
    cmd_def = resultat.get("commandant_def")
    
    # Templates par style
    if style == "annales_royales":
        intro = f"En l'An {annee}, {type_nom} opposa les armées de {region_att} à celles de {region_def}."
        
        if vainqueur == "attaquant":
            corps = f"Les forces de {region_att} remportèrent une victoire {'décisive' if decisive else 'importante'} sur les {terrain}."
        elif vainqueur == "defenseur":
            corps = f"Les défenseurs de {region_def} repoussèrent avec bravoure l'assaut de {region_att}."
        else:
            corps = f"Le combat sur les {terrain} s'acheva sans vainqueur clair, les deux camps revendiquant la victoire."
        
        details = []
        if cmd_att:
            statut = cmd_att.get("statut", "actif")
            if statut == "tue":
                details.append(f"{cmd_att['nom']}, commandant de l'armée attaquante, tomba au champ d'honneur.")
            elif statut == "capture":
                details.append(f"{cmd_att['nom']}, commandant de l'armée attaquante, fut fait prisonnier.")
            elif statut == "blesse":
                details.append(f"{cmd_att['nom']}, commandant de l'armée attaquante, fut grièvement blessé.")
        
        if cmd_def:
            statut = cmd_def.get("statut", "actif")
            if statut == "tue":
                details.append(f"{cmd_def['nom']}, défenseur de {region_def}, mourut en héros.")
            elif statut == "capture":
                details.append(f"{cmd_def['nom']}, défenseur de {region_def}, fut emmené en captivité.")
            elif statut == "blesse":
                details.append(f"{cmd_def['nom']}, défenseur de {region_def}, survécut de justesse.")
        
        pertes = f"Les pertes furent lourdes : {resultat.get('pertes_att', 0)} soldats du côté attaquant, {resultat.get('pertes_def', 0)} du côté défenseur."
        
        texte = intro + " " + corps
        if details:
            texte += " " + " ".join(details)
        texte += " " + pertes
        
        return texte
    
    elif style == "journal_paysan":
        intro = f"En l'An {annee}, on a eu une sacrée bataille près de chez nous."
        
        if vainqueur == "attaquant":
            corps = f"Les gars de {region_att} ont envahi {region_def}. On a caché le bétail et prié pour pas être pris dans le massacre."
        elif vainqueur == "defenseur":
            corps = f"Les défenseurs de {region_def} ont tenu bon contre les envahisseurs de {region_att}. On a même vu des soldats ennemis en fuite sur nos chemins."
        else:
            corps = f"Les deux armées se sont battues toute la journée sans qu'on sache vraiment qui a gagné. Les champs sont piétinés."
        
        pertes = f"On raconte qu'il y a eu {resultat.get('pertes_att', 0) + resultat.get('pertes_def', 0)} morts au total."
        
        return f"{intro} {corps} {pertes}"
    
    elif style == "chant_barde":
        intro = f"Chantez, muses, la {type_nom} de l'An {annee} !"
        
        if vainqueur == "attaquant":
            corps = f"Les braves de {region_att} fondirent sur {region_def} comme la foudre ! Leur victoire {'éclatante' if decisive else 'courageuse'} résonne encore dans les mémoires."
        elif vainqueur == "defenseur":
            corps = f"Ô {region_def} ! Tes défenseurs ont tenu bon face à la tempête de {region_att} ! Leur bravoure est digne des légendes !"
        else:
            corps = f"Sur les {terrain}, deux armées s'entrechoquèrent sans que l'une cède à l'autre. Les bardes chanteront longtemps ce combat indécis."
        
        if cmd_att and cmd_att.get("statut") in ("tue", "capture"):
            corps += f" {cmd_att['nom']} {('tomba glorieusement' if cmd_att['statut'] == 'tue' else 'fut fait prisonnier')}, mais son nom vivra à jamais."
        
        return f"{intro} {corps}"
    
    elif style == "lettre_marchand":
        intro = f"Cher ami, je vous écris en l'An {annee} pour vous informer des récents événements militaires."
        
        if vainqueur == "attaquant":
            corps = f"La {type_nom} entre {region_att} et {region_def} a tourné à l'avantage de l'attaquant. Les routes commerciales sont désormais contrôlées par {region_att}."
        elif vainqueur == "defenseur":
            corps = f"Les forces de {region_att} ont été repoussées par {region_def}. Les routes sont à nouveau sûres, mais les péages ont augmenté."
        else:
            corps = f"L'issue incertaine de la {type_nom} entre {region_att} et {region_def} maintient l'incertitude sur les routes."
        
        impact = f"Les pertes humaines s'élèvent à environ {resultat.get('pertes_att', 0) + resultat.get('pertes_def', 0)} hommes. Le commerce en sera affecté pendant plusieurs mois."
        
        return f"{intro} {corps} {impact}"
    
    else:
        return f"En l'An {annee}, {type_nom} entre {region_att} et {region_def}. Vainqueur : {vainqueur}."

# ===========================================================================
# 10) HISTORIQUE DES BATAILLES
# ===========================================================================
def get_historique_batailles(monde_dynamique, region_id=None, annee=None):
    """
    Retourne l'historique des batailles, éventuellement filtré.
    
    PARAMÈTRES :
      monde_dynamique : monde dynamique
      region_id : filtrer par région (attaquante ou défendante)
      annee : filtrer par année
    
    RETOURNE : liste de résultats de batailles
    """
    batailles = monde_dynamique.get("batailles", [])
    
    if region_id is not None:
        batailles = [b for b in batailles 
                     if b.get("region_att_id") == region_id or b.get("region_def_id") == region_id]
    
    if annee is not None:
        batailles = [b for b in batailles if b.get("annee") == annee]
    
    return batailles

def get_batailles_par_region(monde_dynamique):
    """Groupe les batailles par région."""
    batailles = monde_dynamique.get("batailles", [])
    par_region = defaultdict(list)
    
    for b in batailles:
        par_region[b.get("region_att_id")].append(b)
        par_region[b.get("region_def_id")].append(b)
    
    return dict(par_region)

def get_statistiques_batailles(monde_dynamique):
    """Retourne des statistiques globales sur les batailles."""
    batailles = monde_dynamique.get("batailles", [])
    
    if not batailles:
        return {
            "total": 0,
            "par_vainqueur": {},
            "par_type": {},
            "pertes_totales": 0,
            "commandants_tues": 0,
            "commandants_captures": 0,
        }
    
    par_vainqueur = defaultdict(int)
    par_type = defaultdict(int)
    pertes_totales = 0
    commandants_tues = 0
    commandants_captures = 0
    
    for b in batailles:
        par_vainqueur[b.get("vainqueur", "nul")] += 1
        par_type[b.get("type_bataille", "inconnu")] += 1
        pertes_totales += b.get("pertes_att", 0) + b.get("pertes_def", 0)
        
        cmd_att = b.get("commandant_att")
        cmd_def = b.get("commandant_def")
        
        if cmd_att:
            if cmd_att.get("statut") == "tue":
                commandants_tues += 1
            elif cmd_att.get("statut") == "capture":
                commandants_captures += 1
        
        if cmd_def:
            if cmd_def.get("statut") == "tue":
                commandants_tues += 1
            elif cmd_def.get("statut") == "capture":
                commandants_captures += 1
    
    return {
        "total": len(batailles),
        "par_vainqueur": dict(par_vainqueur),
        "par_type": dict(par_type),
        "pertes_totales": pertes_totales,
        "commandants_tues": commandants_tues,
        "commandants_captures": commandants_captures,
    }

# ===========================================================================
# 11) RÉSUMÉ TEXTUEL
# ===========================================================================
def generer_resume_bataille(resultat):
    """Génère un résumé court d'une bataille."""
    vainqueur = resultat.get("vainqueur", "nul")
    region_att = resultat.get("region_att_nom", "?")
    region_def = resultat.get("region_def_nom", "?")
    type_nom = resultat.get("type_nom", "Bataille")
    
    if vainqueur == "attaquant":
        return f"{type_nom} : {region_att} vainqueur contre {region_def}"
    elif vainqueur == "defenseur":
        return f"{type_nom} : {region_def} a repoussé {region_att}"
    else:
        return f"{type_nom} : match nul entre {region_att} et {region_def}"

def generer_bulletin_batailles(monde_dynamique, max_batailles=10):
    """Génère un bulletin textuel des dernières batailles."""
    batailles = monde_dynamique.get("batailles", [])
    
    lignes = []
    lignes.append("=" * 70)
    lignes.append("BULLETIN DES BATAILLES")
    lignes.append("=" * 70)
    
    stats = get_statistiques_batailles(monde_dynamique)
    lignes.append(f"\n📊 Statistiques globales :")
    lignes.append(f"   Total batailles : {stats['total']}")
    lignes.append(f"   Pertes totales : {stats['pertes_totales']:,} soldats")
    lignes.append(f"   Commandants tués : {stats['commandants_tues']}")
    lignes.append(f"   Commandants capturés : {stats['commandants_captures']}")
    
    if stats["par_vainqueur"]:
        lignes.append(f"   Victoires : {stats['par_vainqueur']}")
    
    lignes.append(f"\n📜 Dernières batailles :")
    lignes.append("-" * 70)
    
    for b in batailles[-max_batailles:]:
        annee = b.get("annee", "?")
        resume = generer_resume_bataille(b)
        lignes.append(f"   An {annee} : {resume}")
        
        cmd_att = b.get("commandant_att")
        cmd_def = b.get("commandant_def")
        
        if cmd_att and cmd_att.get("statut") != "actif":
            lignes.append(f"      ⚔️  {cmd_att['nom']} ({cmd_att.get('race', '?')}) : {cmd_att['statut']}")
        if cmd_def and cmd_def.get("statut") != "actif":
            lignes.append(f"      🛡️  {cmd_def['nom']} ({cmd_def.get('race', '?')}) : {cmd_def['statut']}")
    
    return "\n".join(lignes)

# ===========================================================================
# 12) PERSISTANCE JSON
# ===========================================================================
def sauvegarder_batailles(monde_dynamique, path):
    """Sauvegarde l'historique des batailles en JSON."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    
    batailles = monde_dynamique.get("batailles", [])
    
    with open(path, "w", encoding="utf-8") as f:
        json.dump(batailles, f, indent=2, ensure_ascii=False)
    
    return path

def charger_batailles(path):
    """Charge l'historique des batailles depuis JSON."""
    path = Path(path)
    if not path.exists():
        return []
    
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)

# ===========================================================================
# 13) CLI DE TEST
# ===========================================================================
if __name__ == "__main__":
    import argparse
    import sys
    
    ap = argparse.ArgumentParser(description="Combats hexagonaux (v1.0)")
    ap.add_argument("--test", action="store_true", help="Test de génération")
    ap.add_argument("--seed", type=int, default=42, help="Seed de test")
    a = ap.parse_args()
    
    if a.test:
        print("Test de combats hexagonaux (v1.0)")
        print("=" * 70)
        
        # Mock d'un monde dynamique
        monde_mock = {
            "regions": {
                0: {"nom": "Cendrelune", "moral": 0.75, "tension": 0.40, "richesse": 800,
                    "population": 15000, "biome_dominant": "MO"},
                1: {"nom": "Nordchamp", "moral": 0.65, "tension": 0.35, "richesse": 1200,
                    "population": 20000, "biome_dominant": "PL"},
                2: {"nom": "Valbois", "moral": 0.70, "tension": 0.30, "richesse": 600,
                    "population": 8000, "biome_dominant": "FO"},
                3: {"nom": "Zéphir", "moral": 0.55, "tension": 0.50, "richesse": 900,
                    "population": 25000, "biome_dominant": "CD"},
            },
            "relations": {
                (0, 1): {"type": "guerre", "force": 0.70},
                (2, 3): {"type": "rivalite", "force": 0.50},
            },
            "annee": 5,
            "batailles": [],
        }
        
        # TEST 1 : Résolution d'une bataille
        print("\n⚔️  TEST 1 : Résolution d'une bataille")
        print("-" * 70)
        
        resultat = resoudre_bataille(0, 1, monde_mock, seed=a.seed)
        
        print(f"   Type : {resultat['type_nom']} ({resultat['type_bataille']})")
        print(f"   {resultat['region_att_nom']} (attaquant) vs {resultat['region_def_nom']} (défenseur)")
        print(f"   Terrain : {resultat['terrain_nom']}")
        print(f"   Forces : {resultat['force_att_finale']:.0f} vs {resultat['force_def_finale']:.0f}")
        print(f"   Vainqueur : {resultat['vainqueur']} {'(décisive)' if resultat['victoire_decisive'] else ''}")
        print(f"   Pertes : {resultat['pertes_att']} att / {resultat['pertes_def']} def")
        
        if resultat.get("commandant_att"):
            cmd = resultat["commandant_att"]
            print(f"   Commandant att : {cmd['nom']} ({cmd['race']}) - {cmd['statut']}")
        if resultat.get("commandant_def"):
            cmd = resultat["commandant_def"]
            print(f"   Commandant def : {cmd['nom']} ({cmd['race']}) - {cmd['statut']}")
        
        # TEST 2 : Application des conséquences
        print("\n💥 TEST 2 : Application des conséquences")
        print("-" * 70)
        
        appliquer_consequences_bataille(resultat, monde_mock)
        
        for rid, region in monde_mock["regions"].items():
            print(f"   {region['nom']} : moral={region['moral']:.2f}, tension={region['tension']:.2f}, richesse={region['richesse']}")
            if region.get("occupation"):
                print(f"      ⚠️  OCCUPÉE par {region['occupation']['par_region_nom']} jusqu'à l'an {region['occupation']['fin_annee']}")
        
        # TEST 3 : Récits narratifs (4 styles)
        print("\n📜 TEST 3 : Récits narratifs (4 styles)")
        print("-" * 70)
        
        for style in ["annales_royales", "journal_paysan", "chant_barde", "lettre_marchand"]:
            texte = generer_recit_bataille_narratif(resultat, style=style)
            print(f"\n   📖 {style} :")
            print(f"      {texte[:120]}...")
        
        # TEST 4 : Batailles automatiques
        print("\n🎲 TEST 4 : Batailles automatiques (année 6)")
        print("-" * 70)
        
        batailles_auto = generer_batailles_automatiques(monde_mock, 6, a.seed)
        print(f"   {len(batailles_auto)} bataille(s) générée(s)")
        
        for b in batailles_auto:
            print(f"   - {generer_resume_bataille(b)}")
        
        # TEST 5 : Statistiques globales
        print("\n📊 TEST 5 : Statistiques globales")
        print("-" * 70)
        
        stats = get_statistiques_batailles(monde_mock)
        print(f"   Total batailles : {stats['total']}")
        print(f"   Pertes totales : {stats['pertes_totales']:,}")
        print(f"   Commandants tués : {stats['commandants_tues']}")
        print(f"   Commandants capturés : {stats['commandants_captures']}")
        print(f"   Par vainqueur : {stats['par_vainqueur']}")
        
        # TEST 6 : Bulletin
        print("\n📰 TEST 6 : Bulletin des batailles")
        print("-" * 70)
        
        bulletin = generer_bulletin_batailles(monde_mock)
        print(bulletin)
        
        # TEST 7 : Mise à jour des occupations
        print("\n⏰ TEST 7 : Mise à jour des occupations (an 10)")
        print("-" * 70)
        
        occupations_terminees = mettre_a_jour_occupations(monde_mock, 10)
        print(f"   {len(occupations_terminees)} occupation(s) terminée(s)")
        
        for rid, occ in occupations_terminees:
            print(f"   - {monde_mock['regions'][rid]['nom']} libérée (occupée par {occ['par_region_nom']})")
        
        print("\n✓ Test passé")
        sys.exit(0)
    
    ap.print_help()
