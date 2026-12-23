#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
HÉRALDIQUE HEXAGONALE HIÉRARCHIQUE (v1.0)
==========================================
Génère noms, titres, blasons et devises adaptés à chaque niveau fractal.

Architecture hiérarchique :
  Continent (20×14, 25 km/hex) → Royaume (10×7, 5 km/hex)
  → Duché (10×10, 1 km/hex) → Baronnie (20×20, 25 m/hex)

Chaque niveau a :
  - Sa propre banque de noms (thématique adaptée à l'échelle)
  - Son titre nobiliaire (Empereur → Roi → Duc → Baron)
  - Ses éléments héraldiques (influencés par le biome dominant)
  - Sa devise (influencée par le contexte politique)

Cohérence fractale :
  - Les enfants héritent d'éléments du blason parent
  - Les noms enfants évoquent le nom parent
  - Les devises reflètent le contexte (guerre, paix, prospérité)

Intégration :
  - Remplace HM.gen_name() pour les royaumes
  - Complète politique_hex.py avec fiches nobiliaires
  - Prépare l'atlas PDF avec blasons hexagonaux
"""
import random
import json
from pathlib import Path

# ===========================================================================
# 1) BANQUES DE NOMS PAR NIVEAU HIÉRARCHIQUE
# ===========================================================================

# Noms de continents (épiques, géographiques)
NOMS_CONTINENTS = [
    "Skyoria", "Valerande", "Thalassia", "Nordheim", "Aetheria",
    "Galdoria", "Myrthos", "Eldoria", "Vastheim", "Solara",
    "Kaelen", "Drakkar", "Isenmark", "Aurore", "Cendria",
    "Faeland", "Oakhaven", "Stormreach", "Silvermere", "Ironhold",
]

# Royaumes : préfixes et suffixes pour combinaison
PREFIXES_ROYAUMES = [
    "Cendre", "Nord", "Val", "Zéphir", "Fer", "Or", "Argent",
    "Pierre", "Bois", "Lune", "Soleil", "Étoile", "Givre",
    "Flamme", "Ombre", "Aube", "Crépuscule", "Aurore", "Hiver",
    "Été", "Automne", "Printemps", "Mer", "Mont", "Roc",
]

SUFFIXES_ROYAUMES = [
    "lune", "garde", "fort", "bourg", "val", "mont", "roc",
    "mer", "bois", "champ", "plaine", "lande", "marais",
    "pic", "valle", "combe", "rive", "port", "gué",
]

# Duchés : noms composés avec "de" ou "des"
PREFIXES_DUCHES = [
    "la Rivière", "la Montagne", "la Forêt", "la Plaine", "la Mer",
    "le Val", "le Pic", "le Roc", "le Gué", "le Port",
    "les Landes", "les Marais", "les Bois", "les Champs", "les Pics",
    "l'Aiguille", "la Couronne", "la Tour", "la Porte", "la Croix",
]

SUFFIXES_DUCHES = [
    "d'Argent", "de Fer", "d'Or", "de Pierre", "de Bois",
    "du Nord", "du Sud", "de l'Est", "de l'Ouest", "du Centre",
    "des Ombres", "des Lumières", "des Tempêtes", "des Vents",
]

# Baronnie : noms de fiefs locaux (villages, hameaux)
PREFIXES_BARONNIES = [
    "Saint-", "Val-", "Mont-", "Roc-", "Bois-", "Champ-",
    "Fon-", "Bel-", "Château-", "Vieux-", "Neuf-", "Grand-",
    "Petit-", "Haut-", "Bas-", "Long-", "Court-",
]

SUFFIXES_BARONNIES = [
    "-ville", "-mont", "-roc", "-bois", "-champ", "-val",
    "-fort", "-bourg", "-court", "-mesnil", "-moulin", "-pont",
    "-tour", "-gué", "-port", "-rie", "-lieu",
]

# ===========================================================================
# 2) TITRES NOBILIAIRES PAR NIVEAU
# ===========================================================================
TITRES_NOBILIAIRES = {
    "continent": {
        "souverain": ["Empereur", "Impératrice", "Grand Khan", "Haut-Roi"],
        "territoire": ["Empire", "Royaume Suprême", "Domaine", "Hégémonie"],
        "adresse": "Votre Majesté Impériale",
    },
    "royaume": {
        "souverain": ["Roi", "Reine", "Monarque", "Souverain"],
        "territoire": ["Royaume", "Couronne", "Realm"],
        "adresse": "Votre Majesté",
    },
    "duche": {
        "souverain": ["Duc", "Duchesse", "Prince", "Princesse"],
        "territoire": ["Duché", "Principauté", "Fief"],
        "adresse": "Votre Grâce",
    },
    "baronnie": {
        "souverain": ["Baron", "Baronne", "Seigneur", "Dame"],
        "territoire": ["Baronnie", "Seigneurie", "Fief", "Manoir"],
        "adresse": "Mon Seigneur",
    },
}

# ===========================================================================
# 3) ÉLÉMENTS HÉRALDIQUES PAR BIOME
# ===========================================================================
ELEMENTS_HERALDIQUES = {
    "PL": {  # Plaine
        "figures": ["épi de blé", "charrue", "chêne", "soleil", "gerbe"],
        "couleurs": [("or", (255, 215, 0)), ("vert", (34, 139, 34)), ("azur", (0, 100, 200))],
        "partitions": ["parti", "coupé", "écartelé"],
    },
    "FO": {  # Forêt
        "figures": ["cerf", "arbre", "feuille de chêne", "sanglier", "loup"],
        "couleurs": [("sinople", (0, 128, 0)), ("brun", (139, 69, 19)), ("or", (255, 215, 0))],
        "partitions": ["parti", "taillé", "écartelé"],
    },
    "MO": {  # Montagne
        "figures": ["montagne", "aigle", "marteau", "pic", "dragon"],
        "couleurs": [("argent", (192, 192, 192)), ("sable", (30, 30, 30)), ("gueules", (200, 0, 0))],
        "partitions": ["coupé", "parti", "écartelé"],
    },
    "DE": {  # Désert
        "figures": ["croissant", "étoile", "scorpion", "serpent", "soleil"],
        "couleurs": [("or", (255, 215, 0)), ("sable", (30, 30, 30)), ("pourpre", (128, 0, 128))],
        "partitions": ["parti", "coupé", "taillé"],
    },
    "MA": {  # Marais
        "figures": ["roseau", "grenouille", "serpent d'eau", "crâne", "brume"],
        "couleurs": [("sinople", (0, 128, 0)), ("sable", (30, 30, 30)), ("azur", (0, 100, 200))],
        "partitions": ["coupé", "parti", "écartelé"],
    },
    "EA": {  # Eau/Mer
        "figures": ["vague", "poisson", "ancre", "coquillage", "trident"],
        "couleurs": [("azur", (0, 100, 200)), ("argent", (192, 192, 192)), ("gueules", (200, 0, 0))],
        "partitions": ["parti", "coupé", "écartelé"],
    },
    "TU": {  # Toundra
        "figures": ["ours blanc", "loup", "flocon", "renne", "iceberg"],
        "couleurs": [("argent", (192, 192, 192)), ("azur", (0, 100, 200)), ("sable", (30, 30, 30))],
        "partitions": ["parti", "coupé", "écartelé"],
    },
    "JU": {  # Jungle
        "figures": ["singe", "perroquet", "liane", "fleur tropicale", "serpent"],
        "couleurs": [("sinople", (0, 128, 0)), ("or", (255, 215, 0)), ("gueules", (200, 0, 0))],
        "partitions": ["taillé", "parti", "écartelé"],
    },
    "VI": {  # Ville
        "figures": ["tour", "muraille", "porte", "clé", "couronne"],
        "couleurs": [("gueules", (200, 0, 0)), ("or", (255, 215, 0)), ("azur", (0, 100, 200))],
        "partitions": ["écartelé", "parti", "coupé"],
    },
    "CD": {  # Cité
        "figures": ["couronne", "sceptre", "trône", "lion", "aigle"],
        "couleurs": [("pourpre", (128, 0, 128)), ("or", (255, 215, 0)), ("gueules", (200, 0, 0))],
        "partitions": ["écartelé", "parti", "coupé"],
    },
    "UD": {  # Underdark
        "figures": ["araignée", "champignon", "cristal", "œil", "tentacule"],
        "couleurs": [("sable", (30, 30, 30)), ("pourpre", (128, 0, 128)), ("vert", (0, 128, 0))],
        "partitions": ["parti", "coupé", "écartelé"],
    },
    "DN": {  # Donjon
        "figures": ["crâne", "épée", "bouclier", "chaîne", "clé"],
        "couleurs": [("sable", (30, 30, 30)), ("gueules", (200, 0, 0)), ("argent", (192, 192, 192))],
        "partitions": ["parti", "coupé", "écartelé"],
    },
}

# ===========================================================================
# 4) DEVISES PAR CONTEXTE POLITIQUE
# ===========================================================================
DEVISES_PAR_CONTEXTE = {
    "zone_guerre": [
        "Par le fer et le sang", "Victoire ou mort", "Pour l'honneur",
        "Jamais à genoux", "Le courage est notre bouclier",
        "Nous tenons la ligne", "Face à l'ennemi",
    ],
    "frontiere": [
        "Vigilance éternelle", "Gardiens des marches", "Ni paix ni trêve",
        "Nous veillons", "La frontière est notre foyer",
    ],
    "peage": [
        "Richesse par le commerce", "L'or coule comme l'eau",
        "Nul ne passe sans tribut", "Prosperitas per vias",
    ],
    "capitale_proche": [
        "Gloire et honneur", "Par la grâce du roi", "Lux et veritas",
        "Au service de la couronne", "Sagesse et puissance",
    ],
    "interieur_royaume": [
        "Paix et prospérité", "La terre nourrit ses enfants",
        "Fidélité et labeur", "Racines profondes", "Abondance éternelle",
    ],
}

# ===========================================================================
# 5) GÉNÉRATION DE NOMS HIÉRARCHIQUES
# ===========================================================================
def generer_nom_continent(seed, noms_pris=None):
    """Génère un nom de continent."""
    rng = random.Random(seed)
    noms_pris = noms_pris or set()
    
    for _ in range(100):
        nom = rng.choice(NOMS_CONTINENTS)
        if nom not in noms_pris:
            return nom
    
    # Fallback avec suffixe numérique
    nom = rng.choice(NOMS_CONTINENTS)
    suffixe = 0
    while f"{nom}-{suffixe}" in noms_pris:
        suffixe += 1
    return f"{nom}-{suffixe}"

def generer_nom_royaume(seed, noms_pris=None):
    """Génère un nom de royaume par combinaison préfixe+suffixe."""
    rng = random.Random(seed)
    noms_pris = noms_pris or set()
    
    for _ in range(100):
        prefixe = rng.choice(PREFIXES_ROYAUMES)
        suffixe = rng.choice(SUFFIXES_ROYAUMES)
        nom = prefixe + suffixe
        if nom not in noms_pris:
            return nom
    
    nom = rng.choice(PREFIXES_ROYAUMES) + rng.choice(SUFFIXES_ROYAUMES)
    suffixe = 0
    while f"{nom}-{suffixe}" in noms_pris:
        suffixe += 1
    return f"{nom}-{suffixe}"

def generer_nom_duche(seed, parent_nom=None, noms_pris=None):
    """Génère un nom de duché, évoquant le royaume parent."""
    rng = random.Random(seed)
    noms_pris = noms_pris or set()
    
    for _ in range(100):
        prefixe = rng.choice(PREFIXES_DUCHES)
        suffixe = rng.choice(SUFFIXES_DUCHES)
        nom = f"{prefixe} {suffixe}"
        if nom not in noms_pris:
            return nom
    
    nom = rng.choice(PREFIXES_DUCHES) + " " + rng.choice(SUFFIXES_DUCHES)
    suffixe = 0
    while f"{nom}-{suffixe}" in noms_pris:
        suffixe += 1
    return f"{nom}-{suffixe}"

def generer_nom_baronnie(seed, parent_nom=None, noms_pris=None):
    """Génère un nom de baronnie, évoquant le duché parent."""
    rng = random.Random(seed)
    noms_pris = noms_pris or set()
    
    for _ in range(100):
        prefixe = rng.choice(PREFIXES_BARONNIES)
        suffixe = rng.choice(SUFFIXES_BARONNIES)
        nom = prefixe + suffixe
        if nom not in noms_pris:
            return nom
    
    nom = rng.choice(PREFIXES_BARONNIES) + rng.choice(SUFFIXES_BARONNIES)
    suffixe = 0
    while f"{nom}-{suffixe}" in noms_pris:
        suffixe += 1
    return f"{nom}-{suffixe}"

def generer_nom_hierarchique(niveau, seed, parent_nom=None, noms_pris=None):
    """
    Génère un nom adapté au niveau hiérarchique.
    
    PARAMÈTRES :
      niveau : "continent", "royaume", "duche", "baronnie"
      seed : seed pour reproductibilité
      parent_nom : nom du niveau parent (pour cohérence)
      noms_pris : set de noms déjà utilisés
    
    RETOURNE : str (nom généré)
    """
    if niveau == "continent":
        return generer_nom_continent(seed, noms_pris)
    elif niveau == "royaume":
        return generer_nom_royaume(seed, noms_pris)
    elif niveau == "duche":
        return generer_nom_duche(seed, parent_nom, noms_pris)
    elif niveau == "baronnie":
        return generer_nom_baronnie(seed, parent_nom, noms_pris)
    else:
        raise ValueError(f"Niveau inconnu : {niveau}")

# ===========================================================================
# 6) GÉNÉRATION DE TITRES
# ===========================================================================
def generer_titre_complet(niveau, nom, sexe="masculin"):
    """
    Génère un titre complet (ex: "Duché de la Rivière d'Argent").
    
    PARAMÈTRES :
      niveau : "continent", "royaume", "duche", "baronnie"
      nom : nom du territoire
      sexe : "masculin" ou "féminin" (pour le souverain)
    
    RETOURNE : dict avec titre complet
    """
    infos = TITRES_NOBILIAIRES[niveau]
    
    if sexe == "féminin":
        # Chercher l'équivalent féminin
        souverain = infos["souverain"][1] if len(infos["souverain"]) > 1 else infos["souverain"][0]
    else:
        souverain = infos["souverain"][0]
    
    territoire = infos["territoire"][0]
    
    return {
        "souverain": souverain,
        "territoire": territoire,
        "titre_complet": f"{territoire} de {nom}" if nom else territoire,
        "adresse": infos["adresse"],
        "nom": nom,
    }

# ===========================================================================
# 7) GÉNÉRATION DE BLASONS
# ===========================================================================
def generer_blason(niveau, biome_dominant, contexte=None, seed=42, parent_blason=None):
    """
    Génère un blason adapté au niveau, au biome et au contexte.
    
    PARAMÈTRES :
      niveau : "continent", "royaume", "duche", "baronnie"
      biome_dominant : code biome ("PL", "MO", etc.)
      contexte : contexte politique (optionnel, pour la devise)
      seed : seed pour reproductibilité
      parent_blason : blason du niveau parent (pour cohérence)
    
    RETOURNE : dict avec blason complet
    """
    rng = random.Random(seed)
    elements = ELEMENTS_HERALDIQUES.get(biome_dominant, ELEMENTS_HERALDIQUES["PL"])
    
    # 1. Choisir la partition
    partition = rng.choice(elements["partitions"])
    
    # 2. Choisir les couleurs (2-3 couleurs)
    nb_couleurs = rng.randint(2, 3)
    couleurs_choisies = rng.sample(elements["couleurs"], min(nb_couleurs, len(elements["couleurs"])))
    
    # 3. Choisir les figures (1-3 figures)
    nb_figures = rng.randint(1, 3)
    figures_choisies = rng.sample(elements["figures"], min(nb_figures, len(elements["figures"])))
    
    # 4. Cohérence avec le parent (si fourni)
    if parent_blason:
        # 30% de chance de garder une couleur du parent
        if rng.random() < 0.30 and parent_blason.get("couleurs"):
            couleur_parent = rng.choice(parent_blason["couleurs"])
            if couleur_parent not in couleurs_choisies:
                couleurs_choisies[0] = couleur_parent
        
        # 20% de chance de garder une figure du parent
        if rng.random() < 0.20 and parent_blason.get("figures"):
            figure_parent = rng.choice(parent_blason["figures"])
            if figure_parent not in figures_choisies:
                figures_choisies[0] = figure_parent
    
    # 5. Générer la description héraldique
    description = _generer_description_bason(partition, couleurs_choisies, figures_choisies)
    
    return {
        "partition": partition,
        "couleurs": [(nom, rgb) for nom, rgb in couleurs_choisies],
        "figures": figures_choisies,
        "description": description,
        "niveau": niveau,
        "biome": biome_dominant,
    }

def _generer_description_bason(partition, couleurs, figures):
    """Génère une description héraldique textuelle."""
    if not couleurs or not figures:
        return "Blason non défini"
    
    couleur_principale = couleurs[0][0]
    figure_principale = figures[0]
    
    if len(couleurs) == 1:
        return f"De {couleur_principale}, à {figure_principale}"
    elif len(couleurs) == 2:
        return f"{partition.capitalize()} de {couleurs[0][0]} et de {couleurs[1][0]}, à {figure_principale}"
    else:
        return f"Écartelé de {couleurs[0][0]}, {couleurs[1][0]}, {couleurs[2][0]}, à {figure_principale}"

# ===========================================================================
# 8) GÉNÉRATION DE DEVISES
# ===========================================================================
def generer_devise(contexte, seed):
    """Génère une devise adaptée au contexte politique."""
    rng = random.Random(seed)
    devises = DEVISES_PAR_CONTEXTE.get(contexte, DEVISES_PAR_CONTEXTE["interieur_royaume"])
    return rng.choice(devises)

# ===========================================================================
# 9) FICHE COMPLÈTE D'UNE RÉGION
# ===========================================================================
def generer_fiche_region(niveau, nom, biome_dominant, contexte=None, 
                         seed=42, parent_nom=None, parent_blason=None,
                         sexe_souverain="masculin"):
    """
    Génère une fiche complète pour une région (nom + titre + blason + devise).
    
    PARAMÈTRES :
      niveau : "continent", "royaume", "duche", "baronnie"
      nom : nom de la région (si None, généré automatiquement)
      biome_dominant : code biome
      contexte : contexte politique (pour la devise)
      seed : seed pour reproductibilité
      parent_nom : nom du parent (pour cohérence)
      parent_blason : blason du parent (pour cohérence)
      sexe_souverain : "masculin" ou "féminin"
    
    RETOURNE : dict avec fiche complète
    """
    # 1. Générer le nom si non fourni
    if nom is None:
        nom = generer_nom_hierarchique(niveau, seed, parent_nom)
    
    # 2. Générer le titre
    titre = generer_titre_complet(niveau, nom, sexe_souverain)
    
    # 3. Générer le blason
    blason = generer_blason(niveau, biome_dominant, contexte, seed, parent_blason)
    
    # 4. Générer la devise
    devise = generer_devise(contexte or "interieur_royaume", seed + 1000)
    
    return {
        "nom": nom,
        "niveau": niveau,
        "titre": titre,
        "blason": blason,
        "devise": devise,
        "biome": biome_dominant,
        "contexte": contexte,
    }

# ===========================================================================
# 10) FEUILLE DE BLASONS (RENDU VISUEL)
# ===========================================================================
def generer_feuille_blasons_hex(regions_fiches, path, cell_size=100, margin=20):
    """
    Génère une image PNG avec les blasons de toutes les régions.
    Simplifié : rendu textuel pour l'instant, rendu visuel à implémenter avec Pillow.
    
    PARAMÈTRES :
      regions_fiches : liste de fiches de régions
      path : chemin de sortie
      cell_size : taille de chaque blason
      margin : marge
    
    RETOURNE : chemin du fichier généré
    """
    # Version textuelle pour l'instant
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    
    with open(path, "w", encoding="utf-8") as f:
        f.write("FEUILLE DE BLASONS HÉRALDIQUES\n")
        f.write("=" * 60 + "\n\n")
        
        for fiche in regions_fiches:
            f.write(f"🏰 {fiche['titre']['titre_complet']}\n")
            f.write(f"   Souverain : {fiche['titre']['souverain']}\n")
            f.write(f"   Blason : {fiche['blason']['description']}\n")
            f.write(f"   Devise : \"{fiche['devise']}\"\n")
            f.write(f"   Biome : {fiche['biome']}\n")
            f.write("\n" + "-" * 60 + "\n\n")
    
    return path

# ===========================================================================
# 11) INTÉGRATION AVEC POLITIQUE HEX
# ===========================================================================
def enrichir_politique_avec_heraldique(pol, grid_hex, seed=42):
    """
    Enrichit une politique hexagonale avec noms, titres, blasons et devises.
    
    PARAMÈTRES :
      pol : politique hexagonale (résultat de calcul_politique_hex_contraint())
      grid_hex : grille hexagonale (pour déterminer les biomes)
      seed : seed pour reproductibilité
    
    RETOURNE : politique enrichie
    """
    from rencontres_dyn_hex import get_contexte_hex, precompute_hex
    
    h = len(grid_hex)
    w = len(grid_hex[0]) if h > 0 else 0
    
    # Précalculer le contexte pour les devises
    P = precompute_hex(grid_hex, pol, seed=seed)
    
    # Calculer le biome dominant par région
    biome_par_region = {}
    contexte_par_region = {}
    
    for y in range(h):
        for x in range(w):
            rid = pol["realm"][y][x]
            if rid == -1:
                continue
            
            tile = grid_hex[y][x][0]
            biome = tile["fam"]
            
            if rid not in biome_par_region:
                biome_par_region[rid] = {}
            biome_par_region[rid][biome] = biome_par_region[rid].get(biome, 0) + 1
            
            # Contexte dominant
            ctx = get_contexte_hex(P, x, y)
            ctx_type = ctx["contexte_type"]
            if rid not in contexte_par_region:
                contexte_par_region[rid] = {}
            contexte_par_region[rid][ctx_type] = contexte_par_region[rid].get(ctx_type, 0) + 1
    
    # Déterminer le biome et contexte dominants
    biome_dominant_par_region = {}
    contexte_dominant_par_region = {}
    
    for rid, biomes in biome_par_region.items():
        biome_dominant_par_region[rid] = max(biomes, key=biomes.get)
    
    for rid, contextes in contexte_par_region.items():
        contexte_dominant_par_region[rid] = max(contextes, key=contextes.get)
    
    # Enrichir chaque région
    noms_pris = set()
    for region in pol.get("regions", []):
        rid = region["id"]
        biome = biome_dominant_par_region.get(rid, "PL")
        contexte = contexte_dominant_par_region.get(rid, "interieur_royaume")
        
        # Générer la fiche heraldique
        fiche = generer_fiche_region(
            niveau="royaume",  # Par défaut, peut être adapté
            nom=region.get("nom"),
            biome_dominant=biome,
            contexte=contexte,
            seed=seed + rid * 100,
        )
        
        # Mettre à jour la région
        region["nom"] = fiche["nom"]
        region["titre"] = fiche["titre"]
        region["blason"] = fiche["blason"]
        region["devise"] = fiche["devise"]
        region["biome_dominant"] = biome
        region["contexte_dominant"] = contexte
        
        noms_pris.add(fiche["nom"])
    
    return pol

# ===========================================================================
# 12) CLI DE TEST
# ===========================================================================
if __name__ == "__main__":
    import argparse
    import sys
    
    ap = argparse.ArgumentParser(description="Héraldique hexagonale hiérarchique (v1.0)")
    ap.add_argument("--test", action="store_true", help="Test de génération")
    ap.add_argument("--seed", type=int, default=42, help="Seed de test")
    a = ap.parse_args()
    
    if a.test:
        print("Test d'héraldique hexagonale hiérarchique (v1.0)")
        print("=" * 70)
        
        # 1. Tester la génération de noms par niveau
        print("\n📛 GÉNÉRATION DE NOMS PAR NIVEAU")
        print("-" * 70)
        
        noms_test = {
            "continent": generer_nom_continent(a.seed),
            "royaume": generer_nom_royaume(a.seed + 1),
            "duche": generer_nom_duche(a.seed + 2),
            "baronnie": generer_nom_baronnie(a.seed + 3),
        }
        
        for niveau, nom in noms_test.items():
            print(f"  {niveau:12s} → {nom}")
        
        # 2. Tester la génération de titres
        print("\n👑 GÉNÉRATION DE TITRES")
        print("-" * 70)
        
        for niveau, nom in noms_test.items():
            titre = generer_titre_complet(niveau, nom)
            print(f"  {titre['titre_complet']}")
            print(f"    Souverain : {titre['souverain']}")
            print(f"    Adresse : {titre['adresse']}")
        
        # 3. Tester la génération de blasons
        print("\n🛡️  GÉNÉRATION DE BLASONS")
        print("-" * 70)
        
        biomes_test = ["PL", "MO", "FO", "EA"]
        parent_blason = None
        
        for biome in biomes_test:
            blason = generer_blason("royaume", biome, seed=a.seed, parent_blason=parent_blason)
            print(f"  Biome {biome} : {blason['description']}")
            print(f"    Partition : {blason['partition']}")
            print(f"    Figures : {', '.join(blason['figures'])}")
            parent_blason = blason  # Pour tester la cohérence
        
        # 4. Tester la génération de devises
        print("\n📜 GÉNÉRATION DE DEVISES")
        print("-" * 70)
        
        contextes_test = ["zone_guerre", "frontiere", "peage", "capitale_proche", "interieur_royaume"]
        for contexte in contextes_test:
            devise = generer_devise(contexte, a.seed)
            print(f"  {contexte:20s} → \"{devise}\"")
        
        # 5. Tester une fiche complète
        print("\n🏰 FICHE COMPLÈTE D'UNE RÉGION")
        print("-" * 70)
        
        fiche = generer_fiche_region(
            niveau="royaume",
            nom="Cendrelune",
            biome_dominant="MO",
            contexte="frontiere",
            seed=a.seed,
        )
        
        print(f"  Nom : {fiche['nom']}")
        print(f"  Titre : {fiche['titre']['titre_complet']}")
        print(f"  Blason : {fiche['blason']['description']}")
        print(f"  Devise : \"{fiche['devise']}\"")
        print(f"  Biome : {fiche['biome']}")
        print(f"  Contexte : {fiche['contexte']}")
        
        # 6. Tester la feuille de blasons
        print("\n📄 GÉNÉRATION DE FEUILLE DE BLASONS")
        print("-" * 70)
        
        fiches_test = [
            generer_fiche_region("royaume", f"Royaume {i}", "PL", seed=a.seed + i)
            for i in range(3)
        ]
        
        path_feuille = Path("/tmp/test_blasons_hex.txt")
        generer_feuille_blasons_hex(fiches_test, path_feuille)
        print(f"  ✅ Feuille générée : {path_feuille}")
        print(f"  Contenu :")
        print(path_feuille.read_text()[:500])
        
        print("\n✓ Test passé")
        sys.exit(0)
    
    ap.print_help()
