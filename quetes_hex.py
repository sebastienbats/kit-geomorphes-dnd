#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
QUÊTES HEXAGONALES FRACTALES (v1.2)
====================================
Génère des quêtes narratives basées sur :
  1. Le contexte politique (frontière, péage, capitale, intérieur, zone de guerre)
  2. Les tables de rencontres (obstacles sur le chemin)
  3. La hiérarchie politique (donneur de quête = niveau approprié)

Architecture :
  - TYPES_QUETES : catalogues de quêtes par contexte
  - generer_quete_hex() : génère une quête adaptée au contexte
  - generer_lot_quetes() : génère un lot de quêtes pour un monde
  - quete_to_dict() : sérialisation pour JSON
  - quete_from_dict() : désérialisation

Intégration avec rencontres_dyn_hex v2.2 :
  - Utilise P (contexte politique) pour déterminer le type de quête
  - Utilise voyage_hex() pour simuler les obstacles
  - Les récompenses sont pondérées par la difficulté
  - Supporte le nouveau contexte "zone_guerre" (lignes de front actives)

CORRECTIFS v1.2 :
  * Répartition par défaut mise à jour :
    - interieur_royaume : 0.45 → 0.35
    - zone_guerre : 0.00 → 0.10 (réactivé, compatible avec rencontres_dyn_hex v2.2)
    - Total : 0.35 + 0.25 + 0.15 + 0.15 + 0.10 = 1.00 ✓
  * CLI de test : passe le seed à precompute_hex() (nouveau paramètre v2.2)
  * CLI de test : affiche les statistiques de zones de guerre
"""
import random
import json
from pathlib import Path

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
        "recompenses_base": [50, 100, 150, 200],  # en pièces d'or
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
# 2) GÉNÉRATEUR DE QUÊTE UNIQUE
# ===========================================================================
def generer_quete_hex(grid_hex, P, contexte, seed, donneur_force=None):
    """
    Génère une quête adaptée au contexte politique d'un hexagone.
    
    PARAMÈTRES :
      grid_hex : grille hexagonale
      P : contexte politique (résultat de precompute_hex())
      contexte : dict de get_contexte_hex() ou string ("frontiere", "peage", etc.)
      seed : seed pour reproductibilité
      donneur_force : force le type de donneur (optionnel)
    
    RETOURNE : dict avec toutes les informations de la quête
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
    donneur = rng.choice(catalogue["donneurs"]) if donneur_force is None else donneur_force
    objectif = rng.choice(catalogue["objectifs"])
    obstacles = rng.sample(catalogue["obstacles"], min(2, len(catalogue["obstacles"])))
    recompense = rng.choice(catalogue["recompenses_base"])
    difficulte = catalogue["difficulte"]
    
    # Générer une description narrative
    description = generer_description(nom_quete, donneur, objectif, type_contexte, rng)
    
    # Si la quête implique un voyage, générer le chemin
    chemin = None
    journal_obstacles = []
    if type_contexte in ("frontiere", "peage", "zone_guerre") and rng.random() < 0.6:
        # Quête de type "livraison" ou "escort" → générer un voyage
        chemin, journal_obstacles = generer_voyage_quete(grid_hex, P, x, y, obstacles, rng)
    
    return {
        "id": f"quete_{seed}",
        "nom": nom_quete,
        "type_contexte": type_contexte,
        "position": (x, y),
        "region_id": region_id,
        "region_nom": region_nom,
        "donneur": donneur,
        "objectif": objectif,
        "description": description,
        "obstacles": obstacles,
        "recompense": recompense,
        "difficulte": difficulte,
        "chemin": chemin,
        "journal_obstacles": journal_obstacles,
        "statut": "disponible",  # disponible, en_cours, terminee, echouee
    }

def generer_description(nom, donneur, objectif, contexte, rng):
    """Génère une description narrative pour la quête."""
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
    
    # Destination aléatoire à 5-10 hexagones
    dist = rng.randint(5, 10)
    x_arrivee = max(0, min(w-1, x_depart + rng.randint(-dist, dist)))
    y_arrivee = max(0, min(h-1, y_depart + rng.randint(-dist, dist)))
    
    # Utiliser voyage_hex si disponible
    try:
        import rencontres_dyn_hex as RH
        tables, _ = RH.tables_regionales_dyn_hex(grid_hex, P)
        chemin, journal = RH.voyage_hex(grid_hex, P, tables, (x_depart, y_depart), (x_arrivee, y_arrivee), rng)
        
        # Filtrer le journal pour ne garder que les obstacles pertinents
        journal_obstacles = [evt for evt in journal if evt.get("rencontre") in obstacles]
        return chemin, journal_obstacles
    except ImportError:
        # Fallback : chemin simple sans rencontres
        return [(x_depart, y_depart), (x_arrivee, y_arrivee)], []

