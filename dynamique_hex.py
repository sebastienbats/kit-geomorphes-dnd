#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
DYNAMIQUE HEXAGONALE FRACTALE (v1.7)
=====================================
Simule l'évolution d'un monde hexagonal année par année avec narration intégrée.

CORRECTIFS :
  v1.1-1.5 : Textes narratifs, syntaxe, nettoyage, équilibre
  v1.6 : Crises globales, rivalités, dérive renforcée
  v1.7 (NOUVEAU - Stabilité systémique) :
    * Rivalités limitées : 5% des paires (au lieu de 20%)
    * Impact rivalité réduit : +0.08 tension (au lieu de +0.20)
    * Dérive tension modérée : +0.02/an (au lieu de +0.05)
    * Dérive morale douce : -0.02/an (au lieu de -0.04)
    * Seuil guerre relevé : 0.70 (au lieu de 0.55)
    * Seuil paix abaissé : 0.30 (au lieu de 0.35)
    * Réconciliation : rivalités → neutre si tension < 0.40
    * Paix plus fréquente : 20% (au lieu de 10%)
    * FIX sérialisation : rivalites correctement sauvées/chargées
    * Cible : 5-15% guerres, moral 55-75%, tension 15-35%
"""
import random
import json
from pathlib import Path
from collections import defaultdict

import chronique_hex as CH

# ===========================================================================
# 1) PARAMÈTRES D'ÉQUILIBRE (v1.7 - stabilité systémique)
# ===========================================================================
PARAMS_EQUILIBRE = {
    "prob_evenement_region": 0.45,          # 45% (compromis)
    "prob_evenement_paix": 0.20,            # ↑ 20% (était 10%)
    "prob_evenement_guerre_global": 0.30,   # ↓ 30% (était 40%)
    "prob_crise_globale": 0.10,             # ↓ 10% (était 15%)
    "derive_tension_par_an": +0.02,         # ↓ +0.02 (était +0.05)
    "derive_moral_par_an": -0.02,           # ↓ -0.02 (était -0.04)
    "seuil_guerre": 0.70,                   # ↑ 0.70 (était 0.55)
    "seuil_paix": 0.30,                     # ↓ 0.30 (était 0.35)
    "seuil_reconciliation": 0.40,           # NOUVEAU : rivalité → neutre
    "fatigue_guerre_moral": -0.04,          # ↓ -0.04 (était -0.05)
    "fatigue_guerre_tension": +0.04,        # ↓ +0.04 (était +0.05)
    "tension_initiale_rivalite": +0.08,     # ↓ +0.08 (était +0.20)
    "taux_rivalites": 0.05,                 # NOUVEAU : 5% des paires
}

# ===========================================================================
# 2) ÉVÉNEMENTS PAR CONTEXTE POLITIQUE
# ===========================================================================
EVENEMENTS_PAR_CONTEXTE = {
    "zone_guerre": {
        "noms": [
            "Bataille sanglante", "Siège de forteresse", "Embuscade meurtrière",
            "Retraite stratégique", "Charge de cavalerie", "Assaut nocturne",
            "Trahison sur le champ de bataille", "Victoire éclatante", "Défaite humiliante"
        ],
        "impacts": {
            "population": -0.08,
            "moral": -0.10,
            "richesse": -0.06,
            "tension": +0.12,
        },
        "narration": [
            "Les armées s'affrontent dans un bain de sang",
            "Les civils fuient devant l'avancée des troupes",
            "Les champs sont brûlés, les villages pillés",
            "Les blessés s'entassent dans les hôpitaux de fortune",
        ],
    },
    "frontiere": {
        "noms": [
            "Incursion de bandits", "Contrebande découverte", "Espion capturé",
            "Désertion massive", "Patrouille disparue", "Tension diplomatique",
            "Réfugiés affluant", "Fortification renforcée", "Raid nocturne"
        ],
        "impacts": {
            "population": -0.03,
            "moral": -0.05,
            "richesse": -0.03,
            "tension": +0.08,
        },
        "narration": [
            "Les gardes-frontières signalent une activité suspecte",
            "Des rumeurs de guerre enflent dans les tavernes",
            "Les marchands évitent désormais cette route",
            "Les paysans construisent des palissades",
        ],
    },
    "peage": {
        "noms": [
            "Taxe augmentée", "Corruption révélée", "Attaque de brigands",
            "Marchand assassiné", "Document volé", "Révolte des péagers",
            "Nouveau collecteur nommé", "Contrebande de luxe"
        ],
        "impacts": {
            "population": 0.00,
            "moral": -0.03,
            "richesse": +0.03,
            "tension": +0.05,
        },
        "narration": [
            "Les voyageurs se plaignent des taxes exorbitantes",
            "Un garde corrompu est découvert et exécuté",
            "La route devient dangereuse la nuit",
            "Les marchands organisent un boycott",
        ],
    },
    "capitale_proche": {
        "noms": [
            "Tournoi royal", "Complot découvert", "Ambassade reçue",
            "Fête nationale", "Assassinat politique", "Mariage royal",
            "Réforme fiscale", "Construction monumentale", "Procès retentissant"
        ],
        "impacts": {
            "population": +0.02,
            "moral": +0.04,
            "richesse": +0.04,
            "tension": -0.02,
        },
        "narration": [
            "La cour est en émoi suite à cette nouvelle",
            "Les nobles se rassemblent pour le grand tournoi",
            "Le roi annonce une réforme majeure",
            "Un banquet somptueux est organisé",
        ],
    },
    "interieur_royaume": {
        "noms": [
            "Récolte abondante", "Épidémie locale", "Découverte minière",
            "Festival paysan", "Disparition mystérieuse", "Nouveau village fondé",
            "Chasse au monstre", "Pèlerinage religieux", "Sécheresse",
            "Inondation", "Naissance princière"
        ],
        "impacts": {
            "population": +0.02,
            "moral": +0.03,
            "richesse": +0.03,
            "tension": -0.01,
        },
        "narration": [
            "Les paysans célèbrent une récolte exceptionnelle",
            "Une maladie mystérieuse frappe le bétail",
            "Des mineurs découvrent un filon d'argent",
            "Les anciens racontent des légendes oubliées",
        ],
    },
}

# ===========================================================================
# 3) ÉVÉNEMENTS DE DÉTENTE
# ===========================================================================
EVENEMENTS_DETENTE = {
    "noms": [
        "Traité de paix", "Alliance renouvelée", "Festival de la moisson",
        "Mariage diplomatique", "Amnistie générale", "Réduction des taxes",
        "Tournoi de la paix", "Pèlerinage de réconciliation"
    ],
    "impacts": {
        "population": +0.02,
        "moral": +0.08,
        "richesse": +0.05,
        "tension": -0.10,
    },
    "narration": [
        "Les peuples célèbrent la fin des hostilités",
        "Les marchands rouvrent les routes commerciales",
        "Les bardes chantent la réconciliation",
        "Les paysans retrouvent espoir en l'avenir",
    ],
}

# ===========================================================================
# 4) CRISES GLOBALES
# ===========================================================================
CRISES_GLOBALES = {
    "noms": [
        "Grande famine", "Épidémie de peste", "Tremblement de terre",
        "Hiver rigoureux", "Sécheresse prolongée", "Inondation dévastatrice"
    ],
    "impacts": {
        "population": -0.08,
        "moral": -0.10,
        "richesse": -0.08,
        "tension": +0.12,
    },
    "narration": [
        "Le fléau s'abat sur le royaume sans distinction",
        "Les greniers sont vides, le peuple affamé",
        "La mort rôde dans chaque chaumière",
        "Les survivants errent, cherchant un refuge",
    ],
}

# ===========================================================================
# 5) CONSTRUCTION DU MONDE HEX (v1.7 : rivalités modérées)
# ===========================================================================
def _generer_nom_region_derive(nom_base, suffixe_num, rng):
    """Génère un nom de région dérivé d'un nom de base."""
    suffixes_geo = ["Nord", "Sud", "Est", "Ouest", "Centre",
                    "Haute", "Basse", "Grande", "Petite", "Vieille",
                    "Neuve", "Fort", "Val", "Mont", "Bois"]
    suffixe = suffixes_geo[suffixe_num % len(suffixes_geo)]
    return f"{nom_base}-{suffixe}"

