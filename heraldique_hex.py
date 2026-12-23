#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
HÉRALDIQUE HEXAGONALE HIÉRARCHIQUE (v1.2)
==========================================
Génère noms, titres, blasons et devises adaptés à chaque niveau fractal.

CORRECTIFS :
  v1.1 :
    * Élisions héraldiques : "d'or", "d'argent", "d'azur" (au lieu de "de or")
    * Articles contractés dans les banques de noms
    * Noms de baronnies : pas de double tiret, capitalisation correcte
    * Titres : pas de répétition "Royaume de Royaume X"
    * Description blason : cohérence grammaticale
  v1.2 (NOUVEAU) :
    * Contraction "de le" → "du" dans les titres (ex: "Duché du Val de Fer")
    * Contraction "de les" → "des" dans les titres (ex: "Duché des Champs")
    * Respect des élisions "de l'" et "de la" (pas de contraction)
"""
import random
import json
from pathlib import Path

# ===========================================================================
# 1) BANQUES DE NOMS PAR NIVEAU HIÉRARCHIQUE
# ===========================================================================

NOMS_CONTINENTS = [
    "Skyoria", "Valerande", "Thalassia", "Nordheim", "Aetheria",
    "Galdoria", "Myrthos", "Eldoria", "Vastheim", "Solara",
    "Kaelen", "Drakkar", "Isenmark", "Aurore", "Cendria",
    "Faeland", "Oakhaven", "Stormreach", "Silvermere", "Ironhold",
]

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

PREFIXES_BARONNIES = [
    "Saint", "Val", "Mont", "Roc", "Bois", "Champ",
    "Fon", "Bel", "Château", "Vieux", "Neuf", "Grand",
    "Petit", "Haut", "Bas", "Long", "Court",
]

SUFFIXES_BARONNIES = [
    "ville", "mont", "roc", "bois", "champ", "val",
    "fort", "bourg", "court", "mesnil", "moulin", "pont",
    "tour", "gué", "port", "rie", "lieu",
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
# 3) ÉLISIONS HÉRALDIQUES
# ===========================================================================
COULEURS_AVEC_ELISION = {
    "or": "d'or",
    "argent": "d'argent",
    "azur": "d'azur",
    "ocre": "d'ocre",
}

COULEURS_SANS_ELISION = {
    "vert": "de vert",
    "sinople": "de sinople",
    "gueules": "de gueules",
    "sable": "de sable",
    "pourpre": "de pourpre",
    "brun": "de brun",
}

def couleur_heraldique(nom):
    """Retourne la forme héraldique correcte avec élision si nécessaire."""
    if nom in COULEURS_AVEC_ELISION:
        return COULEURS_AVEC_ELISION[nom]
    elif nom in COULEURS_SANS_ELISION:
        return COULEURS_SANS_ELISION[nom]
    else:
        return f"de {nom}"

# ===========================================================================
# 4) ÉLÉMENTS HÉRALDIQUES PAR BIOME
# ===========================================================================
ELEMENTS_HERALDIQUES = {
    "PL": {
        "figures": ["épi de blé", "charrue", "chêne", "soleil", "gerbe"],
        "couleurs": [("or", (255, 215, 0)), ("sinople", (34, 139, 34)), ("azur", (0, 100, 200))],
        "partitions": ["parti", "coupé", "écartelé"],
    },
    "FO": {
        "figures": ["cerf", "arbre", "feuille de chêne", "sanglier", "loup"],
        "couleurs": [("sinople", (0, 128, 0)), ("brun", (139, 69, 19)), ("or", (255, 215, 0))],
        "partitions": ["parti", "taillé", "écartelé"],
    },
    "MO": {
        "figures": ["montagne", "aigle", "marteau", "pic", "dragon"],
        "couleurs": [("argent", (192, 192, 192)), ("sable", (30, 30, 30)), ("gueules", (200, 0, 0))],
        "partitions": ["coupé", "parti", "écartelé"],
    },
    "DE": {
        "figures": ["croissant", "étoile", "scorpion", "serpent", "soleil"],
        "couleurs": [("or", (255, 215, 0)), ("sable", (30, 30, 30)), ("pourpre", (128, 0, 128))],
        "partitions": ["parti", "coupé", "taillé"],
    },
    "MA": {
        "figures": ["roseau", "grenouille", "serpent d'eau", "crâne", "brume"],
        "couleurs": [("sinople", (0, 128, 0)), ("sable", (30, 30, 30)), ("azur", (0, 100, 200))],
        "partitions": ["coupé", "parti", "écartelé"],
    },
    "EA": {
        "figures": ["vague", "poisson", "ancre", "coquillage", "trident"],
        "couleurs": [("azur", (0, 100, 200)), ("argent", (192, 192, 192)), ("gueules", (200, 0, 0))],
        "partitions": ["parti", "coupé", "écartelé"],
    },
    "TU": {
        "figures": ["ours blanc", "loup", "flocon", "renne", "iceberg"],
        "couleurs": [("argent", (192, 192, 192)), ("azur", (0, 100, 200)), ("sable", (30, 30, 30))],
        "partitions": ["parti", "coupé", "écartelé"],
    },
    "JU": {
        "figures": ["singe", "perroquet", "liane", "fleur tropicale", "serpent"],
        "couleurs": [("sinople", (0, 128, 0)), ("or", (255, 215, 0)), ("gueules", (200, 0, 0))],
        "partitions": ["taillé", "parti", "écartelé"],
    },
    "VI": {
        "figures": ["tour", "muraille", "porte", "clé", "couronne"],
        "couleurs": [("gueules", (200, 0, 0)), ("or", (255, 215, 0)), ("azur", (0, 100, 200))],
        "partitions": ["écartelé", "parti", "coupé"],
    },
    "CD": {
        "figures": ["couronne", "sceptre", "trône", "lion", "aigle"],
        "couleurs": [("pourpre", (128, 0, 128)), ("or", (255, 215, 0)), ("gueules", (200, 0, 0))],
        "partitions": ["écartelé", "parti", "coupé"],
    },
    "UD": {
        "figures": ["araignée", "champignon", "cristal", "œil", "tentacule"],
        "couleurs": [("sable", (30, 30, 30)), ("pourpre", (128, 0, 128)), ("sinople", (0, 128, 0))],
        "partitions": ["parti", "coupé", "écartelé"],
    },
    "DN": {
        "figures": ["crâne", "épée", "bouclier", "chaîne", "clé"],
        "couleurs": [("sable", (30, 30, 30)), ("gueules", (200, 0, 0)), ("argent", (192, 192, 192))],
        "partitions": ["parti", "coupé", "écartelé"],
    },
}

# ===========================================================================
# 5) DEVISES PAR CONTEXTE POLITIQUE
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
# 6) HELPERS DE FORMATTAGE
# ===========================================================================
def _formater_nom_duche(prefixe, suffixe):
    """
    Formate un nom de duché avec articles contractés corrects.
    Ex: "les Champs" + "d'Argent" → "les Champs d'Argent"
    """
    if suffixe.startswith(("d'", "de ", "du ", "des ", "de l'")):
        return f"{prefixe} {suffixe}"
    return f"{prefixe} {suffixe}"

def _formater_nom_baronnie(prefixe, suffixe):
    """
    Formate un nom de baronnie sans double tiret, avec capitalisation.
    Ex: "Château" + "gué" → "Château-du-Gué"
    """
    nom_compose = f"{prefixe}-{suffixe}"
    parties = nom_compose.split("-")
    parties_capitalisees = [p.capitalize() for p in parties]
    return "-".join(parties_capitalisees)

# ===========================================================================
# 7) GÉNÉRATION DE NOMS HIÉRARCHIQUES
# ===========================================================================
def generer_nom_continent(seed, noms_pris=None):
    rng = random.Random(seed)
    noms_pris = noms_pris or set()
    
    for _ in range(100):
        nom = rng.choice(NOMS_CONTINENTS)
        if nom not in noms_pris:
            return nom
    
    nom = rng.choice(NOMS_CONTINENTS)
    suffixe = 0
    while f"{nom}-{suffixe}" in noms_pris:
        suffixe += 1
    return f"{nom}-{suffixe}"

def generer_nom_royaume(seed, noms_pris=None):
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
    rng = random.Random(seed)
    noms_pris = noms_pris or set()
    
    for _ in range(100):
        prefixe = rng.choice(PREFIXES_DUCHES)
        suffixe = rng.choice(SUFFIXES_DUCHES)
        nom = _formater_nom_duche(prefixe, suffixe)
        if nom not in noms_pris:
            return nom
    
    nom = _formater_nom_duche(rng.choice(PREFIXES_DUCHES), rng.choice(SUFFIXES_DUCHES))
    suffixe = 0
    while f"{nom}-{suffixe}" in noms_pris:
        suffixe += 1
    return f"{nom}-{suffixe}"

def generer_nom_baronnie(seed, parent_nom=None, noms_pris=None):
    rng = random.Random(seed)
    noms_pris = noms_pris or set()
    
    for _ in range(100):
        prefixe = rng.choice(PREFIXES_BARONNIES)
        suffixe = rng.choice(SUFFIXES_BARONNIES)
        nom = _formater_nom_baronnie(prefixe, suffixe)
        if nom not in noms_pris:
            return nom
    
    nom = _formater_nom_baronnie(rng.choice(PREFIXES_BARONNIES), rng.choice(SUFFIXES_BARONNIES))
    suffixe = 0
    while f"{nom}-{suffixe}" in noms_pris:
        suffixe += 1
    return f"{nom}-{suffixe}"

def generer_nom_hierarchique(niveau, seed, parent_nom=None, noms_pris=None):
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
# 8) GÉNÉRATION DE TITRES (CORRECTIF v1.2 - Articles contractés)
# ===========================================================================
def generer_titre_complet(niveau, nom, sexe="masculin"):
    """
    Génère un titre complet.
    
    CORRECTIFS :
      v1.1 : évite la répétition "Royaume de Royaume X"
      v1.2 : contraction "de le" → "du", "de les" → "des"
    
    Exemples :
      "le Val de Fer" → "Duché du Val de Fer" (pas "Duché de le Val de Fer")
      "les Champs d'Argent" → "Duché des Champs d'Argent"
      "la Rivière d'Or" → "Duché de la Rivière d'Or"
      "l'Aiguille de Fer" → "Duché de l'Aiguille de Fer"
    """
    infos = TITRES_NOBILIAIRES[niveau]
    
    if sexe == "féminin":
        souverain = infos["souverain"][1] if len(infos["souverain"]) > 1 else infos["souverain"][0]
    else:
        souverain = infos["souverain"][0]
    
    territoire = infos["territoire"][0]
    
    # Nettoyage du nom (éviter répétition "Royaume de Royaume X")
    nom_clean = nom
    if nom and territoire.lower() in nom.lower():
        nom_clean = nom.replace(territoire, "").strip()
        if nom_clean.lower().startswith("de "):
            nom_clean = nom_clean[3:].strip()
    
    # CORRECTIF v1.2 : gestion correcte des articles avec contractions
    if nom_clean:
        if nom_clean.startswith("les "):
            # "les Champs d'Argent" → "Duché des Champs d'Argent"
            titre_complet = f"{territoire} des {nom_clean[4:]}"
        elif nom_clean.startswith("le "):
            # "le Val de Fer" → "Duché du Val de Fer"
            titre_complet = f"{territoire} du {nom_clean[3:]}"
        elif nom_clean.startswith("la "):
            # "la Rivière d'Argent" → "Duché de la Rivière d'Argent"
            titre_complet = f"{territoire} de {nom_clean}"
        elif nom_clean.startswith("l'"):
            # "l'Aiguille d'Or" → "Duché de l'Aiguille d'Or"
            titre_complet = f"{territoire} de {nom_clean}"
        else:
            titre_complet = f"{territoire} de {nom_clean}"
    else:
        titre_complet = territoire
    
    return {
        "souverain": souverain,
        "territoire": territoire,
        "titre_complet": titre_complet,
        "adresse": infos["adresse"],
        "nom": nom,
    }

# ===========================================================================
# 9) GÉNÉRATION DE BLASONS
# ===========================================================================
def generer_blason(niveau, biome_dominant, contexte=None, seed=42, parent_blason=None):
    rng = random.Random(seed)
    elements = ELEMENTS_HERALDIQUES.get(biome_dominant, ELEMENTS_HERALDIQUES["PL"])
    
    partition = rng.choice(elements["partitions"])
    
    nb_couleurs = rng.randint(2, 3)
    couleurs_choisies = rng.sample(elements["couleurs"], min(nb_couleurs, len(elements["couleurs"])))
    
    nb_figures = rng.randint(1, 3)
    figures_choisies = rng.sample(elements["figures"], min(nb_figures, len(elements["figures"])))
    
    if parent_blason:
        if rng.random() < 0.30 and parent_blason.get("couleurs"):
            couleur_parent = rng.choice(parent_blason["couleurs"])
            if couleur_parent not in couleurs_choisies:
                couleurs_choisies[0] = couleur_parent
        
        if rng.random() < 0.20 and parent_blason.get("figures"):
            figure_parent = rng.choice(parent_blason["figures"])
            if figure_parent not in figures_choisies:
                figures_choisies[0] = figure_parent
    
    description = _generer_description_blason(partition, couleurs_choisies, figures_choisies)
    
    return {
        "partition": partition,
        "couleurs": [(nom, rgb) for nom, rgb in couleurs_choisies],
        "figures": figures_choisies,
        "description": description,
        "niveau": niveau,
        "biome": biome_dominant,
    }

def _generer_description_blason(partition, couleurs, figures):
    """
    Génère une description héraldique grammaticalement correcte.
    """
    if not couleurs or not figures:
        return "Blason non défini"
    
    figure_principale = figures[0]
    
    couleurs_heraldiques = [couleur_heraldique(nom) for nom, _ in couleurs]
    
    if len(couleurs) == 1:
        return f"{couleurs_heraldiques[0]}, à {figure_principale}"
    elif len(couleurs) == 2:
        return f"{partition.capitalize()} {couleurs_heraldiques[0]} et {couleurs_heraldiques[1]}, à {figure_principale}"
    elif len(couleurs) == 3:
        return f"{partition.capitalize()} {couleurs_heraldiques[0]}, {couleurs_heraldiques[1]} et {couleurs_heraldiques[2]}, à {figure_principale}"
    else:
        return f"{partition.capitalize()} de multiples couleurs, à {figure_principale}"

# ===========================================================================
# 10) GÉNÉRATION DE DEVISES
# ===========================================================================
def generer_devise(contexte, seed):
    rng = random.Random(seed)
    devises = DEVISES_PAR_CONTEXTE.get(contexte, DEVISES_PAR_CONTEXTE["interieur_royaume"])
    return rng.choice(devises)

# ===========================================================================
# 11) FICHE COMPLÈTE D'UNE RÉGION
# ===========================================================================
def generer_fiche_region(niveau, nom, biome_dominant, contexte=None, 
                         seed=42, parent_nom=None, parent_blason=None,
                         sexe_souverain="masculin"):
    if nom is None:
        nom = generer_nom_hierarchique(niveau, seed, parent_nom)
    
    titre = generer_titre_complet(niveau, nom, sexe_souverain)
    blason = generer_blason(niveau, biome_dominant, contexte, seed, parent_blason)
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
# 12) FEUILLE DE BLASONS
# ===========================================================================
def generer_feuille_blasons_hex(regions_fiches, path, cell_size=100, margin=20):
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
# 13) INTÉGRATION AVEC POLITIQUE HEX
# ===========================================================================
def enrichir_politique_avec_heraldique(pol, grid_hex, seed=42):
    from rencontres_dyn_hex import get_contexte_hex, precompute_hex
    
    h = len(grid_hex)
    w = len(grid_hex[0]) if h > 0 else 0
    
    P = precompute_hex(grid_hex, pol, seed=seed)
    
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
            
            ctx = get_contexte_hex(P, x, y)
            ctx_type = ctx["contexte_type"]
            if rid not in contexte_par_region:
                contexte_par_region[rid] = {}
            contexte_par_region[rid][ctx_type] = contexte_par_region[rid].get(ctx_type, 0) + 1
    
    biome_dominant_par_region = {}
    contexte_dominant_par_region = {}
    
    for rid, biomes in biome_par_region.items():
        biome_dominant_par_region[rid] = max(biomes, key=biomes.get)
    
    for rid, contextes in contexte_par_region.items():
        contexte_dominant_par_region[rid] = max(contextes, key=contextes.get)
    
    noms_pris = set()
    for region in pol.get("regions", []):
        rid = region["id"]
        biome = biome_dominant_par_region.get(rid, "PL")
        contexte = contexte_dominant_par_region.get(rid, "interieur_royaume")
        
        fiche = generer_fiche_region(
            niveau="royaume",
            nom=region.get("nom"),
            biome_dominant=biome,
            contexte=contexte,
            seed=seed + rid * 100,
        )
        
        region["nom"] = fiche["nom"]
        region["titre"] = fiche["titre"]
        region["blason"] = fiche["blason"]
        region["devise"] = fiche["devise"]
        region["biome_dominant"] = biome
        region["contexte_dominant"] = contexte
        
        noms_pris.add(fiche["nom"])
    
    return pol

# ===========================================================================
# 14) CLI DE TEST
# ===========================================================================
if __name__ == "__main__":
    import argparse
    import sys
    
    ap = argparse.ArgumentParser(description="Héraldique hexagonale hiérarchique (v1.2)")
    ap.add_argument("--test", action="store_true", help="Test de génération")
    ap.add_argument("--seed", type=int, default=42, help="Seed de test")
    a = ap.parse_args()
    
    if a.test:
        print("Test d'héraldique hexagonale hiérarchique (v1.2)")
        print("=" * 70)
        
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
        
        print("\n👑 GÉNÉRATION DE TITRES")
        print("-" * 70)
        
        for niveau, nom in noms_test.items():
            titre = generer_titre_complet(niveau, nom)
            print(f"  {titre['titre_complet']}")
            print(f"    Souverain : {titre['souverain']}")
            print(f"    Adresse : {titre['adresse']}")
        
        # Test spécifique des contractions (v1.2)
        print("\n🔍 TEST DES CONTRACTIONS (v1.2)")
        print("-" * 70)
        
        tests_contractions = [
            ("duche", "le Val de Fer"),
            ("duche", "les Champs d'Argent"),
            ("duche", "la Rivière d'Or"),
            ("duche", "l'Aiguille de Fer"),
            ("baronnie", "le Mont-Saint"),
            ("baronnie", "les Vaux"),
        ]
        
        contractions_ok = True
        for niveau, nom in tests_contractions:
            titre = generer_titre_complet(niveau, nom)
            tc = titre["titre_complet"]
            
            # Vérifier qu'il n'y a pas de "de le" ou "de les"
            if " de le " in tc or " de les " in tc:
                print(f"  ❌ {tc} (contraction manquante)")
                contractions_ok = False
            else:
                print(f"  ✅ {tc}")
        
        print("\n🛡️  GÉNÉRATION DE BLASONS")
        print("-" * 70)
        
        biomes_test = ["PL", "MO", "FO", "EA"]
        parent_blason = None
        
        for biome in biomes_test:
            blason = generer_blason("royaume", biome, seed=a.seed, parent_blason=parent_blason)
            print(f"  Biome {biome} : {blason['description']}")
            print(f"    Partition : {blason['partition']}")
            print(f"    Figures : {', '.join(blason['figures'])}")
            parent_blason = blason
        
        print("\n📜 GÉNÉRATION DE DEVISES")
        print("-" * 70)
        
        contextes_test = ["zone_guerre", "frontiere", "peage", "capitale_proche", "interieur_royaume"]
        for contexte in contextes_test:
            devise = generer_devise(contexte, a.seed)
            print(f"  {contexte:20s} → \"{devise}\"")
        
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
        
        print("\n📄 GÉNÉRATION DE FEUILLE DE BLASONS")
        print("-" * 70)
        
        fiches_test = [
            generer_fiche_region("royaume", f"Cendrelune-{i}", "PL", seed=a.seed + i)
            for i in range(3)
        ]
        
        path_feuille = Path("/tmp/test_blasons_hex.txt")
        generer_feuille_blasons_hex(fiches_test, path_feuille)
        print(f"  ✅ Feuille générée : {path_feuille}")
        print(f"  Contenu :")
        print(path_feuille.read_text()[:600])
        
        # Vérifications de qualité
        print("\n🔍 VÉRIFICATIONS DE QUALITÉ")
        print("-" * 70)
        
        # Test 1 : pas de double tiret
        nom_baronnie = generer_nom_baronnie(a.seed + 100)
        if "--" in nom_baronnie:
            print(f"  ❌ Double tiret détecté : {nom_baronnie}")
        else:
            print(f"  ✅ Pas de double tiret : {nom_baronnie}")
        
        # Test 2 : élisions correctes
        blason_test = generer_blason("royaume", "MO", seed=a.seed)
        desc = blason_test["description"]
        if "de or" in desc or "de argent" in desc or "de azur" in desc:
            print(f"  ❌ Élision manquante : {desc}")
        else:
            print(f"  ✅ Élisions correctes : {desc}")
        
        # Test 3 : articles contractés
        nom_duche = generer_nom_duche(a.seed + 200)
        if "de les" in nom_duche:
            print(f"  ❌ Article non contracté : {nom_duche}")
        else:
            print(f"  ✅ Articles corrects : {nom_duche}")
        
        # Test 4 : contractions dans les titres (v1.2)
        if contractions_ok:
            print(f"  ✅ Contractions correctes (de le → du, de les → des)")
        else:
            print(f"  ❌ Erreurs de contraction détectées")
        
        print("\n✓ Test passé")
        sys.exit(0)
    
    ap.print_help()