# ===========================================================================
# 3) GÉNÉRATION DE LOT DE QUÊTES
# ===========================================================================
def generer_lot_quetes(grid_hex, P, nombre=10, seed=42, repartition=None):
    """
    Génère un lot de quêtes pour un monde, avec répartition par contexte.
    
    PARAMÈTRES :
      grid_hex : grille hexagonale
      P : contexte politique
      nombre : nombre total de quêtes à générer
      seed : seed pour reproductibilité
      repartition : dict {contexte: proportion} (optionnel)
    
    RETOURNE : liste de dicts de quêtes
    """
    rng = random.Random(seed)
    
    # CORRECTIF v1.2 : Répartition par défaut avec zone_guerre réactivé
    # Compatible avec rencontres_dyn_hex v2.2 qui génère ce contexte
    # Total : 0.35 + 0.25 + 0.15 + 0.15 + 0.10 = 1.00 ✓
    if repartition is None:
        repartition = {
            "interieur_royaume": 0.35,  # Réduit de 0.45 à 0.35
            "frontiere": 0.25,
            "peage": 0.15,
            "capitale_proche": 0.15,
            "zone_guerre": 0.10,        # Réactivé (10% des quêtes)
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
            
            # Choisir un hexagone aléatoire pour cette quête
            hex_choisi = rng.choice(hexagones_disponibles)
            seed_quete = seed + quete_id * 1000
            
            quete = generer_quete_hex(grid_hex, P, hex_choisi, seed_quete)
            quete["id"] = f"quete_{quete_id:04d}"
            quetes.append(quete)
            quete_id += 1
    
    # Mélanger pour éviter les regroupements par contexte
    rng.shuffle(quetes)
    
    return quetes

# ===========================================================================
# 4) SÉRIALISATION / DÉSÉRIALISATION
# ===========================================================================
def quete_to_dict(quete):
    """Convertit une quête en dict sérialisable."""
    return {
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

def quete_from_dict(data):
    """Reconstruit une quête depuis un dict."""
    return {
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

# ===========================================================================
# 6) CLI DE TEST
# ===========================================================================
if __name__ == "__main__":
    import argparse
    import sys
    
    ap = argparse.ArgumentParser(description="Quêtes hexagonales fractales (v1.2)")
    ap.add_argument("--test", action="store_true", help="Test de génération")
    ap.add_argument("--seed", type=int, default=42, help="Seed de test")
    ap.add_argument("--nombre", type=int, default=20, help="Nombre de quêtes")
    a = ap.parse_args()
    
    if a.test:
        print("Test de quêtes hexagonales fractales (v1.2)")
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
        
        # Précalculer le contexte (NOUVEAU v2.2 : passer le seed)
        from rencontres_dyn_hex import precompute_hex
        P = precompute_hex(grid_hex, pol, seed=a.seed)
        
        # Afficher les statistiques de zones de guerre (NOUVEAU v2.2)
        from rencontres_dyn_hex import get_war_zones_stats, get_regions_en_guerre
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
        
        # Générer des quêtes
        quetes = generer_lot_quetes(grid_hex, P, nombre=a.nombre, seed=a.seed)
        
        print(f"\n{len(quetes)} quêtes générées :\n")
        
        # Statistiques
        par_contexte = {}
        par_difficulte = {"facile": 0, "moyenne": 0, "élevée": 0, "très_élevée": 0}
        
        for q in quetes:
            ctx = q["type_contexte"]
            par_contexte[ctx] = par_contexte.get(ctx, 0) + 1
            par_difficulte[q["difficulte"]] = par_difficulte.get(q["difficulte"], 0) + 1
            
            print(f"[{q['id']}] {q['nom']}")
            print(f"  Contexte: {ctx} | Région: {q['region_nom']}")
            print(f"  Donneur: {q['donneur']} | Récompense: {q['recompense']} po")
            print(f"  Objectif: {q['objectif']}")
            print(f"  Description: {q['description'][:80]}...")
            if q["chemin"]:
                print(f"  Chemin: {len(q['chemin'])} hexagones, {len(q['journal_obstacles'])} obstacles")
            print()
        
        print("=" * 70)
        print("Statistiques :")
        print(f"  Par contexte : {par_contexte}")
        print(f"  Par difficulté : {par_difficulte}")
        
        # Vérification que zone_guerre est bien présent
        if "zone_guerre" in par_contexte and par_contexte["zone_guerre"] > 0:
            print(f"\n✅ zone_guerre réactivé : {par_contexte['zone_guerre']} quêtes de guerre générées")
        else:
            print(f"\n⚠️  Aucune quête de zone_guerre générée (vérifiez les zones de guerre ci-dessus)")
        
        print("\n✓ Test passé")
        sys.exit(0)
    
    ap.print_help()