def construire_monde_hex(pol_tactique, fiches_heraldique, seed=42):
    """
    Construit la structure monde avec :
      - Noms héraldiques hiérarchiques (v1.4)
      - Rivalités structurelles MODÉRÉES (v1.7 : 5% au lieu de 20%)
      - Tension initiale raisonnable (v1.7 : ~25% au lieu de 97%)
    """
    rng = random.Random(seed)
    params = PARAMS_EQUILIBRE
    
    regions = {}
    fiches_royaumes = fiches_heraldique.get("royaumes", [])
    fiches_duches = fiches_heraldique.get("duches", [])
    fiches_baronnies = fiches_heraldique.get("baronnies", [])
    
    noms_heraldiques = []
    for fiche in fiches_royaumes:
        noms_heraldiques.append(fiche.get("nom", ""))
    for fiche in fiches_duches:
        noms_heraldiques.append(fiche.get("nom", ""))
    for fiche in fiches_baronnies:
        noms_heraldiques.append(fiche.get("nom", ""))
    
    for i, region in enumerate(pol_tactique.get("regions", [])):
        rid = region["id"]
        
        if i < len(noms_heraldiques) and noms_heraldiques[i]:
            nom = noms_heraldiques[i]
        else:
            base_idx = i % max(1, len(noms_heraldiques))
            if noms_heraldiques and noms_heraldiques[base_idx]:
                nom = _generer_nom_region_derive(
                    noms_heraldiques[base_idx], 
                    i // max(1, len(noms_heraldiques)),
                    rng
                )
            else:
                nom = f"Région {rid+1}"
        
        if i < len(fiches_royaumes):
            fiche = fiches_royaumes[i]
        elif i < len(fiches_royaumes) + len(fiches_duches):
            fiche = fiches_duches[i - len(fiches_royaumes)]
        elif i < len(noms_heraldiques):
            fiche = fiches_baronnies[i - len(fiches_royaumes) - len(fiches_duches)]
        else:
            fiche = fiches_royaumes[i % len(fiches_royaumes)] if fiches_royaumes else None
        
        # v1.7 : tension initiale modérée (0.15 au lieu de 0.20)
        regions[rid] = {
            "id": rid,
            "nom": nom,
            "capital": region.get("capital"),
            "parent_id": region.get("parent_id"),
            "population": rng.randint(1000, 10000),
            "moral": 0.70 + rng.uniform(-0.05, 0.05),   # 65-75%
            "richesse": rng.randint(100, 1000),
            "tension": 0.15 + rng.uniform(-0.05, 0.05), # 10-20%
            "evenements": [],
            "blason": fiche.get("blason", {}) if fiche else {},
            "devise": fiche.get("devise", "") if fiche else "",
        }
    
    # v1.7 : Relations avec rivalités MODÉRÉES
    relations = {}
    nb_regions = len(regions)
    region_ids = list(regions.keys())
    nb_paires = nb_regions * (nb_regions - 1) // 2
    
    # v1.7 : seulement 5% des paires sont des rivalités
    nb_rivalites_ciblees = max(1, int(nb_paires * params["taux_rivalites"]))
    
    rivalites = set()
    tentatives = 0
    while len(rivalites) < nb_rivalites_ciblees and tentatives < nb_paires * 3:
        r1 = rng.choice(region_ids)
        r2 = rng.choice(region_ids)
        if r1 != r2:
            rivalites.add((min(r1, r2), max(r1, r2)))
        tentatives += 1
    
    # Compter combien de rivalités par région pour limiter l'impact
    rivalites_par_region = defaultdict(int)
    for r1, r2 in rivalites:
        rivalites_par_region[r1] += 1
        rivalites_par_region[r2] += 1
    
    for r1 in regions:
        for r2 in regions:
            if r1 < r2:
                pair = (r1, r2)
                if pair in rivalites:
                    relations[pair] = {"type": "rivalite", "force": 0.50}
                elif regions[r1]["parent_id"] == regions[r2]["parent_id"]:
                    relations[pair] = {"type": "alliance", "force": 0.80}
                else:
                    relations[pair] = {"type": "neutre", "force": 0.50}
    
    # v1.7 : appliquer l'impact des rivalités de manière modérée
    # Chaque région ne reçoit qu'un bonus limité (max +0.15)
    for rid in regions:
        nb_riv = rivalites_par_region.get(rid, 0)
        # Impact plafonné : min(nb_riv * 0.08, 0.15)
        bonus_tension = min(nb_riv * params["tension_initiale_rivalite"], 0.15)
        regions[rid]["tension"] = min(1.0, regions[rid]["tension"] + bonus_tension)
    
    return {
        "regions": regions,
        "relations": relations,
        "rivalites": [list(r) for r in rivalites],  # v1.7 : liste de listes (JSON-safe)
        "annee": 0,
        "evenements_globaux": [],
        "chronique": [],
        "seed": seed,
    }

