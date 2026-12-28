#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
DYNAMIQUE HEXAGONALE FRACTALE (v1.11)
=====================================
Simule l'évolution d'un monde hexagonal année par année avec narration intégrée.

CORRECTIFS v1.8 (Véritable stabilité) :
  * FIN DU CERCLE VICIEUX : La fatigue de guerre RÉDUIT la tension (-0.05/an), 
    poussant automatiquement les régions sous le seuil de paix (0.50).
  * Dérive naturelle vers la paix : tension -0.01/an, moral +0.01/an.
  * Seuil de guerre relevé à 0.75 (difficile à déclencher).
  * Seuil de paix relevé à 0.50 (facile à atteindre quand la tension baisse).
  * Impacts des événements drastiquement réduits (ex: frontière +0.03 tension au lieu de +0.08).
  * Événements de paix puissants : -0.15 de tension pour casser les spirales.
  * Cible : 5-15% guerres, moral 60-80%, tension 15-35%.

CORRECTIFS v1.9 (Intégration Météo) :
  * Import de meteo_hex pour la simulation météorologique mensuelle.
  * Application des impacts météo (voyage, moral, récolte) dans pas_annee_hex().
  * Stockage de meteo_courante et mois_ecoule dans le monde dynamique.
  * Mise à jour de construire_monde_hex pour inclure grid_tactique et pol_tactique.

CORRECTIFS v1.10 (Intégration Combats) :
  * Import de combats_hex pour la simulation des batailles.
  * Génération automatique des batailles entre régions en guerre dans pas_annee_hex().
  * Mise à jour des occupations temporaires à la fin de chaque année.
  * Ajout de "batailles" dans monde_to_dict et charger_monde.

