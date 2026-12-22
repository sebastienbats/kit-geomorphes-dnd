#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
PONT HEXAGONAL → INTÉRIEUR (v1.0)
Module de liaison entre le système hexagonal (generateur_geomorphes_hex.py)
et le système d'intérieur carré (interieur.py).

Rôles :
  1. Mapper les tuiles hexagonales (H0xx, H1xx, H2xx) vers les profils d'intérieur.
  2. Filtrer : seuls les bâtiments/donjons/châteaux sont ouvrables.
  3. Générer des intérieurs déterministes (seed = base + x*31 + y*17).
  4. Lier une grille tactique hexagonale à un dictionnaire d'intérieurs.

Chaîne d'échelles complète :
  Continent (25 km/hex) → Royaume (5 km) → Duché (1 km) → Tactique (25 m/hex) → Intérieur (2 m/tuile carrée)

CLI de test :
  python interieur_hex.py --audit        # vérifie la couverture des profils
  python interieur_hex.py --hex H091     # génère l'intérieur d'une tuile spécifique
  python interieur_hex.py --hex H110     # château
  python interieur_hex.py --hex H121     # kasbah
"""
import random
import os
import argparse
import sys

# ---------------------------------------------------------------------------
# 0) Import du module d'intérieur (interieur.py)
# ---------------------------------------------------------------------------
try:
    import interieur as I
except ImportError as e:
    print(f"[interieur_hex] ERREUR : impossible d'importer interieur.py : {e}", file=sys.stderr)
    print("Vérifiez que interieur.py est dans le même dossier ou dans PYTHONPATH.", file=sys.stderr)
    sys.exit(1)

# ---------------------------------------------------------------------------
# 1) Mapping tuiles hexagonales → profils d'intérieur
# ---------------------------------------------------------------------------

# Profils disponibles (doit correspondre à interieur.PROFILS)
PROFILS_VALIDES = set(I.PROFILS.keys())

# Mapping ID hex → profil (lookup exact)
MAP_HEX_PROFIL = {
    # --- DONJONS (DN) ---
    "H091": "donjon",     # couloir N-S
    "H092": "donjon",     # couloir coudé
    "H093": "donjon",     # porte fermée
    "H094": "donjon",     # salle à portes
    "H095": "donjon",     # escalier descendant
    "H096": "crypte",     # crypte au sarcophage
    "H097": "underdark",  # rivière souterraine

    # --- UNDERDARK (UD) ---
    "H081": "underdark",  # caverne sombre
    "H082": "underdark",  # champignons lumineux
    "H083": "underdark",  # cristaux brillants
    "H084": "underdark",  # lac de magma

    # --- VILLAGES / VILLES (VI) ---
    "H101": "maison",     # ruelle entre chaumières
    "H102": "maison",     # voie courbe
    "H103": "maison",     # carrefour au puits
    "H104": "auberge",    # place de marché
    "H105": "chapelle",   # chapelle
    "H106": "maison",     # pâturage à moutons (ferme)
    "H107": "maison",     # palissade + portail
    "H108": "moulin",     # moulin sur ruisseau
    "H109": "manoir",     # rue pavée N-S
    "H110": "chateau",    # carrefour pavé
    "H111": "chateau",    # canal + pont
    "H112": "chateau",    # porte de rempart

    # --- CITÉS DÉSERTIQUES (CD) ---
    "H121": "kasbah",         # kasbah crénelée
    "H122": "caravanserai",   # bazar aux auvents
    "H123": "kasbah",         # porte monumentale
    "H124": "caravanserai",   # caravansérail
    "H125": "kasbah",         # ruelles ocre
    "H126": "mosquee",        # place à fontaine
    "H127": "kasbah",         # rigoles d'irrigation

    # --- FEATURES SPÉCIALES ---
    "H015": "crypte",         # ruines anciennes (forêt)
    "H024": "repaire",        # ruines ensablées (désert)
    "H074": "temple_jungle",  # pyramide-temple (jungle)
}

# Fallback par famille (si l'ID n'est pas dans MAP_HEX_PROFIL)
FALLBACK_FAMILLE = {
    "DN": "donjon",
    "UD": "underdark",
    "VI": "maison",
    "CD": "kasbah",
}

# Familles hexagonales ouvrables (peuvent avoir un intérieur)
FAMILLES_OUVRABLES = {"DN", "UD", "VI", "CD"}

# Familles hexagonales NON ouvrables (terrain naturel)
FAMILLES_NATURELLES = {"PL", "FO", "DE", "MO", "MA", "EA", "TU", "JU"}


# ---------------------------------------------------------------------------
# 2) Fonctions de lookup
# ---------------------------------------------------------------------------

def profil_pour_hex(tile_hex):
    """
    Retourne le profil d'intérieur pour une tuile hexagonale.
    
    tile_hex : dict avec clés 'id', 'fam', 'nom' (format du catalogue hex)
    Retourne : str (nom du profil) ou None si pas ouvrable
    
    Ordre de résolution :
      1. Lookup par ID exact dans MAP_HEX_PROFIL
      2. Fallback par famille dans FALLBACK_FAMILLE
      3. None (terrain naturel, non ouvrable)
    """
    if tile_hex is None:
        return None
    
    tile_id = tile_hex.get("id", "")
    tile_fam = tile_hex.get("fam", "")
    
    # 1. Lookup par ID exact
    if tile_id in MAP_HEX_PROFIL:
        profil = MAP_HEX_PROFIL[tile_id]
        # Vérifier que le profil existe dans interieur.py
        if profil in PROFILS_VALIDES:
            return profil
        else:
            print(f"[interieur_hex] WARNING : profil '{profil}' pour {tile_id} "
                  f"n'existe pas dans interieur.PROFILS", file=sys.stderr)
    
    # 2. Fallback par famille
    if tile_fam in FALLBACK_FAMILLE:
        return FALLBACK_FAMILLE[tile_fam]
    
    # 3. Non ouvrable
    return None


def est_ouvrable(tile_hex):
    """
    Vérifie si une tuile hexagonale peut avoir un intérieur.
    Retourne True si la famille est dans FAMILLES_OUVRABLES.
    """
    if tile_hex is None:
        return False
    return tile_hex.get("fam", "") in FAMILLES_OUVRABLES


def get_taille_profil(profil):
    """
    Retourne la taille (w, h) d'un profil d'intérieur.
    Utilise interieur.TAILLES_PROFIL.
    """
    return I.TAILLES_PROFIL.get(profil, (6, 5))


# ---------------------------------------------------------------------------
# 3) Génération d'intérieur pour une tuile hex
# ---------------------------------------------------------------------------

def generer_interieur_hex(tile_hex, seed):
    """
    Génère un intérieur carré pour une tuile hexagonale.
    
    tile_hex : dict avec clés 'id', 'fam', 'nom'
    seed : entier déterministe (ex: seed_base + x*31 + y*17)
    
    Retourne : (profil, grid) ou (None, None) si pas ouvrable
    """
    profil = profil_pour_hex(tile_hex)
    if profil is None:
        return None, None
    
    # Taille selon le profil
    w, h = get_taille_profil(profil)
    
    # Pool de tuiles selon le profil
    pool = I.PROFILS.get(profil)
    if pool is None:
        print(f"[interieur_hex] ERREUR : profil '{profil}' sans pool de tuiles", file=sys.stderr)
        return None, None
    
    # Génération via interieur.generer_int
    try:
        grid = I.generer_int(w, h, seed, pool=pool)
    except SystemExit as e:
        print(f"[interieur_hex] ERREUR génération profil '{profil}' (seed={seed}) : {e}", file=sys.stderr)
        return None, None
    
    return profil, grid


def generer_et_rendre(tile_hex, seed, cell=256, sat=1.0):
    """
    Génère un intérieur ET le rend en image PNG.
    
    Retourne : (profil, grid, image) ou (None, None, None)
    """
    profil, grid = generer_interieur_hex(tile_hex, seed)
    if profil is None:
        return None, None, None
    
    img = I.rendu_interieur(grid, cell=cell, sat=sat)
    return profil, grid, img


# ---------------------------------------------------------------------------
# 4) Liaison complète d'une grille tactique
# ---------------------------------------------------------------------------

def lier_interieurs_hex(grid_tact, seed_base):
    """
    Crée un dictionnaire {(x, y): (profil, grid)} pour toutes les tuiles
    ouvrables de la grille tactique hexagonale.
    
    grid_tact : grille hexagonale 2D (liste de listes de (tile, k, edges))
    seed_base : seed de base pour la génération déterministe
    
    Retourne : dict {(x, y): (profil, grid)}
    """
    out = {}
    for y, row in enumerate(grid_tact):
        for x, cell in enumerate(row):
            if cell is None:
                continue
            
            tile_hex, k, e = cell
            
            if not est_ouvrable(tile_hex):
                continue
            
            # Seed déterministe par position
            seed = seed_base + x * 31 + y * 17
            
            profil, grid = generer_interieur_hex(tile_hex, seed)
            if profil is not None:
                out[(x, y)] = (profil, grid)
    
    return out


def lier_interieurs_hex_complet(grid_tact, seed_base, cell=256, sat=1.0):
    """
    Version étendue qui retourne aussi les images rendues.
    
    Retourne : dict {(x, y): (profil, grid, image)}
    """
    out = {}
    for y, row in enumerate(grid_tact):
        for x, cell in enumerate(row):
            if cell is None:
                continue
            
            tile_hex, k, e = cell
            
            if not est_ouvrable(tile_hex):
                continue
            
            seed = seed_base + x * 31 + y * 17
            profil, grid, img = generer_et_rendre(tile_hex, seed, cell=cell, sat=sat)
            
            if profil is not None:
                out[(x, y)] = (profil, grid, img)
    
    return out


# ---------------------------------------------------------------------------
# 5) Statistiques et audit
# ---------------------------------------------------------------------------

def stats_couverture():
    """
    Retourne des statistiques sur la couverture du mapping hex → intérieur.
    """
    total = len(MAP_HEX_PROFIL)
    ouvrables = sum(1 for p in MAP_HEX_PROFIL.values() if p in PROFILS_VALIDES)
    invalides = total - ouvrables
    
    # Compter par famille
    par_famille = {}
    for tile_id, profil in MAP_HEX_PROFIL.items():
        fam = tile_id[1]  # H0xx → 0, H1xx → 1, etc.
        # Mieux : extraire la famille du catalogue
        for t in I.CATALOGUE_INT:
            pass  # pas nécessaire ici
    
    return {
        "total_mappings": total,
        "profils_valides": ouvrables,
        "profils_invalides": invalides,
        "profils_disponibles": sorted(PROFILS_VALIDES),
    }


def audit_couverture():
    """
    Vérifie que tous les profils référencés existent dans interieur.py.
    """
    print("=" * 70)
    print("AUDIT COUVERTURE interieur_hex.py")
    print("=" * 70)
    
    stats = stats_couverture()
    print(f"\nTotal mappings hex → profil : {stats['total_mappings']}")
    print(f"Profils valides : {stats['profils_valides']}")
    print(f"Profils invalides : {stats['profils_invalides']}")
    print(f"\nProfils disponibles dans interieur.py :")
    for p in stats['profils_disponibles']:
        w, h = get_taille_profil(p)
        print(f"  - {p:20s} ({w}x{h})")
    
    # Vérifier les mappings
    print(f"\nMappings hex → profil :")
    for tile_id in sorted(MAP_HEX_PROFIL.keys()):
        profil = MAP_HEX_PROFIL[tile_id]
        valide = "✓" if profil in PROFILS_VALIDES else "✗"
        print(f"  {valide} {tile_id:6s} → {profil}")
    
    print("\n" + "=" * 70)
    if stats['profils_invalides'] == 0:
        print("RÉSULTAT : COUVERTURE COMPLÈTE ✓")
    else:
        print(f"RÉSULTAT : {stats['profils_invalides']} PROFILS INVALIDES ✗")
    print("=" * 70)
    
    return stats['profils_invalides'] == 0


# ---------------------------------------------------------------------------
# 6) CLI de test
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="Pont hexagonal → intérieur (v1.0)")
    ap.add_argument("--audit", action="store_true", help="Vérifie la couverture des profils")
    ap.add_argument("--hex", type=str, default=None, help="ID de tuile hex à tester (ex: H091, H110)")
    ap.add_argument("--seed", type=int, default=42, help="Seed de génération")
    ap.add_argument("--cell", type=int, default=256, help="Taille de cellule en pixels")
    ap.add_argument("--sat", type=float, default=1.0, help="Saturation (0=n&b, 1=teinté)")
    ap.add_argument("--out", type=str, default="interieur_hex.png", help="Fichier de sortie")
    a = ap.parse_args()
    
    if a.audit:
        ok = audit_couverture()
        sys.exit(0 if ok else 1)
    
    if a.hex:
        # Chercher la tuile dans le catalogue hex
        try:
            import generateur_geomorphes_hex as GH
        except ImportError:
            print(f"[interieur_hex] ERREUR : impossible d'importer generateur_geomorphes_hex.py", file=sys.stderr)
            sys.exit(1)
        
        tile_hex = None
        for t in GH.CATALOGUE_HEX:
            if t["id"] == a.hex:
                tile_hex = t
                break
        
        if tile_hex is None:
            print(f"[interieur_hex] ERREUR : tuile '{a.hex}' non trouvée dans le catalogue hex", file=sys.stderr)
            sys.exit(1)
        
        print(f"[interieur_hex] Tuile : {tile_hex['id']} ({tile_hex['nom']}) - famille {tile_hex['fam']}")
        
        profil, grid, img = generer_et_rendre(tile_hex, a.seed, cell=a.cell, sat=a.sat)
        
        if profil is None:
            print(f"[interieur_hex] ERREUR : pas de profil pour {a.hex}")
            sys.exit(1)
        
        print(f"[interieur_hex] Profil : {profil}")
        print(f"[interieur_hex] Taille : {len(grid[0])}x{len(grid)}")
        print(f"[interieur_hex] Sauvegarde : {a.out}")
        
        img.save(a.out)
        print(f"[interieur_hex] OK")
    else:
        ap.print_help()