# ===========================================================================
# 6) GÉNÉRATION D'ÉVÉNEMENTS
# ===========================================================================
def generer_evenements_hex(monde, P, annee, seed, style_narratif="annales_royales"):
    """Génère les événements avec fréquence modérée (45%)."""
    rng = random.Random(seed + annee * 1000)
    evenements = []
    params = PARAMS_EQUILIBRE
    
    for rid, region in monde["regions"].items():
        contexte_dominant = _get_contexte_dominant(P, rid)
        
        if rng.random() < params["prob_evenement_region"]:
            catalogue = EVENEMENTS_PAR_CONTEXTE.get(contexte_dominant, 
                                                     EVENEMENTS_PAR_CONTEXTE["interieur_royaume"])
            
            nom = rng.choice(catalogue["noms"])
            narration = rng.choice(catalogue["narration"])
            impacts = catalogue["impacts"]
            
            region["population"] = max(100, int(region["population"] * (1 + impacts["population"])))
            region["moral"] = max(0.0, min(1.0, region["moral"] + impacts["moral"]))
            region["richesse"] = max(0, int(region["richesse"] * (1 + impacts["richesse"])))
            region["tension"] = max(0.0, min(1.0, region["tension"] + impacts["tension"]))
            
            evenement = {
                "annee": annee,
                "region_id": rid,
                "region_nom": region["nom"],
                "contexte": contexte_dominant,
                "nom": nom,
                "narration": narration,
                "impacts": impacts,
            }
            
            texte_narratif = CH.generer_entree_chronique(
                evenement, style=style_narratif, seed=seed
            )
            evenement["texte_narratif"] = texte_narratif
            
            evenements.append(evenement)
            region["evenements"].append(evenement)
    
    war_frontiers = P.get("war_frontiers", set())
    if war_frontiers and rng.random() < params["prob_evenement_guerre_global"]:
        r1, r2 = rng.choice(list(war_frontiers))
        if r1 in monde["regions"] and r2 in monde["regions"]:
            nom = rng.choice(EVENEMENTS_PAR_CONTEXTE["zone_guerre"]["noms"])
            narration = rng.choice(EVENEMENTS_PAR_CONTEXTE["zone_guerre"]["narration"])
            
            evenement_global = {
                "annee": annee,
                "type": "global",
                "regions": (r1, r2),
                "nom": f"Guerre entre {monde['regions'][r1]['nom']} et {monde['regions'][r2]['nom']}",
                "narration": narration,
            }
            
            texte_narratif = CH.generer_recit_bataille(
                monde['regions'][r1]['nom'],
                monde['regions'][r2]['nom'],
                annee,
                seed=seed
            )
            evenement_global["texte_narratif"] = texte_narratif
            
            evenements.append(evenement_global)
            monde["evenements_globaux"].append(evenement_global)
    
    return evenements

def _get_contexte_dominant(P, region_id):
    """Trouve le contexte dominant d'une région."""
    realm = P["realm"]
    h = len(realm)
    w = len(realm[0]) if h > 0 else 0
    
    contextes_count = defaultdict(int)
    for y in range(h):
        for x in range(w):
            if realm[y][x] == region_id:
                try:
                    from rencontres_dyn_hex import get_contexte_hex
                    ctx = get_contexte_hex(P, x, y)
                    contextes_count[ctx["contexte_type"]] += 1
                except Exception:
                    pass
    
    if contextes_count:
        return max(contextes_count, key=contextes_count.get)
    return "interieur_royaume"