CORRECTIFS v1.11 (Intégration Événements MJ) :
  * Import de evenements_hex pour l'orchestration d'événements narratifs.
  * Déclenchement automatique d'événements MJ annuels (30% de chance).
  * Intégration des événements MJ dans la chronique et les conséquences mondiales.
  * Support des chaînes narratives (mémoire d'état dans monde_dynamique).
"""
import random
import json
from pathlib import Path
from collections import defaultdict

import chronique_hex as CH
import meteo_hex as MH
import combats_hex as CB
import evenements_hex as EH  # NOUVEAU v1.11

# ===========================================================================
# 1) PARAMÈTRES D'ÉQUILIBRE (v1.8 - Stabilité garantie)
# ===========================================================================
PARAMS_EQUILIBRE = {
    "prob_evenement_region": 0.40,          # 40%
    "prob_evenement_paix": 0.25,            # 25% (fréquent pour casser les spirales)
    "prob_evenement_guerre_global": 0.15,   # 15%
    "prob_crise_globale": 0.08,             # 8%
    "derive_tension_par_an": -0.01,         # NOUVEAU : tendance naturelle à l'apaisement
    "derive_moral_par_an": +0.01,           # NOUVEAU : récupération naturelle
    "seuil_guerre": 0.75,                   # ↑ 0.75 (difficile à atteindre)
    "seuil_paix": 0.50,                     # ↑ 0.50 (facile à atteindre quand la tension baisse)
    "seuil_reconciliation": 0.40,           # Rivalité → neutre
    "fatigue_guerre_moral": -0.02,          # ↓ -0.02 (modéré)
    "fatigue_guerre_tension": -0.05,        # 🔄 INVERSÉ : la fatigue de guerre RÉDUIT la tension !
    "tension_initiale_rivalite": +0.05,     # ↓ +0.05 (très modéré)
    "taux_rivalites": 0.05,                 # 5% des paires
}

# ===========================================================================
# 2) ÉVÉNEMENTS PAR CONTEXTE (Impacts réduits v1.8)
# ===========================================================================
EVENEMENTS_PAR_CONTEXTE = {
    "zone_guerre": {
        "noms": [
            "Bataille sanglante", "Siège de forteresse", "Embuscade meurtrière",
            "Retraite stratégique", "Charge de cavalerie", "Assaut nocturne",
            "Trahison sur le champ de bataille", "Victoire éclatante", "Défaite humiliante"
        ],
        "impacts": {
            "population": -0.05,
            "moral": -0.05,
            "richesse": -0.05,
            "tension": +0.05,  # ↓ (était +0.12)
        },
        "narration": [
            "Les armées s'affrontent dans un bain de sang",
            "Les civils fuient devant l'avancée des troupes",
            "Les champs sont brûlés, les villages pillés",
        ],
    },
    "frontiere": {
        "noms": [
            "Incursion de bandits", "Contrebande découverte", "Espion capturé",
            "Désertion massive", "Patrouille disparue", "Tension diplomatique",
            "Réfugiés affluant", "Fortification renforcée", "Raid nocturne"
        ],
        "impacts": {
            "population": -0.02,
            "moral": -0.02,
            "richesse": -0.02,
            "tension": +0.03,  # ↓ (était +0.08)
        },
        "narration": [
            "Les gardes-frontières signalent une activité suspecte",
            "Des rumeurs de guerre enflent dans les tavernes",
            "Les marchands évitent désormais cette route",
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
            "moral": -0.01,
            "richesse": +0.02,
            "tension": +0.02,  # ↓ (était +0.05)
        },
        "narration": [
            "Les voyageurs se plaignent des taxes exorbitantes",
            "Un garde corrompu est découvert et exécuté",
            "La route devient dangereuse la nuit",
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
            "richesse": +0.03,
            "tension": -0.03,  # ↓ (était -0.02)
        },
        "narration": [
            "La cour est en émoi suite à cette nouvelle",
            "Les nobles se rassemblent pour le grand tournoi",
            "Le roi annonce une réforme majeure",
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
            "richesse": +0.02,
            "tension": -0.02,
        },
        "narration": [
            "Les paysans célèbrent une récolte exceptionnelle",
            "Une maladie mystérieuse frappe le bétail",
            "Des mineurs découvrent un filon d'argent",
        ],
    },
}

# ===========================================================================
# 3) ÉVÉNEMENTS DE DÉTENTE (Puissants pour casser les spirales)
# ===========================================================================
EVENEMENTS_DETENTE = {
    "noms": [
        "Traité de paix", "Alliance renouvelée", "Festival de la moisson",
        "Mariage diplomatique", "Amnistie générale", "Réduction des taxes",
        "Tournoi de la paix", "Pèlerinage de réconciliation"
    ],
    "impacts": {
        "population": +0.02,
        "moral": +0.10,
        "richesse": +0.05,
        "tension": -0.15,  # ↓↓↓ Forte réduction de tension
    },
    "narration": [
        "Les peuples célèbrent la fin des hostilités",
        "Les marchands rouvrent les routes commerciales",
        "Les bardes chantent la réconciliation",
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
        "population": -0.05,
        "moral": -0.08,
        "richesse": -0.05,
        "tension": +0.08,  # ↓ (était +0.12)
    },
    "narration": [
        "Le fléau s'abat sur le royaume sans distinction",
        "Les greniers sont vides, le peuple affamé",
        "La mort rôde dans chaque chaumière",
    ],
}

# ===========================================================================
# 5) CONSTRUCTION DU MONDE HEX
# ===========================================================================
def _generer_nom_region_derive(nom_base, suffixe_num, rng):
    suffixes_geo = ["Nord", "Sud", "Est", "Ouest", "Centre",
                    "Haute", "Basse", "Grande", "Petite", "Vieille",
                    "Neuve", "Fort", "Val", "Mont", "Bois"]
    suffixe = suffixes_geo[suffixe_num % len(suffixes_geo)]
    return f"{nom_base}-{suffixe}"

def construire_monde_hex(pol_tactique, fiches_heraldique, seed=42, grid_tactique=None):
    rng = random.Random(seed)
    params = PARAMS_EQUILIBRE
    
    regions = {}
    fiches_royaumes = fiches_heraldique.get("royaumes", [])
    fiches_duches = fiches_heraldique.get("duches", [])
    fiches_baronnies = fiches_heraldique.get("baronnies", [])
    
    noms_heraldiques = []
    for fiche in fiches_royaumes: noms_heraldiques.append(fiche.get("nom", ""))
    for fiche in fiches_duches: noms_heraldiques.append(fiche.get("nom", ""))
    for fiche in fiches_baronnies: noms_heraldiques.append(fiche.get("nom", ""))
    
    for i, region in enumerate(pol_tactique.get("regions", [])):
        rid = region["id"]
        
        if i < len(noms_heraldiques) and noms_heraldiques[i]:
            nom = noms_heraldiques[i]
        else:
            base_idx = i % max(1, len(noms_heraldiques))
            if noms_heraldiques and noms_heraldiques[base_idx]:
                nom = _generer_nom_region_derive(noms_heraldiques[base_idx], i // max(1, len(noms_heraldiques)), rng)
            else:
                nom = f"Région {rid+1}"
        
        if i < len(fiches_royaumes): fiche = fiches_royaumes[i]
        elif i < len(fiches_royaumes) + len(fiches_duches): fiche = fiches_duches[i - len(fiches_royaumes)]
        elif i < len(noms_heraldiques): fiche = fiches_baronnies[i - len(fiches_royaumes) - len(fiches_duches)]
        else: fiche = fiches_royaumes[i % len(fiches_royaumes)] if fiches_royaumes else None
        
        regions[rid] = {
            "id": rid, "nom": nom, "capital": region.get("capital"),
            "parent_id": region.get("parent_id"),
            "population": rng.randint(1000, 10000),
            "moral": 0.70 + rng.uniform(-0.05, 0.05),
            "richesse": rng.randint(100, 1000),
            "tension": 0.15 + rng.uniform(-0.05, 0.05),
            "evenements": [],
            "blason": fiche.get("blason", {}) if fiche else {},
            "devise": fiche.get("devise", "") if fiche else "",
        }
    
    relations = {}
    nb_regions = len(regions)
    region_ids = list(regions.keys())
    nb_paires = nb_regions * (nb_regions - 1) // 2
    nb_rivalites_ciblees = max(1, int(nb_paires * params["taux_rivalites"]))
    
    rivalites = set()
    tentatives = 0
    while len(rivalites) < nb_rivalites_ciblees and tentatives < nb_paires * 3:
        r1, r2 = rng.choice(region_ids), rng.choice(region_ids)
        if r1 != r2: rivalites.add((min(r1, r2), max(r1, r2)))
        tentatives += 1
    
    rivalites_par_region = defaultdict(int)
    for r1, r2 in rivalites:
        rivalites_par_region[r1] += 1
        rivalites_par_region[r2] += 1
    
    for r1 in regions:
        for r2 in regions:
            if r1 < r2:
                pair = (r1, r2)
                if pair in rivalites: relations[pair] = {"type": "rivalite", "force": 0.50}
                elif regions[r1]["parent_id"] == regions[r2]["parent_id"]: relations[pair] = {"type": "alliance", "force": 0.80}
                else: relations[pair] = {"type": "neutre", "force": 0.50}
    
    for rid in regions:
        nb_riv = rivalites_par_region.get(rid, 0)
        bonus_tension = min(nb_riv * params["tension_initiale_rivalite"], 0.10)
        regions[rid]["tension"] = min(1.0, regions[rid]["tension"] + bonus_tension)
    
    return {
        "regions": regions, 
        "relations": relations,
        "rivalites": [list(r) for r in rivalites],
        "annee": 0, 
        "mois_ecoule": 0,
        "meteo_courante": None,
        "grid_tactique": grid_tactique,
        "pol_tactique": pol_tactique,
        "evenements_globaux": [], 
        "chaines_actives": {},  # NOUVEAU v1.11
        "chronique": [], 
        "seed": seed,
    }

# ===========================================================================
# 6) GÉNÉRATION D'ÉVÉNEMENTS
# ===========================================================================
def generer_evenements_hex(monde, P, annee, seed, style_narratif="annales_royales"):
    rng = random.Random(seed + annee * 1000)
    evenements = []
    params = PARAMS_EQUILIBRE
    
    for rid, region in monde["regions"].items():
        contexte_dominant = _get_contexte_dominant(P, rid)
        if rng.random() < params["prob_evenement_region"]:
            catalogue = EVENEMENTS_PAR_CONTEXTE.get(contexte_dominant, EVENEMENTS_PAR_CONTEXTE["interieur_royaume"])
            nom = rng.choice(catalogue["noms"])
            narration = rng.choice(catalogue["narration"])
            impacts = catalogue["impacts"]
            
            region["population"] = max(100, int(region["population"] * (1 + impacts["population"])))
            region["moral"] = max(0.0, min(1.0, region["moral"] + impacts["moral"]))
            region["richesse"] = max(0, int(region["richesse"] * (1 + impacts["richesse"])))
            region["tension"] = max(0.0, min(1.0, region["tension"] + impacts["tension"]))
            
            evenement = {
                "annee": annee, "region_id": rid, "region_nom": region["nom"],
                "contexte": contexte_dominant, "nom": nom, "narration": narration, "impacts": impacts,
            }
            evenement["texte_narratif"] = CH.generer_entree_chronique(evenement, style=style_narratif, seed=seed)
            evenements.append(evenement)
            region["evenements"].append(evenement)
    
    war_frontiers = P.get("war_frontiers", set())
    if war_frontiers and rng.random() < params["prob_evenement_guerre_global"]:
        r1, r2 = rng.choice(list(war_frontiers))
        if r1 in monde["regions"] and r2 in monde["regions"]:
            nom = rng.choice(EVENEMENTS_PAR_CONTEXTE["zone_guerre"]["noms"])
            narration = rng.choice(EVENEMENTS_PAR_CONTEXTE["zone_guerre"]["narration"])
            evenement_global = {
                "annee": annee, "type": "global", "regions": (r1, r2),
                "nom": f"Guerre entre {monde['regions'][r1]['nom']} et {monde['regions'][r2]['nom']}",
                "narration": narration,
            }
            evenement_global["texte_narratif"] = CH.generer_recit_bataille(monde['regions'][r1]['nom'], monde['regions'][r2]['nom'], annee, seed=seed)
            evenements.append(evenement_global)
            monde["evenements_globaux"].append(evenement_global)
    
    return evenements

def _get_contexte_dominant(P, region_id):
    realm = P["realm"]
    h, w = len(realm), len(realm[0]) if len(realm) > 0 else 0
    contextes_count = defaultdict(int)
    for y in range(h):
        for x in range(w):
            if realm[y][x] == region_id:
                try:
                    from rencontres_dyn_hex import get_contexte_hex
                    ctx = get_contexte_hex(P, x, y)
                    contextes_count[ctx["contexte_type"]] += 1
                except Exception: pass
    return max(contextes_count, key=contextes_count.get) if contextes_count else "interieur_royaume"

# ===========================================================================
# 7) PAS D'ANNÉE (v1.11 : Intégration Météo + Combats + Événements MJ)
# ===========================================================================
def pas_annee_hex(monde, P, annee, seed, style_narratif="annales_royales"):
    rng = random.Random(seed + annee * 7777)
    params = PARAMS_EQUILIBRE
    
    # 1. Crise globale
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
            "annee": annee, "type": "global_crise", "nom": nom_crise, "narration": narration_crise,
            "texte_narratif": f"En l'An {annee}, une {nom_crise} s'abattit sur le royaume. {narration_crise}",
        }
        monde["evenements_globaux"].append(crise_globale)
    
    # 2. Événements normaux
    evenements = generer_evenements_hex(monde, P, annee, seed, style_narratif)
    if crise_globale: evenements.append(crise_globale)
    
    # 3. Événement de paix (25% de chance)
    if rng.random() < params["prob_evenement_paix"]:
        nom_detente = rng.choice(EVENEMENTS_DETENTE["noms"])
        narration_detente = rng.choice(EVENEMENTS_DETENTE["narration"])
        impacts_detente = EVENEMENTS_DETENTE["impacts"]
        
        for rid, region in monde["regions"].items():
            region["population"] = max(100, int(region["population"] * (1 + impacts_detente["population"])))
            region["moral"] = min(1.0, region["moral"] + impacts_detente["moral"])
            region["richesse"] = max(0, int(region["richesse"] * (1 + impacts_detente["richesse"])))
            region["tension"] = max(0.0, region["tension"] + impacts_detente["tension"])
        
        guerres_converties, rivalites_converties = 0, 0
        for (r1, r2), relation in list(monde["relations"].items()):
            if relation["type"] == "guerre" and rng.random() < 0.40:
                relation["type"] = "paix"
                relation["force"] = 0.70
                guerres_converties += 1
            elif relation["type"] == "rivalite" and rng.random() < 0.20:
                relation["type"] = "neutre"
                relation["force"] = 0.50
                rivalites_converties += 1
        
        evenement_paix = {
            "annee": annee, "type": "global_paix", "nom": nom_detente, "narration": narration_detente,
            "guerres_converties": guerres_converties, "rivalites_converties": rivalites_converties,
            "texte_narratif": f"En l'An {annee}, {nom_detente} apaisa les esprits dans tout le royaume. {narration_detente}",
        }
        evenements.append(evenement_paix)
        monde["evenements_globaux"].append(evenement_paix)
    
    # 4. Dérive naturelle (v1.8 : vers la paix)
    for rid, region in monde["regions"].items():
        region["tension"] = max(0.0, region["tension"] + params["derive_tension_par_an"])
        region["moral"] = min(1.0, region["moral"] + params["derive_moral_par_an"])
    
    # 5. Application de la météo mensuelle (v1.9)
    grid_tactique = monde.get("grid_tactique")
    pol_tactique = monde.get("pol_tactique")
    if grid_tactique and pol_tactique:
        mois_debut = (annee - 1) * 12
        for mois_annee in range(12):
            mois_total = mois_debut + mois_annee
            try:
                meteo_continent = MH.generer_meteo_continent(
                    grid_tactique, pol_tactique, mois_total, seed + mois_total
                )
                MH.appliquer_impacts_meteo(monde, meteo_continent, mois_total)
                
                # Sauvegarder l'état météo de la fin d'année
                if mois_annee == 11:
                    monde["meteo_courante"] = meteo_continent
                    monde["mois_ecoule"] = mois_total
            except Exception as e:
                print(f"[WARN] Météo mois {mois_total} échoué : {e}")
    
    # 6. NOUVEAU v1.10 : Batailles automatiques entre régions en guerre
    try:
        batailles_annee = CB.generer_batailles_automatiques(monde, annee, seed)
        if batailles_annee:
            for bataille in batailles_annee:
                # Créer un événement global pour la chronique
                recit = CB.generer_recit_bataille_narratif(bataille, style=style_narratif)
                evenement_bataille = {
                    "annee": annee,
                    "type": "global_bataille",
                    "regions": (bataille["region_att_id"], bataille["region_def_id"]),
                    "nom": bataille["type_nom"],
                    "narration": recit,
                    "texte_narratif": recit,
                    "bataille_id": bataille["id"],
                }
                evenements.append(evenement_bataille)
                monde["evenements_globaux"].append(evenement_bataille)
            
            print(f"[combats] Année {annee} : {len(batailles_annee)} bataille(s) automatique(s)")
    except Exception as e:
        print(f"[WARN] Batailles automatiques échoué : {e}")
    
    # 7. NOUVEAU v1.10 : Mise à jour des occupations temporaires
    try:
        occupations_terminees = CB.mettre_a_jour_occupations(monde, annee)
        if occupations_terminees:
            print(f"[combats] Année {annee} : {len(occupations_terminees)} occupation(s) terminée(s)")
    except Exception as e:
        print(f"[WARN] Mise à jour occupations échoué : {e}")

    # 8. NOUVEAU v1.11 : Événement MJ automatique
    try:
        evt_mj = EH.declencher_evenement_automatique(monde, annee, seed)
        if evt_mj and "erreur" not in evt_mj:
            EH.appliquer_consequences_evenement(evt_mj, monde)
            
            # Créer un événement global pour la chronique
            recit = EH.generer_recit_evenement(evt_mj, style=style_narratif)
            evenement_mj = {
                "annee": annee,
                "type": f"mj_{evt_mj['categorie']}",
                "regions": (evt_mj["region_id"],),
                "nom": evt_mj["description"],
                "narration": recit,
                "texte_narratif": recit,
                "evenement_id": evt_mj["id"],
            }
            evenements.append(evenement_mj)
            monde["evenements_globaux"].append(evenement_mj)
            
            print(f"[evenements] Année {annee} : {evt_mj['icon']} {evt_mj['description']}")
    except Exception as e:
        print(f"[WARN] Événement MJ échoué : {e}")
    
    # 9. Fatigue de guerre (v1.8 : RÉDUIT la tension pour permettre la paix)
    for (r1, r2), relation in monde["relations"].items():
        if relation["type"] == "guerre":
            for rid in (r1, r2):
                if rid in monde["regions"]:
                    monde["regions"][rid]["moral"] = max(0.0, monde["regions"][rid]["moral"] + params["fatigue_guerre_moral"])
                    monde["regions"][rid]["tension"] = max(0.0, monde["regions"][rid]["tension"] + params["fatigue_guerre_tension"])
    
    # 10. Mise à jour des relations
    for (r1, r2), relation in monde["relations"].items():
        if r1 in monde["regions"] and r2 in monde["regions"]:
            tension_moyenne = (monde["regions"][r1]["tension"] + monde["regions"][r2]["tension"]) / 2
            
            if tension_moyenne > params["seuil_guerre"] and relation["type"] not in ("guerre",):
                relation["type"] = "guerre"
                relation["force"] = tension_moyenne
            elif tension_moyenne < params["seuil_paix"] and relation["type"] == "guerre":
                relation["type"] = "paix"
                relation["force"] = 1.0 - tension_moyenne
            elif tension_moyenne < params["seuil_reconciliation"] and relation["type"] == "rivalite":
                relation["type"] = "neutre"
                relation["force"] = 0.50
    
    if evenements:
        monde["chronique"].append({"annee": annee, "evenements": evenements, "resume": _generer_resume_annee(evenements)})
    monde["annee"] = annee
    return evenements

def _generer_resume_annee(evenements):
    if not evenements: return "Une année paisible sans événement majeur."
    nb_guerre = sum(1 for e in evenements if e.get("contexte") == "zone_guerre" or e.get("type") == "global")
    nb_frontiere = sum(1 for e in evenements if e.get("contexte") == "frontiere")
    nb_interieur = sum(1 for e in evenements if e.get("contexte") == "interieur_royaume")
    nb_peage = sum(1 for e in evenements if e.get("contexte") == "peage")
    nb_capitale = sum(1 for e in evenements if e.get("contexte") == "capitale_proche")
    nb_paix = sum(1 for e in evenements if e.get("type") == "global_paix")
    nb_crise = sum(1 for e in evenements if e.get("type") == "global_crise")
    
    phrases = []
    if nb_crise > 0: phrases.append(f"{nb_crise} crise(s) majeure(s) ont frappé le royaume")
    if nb_paix > 0: phrases.append(f"{nb_paix} événement(s) de paix ont apaisé le royaume")
    if nb_guerre > 0: phrases.append(f"{nb_guerre} bataille(s) ont secoué le royaume")
    if nb_frontiere > 0: phrases.append(f"{nb_frontiere} incident(s) frontalier(s) ont été rapportés")
    if nb_peage > 0: phrases.append(f"{nb_peage} problème(s) de péage ont été signalés")
    if nb_capitale > 0: phrases.append(f"{nb_capitale} événement(s) ont marqué la capitale")
    if nb_interieur > 0: phrases.append(f"{nb_interieur} événement(s) ont marqué les campagnes")
    return ". ".join(phrases) + "." if phrases else "Année calme."

# ===========================================================================
# 8) CHRONIQUES ET UTILITAIRES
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

def generer_chronique_regionale(monde, region_id, style="annales_royales", seed=42):
    if region_id not in monde["regions"]: return ""
    return CH.generer_chronique_region(monde["regions"][region_id]["nom"], monde["regions"][region_id].get("evenements", []), style=style, seed=seed)

def generer_chronique_royaume(monde, royaume_nom, regions_ids, style="annales_royales", seed=42):
    regions_evenements = {monde["regions"][rid]["nom"]: monde["regions"][rid].get("evenements", []) for rid in regions_ids if rid in monde["regions"]}
    return CH.generer_chronique_reyaume(royaume_nom, regions_evenements, style=style, seed=seed)

def generer_chronique_continent(monde, continent_nom, royaumes, style="annales_royales", seed=42):
    royaumes_evenements = {}
    for royaume_nom, regions_ids in royaumes.items():
        royaumes_evenements[royaume_nom] = {monde["regions"][rid]["nom"]: monde["regions"][rid].get("evenements", []) for rid in regions_ids if rid in monde["regions"]}
    return CH.generer_chronique_continent(continent_nom, royaumes_evenements, style=style, seed=seed)

def get_rivalites(monde):
    return [(r1, r2, monde["regions"][r1]["nom"], monde["regions"][r2]["nom"]) for (r1, r2), rel in monde["relations"].items() if rel["type"] == "rivalite"]

def get_regions_en_guerre(monde):
    return [(r1, r2, monde["regions"][r1]["nom"], monde["regions"][r2]["nom"]) for (r1, r2), rel in monde["relations"].items() if rel["type"] == "guerre"]

def get_alliances(monde):
    """Retourne la liste des alliances."""
    alliances = []
    for (r1, r2), rel in monde["relations"].items():
        if rel["type"] == "alliance":
            alliances.append((r1, r2, 
                             monde["regions"][r1]["nom"], 
                             monde["regions"][r2]["nom"]))
    return alliances

def get_statistiques_monde(monde):
    regions = monde["regions"]
    return {
        "annee": monde["annee"], "nb_regions": len(regions),
        "population_totale": sum(r["population"] for r in regions.values()),
        "moral_moyen": sum(r["moral"] for r in regions.values()) / len(regions) if regions else 0,
        "richesse_totale": sum(r["richesse"] for r in regions.values()),
        "tension_moyenne": sum(r["tension"] for r in regions.values()) / len(regions) if regions else 0,
        "nb_guerres": sum(1 for rel in monde["relations"].values() if rel["type"] == "guerre"),
        "nb_alliances": sum(1 for rel in monde["relations"].values() if rel["type"] == "alliance"),
        "nb_paix": sum(1 for rel in monde["relations"].values() if rel["type"] == "paix"),
        "nb_rivalites": sum(1 for rel in monde["relations"].values() if rel["type"] == "rivalite"),
        "nb_neutres": sum(1 for rel in monde["relations"].values() if rel["type"] == "neutre"),
        "nb_evenements": sum(len(r["evenements"]) for r in regions.values()),
    }

def monde_to_dict(monde):
    return {
        "regions": {str(rid): {**r, "capital": list(r["capital"]) if r["capital"] else None, 
                  "evenements": [{k: e.get(k) for k in ["annee", "region_id", "region_nom", "contexte", "type", "nom", "narration", "texte_narratif"]} for e in r["evenements"]]} for rid, r in monde["regions"].items()},
        "relations": {f"{r1},{r2}": {"type": rel["type"], "force": rel["force"]} for (r1, r2), rel in monde["relations"].items()},
        "rivalites": monde.get("rivalites", []), 
        "annee": monde["annee"],
        "mois_ecoule": monde.get("mois_ecoule", 0),
        "batailles": monde.get("batailles", []),
        "chaines_actives": monde.get("chaines_actives", {}),  # NOUVEAU v1.11
        "evenements_globaux": [{**e, "regions": list(e["regions"]) if "regions" in e else []} for e in monde["evenements_globaux"]],
        "chronique": monde["chronique"], 
        "seed": monde.get("seed", 42),
    }

def sauvegarder_monde(monde, path):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    json.dump(monde_to_dict(monde), open(path, "w"), indent=2, ensure_ascii=False)
    return path

def charger_monde(path):
    if not Path(path).exists(): return None
    data = json.load(open(path))
    regions = {int(rid): {**r, "capital": tuple(r["capital"]) if r["capital"] else None} for rid, r in data["regions"].items()}
    relations = {(int(r1), int(r2)): rel for cle, rel in data["relations"].items() for r1, r2 in [cle.split(",")]}
    evenements_globaux = [{**e, "regions": tuple(e["regions"])} for e in data.get("evenements_globaux", [])]
    
    return {
        "regions": regions, 
        "relations": relations, 
        "rivalites": [tuple(r) for r in data.get("rivalites", [])],
        "annee": data["annee"], 
        "mois_ecoule": data.get("mois_ecoule", 0),
        "batailles": data.get("batailles", []),
        "chaines_actives": data.get("chaines_actives", {}),  # NOUVEAU v1.11
        "meteo_courante": None,                      
        "grid_tactique": None,                       
        "pol_tactique": None,                        
        "evenements_globaux": evenements_globaux, 
        "chronique": data["chronique"], 
        "seed": data.get("seed", 42)
    }

def generer_chronique_textuelle(monde, max_evenements_par_annee=5):
    """
    Génère une chronique textuelle lisible du monde.
    CORRECTIF : évite les backslashes dans les f-strings (interdit en Python)
    """
    emojis_contexte = {
        "zone_guerre": "⚔️", "frontiere": "🗺️", "peage": "🛂",
        "capitale_proche": "👑", "interieur_royaume": "🏡",
    }
    
    lignes = []
    lignes.append("=" * 70)
    lignes.append(f"CHRONIQUE DU MONDE — Année {monde['annee']}")
    lignes.append("=" * 70)
    lignes.append("")
    
    for entree in monde["chronique"]:
        lignes.append(f"📆 ANNÉE {entree['annee']}")
        lignes.append("-" * 70)
        lignes.append(f"   Résumé : {entree['resume']}")
        lignes.append("")
        
        evenements_locaux = [e for e in entree["evenements"] 
                            if e.get("type") not in ("global", "global_paix", "global_crise", "mj_crise", "mj_opportunite", "mj_mystere", "mj_social", "mj_naturel", "mj_magique")]
        evenements_globaux = [e for e in entree["evenements"] 
                             if e.get("type") in ("global", "global_paix", "global_crise", "mj_crise", "mj_opportunite", "mj_mystere", "mj_social", "mj_naturel", "mj_magique")]
        
        # Événements globaux (crises, paix, guerres, événements MJ)
        for evt in evenements_globaux[:3]:
            type_evt = evt.get("type", "")
            if type_evt == "global_paix":
                emoji = "🕊️"
            elif type_evt == "global_crise" or type_evt == "mj_crise":
                emoji = "💀"
            elif type_evt.startswith("mj_"):
                emoji = "🎲"
            else:
                emoji = "⚔️"
            
            texte = evt.get("texte_narratif")
            if texte:
                lignes.append(f"   {emoji} {texte}")
            else:
                lignes.append(f"   {emoji} {evt.get('nom', 'Événement')}")
                lignes.append(f"      {evt.get('narration', '')}")
        
        if evenements_globaux:
            lignes.append("")
        
        # Événements régionaux
        if evenements_locaux:
            lignes.append("   📍 Événements régionaux :")
            for evt in evenements_locaux[:max_evenements_par_annee]:
                contexte = evt.get("contexte", "")
                emoji = emojis_contexte.get(contexte, "📍")
                
                # CORRECTIF : extraire le texte dans une variable locale
                texte = evt.get("texte_narratif")
                if texte:
                    lignes.append(f"      {emoji} {texte}")
                else:
                    region_nom = evt.get("region_nom", "?")
                    evt_nom = evt.get("nom", "?")
                    narration = evt.get("narration", "")
                    lignes.append(f"      {emoji} {region_nom} : {evt_nom}")
                    lignes.append(f"         {narration}")
            
            if len(evenements_locaux) > max_evenements_par_annee:
                reste = len(evenements_locaux) - max_evenements_par_annee
                lignes.append(f"      ... et {reste} autre(s) événement(s)")
            lignes.append("")
    
    # Statistiques finales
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

if __name__ == "__main__":
    import argparse, sys
    ap = argparse.ArgumentParser(description="Dynamique hexagonale fractale (v1.11)")
    ap.add_argument("--test", action="store_true")
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--annees", type=int, default=10)
    a = ap.parse_args()
    if a.test:
        print("Test de dynamique hexagonale fractale (v1.11 — Stabilité + Météo + Combats + Événements MJ)")
        print("=" * 70)
        print(f"Paramètres : tension_initiale_rivalite={PARAMS_EQUILIBRE['tension_initiale_rivalite']}, derive_tension={PARAMS_EQUILIBRE['derive_tension_par_an']}, fatigue_guerre_tension={PARAMS_EQUILIBRE['fatigue_guerre_tension']}")
        
        # Mock minimal pour test autonome
        w, h = 20, 20
        pol_tactique = {"realm": [[0]*w for _ in range(h)], "caps": [(3,3), (16,3), (3,16), (16,16)],
                        "regions": [{"id": i, "nom": f"Région {i}"} for i in range(4)]}
        for y in range(h):
            for x in range(w):
                pol_tactique["realm"][y][x] = 0 if x < 10 and y < 10 else 1 if x >= 10 and y < 10 else 2 if x < 10 else 3
        
        fiches_heraldique = {"royaumes": [{"nom": "Cendrelune"}, {"nom": "Nordchamp"}, {"nom": "Valbois"}, {"nom": "Zéphir"}]}
        
        from rencontres_dyn_hex import precompute_hex
        grid_hex = [[({"id": "H001", "fam": "PL", "nom": "plaine"}, 0, (("PL", None),) * 6)] * w for _ in range(h)]
        P = precompute_hex(grid_hex, pol_tactique, seed=a.seed)
        
        # v1.9/v1.10/v1.11 : passage de grid_hex pour la météo, les combats et les événements
        monde = construire_monde_hex(pol_tactique, fiches_heraldique, seed=a.seed, grid_tactique=grid_hex)
        print(f"\n✅ Monde construit : {len(monde['regions'])} régions, {len(get_rivalites(monde))} rivalités")
        
        chronique_hex(monde, annees=a.annees, seed=a.seed, P=P)
        
        stats = get_statistiques_monde(monde)
        nb_relations = len(monde["relations"])
        pct_guerres = stats['nb_guerres'] * 100 / nb_relations if nb_relations > 0 else 0
        
        print(f"\n📊 ÉQUILIBRE FINAL (v1.11)")
        print(f"   Guerres : {stats['nb_guerres']} ({pct_guerres:.1f}%) | Rivalités : {stats['nb_rivalites']} | Paix : {stats['nb_paix']}")
        print(f"   Moral : {stats['moral_moyen']*100:.0f}% | Tension : {stats['tension_moyenne']*100:.0f}%")
        print(f"   Mois écoulés : {monde.get('mois_ecoule', 0)}")
        print(f"   Batailles enregistrées : {len(monde.get('batailles', []))}")
        print(f"   Chaînes actives : {len(monde.get('chaines_actives', {}))}")
        
        if 5 <= pct_guerres <= 15 and 55 <= stats['moral_moyen']*100 <= 80 and 15 <= stats['tension_moyenne']*100 <= 35:
            print("   ✅ ÉQUILIBRE PARFAIT ATTEINT")
        else:
            print("   ⚠️  Équilibre à ajuster")
            
        sys.exit(0)
