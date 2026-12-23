#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
DYNAMIQUE HEXAGONALE FRACTALE (v1.1)
=====================================
Simule l'évolution d'un monde hexagonal année par année avec narration intégrée.

Architecture :
  - construire_monde_hex() : initialise le monde avec régions, relations, stats
  - pas_annee_hex() : simule une année d'évolution
  - generer_evenements_hex() : événements contextuels + textes narratifs
  - chronique_hex() : génère une chronique narrative sur N années
  - generer_chronique_regionale() : chronique d'une région (style libre)
  - generer_chronique_royaume() : chronique d'un royaume
  - generer_chronique_continent() : chronique d'un continent
  - relations_hex() : gère les relations entre régions (alliances, tensions)
  - sauvegarder_monde() / charger_monde() : persistance JSON

Intégration avec chronique_hex.py (v1.0) :
  - Chaque événement génère automatiquement un texte narratif
  - 4 styles disponibles : annales_royales, journal_paysan, chant_barde, lettre_marchand
  - Les chroniques hiérarchiques utilisent les fiches héraldiques
  - Seed déterministe pour reproductibilité

CORRECTIF v1.1 :
  * Chaque événement contient maintenant un champ "texte_narratif"
  * Nouvelles fonctions : generer_chronique_regionale/royaume/continent
  * generer_chronique_textuelle() utilise les textes narratifs
  * Sauvegarde des textes dans le JSON