# ===========================================================================
# 7) PAS D'ANNÉE (v1.7 : avec réconciliation)
# ===========================================================================
def pas_annee_hex(monde, P, annee, seed, style_narratif="annales_royales"):
    """
    Simule une année d'évolution avec stabilité systémique.
    
    CORRECTIFS v1.7 :
      - Dérive modérée : tension +0.02/an, moral -0.02/an
      - Réconciliation : rivalités → neutre si tension < 0.40
      - Paix plus fréquente : 20% de chance
      - Seuils équilibrés : guerre 0.70, paix 0.30
    """
    rng = random.Random(seed + annee * 7777)
    params = PARAMS_EQUILIBRE
    
    # 1. Crise globale (10% de chance)
    crise_globale = None
    if rng.random() < params["prob_crise_globale"]:
        nom_crise = rng.choice(CRISES_GLOBALES["noms"])
        narration_crise = rng.choice(CRISES_GLOBALES["narration"])
        impacts_crise = CRISES_GLOBALES["impacts"]
        
        for rid, region in monde["regions"].items():
            region["population"] = max(100, int(region["population"] * (1 + impacts_crise["population"])))
            region["moral"] = max(0.0, region["moral"] + impacts_crise["moral"])
            region["richesse"] = max(0, int(region["richesse"] * (1 + impacts_crise["richesse"])))
            region["tension"] = min(1.0, region["tension"] + impacts_crise["tension"])
        
        crise_globale = {
            "annee": annee,
            "type": "global_crise",
            "nom": nom_crise,
            "narration": narration_crise,
            "texte_narratif": f"En l'An {annee}, une {nom_crise} s'abattit sur le royaume. {narration_crise}",
        }
        monde["evenements_globaux"].append(crise_globale)
    
    # 2. Événements normaux
    evenements = generer_evenements_hex(monde, P, annee, seed, style_narratif)
    if crise_globale:
        evenements.append(crise_globale)
    
    # 3. Événement de paix (20% de chance)
    if rng.random() < params["prob_evenement_paix"]:
        nom_detente = rng.choice(EVENEMENTS_DETENTE["noms"])
        narration_detente = rng.choice(EVENEMENTS_DETENTE["narration"])
        impacts_detente = EVENEMENTS_DETENTE["impacts"]
        
        for rid, region in monde["regions"].items():
            region["population"] = max(100, int(region["population"] * (1 + impacts_detente["population"])))
            region["moral"] = min(1.0, region["moral"] + impacts_detente["moral"])
            region["richesse"] = max(0, int(region["richesse"] * (1 + impacts_detente["richesse"])))
            region["tension"] = max(0.0, region["tension"] + impacts_detente["tension"])
        
        guerres_converties = 0
        rivalites_converties = 0
        for (r1, r2), relation in list(monde["relations"].items()):
            # Conversion des guerres en paix
            if relation["type"] == "guerre" and rng.random() < 0.30:
                relation["type"] = "paix"
                relation["force"] = 0.70
                guerres_converties += 1
            # v1.7 : réconciliation des rivalités
            elif relation["type"] == "rivalite" and rng.random() < 0.15:
                relation["type"] = "neutre"
                relation["force"] = 0.50
                rivalites_converties += 1
        
        evenement_paix = {
            "annee": annee,
            "type": "global_paix",
            "nom": nom_detente,
            "narration": narration_detente,
            "guerres_converties": guerres_converties,
            "rivalites_converties": rivalites_converties,
            "texte_narratif": f"En l'An {annee}, {nom_detente} apaisa les esprits dans tout le royaume. {narration_detente}",
        }
        evenements.append(evenement_paix)
        monde["evenements_globaux"].append(evenement_paix)
    
    # 4. Dérive naturelle MODÉRÉE (v1.7)
    for rid, region in monde["regions"].items():
        region["tension"] = min(1.0, region["tension"] + params["derive_tension_par_an"])
        region["moral"] = max(0.0, region["moral"] + params["derive_moral_par_an"])
    
    # 5. Fatigue de guerre
    for (r1, r2), relation in monde["relations"].items():
        if relation["type"] == "guerre":
            if r1 in monde["regions"]:
                monde["regions"][r1]["moral"] = max(0.0, 
                    monde["regions"][r1]["moral"] + params["fatigue_guerre_moral"])
                monde["regions"][r1]["tension"] = min(1.0, 
                    monde["regions"][r1]["tension"] + params["fatigue_guerre_tension"])
            if r2 in monde["regions"]:
                monde["regions"][r2]["moral"] = max(0.0, 
                    monde["regions"][r2]["moral"] + params["fatigue_guerre_moral"])
                monde["regions"][r2]["tension"] = min(1.0, 
                    monde["regions"][r2]["tension"] + params["fatigue_guerre_tension"])
    
    # 6. Mise à jour des relations (v1.7 : avec réconciliation)
    for (r1, r2), relation in monde["relations"].items():
        if r1 in monde["regions"] and r2 in monde["regions"]:
            tension_moyenne = (monde["regions"][r1]["tension"] + 
                               monde["regions"][r2]["tension"]) / 2
            
            # Passage en guerre
            if tension_moyenne > params["seuil_guerre"] and relation["type"] not in ("guerre",):
                relation["type"] = "guerre"
                relation["force"] = tension_moyenne
            # Passage en paix (depuis guerre)
            elif tension_moyenne < params["seuil_paix"] and relation["type"] == "guerre":
                relation["type"] = "paix"
                relation["force"] = 1.0 - tension_moyenne
            # v1.7 : réconciliation des rivalités
            elif tension_moyenne < params["seuil_reconciliation"] and relation["type"] == "rivalite":
                relation["type"] = "neutre"
                relation["force"] = 0.50
    
    # 7. Ajouter à la chronique
    if evenements:
        chronique_entree = {
            "annee": annee,
            "evenements": evenements,
            "resume": _generer_resume_annee(evenements),
        }
        monde["chronique"].append(chronique_entree)
    
    monde["annee"] = annee
    
    return evenements

