#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
QUÊTES HEXAGONALES FRACTALES (v1.3)
====================================
Génère des quêtes narratives basées sur :
  1. Le contexte politique (frontière, péage, capitale, intérieur, zone de guerre)
  2. Les tables de rencontres (obstacles sur le chemin)
  3. La hiérarchie politique (donneur de quête = niveau approprié)
  4. Un PNJ donneur cohérent avec race, humeur et dialogue (v1.3)

Architecture :
  - TYPES_QUETES : catalogues de quêtes par contexte
  - generer_quete_hex() : génère une quête adaptée au contexte + PNJ donneur (v1.3)
  - generer_lot_quetes() : génère un lot de quêtes pour un monde
  - quete_to_dict() / quete_from_dict() : sérialisation (inclut PNJ v1.3)
  - _generer_description_avec_pnj() : description narrative enrichie (v1.3)

Intégration avec les modules hexagonaux :
  - rencontres_dyn_hex v2.4 : contextes politiques + zones de guerre
  - pnj_hex v1.1 : PNJ donneurs hiérarchiques multi-races
  - dynamique_hex v1.8 : état du monde (moral, tension, événements)
  - heraldique_hex v1.2 : noms et titres des régions

CORRECTIFS :
  v1.2 :
    * Répartition par défaut : zone_guerre réactivé (10%)
    * CLI : statistiques de zones de guerre
  v1.3 (NOUVEAU) :
    * Chaque quête a automatiquement un PNJ donneur cohérent
    * PNJ adapté au contexte, à la race du donneur, à l'humeur
    * Dialogue personnalisé selon race/humeur/difficulté
    * Description narrative enrichie intégrant le PNJ
    * Sérialisation JSON du PNJ donneur
    * monde_dynamique optionnel (rétrocompatibilité v1.2)