"""
import random
import json
from pathlib import Path
from collections import defaultdict

# Import du module de narration
import chronique_hex as CH

# ===========================================================================
# 1) ÉVÉNEMENTS PAR CONTEXTE POLITIQUE
# ===========================================================================
EVENEMENTS_PAR_CONTEXTE = {
    "zone_guerre": {
        "noms": [
            "Bataille sanglante", "Siège de forteresse", "Embuscade meurtrière",
            "Retraite stratégique", "Charge de cavalerie", "Bombardement d'artillerie",
            "Assaut nocturne", "Trahison sur le champ de bataille",
            "Massacre de civils", "Victoire éclatante", "Défaite humiliante"
        ],
        "impacts": {
            "population": -0.15,
            "moral": -0.20,
            "richesse": -0.10,
            "tension": +0.25,
        },
        "narration": [
            "Les armées s'affrontent dans un bain de sang",
            "Les civils fuient devant l'avancée des troupes",
            "Les champs sont brûlés, les villages pillés",
            "Les blessés s'entassent dans les hôpitaux de fortune",
            "Les mercenaires se battent pour le plus offrant",
        ],
    },
    "frontiere": {
        "noms": [
            "Incursion de bandits", "Contrebande découverte", "Espion capturé",
            "Désertion massive", "Patrouille disparue", "Tension diplomatique",
            "Réfugiés affluant", "Fortification renforcée", "Raid nocturne"
        ],
        "impacts": {
            "population": -0.05,
            "moral": -0.10,
            "richesse": -0.05,
            "tension": +0.15,
        },
        "narration": [
            "Les gardes-frontières signalent une activité suspecte",
            "Des rumeurs de guerre enflent dans les tavernes",
            "Les marchands évitent désormais cette route",
            "Les paysans construisent des palissades",
            "Des espions étrangers ont été aperçus",
        ],
    },
    "peage": {
        "noms": [
            "Taxe augmentée", "Corruption révélée", "Attaque de brigands",
            "Marchand assassiné", "Document volé", "Révolte des péagers",
            "Nouveau collecteur nommé", "Contrebande de luxe", "Embouteillage"
        ],
        "impacts": {
            "population": 0.00,
            "moral": -0.05,
            "richesse": +0.05,
            "tension": +0.10,
        },
        "narration": [
            "Les voyageurs se plaignent des taxes exorbitantes",
            "Un garde corrompu est découvert et exécuté",
            "La route devient dangereuse la nuit",
            "Les marchands organisent un boycott",
            "Les caravanes s'accumulent aux portes",
        ],
    },
    "capitale_proche": {
        "noms": [
            "Tournoi royal", "Complot découvert", "Ambassade reçue",
            "Fête nationale", "Assassinat politique", "Mariage royal",
            "Réforme fiscale", "Construction monumentale", "Procès retentissant"
        ],
        "impacts": {
            "population": +0.05,
            "moral": +0.10,
            "richesse": +0.10,
            "tension": -0.05,
        },
        "narration": [
            "La cour est en émoi suite à cette nouvelle",
            "Les nobles se rassemblent pour le grand tournoi",
            "Le roi annonce une réforme majeure",
            "Les espions étrangers multiplient leurs activités",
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
            "moral": +0.05,
            "richesse": +0.05,
            "tension": -0.02,
        },
        "narration": [
            "Les paysans célèbrent une récolte exceptionnelle",
            "Une maladie mystérieuse frappe le bétail",
            "Des mineurs découvrent un filon d'argent",
            "Les anciens racontent des légendes oubliées",
            "Un nouveau temple est inauguré",
        ],
    },
}

# ===========================================================================
# 2) CONSTRUCTION DU MONDE HEX
# ===========================================================================
def construire_monde_hex(pol_tactique, fiches_heraldique, seed=42):
    """
    Construit la structure monde à partir de la politique tactique et des fiches héraldiques.
    """
    rng = random.Random(seed)
    
    # 1. Initialiser les régions avec leurs stats
    regions = {}
    fiches_royaumes = fiches_heraldique.get("royaumes", [])
    
    for i, region in enumerate(pol_tactique.get("regions", [])):
        rid = region["id"]
        
        # Trouver la fiche héraldique correspondante
        fiche = fiches_royaumes[i % len(fiches_royaumes)] if fiches_royaumes else None
        nom = fiche.get("nom", f"Région {rid+1}") if fiche else f"Région {rid+1}"
        
        regions[rid] = {
            "id": rid,
            "nom": nom,
            "capital": region.get("capital"),
            "parent_id": region.get("parent_id"),
            "population": rng.randint(1000, 10000),
            "moral": 0.70 + rng.uniform(-0.10, 0.10),
            "richesse": rng.randint(100, 1000),
            "tension": 0.10 + rng.uniform(-0.05, 0.05),
            "evenements": [],
            "blason": fiche.get("blason", {}) if fiche else {},
            "devise": fiche.get("devise", "") if fiche else "",
        }
    
    # 2. Calculer les relations entre régions
    relations = {}
    for r1 in regions:
        for r2 in regions:
            if r1 < r2:
                if regions[r1]["parent_id"] == regions[r2]["parent_id"]:
                    relations[(r1, r2)] = {"type": "alliance", "force": 0.80}
                else:
                    relations[(r1, r2)] = {"type": "neutre", "force": 0.50}
    
    # 3. Structure monde
    monde = {
        "regions": regions,
        "relations": relations,
        "annee": 0,
        "evenements_globaux": [],
        "chronique": [],
        "seed": seed,
    }
    
    return monde

# ===========================================================================
# 3) GÉNÉRATION D'ÉVÉNEMENTS (v1.1 : avec texte narratif)
# ===========================================================================
def generer_evenements_hex(monde, P, annee, seed, style_narratif="annales_royales"):
    """
    Génère les événements pour une année donnée avec texte narratif intégré.
    
    PARAMÈTRES :
      monde : structure monde
      P : contexte politique
      annee : année courante
      seed : seed pour reproductibilité
      style_narratif : style de narration (annales_royales, journal_paysan, etc.)
    
    RETOURNE : liste d'événements (avec texte_narratif)
    """
    rng = random.Random(seed + annee * 1000)
    evenements = []
    
    # 1. Événements par région
    for rid, region in monde["regions"].items():
        contexte_dominant = _get_contexte_dominant(P, rid)
        
        if rng.random() < 0.30:
            catalogue = EVENEMENTS_PAR_CONTEXTE.get(contexte_dominant, 
                                                     EVENEMENTS_PAR_CONTEXTE["interieur_royaume"])
            
            nom = rng.choice(catalogue["noms"])
            narration = rng.choice(catalogue["narration"])
            impacts = catalogue["impacts"]
            
            # Appliquer les impacts
            region["population"] = max(100, int(region["population"] * (1 + impacts["population"])))
            region["moral"] = max(0.0, min(1.0, region["moral"] + impacts["moral"]))
            region["richesse"] = max(0, int(region["richesse"] * (1 + impacts["richesse"])))
            region["tension"] = max(0.0, min(1.0, region["tension"] + impacts["tension"]))
            
            # Construire l'événement
            evenement = {
                "annee": annee,
                "region_id": rid,
                "region_nom": region["nom"],
                "contexte": contexte_dominant,
                "nom": nom,
                "narration": narration,
                "impacts": impacts,
            }
            
            # v1.1 : Générer le texte narratif
            texte_narratif = CH.generer_entree_chronique(
                evenement, 
                style=style_narratif, 
                seed=seed
            )
            evenement["texte_narratif"] = texte_narratif
            
            evenements.append(evenement)
            region["evenements"].append(evenement)
    
    # 2. Événements globaux (zones de guerre)
    war_frontiers = P.get("war_frontiers", set())
    if war_frontiers and rng.random() < 0.50:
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
            
            # v1.1 : Générer le récit de bataille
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
# 4) PAS D'ANNÉE (v1.1 : avec style narratif)
# ===========================================================================
def pas_annee_hex(monde, P, annee, seed, style_narratif="annales_royales"):
    """
    Simule une année d'évolution du monde.
    """
    # 1. Générer les événements avec textes narratifs
    evenements = generer_evenements_hex(monde, P, annee, seed, style_narratif)
    
    # 2. Mettre à jour les relations
    for (r1, r2), relation in monde["relations"].items():
        if r1 in monde["regions"] and r2 in monde["regions"]:
            tension_moyenne = (monde["regions"][r1]["tension"] + 
                               monde["regions"][r2]["tension"]) / 2
            
            if tension_moyenne > 0.70 and relation["type"] != "guerre":
                relation["type"] = "guerre"
                relation["force"] = tension_moyenne
            elif tension_moyenne < 0.30 and relation["type"] == "guerre":
                relation["type"] = "paix"
                relation["force"] = 1.0 - tension_moyenne
    
    # 3. Ajouter à la chronique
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
    
    phrases = []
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
# 5) CHRONIQUE NARRATIVE (v1.1 : avec style et textes narratifs)
# ===========================================================================
def chronique_hex(monde, annees=5, seed=42, P=None, style_narratif="annales_royales"):
    """
    Génère une chronique narrative sur plusieurs années.
    """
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
# 6) CHRONIQUES HIÉRARCHIQUES (NOUVEAU v1.1)
# ===========================================================================
def generer_chronique_regionale(monde, region_id, style="annales_royales", seed=42):
    """
    Génère une chronique complète pour une région donnée.
    
    PARAMÈTRES :
      monde : structure monde
      region_id : ID de la région
      style : style narratif
      seed : seed pour reproductibilité
    
    RETOURNE : str (texte narratif complet)
    """
    if region_id not in monde["regions"]:
        return ""
    
    region = monde["regions"][region_id]
    evenements = region.get("evenements", [])
    
    return CH.generer_chronique_region(
        region["nom"], 
        evenements, 
        style=style, 
        seed=seed
    )

def generer_chronique_royaume(monde, royaume_nom, regions_ids, 
                               style="annales_royales", seed=42):
    """
    Génère une chronique pour un royaume (plusieurs régions).
    
    PARAMÈTRES :
      monde : structure monde
      royaume_nom : nom du royaume
      regions_ids : liste des IDs de régions du royaume
      style : style narratif
      seed : seed pour reproductibilité
    
    RETOURNE : str (texte narratif complet)
    """
    regions_evenements = {}
    for rid in regions_ids:
        if rid in monde["regions"]:
            region = monde["regions"][rid]
            regions_evenements[region["nom"]] = region.get("evenements", [])
    
    return CH.generer_chronique_reyaume(
        royaume_nom,
        regions_evenements,
        style=style,
        seed=seed
    )

def generer_chronique_continent(monde, continent_nom, royaumes, 
                                 style="annales_royales", seed=42):
    """
    Génère une chronique pour un continent (plusieurs royaumes).
    
    PARAMÈTRES :
      monde : structure monde
      continent_nom : nom du continent
      royaumes : dict {royaume_nom: [regions_ids]}
      style : style narratif
      seed : seed pour reproductibilité
    
    RETOURNE : str (texte narratif complet)
    """
    royaumes_evenements = {}
    for royaume_nom, regions_ids in royaumes.items():
        regions_evenements = {}
        for rid in regions_ids:
            if rid in monde["regions"]:
                region = monde["regions"][rid]
                regions_evenements[region["nom"]] = region.get("evenements", [])
        royaumes_evenements[royaume_nom] = regions_evenements
    
    return CH.generer_chronique_continent(
        continent_nom,
        royaumes_evenements,
        style=style,
        seed=seed
    )

# ===========================================================================
# 7) RELATIONS ENTRE RÉGIONS
# ===========================================================================
def get_relations_region(monde, region_id):
    """Retourne toutes les relations d'une région donnée."""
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
    """Retourne la liste des paires de régions en guerre."""
    guerres = []
    for (r1, r2), rel in monde["relations"].items():
        if rel["type"] == "guerre":
            guerres.append((r1, r2, 
                           monde["regions"][r1]["nom"], 
                           monde["regions"][r2]["nom"]))
    return guerres