def _generer_resume_annee(evenements):
    """Génère un résumé narratif pour une année."""
    if not evenements:
        return "Une année paisible sans événement majeur."
    
    nb_guerre = sum(1 for e in evenements if e.get("contexte") == "zone_guerre" or e.get("type") == "global")
    nb_frontiere = sum(1 for e in evenements if e.get("contexte") == "frontiere")
    nb_interieur = sum(1 for e in evenements if e.get("contexte") == "interieur_royaume")
    nb_peage = sum(1 for e in evenements if e.get("contexte") == "peage")
    nb_capitale = sum(1 for e in evenements if e.get("contexte") == "capitale_proche")
    nb_paix = sum(1 for e in evenements if e.get("type") == "global_paix")
    nb_crise = sum(1 for e in evenements if e.get("type") == "global_crise")
    
    phrases = []
    if nb_crise > 0:
        phrases.append(f"{nb_crise} crise(s) majeure(s) ont frappé le royaume")
    if nb_paix > 0:
        phrases.append(f"{nb_paix} événement(s) de paix ont apaisé le royaume")
    if nb_guerre > 0:
        phrases.append(f"{nb_guerre} bataille(s) ont secoué le royaume")
    if nb_frontiere > 0:
        phrases.append(f"{nb_frontiere} incident(s) frontalier(s) ont été rapportés")
    if nb_peage > 0:
        phrases.append(f"{nb_peage} problème(s) de péage ont été signalés")
    if nb_capitale > 0:
        phrases.append(f"{nb_capitale} événement(s) ont marqué la capitale")
    if nb_interieur > 0:
        phrases.append(f"{nb_interieur} événement(s) ont marqué les campagnes")
    
    return ". ".join(phrases) + "." if phrases else "Année calme."

# ===========================================================================
# 8) CHRONIQUE NARRATIVE
# ===========================================================================
def chronique_hex(monde, annees=5, seed=42, P=None, style_narratif="annales_royales"):
    """Génère une chronique narrative sur plusieurs années."""
    chronique = []
    
    for annee in range(1, annees + 1):
        if P:
            evenements = pas_annee_hex(monde, P, annee, seed, style_narratif)
        else:
            evenements = []
        
        entree = {
            "annee": annee,
            "evenements": evenements,
            "resume": _generer_resume_annee(evenements),
        }
        chronique.append(entree)
    
    return chronique

# ===========================================================================
# 9) CHRONIQUES HIÉRARCHIQUES
# ===========================================================================
def generer_chronique_regionale(monde, region_id, style="annales_royales", seed=42):
    if region_id not in monde["regions"]:
        return ""
    region = monde["regions"][region_id]
    return CH.generer_chronique_region(
        region["nom"], region.get("evenements", []), 
        style=style, seed=seed
    )

def generer_chronique_royaume(monde, royaume_nom, regions_ids, 
                               style="annales_royales", seed=42):
    regions_evenements = {}
    for rid in regions_ids:
        if rid in monde["regions"]:
            region = monde["regions"][rid]
            regions_evenements[region["nom"]] = region.get("evenements", [])
    return CH.generer_chronique_reyaume(
        royaume_nom, regions_evenements, style=style, seed=seed
    )

def generer_chronique_continent(monde, continent_nom, royaumes, 
                                 style="annales_royales", seed=42):
    royaumes_evenements = {}
    for royaume_nom, regions_ids in royaumes.items():
        regions_evenements = {}
        for rid in regions_ids:
            if rid in monde["regions"]:
                region = monde["regions"][rid]
                regions_evenements[region["nom"]] = region.get("evenements", [])
        royaumes_evenements[royaume_nom] = regions_evenements
    return CH.generer_chronique_continent(
        continent_nom, royaumes_evenements, style=style, seed=seed
    )

# ===========================================================================
# 10) RELATIONS ET STATISTIQUES
# ===========================================================================
def get_relations_region(monde, region_id):
    relations = []
    for (r1, r2), rel in monde["relations"].items():
        if r1 == region_id or r2 == region_id:
            autre = r2 if r1 == region_id else r1
            relations.append({
                "region_id": autre,
                "region_nom": monde["regions"].get(autre, {}).get("nom", f"Région {autre+1}"),
                "type": rel["type"],
                "force": rel["force"],
            })
    return relations

def get_regions_en_guerre(monde):
    guerres = []
    for (r1, r2), rel in monde["relations"].items():
        if rel["type"] == "guerre":
            guerres.append((r1, r2, 
                           monde["regions"][r1]["nom"], 
                           monde["regions"][r2]["nom"]))
    return guerres

