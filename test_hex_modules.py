#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
TESTS DES 3 MODULES HEXAGONAUX
Valide : hex_utils, kit_extensions_hex, rencontres_dyn_hex
"""
import sys
import os
import random
from pathlib import Path

# Ajout du dossier parent au path
ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

# Imports des modules à tester
import hex_utils as HU
import kit_extensions_hex as KH
import rencontres_dyn_hex as RH
import generateur_geomorphes_hex as GH

# ===========================================================================
# UTILITAIRE : générer une petite grille tactique pour les tests
# ===========================================================================
def generer_grille_test(w=20, h=20, seed=42):
    """Génère une grille tactique hexagonale 20×20 pour les tests."""
    print(f"🔧 Génération d'une grille tactique {w}×{h} (seed={seed})...")
    grid, elev_map, biome_map = GH.generer_tactique_hex(
        w=w, h=h, seed=seed,
        biome_dominant='PL',  # plaine pour avoir des capitales valides
        sea_level=0.20, scale=8.0, mountain_level=0.75,
        temp_range=(0.30, 0.60),
        num_rivers=2, num_routes=2, num_features=10
    )
    print(f"   ✅ Grille générée : {w}×{h} = {w*h} hex")
    return grid, elev_map

# ===========================================================================
# TEST 1 : hex_utils.py
# ===========================================================================
def test_hex_utils():
    print("\n" + "="*70)
    print("TEST 1 : hex_utils.py — Primitives hexagonales")
    print("="*70)
    
    # 1.1 Distance hexagonale
    print("\n📏 1.1 Distance hexagonale")
    d1 = HU.hex_distance(0, 0, 3, 3)
    d2 = HU.hex_distance(5, 5, 5, 5)
    d3 = HU.hex_distance(0, 0, 10, 0)
    print(f"   hex_distance(0,0 → 3,3) = {d1} (attendu: 5)")
    print(f"   hex_distance(5,5 → 5,5) = {d2} (attendu: 0)")
    print(f"   hex_distance(0,0 → 10,0) = {d3} (attendu: 10)")
    assert d1 == 5, f"Erreur: {d1} != 5"
    assert d2 == 0, f"Erreur: {d2} != 0"
    assert d3 == 10, f"Erreur: {d3} != 10"
    print("   ✅ Distances correctes")
    
    # 1.2 Conversion cube ↔ hex
    print("\n🔄 1.2 Conversion cube ↔ hex")
    for x, y in [(0,0), (5,3), (10,7), (1,1)]:
        q, r, s = HU.hex_to_cube(x, y)
        x2, y2 = HU.cube_to_hex(q, r)
        assert (x, y) == (x2, y2), f"Erreur conversion: ({x},{y}) → ({q},{r},{s}) → ({x2},{y2})"
        print(f"   ({x},{y}) → cube({q},{r},{s}) → ({x2},{y2}) ✅")
    
    # 1.3 Voisins
    print("\n🔗 1.3 Voisins hexagonaux")
    voisins = HU.get_neighbors(5, 5, 20, 20)
    print(f"   Voisins de (5,5) dans 20×20 : {len(voisins)} (attendu: 6)")
    assert len(voisins) == 6
    voisins_bord = HU.get_neighbors(0, 0, 20, 20)
    print(f"   Voisins de (0,0) dans 20×20 : {len(voisins_bord)} (attendu: 2, coin odd-q)")
    assert len(voisins_bord) == 2
    
    # 1.4 Pathfinding A*
    print("\n🛤️  1.4 Pathfinding A*")
    chemin = HU.hex_pathfind((0, 0), (10, 10), 20, 20)
    if chemin:
        print(f"   Chemin (0,0) → (10,10) : {len(chemin)} étapes")
        print(f"   Distance hex : {HU.hex_distance(0, 0, 10, 10)}")
        assert len(chemin) >= HU.hex_distance(0, 0, 10, 10) + 1
        print("   ✅ Chemin valide")
    else:
        print("   ❌ Aucun chemin trouvé")
        return False
    
    # 1.5 Voronoï hexagonal
    print("\n🗺️  1.5 Voronoï hexagonal")
    seeds = [(2, 2, 0), (15, 2, 1), (2, 15, 2), (15, 15, 3)]
    voronoi = HU.hex_voronoi(seeds, 20, 20)
    regions = set()
    for row in voronoi:
        for v in row:
            if v != -1:
                regions.add(v)
    print(f"   4 seeds → {len(regions)} régions (attendu: 4)")
    assert len(regions) == 4
    
    # 1.6 Frontières
    print("\n🚧 1.6 Frontières Voronoï")
    borders = HU.get_borders(voronoi, 20, 20)
    print(f"   {len(borders)} arêtes frontières détectées")
    assert len(borders) > 0
    print("   ✅ Frontières valides")
    
    print("\n✅ TEST 1 PASSÉ : hex_utils.py fonctionnel")
    return True

# ===========================================================================
# TEST 2 : kit_extensions_hex.py
# ===========================================================================
def test_kit_extensions_hex(grid_test):
    print("\n" + "="*70)
    print("TEST 2 : kit_extensions_hex.py — Politique hexagonale")
    print("="*70)
    
    h = len(grid_test)
    w = len(grid_test[0])
    
    # 2.1 Calcul politique
    print("\n👑 2.1 Calcul politique hexagonal")
    pol = KH.calcul_politique_hex(grid_test, seed=42, num_royaumes=4)
    print(f"   {len(pol['caps'])} capitales : {pol['caps']}")
    print(f"   {len(pol['royaumes'])} royaumes définis")
    assert len(pol['caps']) == 4
    assert len(pol['royaumes']) == 4
    
    # Vérifier que toutes les cases sont attribuées
    realm = pol['realm']
    total_cases = sum(1 for row in realm for v in row if v != -1)
    print(f"   {total_cases}/{w*h} cases attribuées à un royaume")
    assert total_cases == w * h
    
    # 2.2 Frontières et péages
    print("\n🚧 2.2 Frontières et péages")
    bords, peages = KH.bords_politique_hex(grid_test, pol)
    print(f"   {len(bords)} arêtes frontières")
    print(f"   {len(peages)} péages entre royaumes")
    assert len(bords) > 0
    assert len(peages) > 0
    
    # 2.3 Overlay politique (test visuel)
    print("\n🎨 2.3 Overlay politique (rendu PNG)")
    try:
        from PIL import Image
        img = GH.rendu_schema_hex(grid_test, cell=40, gap=0)
        KH.overlay_politique_hex(img, grid_test, pol, bords, peages, cell=40)
        img.save("test_politique_hex.png")
        print("   ✅ Image sauvegardée : test_politique_hex.png")
    except Exception as e:
        print(f"   ⚠️  Overlay non testé (Pillow absent ?) : {e}")
    
    print("\n✅ TEST 2 PASSÉ : kit_extensions_hex.py fonctionnel")
    return True

# ===========================================================================
# TEST 3 : rencontres_dyn_hex.py
# ===========================================================================
def test_rencontres_dyn_hex(grid_test):
    print("\n" + "="*70)
    print("TEST 3 : rencontres_dyn_hex.py — Rencontres & voyages hex")
    print("="*70)
    
    # 3.1 Politique requise pour precompute
    print("\n📊 3.1 Précalcul des données régionales")
    pol = KH.calcul_politique_hex(grid_test, seed=42, num_royaumes=4)
    P = RH.precompute_hex(grid_test, pol)
    print(f"   {len(P['dominant_biome'])} régions avec biome dominant")
    print(f"   Biomes dominants : {P['dominant_biome']}")
    assert len(P['dominant_biome']) > 0
    
    # 3.2 Tables régionales
    print("\n📋 3.2 Tables de rencontres régionales")
    tables, fam_sit = RH.tables_regionales_dyn_hex(grid_test, P)
    print(f"   {len(tables)} régions avec tables")
    print(f"   {len(fam_sit)} familles de situations")
    for rid, table in list(tables.items())[:2]:
        print(f"   Région {rid} : {len(table)} rencontres")
    assert len(tables) > 0
    
    # 3.3 Table locale
    print("\n🎲 3.3 Table locale (tuile spécifique)")
    table_locale = RH.table_locale_hex(grid_test, P, 5, 5)
    print(f"   Table pour (5,5) : {table_locale}")
    assert table_locale is not None
    assert len(table_locale) > 0
    
    # 3.4 Voyage avec pathfinding
    print("\n🚶 3.4 Voyage hexagonal avec rencontres")
    rng = random.Random(42)
    dep = (2, 2)
    arr = (15, 15)
    chemin, journal = RH.voyage_hex(grid_test, P, tables, dep, arr, rng)
    print(f"   Départ : {dep} → Arrivée : {arr}")
    print(f"   Chemin : {len(chemin)} étapes")
    print(f"   Rencontres : {len(journal)} événements")
    assert len(chemin) > 0
    for evt in journal[:3]:
        print(f"     - Étape {evt['etape']} @ {evt['position']} : {evt['rencontre']} ({evt['biome']})")
    
    print("\n✅ TEST 3 PASSÉ : rencontres_dyn_hex.py fonctionnel")
    return True

# ===========================================================================
# MAIN
# ===========================================================================
if __name__ == "__main__":
    print("🧪 TESTS DES MODULES HEXAGONAUX")
    print("="*70)
    
    # Générer une grille de test
    grid_test, elev_map = generer_grille_test(w=20, h=20, seed=42)
    
    # Exécuter les 3 tests
    results = []
    results.append(("hex_utils", test_hex_utils()))
    results.append(("kit_extensions_hex", test_kit_extensions_hex(grid_test)))
    results.append(("rencontres_dyn_hex", test_rencontres_dyn_hex(grid_test)))
    
    # Résumé
    print("\n" + "="*70)
    print("RÉSUMÉ DES TESTS")
    print("="*70)
    for name, ok in results:
        status = "✅ PASSÉ" if ok else "❌ ÉCHOUÉ"
        print(f"   {name:30s} : {status}")
    
    if all(ok for _, ok in results):
        print("\n🎉 TOUS LES TESTS SONT PASSÉS !")
        print("Les 3 modules sont prêts pour l'intégration dans service.py")
        sys.exit(0)
    else:
        print("\n⚠️  Certains tests ont échoué. Vérifiez les erreurs ci-dessus.")
        sys.exit(1)