def get_alliances(monde):
    """Retourne la liste des alliances."""
    alliances = []
    for (r1, r2), rel in monde["relations"].items():
        if rel["type"] == "alliance":
            alliances.append((r1, r2, 
                             monde["regions"][r1]["nom"], 
                             monde["regions"][r2]["nom"]))
    return alliances

# ===========================================================================
# 8) STATISTIQUES DU MONDE
# ===========================================================================
def get_statistiques_monde(monde):
    """Retourne des statistiques globales sur le monde."""
    regions = monde["regions"]
    
    population_totale = sum(r["population"] for r in regions.values())
    moral_moyen = sum(r["moral"] for r in regions.values()) / len(regions) if regions else 0
    richesse_totale = sum(r["richesse"] for r in regions.values())
    tension_moyenne = sum(r["tension"] for r in regions.values()) / len(regions) if regions else 0
    
    nb_guerres = sum(1 for rel in monde["relations"].values() if rel["type"] == "guerre")
    nb_alliances = sum(1 for rel in monde["relations"].values() if rel["type"] == "alliance")
    
    return {
        "annee": monde["annee"],
        "nb_regions": len(regions),
        "population_totale": population_totale,
        "moral_moyen": moral_moyen,
        "richesse_totale": richesse_totale,
        "tension_moyenne": tension_moyenne,
        "nb_guerres": nb_guerres,
        "nb_alliances": nb_alliances,
        "nb_evenements": sum(len(r["evenements"]) for r in regions.values()),
    }