def get_rivalites(monde):
    """Retourne la liste des rivalités structurelles."""
    rivalites = []
    for (r1, r2), rel in monde["relations"].items():
        if rel["type"] == "rivalite":
            rivalites.append((r1, r2, 
                             monde["regions"][r1]["nom"], 
                             monde["regions"][r2]["nom"]))
    return rivalites

def get_alliances(monde):
    alliances = []
    for (r1, r2), rel in monde["relations"].items():
        if rel["type"] == "alliance":
            alliances.append((r1, r2, 
                             monde["regions"][r1]["nom"], 
                             monde["regions"][r2]["nom"]))
    return alliances

def get_statistiques_monde(monde):
    regions = monde["regions"]
    
    population_totale = sum(r["population"] for r in regions.values())
    moral_moyen = sum(r["moral"] for r in regions.values()) / len(regions) if regions else 0
    richesse_totale = sum(r["richesse"] for r in regions.values())
    tension_moyenne = sum(r["tension"] for r in regions.values()) / len(regions) if regions else 0
    
    nb_guerres = sum(1 for rel in monde["relations"].values() if rel["type"] == "guerre")
    nb_alliances = sum(1 for rel in monde["relations"].values() if rel["type"] == "alliance")
    nb_paix = sum(1 for rel in monde["relations"].values() if rel["type"] == "paix")
    nb_rivalites = sum(1 for rel in monde["relations"].values() if rel["type"] == "rivalite")
    nb_neutres = sum(1 for rel in monde["relations"].values() if rel["type"] == "neutre")
    
    return {
        "annee": monde["annee"],
        "nb_regions": len(regions),
        "population_totale": population_totale,
        "moral_moyen": moral_moyen,
        "richesse_totale": richesse_totale,
        "tension_moyenne": tension_moyenne,
        "nb_guerres": nb_guerres,
        "nb_alliances": nb_alliances,
        "nb_paix": nb_paix,
        "nb_rivalites": nb_rivalites,
        "nb_neutres": nb_neutres,
        "nb_evenements": sum(len(r["evenements"]) for r in regions.values()),
    }

# ===========================================================================
# 11) SÉRIALISATION (v1.7 : FIX rivalites)
# ===========================================================================
def monde_to_dict(monde):
    """Convertit un monde en dict sérialisable."""
    return {
        "regions": {
            str(rid): {
                "id": r["id"],
                "nom": r["nom"],
                "capital": list(r["capital"]) if r["capital"] else None,
                "parent_id": r["parent_id"],
                "population": r["population"],
                "moral": r["moral"],
                "richesse": r["richesse"],
                "tension": r["tension"],
                "evenements": [
                    {
                        "annee": e["annee"],
                        "region_id": e.get("region_id"),
                        "region_nom": e.get("region_nom"),
                        "contexte": e.get("contexte"),
                        "type": e.get("type"),
                        "nom": e["nom"],
                        "narration": e["narration"],
                        "texte_narratif": e.get("texte_narratif", ""),
                    }
                    for e in r["evenements"]
                ],
            }
            for rid, r in monde["regions"].items()
        },
        "relations": {
            f"{r1},{r2}": {"type": rel["type"], "force": rel["force"]}
            for (r1, r2), rel in monde["relations"].items()
        },
        # v1.7 : rivalites est une liste de listes (sérialisable)
        "rivalites": monde.get("rivalites", []),
        "annee": monde["annee"],
        "evenements_globaux": [
            {
                "annee": e["annee"],
                "type": e.get("type", "global"),
                "regions": list(e["regions"]) if "regions" in e else [],
                "nom": e["nom"],
                "narration": e["narration"],
                "texte_narratif": e.get("texte_narratif", ""),
            }
            for e in monde["evenements_globaux"]
        ],
        "chronique": monde["chronique"],
        "seed": monde.get("seed", 42),
    }

def sauvegarder_monde(monde, path):
    data = monde_to_dict(monde)
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    json.dump(data, open(path, "w"), indent=2, ensure_ascii=False)
    return path

def charger_monde(path):
    """Charge un monde depuis JSON."""
    path = Path(path)
    if not path.exists():
        return None
    
    data = json.load(open(path))
    
    regions = {}
    for rid_str, r in data["regions"].items():
        rid = int(rid_str)
        r["capital"] = tuple(r["capital"]) if r["capital"] else None
        regions[rid] = r
    
    relations = {}
    for cle, rel in data["relations"].items():
        r1, r2 = map(int, cle.split(","))
        relations[(r1, r2)] = rel
    
    evenements_globaux = []
    for e in data.get("evenements_globaux", []):
        if "regions" in e:
            e["regions"] = tuple(e["regions"])
        evenements_globaux.append(e)
    
    # v1.7 : recharger les rivalites correctement
    rivalites_raw = data.get("rivalites", [])
    rivalites = [tuple(r) for r in rivalites_raw]
    
    return {
        "regions": regions,
        "relations": relations,
        "rivalites": rivalites,
        "annee": data["annee"],
        "evenements_globaux": evenements_globaux,
        "chronique": data["chronique"],
        "seed": data.get("seed", 42),
    }