"""
import random
import json
from pathlib import Path

# v1.3 : import du module PNJ
import pnj_hex as PH

# ===========================================================================
# 1) TYPES DE QUÊTES PAR CONTEXTE POLITIQUE
# ===========================================================================
TYPES_QUETES = {
    "frontiere": {
        "noms": [
            "Patrouille de frontière", "Contrebande à démasquer", "Espion à intercepter",
            "Refugiés à escorter", "Déserteurs à capturer", "Marchands à protéger",
            "Message secret à livrer", "Trahison à découvrir"
        ],
        "donneurs": ["capitaine_garde", "espion_royal", "marchand_effraye", "refugie"],
        "objectifs": [
            "surveiller un point de passage", "intercepter un convoi suspect",
            "escorter des civils en danger", "livrer un message codé",
            "découvrir un traître dans les rangs"
        ],
        "obstacles": ["bandits", "contrebandiers", "espions", "déserteurs", "patrouille_enemie"],
        "recompenses_base": [50, 100, 150, 200],
        "difficulte": "moyenne",
    },
    "peage": {
        "noms": [
            "Taxe impayée", "Corruption au péage", "Attaque de bandits",
            "Document officiel à récupérer", "Marchand en détresse",
            "Contrebande de luxe", "Garde corrompu à dénoncer"
        ],
        "donneurs": ["collecteur_impots", "marchand_royal", "capitaine_peage", "noble_voyageur"],
        "objectifs": [
            "récupérer une taxe impayée", "enquêter sur une corruption",
            "protéger un convoi de valeur", "livrer un document scellé",
            "arrêter un garde corrompu"
        ],
        "obstacles": ["gardes_corrompus", "bandits_organises", "marchands_malhonnetes", "corrupteurs"],
        "recompenses_base": [75, 125, 175, 250],
        "difficulte": "moyenne",
    },
    "capitale_proche": {
        "noms": [
            "Audience royale", "Tournoi des champions", "Enquête noble",
            "Vol du trésor royal", "Complot à déjouer", "Ambassadeur à escorter",
            "Tournoi d'escrime", "Bal masqué infiltré"
        ],
        "donneurs": ["noble", "ambassadeur", "capitaine_garde_royale", "marchand_riche", "pretre_haut_place"],
        "objectifs": [
            "représenter le royaume lors d'un tournoi", "enquêter sur un vol au palais",
            "découvrir un complot contre le roi", "escorter un ambassadeur étranger",
            "infiltrer un bal masqué pour espionner"
        ],
        "obstacles": ["nobles_hostiles", "espions_etrangers", "gardes_royales", "assassins"],
        "recompenses_base": [150, 250, 400, 600],
        "difficulte": "élevée",
    },
    "interieur_royaume": {
        "noms": [
            "Récolte à protéger", "Chasse au monstre", "Livraison de marchandises",
            "Disparition mystérieuse", "Puits empoisonné", "Bétail volé",
            "Ruines à explorer", "Ermitage à visiter"
        ],
        "donneurs": ["paysan", "berger", "marchand_local", "pretre_village", "ancien_sage"],
        "objectifs": [
            "protéger les récoltes des prédateurs", "chasser un monstre terrorisant la région",
            "livrer des marchandises à un village voisin", "enquêter sur une disparition",
            "purifier un puits empoisonné", "retrouver du bétail volé"
        ],
        "obstacles": ["loups", "ours", "bandits_isoles", "creatures_sauvages", "fantomes"],
        "recompenses_base": [25, 50, 75, 100],
        "difficulte": "facile",
    },
    "zone_guerre": {
        "noms": [
            "Ravitaillement du front", "Message au général", "Blessés à évacuer",
            "Sabotage ennemi", "Reconnaissance derrière les lignes",
            "Déserteurs à recruter", "Armes à récupérer"
        ],
        "donneurs": ["general", "intendant", "medecin_militaire", "espion_double"],
        "objectifs": [
            "livrer du ravitaillement au front", "transmettre un message au général",
            "évacuer des blessés vers l'arrière", "saboter une position ennemie",
            "effectuer une mission de reconnaissance"
        ],
        "obstacles": ["soldats_ennemis", "mercenaires", "pillards", "artillerie"],
        "recompenses_base": [100, 200, 300, 500],
        "difficulte": "très_élevée",
    },
}

# ===========================================================================
# 2) GÉNÉRATEUR DE QUÊTE UNIQUE (v1.3 : avec PNJ donneur)
# ===========================================================================
def generer_quete_hex(grid_hex, P, contexte, seed, donneur_force=None, monde_dynamique=None):
    """
    Génère une quête adaptée au contexte politique d'un hexagone.
    
    v1.3 : génère automatiquement un PNJ donneur cohérent avec la quête.
    
    PARAMÈTRES :
      grid_hex : grille hexagonale
      P : contexte politique (résultat de precompute_hex())
      contexte : dict de get_contexte_hex() ou string
      seed : seed pour reproductibilité
      donneur_force : force le type de donneur (optionnel)
      monde_dynamique : monde dynamique (optionnel, pour PNJ cohérents)
    
    RETOURNE : dict avec toutes les informations de la quête + PNJ donneur
    """
    rng = random.Random(seed)
    
    # Extraire le type de contexte
    if isinstance(contexte, dict):
        type_contexte = contexte.get("contexte_type", "interieur_royaume")
        x, y = contexte.get("x", 0), contexte.get("y", 0)
        region_id = contexte.get("region_id", 0)
        region_nom = contexte.get("region_nom", "Région inconnue")
    else:
        type_contexte = contexte
        x, y = 0, 0
        region_id = 0
        region_nom = "Région inconnue"
    
    # Récupérer le catalogue de quêtes pour ce contexte
    catalogue = TYPES_QUETES.get(type_contexte, TYPES_QUETES["interieur_royaume"])
    
    # Choisir les éléments de la quête
    nom_quete = rng.choice(catalogue["noms"])
    type_donneur = rng.choice(catalogue["donneurs"]) if donneur_force is None else donneur_force
    objectif = rng.choice(catalogue["objectifs"])
    obstacles = rng.sample(catalogue["obstacles"], min(2, len(catalogue["obstacles"])))
    recompense = rng.choice(catalogue["recompenses_base"])
    difficulte = catalogue["difficulte"]
    
    # v1.3 : Construire la quête de base pour générer le PNJ donneur
    quete_base = {
        "id": f"quete_{seed}",
        "nom": nom_quete,
        "type_contexte": type_contexte,
        "donneur": type_donneur,
        "objectif": objectif,
        "difficulte": difficulte,
        "recompense": recompense,
    }
    
    # v1.3 : Générer automatiquement le PNJ donneur
    pnj_donneur = PH.generer_pnj_donneur_quete(
        quete_base,
        monde_dynamique=monde_dynamique,
        region_id=region_id,
        seed=seed + 9999  # Seed différent pour éviter collisions
    )
    
    # v1.3 : Générer une description narrative enrichie avec le PNJ
    description = _generer_description_avec_pnj(nom_quete, pnj_donneur, objectif, type_contexte, rng)
    
    # Si la quête implique un voyage, générer le chemin
    chemin = None
    journal_obstacles = []
    if type_contexte in ("frontiere", "peage", "zone_guerre") and rng.random() < 0.6:
        chemin, journal_obstacles = generer_voyage_quete(grid_hex, P, x, y, obstacles, rng)
    
    return {
        "id": f"quete_{seed}",
        "nom": nom_quete,
        "type_contexte": type_contexte,
        "position": (x, y),
        "region_id": region_id,
        "region_nom": region_nom,
        "donneur": type_donneur,
        "pnj_donneur": pnj_donneur,  # v1.3 : PNJ complet
        "objectif": objectif,
        "description": description,
        "obstacles": obstacles,
        "recompense": recompense,
        "difficulte": difficulte,
        "chemin": chemin,
        "journal_obstacles": journal_obstacles,
        "statut": "disponible",
    }

def _generer_description_avec_pnj(nom_quete, pnj_donneur, objectif, contexte, rng):
    """
    v1.3 : Génère une description narrative qui intègre le PNJ donneur.
    Utilise la race, le titre, l'humeur du PNJ pour une immersion maximale.
    """
    nom_pnj = pnj_donneur["prenom"]
    nom_famille = pnj_donneur["nom_famille"]
    titre = pnj_donneur["titre_donneur"]
    race = pnj_donneur["race"]
    humeur = pnj_donneur["humeur"]
    
    # Introductions selon la race
    intros_par_race = {
        "humain": [
            f"Un {titre} humain du nom de {nom_pnj} {nom_famille} vous approche avec une demande urgente :",
            f"Vous croisez {nom_pnj} {nom_famille}, un {titre} humain, qui vous supplie de l'aider :",
            f"Dans une taverne enfumée, {nom_pnj} {nom_famille}, {titre} humain, vous prend à part :",
        ],
        "nain": [
            f"Un {titre} nain, {nom_pnj} {nom_famille}, vous barre le chemin d'un air grave :",
            f"Le {titre} {nom_pnj} {nom_famille}, de la puissante lignée naine, s'adresse à vous :",
            f"Au détour d'un sentier montagneux, {nom_pnj} {nom_famille}, {titre} nain à la barbe tressée, vous interpelle :",
        ],
        "elfe": [
            f"Un {titre} elfe d'une grâce rare, {nom_pnj} {nom_famille}, vous interpelle d'une voix mélodieuse :",
            f"Vous rencontrez {nom_pnj} {nom_famille}, {titre} elfe aux yeux anciens, qui vous confie une mission :",
            f"Sous la canopée d'une forêt ancienne, {nom_pnj} {nom_famille}, {titre} elfe, apparaît devant vous :",
        ],
        "hobbit": [
            f"Un petit {titre} hobbit, {nom_pnj} {nom_famille}, vous hèle depuis le bord de la route :",
            f"{nom_pnj} {nom_famille}, {titre} hobbit à l'air {humeur.lower()}, s'approche de vous en trottinant :",
            f"Près d'un champ de tabac, {nom_pnj} {nom_famille}, {titre} hobbit rondouillard, vous fait signe :",
        ],
    }
    
    intros = intros_par_race.get(race, intros_par_race["humain"])
    intro = rng.choice(intros)
    
    # Corps selon l'humeur
    corps_par_humeur = {
        "Inquiet": f"Sa voix tremble légèrement lorsqu'il vous demande d'{objectif.lower()}.",
        "Déterminé": f"D'un ton ferme, il vous demande d'{objectif.lower()}.",
        "Urgent": f"Visiblement pressé, il vous prie d'{objectif.lower()} sans délai.",
        "Blessé": f"Affaibli par ses blessures, il vous demande d'{objectif.lower()}.",
        "Méfiant": f"Après vous avoir observé longuement, il vous confie qu'il a besoin d'{objectif.lower()}.",
        "Effrayé": f"Tremblant de peur, il vous supplie d'{objectif.lower()}.",
        "Pressé": f"Sans prendre le temps de souffler, il vous demande d'{objectif.lower()}.",
        "Vigilant": f"Après avoir vérifié que personne n'écoute, il vous demande d'{objectif.lower()}.",
        "Humble": f"Les larmes aux yeux, il vous demande humblement d'{objectif.lower()}.",
        "Reconnaissant": f"Les mains jointes, il vous demande d'{objectif.lower()}, promettant sa gratitude éternelle.",
        "Espoir": f"Un espoir fragile dans le regard, il vous demande d'{objectif.lower()}.",
        "Accueillant": f"Avec un large sourire, il vous propose de l'aider à {objectif.lower()}.",
        "Fier": f"Redressant son échine, il vous demande d'{objectif.lower()} au nom de son honneur.",
        "Optimiste": f"D'un ton enjoué, il vous demande d'{objectif.lower()}, certain de votre succès.",
        "Bienveillant": f"D'une voix douce, il vous demande d'{objectif.lower()} pour le bien de tous.",
        "Paranoïaque": f"Jetant des regards nerveux autour de lui, il vous demande d'{objectif.lower()}.",
        "Agressif": f"D'un ton menaçant, il exige que vous l'aidiez à {objectif.lower()}.",
        "Épuisé": f"D'une voix rauque de fatigue, il vous demande d'{objectif.lower()}.",
        "Déprimé": f"D'un ton morne, il vous demande d'{objectif.lower()}, sans grand espoir.",
        "Résigné": f"Acceptant son sort, il vous demande d'{objectif.lower()}, las de lutter.",
        "Cynique": f"Avec un sourire en coin, il vous demande d'{objectif.lower()}.",
        "Désespéré": f"Au bord des larmes, il vous supplie d'{objectif.lower()}.",
        "Pragmatique": f"Sans détours, il vous expose sa requête : {objectif.lower()}.",
        "Réservé": f"D'une voix mesurée, il vous demande d'{objectif.lower()}.",
        "Affairé": f"Entre deux tâches, il vous demande rapidement d'{objectif.lower()}.",
        "Curieux": f"Avec intérêt, il vous propose de l'aider à {objectif.lower()}.",
        "Réfléchi": f"Après mûre réflexion, il vous demande d'{objectif.lower()}.",
    }
    
    corps = corps_par_humeur.get(humeur, f"Il vous demande d'{objectif.lower()}.")
    
    # Conclusion selon la difficulté
    conclusions = {
        "facile": "La tâche semble à votre portée, et une modeste récompense vous attend.",
        "moyenne": "L'affaire présente quelques risques, mais la récompense est attrayante.",
        "élevée": "La mission s'annonce périlleuse, mais la récompense sera à la hauteur.",
        "très_élevée": "Seul un véritable héros pourrait réussir. La gloire et la fortune vous attendent.",
    }
    
    difficulte = pnj_donneur.get("quete_associee", {}).get("difficulte", "moyenne")
    conclusion = conclusions.get(difficulte, conclusions["moyenne"])
    
    return f"{intro} {corps} {conclusion}"

def generer_description(nom, donneur, objectif, contexte, rng):
    """
    Génère une description narrative pour la quête (version legacy).
    v1.3 : conservée pour rétrocompatibilité, mais _generer_description_avec_pnj() est préférée.
    """
    intros = [
        f"Un {donneur.replace('_', ' ')} vous approche avec une demande urgente :",
        f"Dans la région, un {donneur.replace('_', ' ')} cherche de l'aide pour :",
        f"Une rumeur circule : un {donneur.replace('_', ' ')} offre une récompense pour :",
        f"Vous croisez un {donneur.replace('_', ' ')} qui vous supplie de :",
    ]
    intros_obj = [
        f"{objectif.capitalize()}. La tâche semble dangereuse mais la récompense en vaut la peine.",
        f"{objectif.capitalize()}. Le temps presse et les enjeux sont considérables.",
        f"{objectif.capitalize()}. Plusieurs aventuriers ont déjà échoué avant vous.",
        f"{objectif.capitalize()}. Votre réussite pourrait changer le destin de la région.",
    ]
    return rng.choice(intros) + " " + rng.choice(intros_obj)

def generer_voyage_quete(grid_hex, P, x_depart, y_depart, obstacles, rng):
    """
    Génère un voyage pour une quête de type livraison/escort.
    Retourne (chemin, journal_obstacles).
    """
    h = len(grid_hex)
    w = len(grid_hex[0]) if h > 0 else 0
    
    dist = rng.randint(5, 10)
    x_arrivee = max(0, min(w-1, x_depart + rng.randint(-dist, dist)))
    y_arrivee = max(0, min(h-1, y_depart + rng.randint(-dist, dist)))
    
    try:
        import rencontres_dyn_hex as RH
        tables, _ = RH.tables_regionales_dyn_hex(grid_hex, P)
        chemin, journal = RH.voyage_hex(grid_hex, P, tables, (x_depart, y_depart), (x_arrivee, y_arrivee), rng)
        
        journal_obstacles = [evt for evt in journal if evt.get("rencontre") in obstacles]
        return chemin, journal_obstacles
    except ImportError:
        return [(x_depart, y_depart), (x_arrivee, y_arrivee)], []

# ===========================================================================
# 3) GÉNÉRATION DE LOT DE QUÊTES (v1.3 : avec monde_dynamique)
# ===========================================================================
def generer_lot_quetes(grid_hex, P, nombre=10, seed=42, repartition=None, monde_dynamique=None):
    """
    Génère un lot de quêtes pour un monde, avec répartition par contexte.
    
    v1.3 : accepte monde_dynamique pour PNJ donneurs cohérents.
    
    PARAMÈTRES :
      grid_hex : grille hexagonale
      P : contexte politique
      nombre : nombre total de quêtes à générer
      seed : seed pour reproductibilité
      repartition : dict {contexte: proportion} (optionnel)
      monde_dynamique : monde dynamique (optionnel, pour PNJ cohérents)
    
    RETOURNE : liste de dicts de quêtes
    """
    rng = random.Random(seed)
    
    if repartition is None:
        repartition = {
            "interieur_royaume": 0.35,
            "frontiere": 0.25,
            "peage": 0.15,
            "capitale_proche": 0.15,
            "zone_guerre": 0.10,
        }
    
    # Collecter les hexagones par contexte
    hexagones_par_contexte = {ctx: [] for ctx in repartition.keys()}
    h = len(grid_hex)
    w = len(grid_hex[0]) if h > 0 else 0
    
    for y in range(h):
        for x in range(w):
            from rencontres_dyn_hex import get_contexte_hex
            ctx = get_contexte_hex(P, x, y)
            type_ctx = ctx["contexte_type"]
            if type_ctx in hexagones_par_contexte:
                hexagones_par_contexte[type_ctx].append(ctx)
    
    # Générer les quêtes
    quetes = []
    quete_id = 0
    
    for contexte, proportion in repartition.items():
        nombre_contexte = int(nombre * proportion)
        hexagones_disponibles = hexagones_par_contexte.get(contexte, [])
        
        for i in range(nombre_contexte):
            if not hexagones_disponibles:
                break
            
            hex_choisi = rng.choice(hexagones_disponibles)
            seed_quete = seed + quete_id * 1000
            
            # v1.3 : passer monde_dynamique pour PNJ cohérents
            quete = generer_quete_hex(
                grid_hex, P, hex_choisi, seed_quete,
                monde_dynamique=monde_dynamique
            )
            quete["id"] = f"quete_{quete_id:04d}"
            quetes.append(quete)
            quete_id += 1
    
    rng.shuffle(quetes)
    
    return quetes

# ===========================================================================
# 4) SÉRIALISATION / DÉSÉRIALISATION (v1.3 : avec PNJ donneur)
# ===========================================================================
def quete_to_dict(quete):
    """
    Convertit une quête en dict sérialisable.
    v1.3 : inclut le PNJ donneur (version sérialisée).
    """
    data = {
        "id": quete["id"],
        "nom": quete["nom"],
        "type_contexte": quete["type_contexte"],
        "position": list(quete["position"]),
        "region_id": quete["region_id"],
        "region_nom": quete["region_nom"],
        "donneur": quete["donneur"],
        "objectif": quete["objectif"],
        "description": quete["description"],
        "obstacles": quete["obstacles"],
        "recompense": quete["recompense"],
        "difficulte": quete["difficulte"],
        "chemin": [list(p) for p in quete["chemin"]] if quete["chemin"] else None,
        "journal_obstacles": [
            {
                "etape": evt["etape"],
                "position": list(evt["position"]),
                "rencontre": evt["rencontre"],
                "contexte": evt["contexte"],
            }
            for evt in quete.get("journal_obstacles", [])
        ],
        "statut": quete["statut"],
    }
    
    # v1.3 : inclure le PNJ donneur s'il existe
    if "pnj_donneur" in quete and quete["pnj_donneur"]:
        pnj = quete["pnj_donneur"]
        data["pnj_donneur"] = {
            "id": pnj.get("id"),
            "nom": pnj.get("nom"),
            "prenom": pnj.get("prenom"),
            "nom_famille": pnj.get("nom_famille"),
            "race": pnj.get("race"),
            "sexe": pnj.get("sexe"),
            "titre": pnj.get("titre"),
            "titre_donneur": pnj.get("titre_donneur"),
            "type_donneur": pnj.get("type_donneur"),
            "humeur": pnj.get("humeur"),
            "dialogue_quete": pnj.get("dialogue_quete"),
            "inventaire": pnj.get("inventaire", []),
            "traits_culturels": pnj.get("traits_culturels", []),
        }
    
    return data

def quete_from_dict(data):
    """
    Reconstruit une quête depuis un dict.
    v1.3 : restaure le PNJ donneur s'il est présent.
    """
    quete = {
        "id": data["id"],
        "nom": data["nom"],
        "type_contexte": data["type_contexte"],
        "position": tuple(data["position"]),
        "region_id": data["region_id"],
        "region_nom": data["region_nom"],
        "donneur": data["donneur"],
        "objectif": data["objectif"],
        "description": data["description"],
        "obstacles": data["obstacles"],
        "recompense": data["recompense"],
        "difficulte": data["difficulte"],
        "chemin": [tuple(p) for p in data["chemin"]] if data["chemin"] else None,
        "journal_obstacles": [
            {
                "etape": evt["etape"],
                "position": tuple(evt["position"]),
                "rencontre": evt["rencontre"],
                "contexte": evt["contexte"],
            }
            for evt in data.get("journal_obstacles", [])
        ],
        "statut": data["statut"],
    }
    
    # v1.3 : restaurer le PNJ donneur s'il est présent
    if "pnj_donneur" in data and data["pnj_donneur"]:
        quete["pnj_donneur"] = data["pnj_donneur"]
    
    return quete

def sauvegarder_quetes(quetes, path):
    """Sauvegarde un lot de quêtes en JSON."""
    data = [quete_to_dict(q) for q in quetes]
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    json.dump(data, open(path, "w"), indent=2, ensure_ascii=False)
    return path

def charger_quetes(path):
    """Charge un lot de quêtes depuis JSON."""
    path = Path(path)
    if not path.exists():
        return []
    data = json.load(open(path))
    return [quete_from_dict(d) for d in data]

# ===========================================================================
# 5) FILTRAGE ET RECHERCHE
# ===========================================================================
def filtrer_quetes(quetes, type_contexte=None, difficulte=None, region_id=None, statut=None):
    """Filtre un lot de quêtes selon des critères."""
    resultats = quetes
    
    if type_contexte:
        resultats = [q for q in resultats if q["type_contexte"] == type_contexte]
    if difficulte:
        resultats = [q for q in resultats if q["difficulte"] == difficulte]
    if region_id is not None:
        resultats = [q for q in resultats if q["region_id"] == region_id]
    if statut:
        resultats = [q for q in resultats if q["statut"] == statut]
    
    return resultats

def filtrer_quetes_par_race_donneur(quetes, race):
    """v1.3 : Filtre les quêtes par race du donneur."""
    return [q for q in quetes 
            if q.get("pnj_donneur") and q["pnj_donneur"].get("race") == race]

def filtrer_quetes_par_humeur_donneur(quetes, humeur):
    """v1.3 : Filtre les quêtes par humeur du donneur."""
    return [q for q in quetes 
            if q.get("pnj_donneur") and q["pnj_donneur"].get("humeur") == humeur]

def quetes_par_region(quetes):
    """Groupe les quêtes par région."""
    groupes = {}
    for q in quetes:
        rid = q["region_id"]
        if rid not in groupes:
            groupes[rid] = []
        groupes[rid].append(q)
    return groupes

def quetes_par_difficulte(quetes):
    """Groupe les quêtes par difficulté."""
    groupes = {"facile": [], "moyenne": [], "élevée": [], "très_élevée": []}
    for q in quetes:
        diff = q["difficulte"]
        if diff in groupes:
            groupes[diff].append(q)
    return groupes

def quetes_par_race_donneur(quetes):
    """v1.3 : Groupe les quêtes par race du donneur."""
    groupes = {}
    for q in quetes:
        pnj = q.get("pnj_donneur")
        if pnj:
            race = pnj.get("race", "inconnu")
            if race not in groupes:
                groupes[race] = []
            groupes[race].append(q)
    return groupes

# ===========================================================================
# 6) CLI DE TEST (v1.3 : affiche les PNJ donneurs)
# ===========================================================================
if __name__ == "__main__":
    import argparse
    import sys
    
    ap = argparse.ArgumentParser(description="Quêtes hexagonales fractales (v1.3)")
    ap.add_argument("--test", action="store_true", help="Test de génération")
    ap.add_argument("--seed", type=int, default=42, help="Seed de test")
    ap.add_argument("--nombre", type=int, default=10, help="Nombre de quêtes")
    a = ap.parse_args()
    
    if a.test:
        print("Test de quêtes hexagonales fractales (v1.3 — avec PNJ donneurs)")
        print("=" * 70)
        
        # Créer une grille factice 20×20
        w, h = 20, 20
        grid_hex = [[({"id": "H001", "fam": "PL", "nom": "plaine"}, 0, 
                       (("PL", None),) * 6)] * w for _ in range(h)]
        
        # Politique avec 4 régions
        pol = {
            "realm": [[0]*w for _ in range(h)],
            "caps": [(3, 3), (16, 3), (3, 16), (16, 16)],
            "regions": [
                {"id": 0, "nom": "Royaume du Nord-Ouest", "capital": (3, 3)},
                {"id": 1, "nom": "Royaume du Nord-Est", "capital": (16, 3)},
                {"id": 2, "nom": "Royaume du Sud-Ouest", "capital": (3, 16)},
                {"id": 3, "nom": "Royaume du Sud-Est", "capital": (16, 16)},
            ],
        }
        for y in range(h):
            for x in range(w):
                if x < 10 and y < 10:
                    pol["realm"][y][x] = 0
                elif x >= 10 and y < 10:
                    pol["realm"][y][x] = 1
                elif x < 10 and y >= 10:
                    pol["realm"][y][x] = 2
                else:
                    pol["realm"][y][x] = 3
        
        # Précalculer le contexte
        from rencontres_dyn_hex import precompute_hex, get_war_zones_stats, get_regions_en_guerre
        P = precompute_hex(grid_hex, pol, seed=a.seed)
        
        # Créer un monde dynamique mock pour les PNJ cohérents
        import dynamique_hex as DH
        fiches_mock = {
            "royaumes": [
                {"nom": "Royaume du Nord-Ouest", "blason": {}, "devise": "Vigilance éternelle"},
                {"nom": "Royaume du Nord-Est", "blason": {}, "devise": "Paix et prospérité"},
                {"nom": "Royaume du Sud-Ouest", "blason": {}, "devise": "Racines profondes"},
                {"nom": "Royaume du Sud-Est", "blason": {}, "devise": "Gloire et honneur"},
            ],
        }
        monde = DH.construire_monde_hex(pol, fiches_mock, seed=a.seed)
        
        # Afficher les statistiques de zones de guerre
        war_stats = get_war_zones_stats(P)
        print(f"\n📊 Zones de guerre détectées :")
        print(f"   {war_stats['total_war_cells']} hexagones ({war_stats['pourcentage']:.1f}%)")
        regions_guerre = get_regions_en_guerre(P)
        if regions_guerre:
            print(f"   Conflits actifs :")
            for r1, r2, n1, n2 in regions_guerre:
                print(f"     ⚔️  {n1} ↔ {n2}")
        else:
            print(f"   Aucun conflit actif (seed={a.seed})")
        
        # Générer des quêtes avec PNJ donneurs
        print(f"\n🎭 Génération de {a.nombre} quêtes avec PNJ donneurs...")
        quetes = generer_lot_quetes(
            grid_hex, P, nombre=a.nombre, seed=a.seed,
            monde_dynamique=monde
        )
        
        print(f"\n{len(quetes)} quêtes générées :\n")
        
        # Statistiques
        par_contexte = {}
        par_difficulte = {"facile": 0, "moyenne": 0, "élevée": 0, "très_élevée": 0}
        par_race = {}
        nb_avec_pnj = 0
        
        for q in quetes:
            ctx = q["type_contexte"]
            par_contexte[ctx] = par_contexte.get(ctx, 0) + 1
            par_difficulte[q["difficulte"]] = par_difficulte.get(q["difficulte"], 0) + 1
            
            pnj = q.get("pnj_donneur")
            if pnj:
                nb_avec_pnj += 1
                race = pnj.get("race", "?")
                par_race[race] = par_race.get(race, 0) + 1
            
            print(f"[{q['id']}] {q['nom']}")
            print(f"  Contexte: {ctx} | Région: {q['region_nom']}")
            if pnj:
                print(f"  🎭 PNJ donneur : {pnj['titre_donneur']} - {pnj['nom']} ({pnj['race']}, {pnj['sexe']})")
                print(f"     Humeur : {pnj['humeur']}")
                print(f"     💬 \"{pnj['dialogue_quete'][:80]}...\"")
            else:
                print(f"  Donneur: {q['donneur']} (pas de PNJ)")
            print(f"  Récompense: {q['recompense']} po | Difficulté: {q['difficulte']}")
            print(f"  Objectif: {q['objectif']}")
            print(f"  Description: {q['description'][:100]}...")
            if q["chemin"]:
                print(f"  Chemin: {len(q['chemin'])} hexagones, {len(q['journal_obstacles'])} obstacles")
            print()
        
        print("=" * 70)
        print("Statistiques :")
        print(f"  Par contexte : {par_contexte}")
        print(f"  Par difficulté : {par_difficulte}")
        print(f"  Par race de donneur : {par_race}")
        print(f"  Quêtes avec PNJ : {nb_avec_pnj}/{len(quetes)}")
        
        # Test de sérialisation
        print(f"\n💾 Test de sérialisation...")
        path_test = Path("/tmp/test_quetes_v13.json")
        sauvegarder_quetes(quetes, path_test)
        print(f"   ✅ Sauvegardé : {path_test} ({path_test.stat().st_size} octets)")
        
        quetes_chargees = charger_quetes(path_test)
        nb_pnj_charges = sum(1 for q in quetes_chargees if q.get("pnj_donneur"))
        print(f"   ✅ Rechargé : {len(quetes_chargees)} quêtes, {nb_pnj_charges} PNJ donneurs")
        
        # Vérification
        if nb_avec_pnj == len(quetes):
            print(f"\n✅ v1.3 validée : toutes les quêtes ont un PNJ donneur")
        else:
            print(f"\n⚠️  {len(quetes) - nb_avec_pnj} quête(s) sans PNJ donneur")
        
        if "zone_guerre" in par_contexte and par_contexte["zone_guerre"] > 0:
            print(f"✅ zone_guerre : {par_contexte['zone_guerre']} quêtes de guerre générées")
        
        print("\n✓ Test passé")
        sys.exit(0)
    
    ap.print_help()