# ===========================================================================
# 9) SÉRIALISATION (v1.1 : avec textes narratifs)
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
                        "region_id": e["region_id"],
                        "region_nom": e["region_nom"],
                        "contexte": e["contexte"],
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
            f"{r1},{r2}": {
                "type": rel["type"],
                "force": rel["force"],
            }
            for (r1, r2), rel in monde["relations"].items()
        },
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
    """Sauvegarde un monde en JSON."""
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
    
    # Reconstruire les événements globaux
    evenements_globaux = []
    for e in data.get("evenements_globaux", []):
        if "regions" in e:
            e["regions"] = tuple(e["regions"])
        evenements_globaux.append(e)
    
    return {
        "regions": regions,
        "relations": relations,
        "annee": data["annee"],
        "evenements_globaux": evenements_globaux,
        "chronique": data["chronique"],
        "seed": data.get("seed", 42),
    }

# ===========================================================================
# 10) GÉNÉRATION DE CHRONIQUE TEXTUELLE (v1.1 : utilise les textes narratifs)
# ===========================================================================
def generer_chronique_textuelle(monde, max_evenements_par_annee=5):
    """
    Génère une chronique textuelle lisible du monde.
    v1.1 : utilise les textes narratifs générés par chronique_hex.py
    """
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
        
        evenements_locaux = [e for e in entree["evenements"] if e.get("type") != "global"]
        evenements_globaux = [e for e in entree["evenements"] if e.get("type") == "global"]
        
        if evenements_globaux:
            lignes.append("   ⚔️  Événements globaux :")
            for evt in evenements_globaux[:3]:
                # v1.1 : utiliser le texte narratif s'il existe
                texte = evt.get("texte_narratif")
                if texte:
                    lignes.append(f"      • {texte}")
                else:
                    lignes.append(f"      • {evt['nom']}")
                    lignes.append(f"        {evt['narration']}")
            lignes.append("")
        
        if evenements_locaux:
            lignes.append("   📍 Événements régionaux :")
            for evt in evenements_locaux[:max_evenements_par_annee]:
                emoji = _get_emoji_contexte(evt["contexte"])
                # v1.1 : utiliser le texte narratif s'il existe
                texte = evt.get("texte_narratif")
                if texte:
                    lignes.append(f"      {emoji} {texte}")
                else:
                    lignes.append(f"      {emoji} {evt['region_nom']} : {evt['nom']}")
                    lignes.append(f"         {evt['narration']}")
            if len(evenements_locaux) > max_evenements_par_annee:
                lignes.append(f"      ... et {len(evenements_locaux) - max_evenements_par_annee} autre(s) événement(s)")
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
    lignes.append(f"   Alliances : {stats['nb_alliances']}")
    lignes.append("=" * 70)
    
    return "\n".join(lignes)

def _get_emoji_contexte(contexte):
    """Retourne un emoji pour un contexte."""
    emojis = {
        "zone_guerre": "⚔️",
        "frontiere": "🗺️",
        "peage": "🛂",
        "capitale_proche": "👑",
        "interieur_royaume": "🏡",
    }
    return emojis.get(contexte, "📍")