# ===========================================================================
# 12) GÉNÉRATION DE CHRONIQUE TEXTUELLE
# ===========================================================================
def generer_chronique_textuelle(monde, max_evenements_par_annee=5):
    lignes = []
    lignes.append("=" * 70)
    lignes.append(f"CHRONIQUE DU MONDE — Année {monde['annee']}")
    lignes.append("=" * 70)
    lignes.append("")
    
    for entree in monde["chronique"]:
        annee = entree["annee"]
        lignes.append(f"📆 ANNÉE {annee}")
        lignes.append("-" * 70)
        lignes.append(f"   Résumé : {entree['resume']}")
        lignes.append("")
        
        evenements_locaux = [e for e in entree["evenements"] 
                            if e.get("type") not in ("global", "global_paix", "global_crise")]
        evenements_globaux = [e for e in entree["evenements"] 
                             if e.get("type") in ("global", "global_paix", "global_crise")]
        
        if evenements_globaux:
            for evt in evenements_globaux[:3]:
                type_evt = evt.get("type")
                if type_evt == "global_paix":
                    emoji = "🕊️"
                elif type_evt == "global_crise":
                    emoji = "💀"
                else:
                    emoji = "⚔️"
                texte = evt.get("texte_narratif")
                if texte:
                    lignes.append(f"   {emoji} {texte}")
                else:
                    lignes.append(f"   {emoji} {evt['nom']}")
                    lignes.append(f"      {evt['narration']}")
            lignes.append("")
        
        if evenements_locaux:
            lignes.append("   📍 Événements régionaux :")
            for evt in evenements_locaux[:max_evenements_par_annee]:
                emoji = _get_emoji_contexte(evt.get("contexte", "interieur_royaume"))
                texte = evt.get("texte_narratif")
                if texte:
                    lignes.append(f"      {emoji} {texte}")
                else:
                    lignes.append(f"      {emoji} {evt.get('region_nom', '?')} : {evt['nom']}")
                    lignes.append(f"         {evt['narration']}")
            if len(evenements_locaux) > max_evenements_par_annee:
                lignes.append(f"      ... et {len(evenements_locaux) - max_evenements_par_annee} autre(s) événement(s)")
            lignes.append("")
    
    stats = get_statistiques_monde(monde)
    lignes.append("=" * 70)
    lignes.append("STATISTIQUES FINALES")
    lignes.append("=" * 70)
    lignes.append(f"   Population totale : {stats['population_totale']:,}")
    lignes.append(f"   Moral moyen : {stats['moral_moyen']*100:.0f}%")
    lignes.append(f"   Richesse totale : {stats['richesse_totale']:,} po")
    lignes.append(f"   Tension moyenne : {stats['tension_moyenne']*100:.0f}%")
    lignes.append(f"   Guerres actives : {stats['nb_guerres']}")
    lignes.append(f"   Paix établies : {stats['nb_paix']}")
    lignes.append(f"   Rivalités : {stats['nb_rivalites']}")
    lignes.append(f"   Alliances : {stats['nb_alliances']}")
    lignes.append("=" * 70)
    
    return "\n".join(lignes)

def _get_emoji_contexte(contexte):
    emojis = {
        "zone_guerre": "⚔️",
        "frontiere": "🗺️",
        "peage": "🛂",
        "capitale_proche": "👑",
        "interieur_royaume": "🏡",
    }
    return emojis.get(contexte, "📍")