# ===========================================================================
# 11) CLI DE TEST
# ===========================================================================
if __name__ == "__main__":
    import argparse
    import sys
    
    ap = argparse.ArgumentParser(description="Dynamique hexagonale fractale (v1.1)")
    ap.add_argument("--test", action="store_true", help="Test de simulation")
    ap.add_argument("--seed", type=int, default=42, help="Seed de test")
    ap.add_argument("--annees", type=int, default=5, help="Nombre d'années")
    ap.add_argument("--style", type=str, default="annales_royales",
                    choices=["annales_royales", "journal_paysan", "chant_barde", "lettre_marchand"],
                    help="Style narratif")
    a = ap.parse_args()
    
    if a.test:
        print("Test de dynamique hexagonale fractale (v1.1)")
        print("=" * 70)
        print(f"Style narratif : {a.style}")
        print("=" * 70)
        
        # Créer une grille factice 20×20
        w, h = 20, 20
        grid_hex = [[({"id": "H001", "fam": "PL", "nom": "plaine"}, 0, 
                       (("PL", None),) * 6)] * w for _ in range(h)]
        
        # Politique avec 4 régions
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
        
        # Fiches héraldiques factices
        fiches_heraldique = {
            "continent": {"nom": "Nordheim"},
            "royaumes": [
                {"nom": "Cendrelune", "blason": {}, "devise": "Vigilance éternelle"},
                {"nom": "Nordchamp", "blason": {}, "devise": "Paix et prospérité"},
                {"nom": "Valbois", "blason": {}, "devise": "Racines profondes"},
                {"nom": "Zéphir", "blason": {}, "devise": "Gloire et honneur"},
            ],
        }
        
        # Précalculer le contexte
        from rencontres_dyn_hex import precompute_hex
        P = precompute_hex(grid_hex, pol_tactique, seed=a.seed)
        
        # Construire le monde
        monde = construire_monde_hex(pol_tactique, fiches_heraldique, seed=a.seed)
        print(f"\n✅ Monde construit : {len(monde['regions'])} régions")
        
        # Simuler plusieurs années avec le style choisi
        print(f"\n📅 Simulation de {a.annees} années (style: {a.style})...")
        chronique = chronique_hex(monde, annees=a.annees, seed=a.seed, P=P, 
                                   style_narratif=a.style)
        
        # Afficher la chronique textuelle
        print("\n" + generer_chronique_textuelle(monde))
        
        # v1.1 : Générer une chronique régionale
        print("\n" + "=" * 70)
        print("CHRONIQUE RÉGIONALE (Cendrelune)")
        print("=" * 70)
        chronique_region = generer_chronique_regionale(monde, 0, style=a.style, seed=a.seed)
        print(chronique_region)
        
        # v1.1 : Générer une chronique de royaume
        print("\n" + "=" * 70)
        print("CHRONIQUE DU ROYAUME")
        print("=" * 70)
        chronique_royaume = generer_chronique_royaume(
            monde, "Royaume du Nord", [0, 1], 
            style=a.style, seed=a.seed
        )
        print(chronique_royaume)
        
        # v1.1 : Générer une chronique de continent
        print("\n" + "=" * 70)
        print("CHRONIQUE DU CONTINENT")
        print("=" * 70)
        royaumes = {
            "Royaume du Nord": [0, 1],
            "Royaume du Sud": [2, 3],
        }
        chronique_continent = generer_chronique_continent(
            monde, "Nordheim", royaumes,
            style=a.style, seed=a.seed
        )
        print(chronique_continent)
        
        # Sauvegarder
        path_save = Path("/tmp/test_monde_hex.json")
        sauvegarder_monde(monde, path_save)
        print(f"\n💾 Monde sauvegardé : {path_save}")
        
        # Recharger et vérifier
        monde_charge = charger_monde(path_save)
        if monde_charge:
            print(f"✅ Monde rechargé : année {monde_charge['annee']}, {len(monde_charge['regions'])} régions")
            
            # Vérifier que les textes narratifs sont bien présents
            nb_textes = 0
            for rid, region in monde_charge["regions"].items():
                for evt in region["evenements"]:
                    if evt.get("texte_narratif"):
                        nb_textes += 1
            print(f"✅ Textes narratifs sauvegardés : {nb_textes}")
        else:
            print(f"❌ Échec du rechargement")
        
        print(f"\n✓ Test passé")
        sys.exit(0)
    
    ap.print_help()