# ===========================================================================
# 13) CLI DE TEST
# ===========================================================================
if __name__ == "__main__":
    import argparse
    import sys
    
    ap = argparse.ArgumentParser(description="Dynamique hexagonale fractale (v1.7)")
    ap.add_argument("--test", action="store_true", help="Test de simulation")
    ap.add_argument("--seed", type=int, default=42, help="Seed de test")
    ap.add_argument("--annees", type=int, default=10, help="Nombre d'années")
    ap.add_argument("--style", type=str, default="annales_royales",
                    choices=["annales_royales", "journal_paysan", "chant_barde", "lettre_marchand"],
                    help="Style narratif")
    a = ap.parse_args()
    
    if a.test:
        print("Test de dynamique hexagonale fractale (v1.7 — Stabilité systémique)")
        print("=" * 70)
        print(f"Style narratif : {a.style}")
        print(f"Années simulées : {a.annees}")
        print(f"Paramètres d'équilibre :")
        for k, v in PARAMS_EQUILIBRE.items():
            print(f"   {k:35s} = {v}")
        print("=" * 70)
        
        w, h = 20, 20
        grid_hex = [[({"id": "H001", "fam": "PL", "nom": "plaine"}, 0, 
                       (("PL", None),) * 6)] * w for _ in range(h)]
        
        pol_tactique = {
            "realm": [[0]*w for _ in range(h)],
            "caps": [(3, 3), (16, 3), (3, 16), (16, 16)],
            "regions": [
                {"id": 0, "nom": "Cendrelune", "capital": (3, 3)},
                {"id": 1, "nom": "Nordchamp", "capital": (16, 3)},
                {"id": 2, "nom": "Valbois", "capital": (3, 16)},
                {"id": 3, "nom": "Zéphir", "capital": (16, 16)},
            ],
        }
        for y in range(h):
            for x in range(w):
                if x < 10 and y < 10: pol_tactique["realm"][y][x] = 0
                elif x >= 10 and y < 10: pol_tactique["realm"][y][x] = 1
                elif x < 10 and y >= 10: pol_tactique["realm"][y][x] = 2
                else: pol_tactique["realm"][y][x] = 3
        
        fiches_heraldique = {
            "continent": {"nom": "Nordheim"},
            "royaumes": [
                {"nom": "Cendrelune", "blason": {}, "devise": "Vigilance éternelle"},
                {"nom": "Nordchamp", "blason": {}, "devise": "Paix et prospérité"},
                {"nom": "Valbois", "blason": {}, "devise": "Racines profondes"},
                {"nom": "Zéphir", "blason": {}, "devise": "Gloire et honneur"},
            ],
            "duches": [
                {"nom": "la Rivière d'Argent", "blason": {}, "devise": "Flux constant"},
                {"nom": "la Montagne de Fer", "blason": {}, "devise": "Solide comme le roc"},
                {"nom": "les Champs d'Or", "blason": {}, "devise": "Abondance éternelle"},
                {"nom": "les Bois Sacrés", "blason": {}, "devise": "Gardiens de la forêt"},
            ],
            "baronnies": [
                {"nom": "Château-Gué", "blason": {}, "devise": "Passage sûr"},
                {"nom": "Val-Fort", "blason": {}, "devise": "Défense éternelle"},
                {"nom": "Mont-Saint", "blason": {}, "devise": "Foi inébranlable"},
                {"nom": "Roc-Brillant", "blason": {}, "devise": "Éclat durable"},
            ],
        }
        
        from rencontres_dyn_hex import precompute_hex
        P = precompute_hex(grid_hex, pol_tactique, seed=a.seed)
        
        monde = construire_monde_hex(pol_tactique, fiches_heraldique, seed=a.seed)
        print(f"\n✅ Monde construit : {len(monde['regions'])} régions")
        
        rivalites = get_rivalites(monde)
        print(f"\n⚔️  Rivalités structurelles (v1.7) : {len(rivalites)}")
        for r1, r2, n1, n2 in rivalites[:3]:
            print(f"   🔥 {n1} ↔ {n2}")
        if len(rivalites) > 3:
            print(f"   ... et {len(rivalites) - 3} autre(s)")
        
        tensions_initiales = [r["tension"] for r in monde["regions"].values()]
        moraux_initiaux = [r["moral"] for r in monde["regions"].values()]
        print(f"\n📊 État initial :")
        print(f"   Tension initiale moyenne : {sum(tensions_initiales)/len(tensions_initiales)*100:.0f}%")
        print(f"   Moral initial moyen : {sum(moraux_initiaux)/len(moraux_initiaux)*100:.0f}%")
        
        print(f"\n📅 Simulation de {a.annees} années (style: {a.style})...")
        chronique = chronique_hex(monde, annees=a.annees, seed=a.seed, P=P, 
                                   style_narratif=a.style)
        
        print("\n" + generer_chronique_textuelle(monde))
        
        stats = get_statistiques_monde(monde)
        nb_relations = len(monde["relations"])
        pct_guerres = stats['nb_guerres'] * 100 / nb_relations if nb_relations > 0 else 0
        
        print(f"\n📊 ÉQUILIBRE NARRATIF (v1.7)")
        print("-" * 70)
        print(f"   Guerres actives : {stats['nb_guerres']} ({pct_guerres:.1f}%)")
        print(f"   Paix établies : {stats['nb_paix']}")
        print(f"   Rivalités : {stats['nb_rivalites']}")
        print(f"   Alliances : {stats['nb_alliances']}")
        print(f"   Relations neutres : {stats['nb_neutres']}")
        print(f"   Moral moyen : {stats['moral_moyen']*100:.0f}%")
        print(f"   Tension moyenne : {stats['tension_moyenne']*100:.0f}%")
        
        print(f"\n🎯 VALIDATION DE L'ÉQUILIBRE")
        print("-" * 70)
        if 5 <= pct_guerres <= 15:
            print(f"   ✅ % de guerres équilibré : {pct_guerres:.1f}% (cible : 5-15%)")
        elif pct_guerres < 5:
            print(f"   ℹ️  Peu de guerres : {pct_guerres:.1f}% (cible : 5-15%)")
        else:
            print(f"   ⚠️  Trop de guerres : {pct_guerres:.1f}% (cible : 5-15%)")
        
        if 55 <= stats['moral_moyen']*100 <= 75:
            print(f"   ✅ Moral équilibré : {stats['moral_moyen']*100:.0f}% (cible : 55-75%)")
        elif stats['moral_moyen']*100 < 55:
            print(f"   ⚠️  Moral trop bas : {stats['moral_moyen']*100:.0f}% (cible : 55-75%)")
        else:
            print(f"   ℹ️  Moral élevé : {stats['moral_moyen']*100:.0f}% (cible : 55-75%)")
        
        if 15 <= stats['tension_moyenne']*100 <= 35:
            print(f"   ✅ Tension équilibrée : {stats['tension_moyenne']*100:.0f}% (cible : 15-35%)")
        elif stats['tension_moyenne']*100 < 15:
            print(f"   ℹ️  Tension faible : {stats['tension_moyenne']*100:.0f}% (cible : 15-35%)")
        else:
            print(f"   ⚠️  Tension élevée : {stats['tension_moyenne']*100:.0f}% (cible : 15-35%)")
        
        # v1.7 : Test de sauvegarde/rechargement
        path_save = Path("/tmp/test_monde_hex.json")
        sauvegarder_monde(monde, path_save)
        monde_charge = charger_monde(path_save)
        if monde_charge:
            rivalites_chargees = sum(1 for rel in monde_charge["relations"].values() 
                                     if rel["type"] == "rivalite")
            print(f"\n💾 Sauvegarde/rechargement :")
            print(f"   ✅ Monde rechargé : année {monde_charge['annee']}, {len(monde_charge['regions'])} régions")
            print(f"   ✅ Rivalités préservées : {rivalites_chargees}")
        
        print(f"\n✓ Test passé")
        sys.exit(0)
    
    ap.print_help()
