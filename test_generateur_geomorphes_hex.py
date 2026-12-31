#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
TEST D'INTÉGRATION COMPLÈTE — generateur_geomorphes_hex.py v2.9.25
====================================================================

Vérifie :
  1. Import du module
  2. Génération de biomes (make_biome_map_advanced)
  3. Réconciliation biome ↔ élévation (BIOME_ELEV_RANGE)
  4. Génération hexagonale (generer_hex)
  5. Rivières (add_rivers)
  6. Routes (add_routes)
  7. Génération tactique complète (generer_tactique_hex)
  8. Cohérence biome/altitude
  9. Topologie flat-top odd-q
  10. Sérialisation/désérialisation

Usage :
  python3 test_generateur_geomorphes_hex.py [--seed 42] [--w 10] [--h 10]
"""

import sys
import os
import time
import random
import argparse
from pathlib import Path

# ===========================================================================
# CONFIGURATION DES CHEMINS
# ===========================================================================
ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

# ===========================================================================
# IMPORTS
# ===========================================================================
try:
    import generateur_geomorphes_hex as GH
    print("✅ Import de generateur_geomorphes_hex réussi")
except ImportError as e:
    print(f"❌ Échec de l'import : {e}")
    sys.exit(1)

# ===========================================================================
# HELPERS DE TEST
# ===========================================================================
class TestResult:
    def __init__(self):
        self.passed = 0
        self.failed = 0
        self.errors = []

    def check(self, name, condition, detail=""):
        if condition:
            self.passed += 1
            print(f"  ✅ {name}")
        else:
            self.failed += 1
            self.errors.append(f"{name}: {detail}")
            print(f"  ❌ {name} — {detail}")

    def summary(self):
        total = self.passed + self.failed
        print(f"\n{'='*70}")
        print(f"RÉSULTATS : {self.passed}/{total} tests réussis")
        if self.errors:
            print(f"\nÉCHECS :")
            for err in self.errors:
                print(f"  • {err}")
        print(f"{'='*70}")
        return self.failed == 0

# ===========================================================================
# TEST 1 : CONFIGURATION
# ===========================================================================
def test_config(result):
    print("\n[TEST 1] Configuration HexMapConfig")
    config = GH.HexMapConfig()
    result.check("Config créée", config is not None)
    result.check("seed par défaut", config.seed == 42)
    result.check("w par défaut", config.w == 20)
    result.check("h par défaut", config.h == 14)
    result.check("sea_level", config.sea_level == 0.30)
    result.check("mountain_level", config.mountain_level == 0.62)
    result.check("BIOME_ELEV_RANGE existe", hasattr(GH, "BIOME_ELEV_RANGE"))
    result.check("BIOME_ELEV_RANGE contient MO", "MO" in GH.BIOME_ELEV_RANGE)
    result.check("BIOME_ELEV_RANGE contient PL", "PL" in GH.BIOME_ELEV_RANGE)
    result.check("BIOME_ELEV_RANGE contient EA", "EA" in GH.BIOME_ELEV_RANGE)

# ===========================================================================
# TEST 2 : GÉNÉRATION DE BIOMES
# ===========================================================================
def test_biome_map(result, w=10, h=10, seed=42):
    print(f"\n[TEST 2] make_biome_map_advanced ({w}x{h}, seed={seed})")
    config = GH.HexMapConfig()
    config.seed = seed
    config.w = w
    config.h = h

    biome_map, elev_map, temp_map, humid_map = GH.make_biome_map_advanced(w, h, config)

    result.check("biome_map créé", biome_map is not None)
    result.check("elev_map créé", elev_map is not None)
    result.check("temp_map créé", temp_map is not None)
    result.check("humid_map créé", humid_map is not None)

    result.check("biome_map dimensions", len(biome_map) == h and len(biome_map[0]) == w)
    result.check("elev_map dimensions", len(elev_map) == h and len(elev_map[0]) == w)

    # Vérifier que tous les biomes sont valides
    valid_biomes = set(GH.TERRAINS.keys())
    all_valid = all(
        cell in valid_biomes
        for row in biome_map
        for cell in row
        if cell is not None
    )
    result.check("Tous les biomes valides", all_valid, f"Biomes trouvés: {set(c for row in biome_map for c in row if c)}")

    # Vérifier la plage d'élévation
    min_elev = min(min(row) for row in elev_map)
    max_elev = max(max(row) for row in elev_map)
    result.check("elev_map dans [0, 1]", 0.0 <= min_elev and max_elev <= 1.0, f"[{min_elev:.3f}, {max_elev:.3f}]")

    # Compter les biomes
    from collections import Counter
    counts = Counter(cell for row in biome_map for cell in row if cell)
    print(f"  Distribution biomes: {dict(counts.most_common())}")
    result.check("Au moins 2 biomes différents", len(counts) >= 2)

    return biome_map, elev_map

# ===========================================================================
# TEST 3 : RÉCONCILIATION BIOME ↔ ÉLÉVATION
# ===========================================================================
def test_reconciliation(result, biome_map, elev_map):
    print("\n[TEST 3] _reconcile_elevation_with_biome")
    h = len(biome_map)
    w = len(biome_map[0])

    # Sauvegarder les valeurs avant
    elev_before = [row[:] for row in elev_map]

    # Appliquer la réconciliation
    elev_after = GH._reconcile_elevation_with_biome(biome_map, elev_map)

    result.check("elev_after créé", elev_after is not None)
    result.check("elev_after dimensions", len(elev_after) == h and len(elev_after[0]) == w)

    # Vérifier la cohérence biome/altitude
    errors = []
    for y in range(h):
        for x in range(w):
            fam = biome_map[y][x]
            e = elev_after[y][x]
            if fam in GH.BIOME_ELEV_RANGE:
                lo, hi = GH.BIOME_ELEV_RANGE[fam]
                if not (lo - 0.01 <= e <= hi + 0.01):
                    errors.append(f"({x},{y}) {fam}: {e:.3f} hors [{lo}, {hi}]")

    result.check("Toutes les altitudes dans la plage du biome", len(errors) == 0, f"{len(errors)} erreurs: {errors[:3]}")

    # Vérifier que la variation est préservée
    # (les valeurs ne doivent pas être toutes identiques)
    unique_vals = set(round(e, 2) for row in elev_after for e in row)
    result.check("Variation préservée", len(unique_vals) > 5, f"Seulement {len(unique_vals)} valeurs uniques")

    # Vérifier cas spécifiques
    for y in range(h):
        for x in range(w):
            fam = biome_map[y][x]
            e = elev_after[y][x]
            if fam == "MO":
                result.check(f"MO à ({x},{y}) >= 0.62", e >= 0.60, f"e={e:.3f}")
                break
        else:
            continue
        break

    return elev_after

# ===========================================================================
# TEST 4 : GÉNÉRATION HEXAGONALE
# ===========================================================================
def test_generer_hex(result, w=8, h=8, seed=42, biome_map=None):
    print(f"\n[TEST 4] generer_hex ({w}x{h}, seed={seed})")
    start = time.time()

    grid = GH.generer_hex(w, h, seed=seed, biome_map=biome_map, timeout=30)

    elapsed = time.time() - start
    result.check("Grid créé", grid is not None)
    result.check("Grid dimensions", len(grid) == h and len(grid[0]) == w)
    result.check(f"Généré en {elapsed:.1f}s", elapsed < 30)

    # Vérifier que toutes les cellules sont remplies
    empty = sum(1 for row in grid for cell in row if cell is None)
    result.check("Aucune cellule vide", empty == 0, f"{empty} cellules vides")

    # Vérifier la structure des cellules
    for y in range(h):
        for x in range(w):
            cell = grid[y][x]
            result.check(f"Cellule ({x},{y}) structure", 
                        isinstance(cell, tuple) and len(cell) >= 3,
                        f"cell={type(cell)}")
            if isinstance(cell, tuple) and len(cell) >= 3:
                tile, k, edges = cell[0], cell[1], cell[2]
                result.check(f"Cellule ({x},{y}) tile dict", isinstance(tile, dict) and "fam" in tile)
                result.check(f"Cellule ({x},{y}) edges tuple", isinstance(edges, tuple) and len(edges) == 6)

    # Compter les biomes
    counts = GH.count_biomes(grid)
    print(f"  Distribution biomes: {counts}")
    result.check("Au moins 1 biome", len(counts) > 0)

    return grid

# ===========================================================================
# TEST 5 : RIVIÈRES
# ===========================================================================
def test_add_rivers(result, grid, elev_map, seed=42):
    print(f"\n[TEST 5] add_rivers (seed={seed})")
    h = len(grid)
    w = len(grid[0])

    # Compter les arêtes 'v' avant
    v_before = sum(
        1 for row in grid for cell in row
        if isinstance(cell, tuple) and len(cell) >= 3
        for edge in cell[2]
        if isinstance(edge, tuple) and len(edge) >= 2 and edge[1] == 'v'
    )

    GH.add_rivers(grid, elev_map, seed, num_rivers=3, max_len=100)

    # Compter les arêtes 'v' après
    v_after = sum(
        1 for row in grid for cell in row
        if isinstance(cell, tuple) and len(cell) >= 3
        for edge in cell[2]
        if isinstance(edge, tuple) and len(edge) >= 2 and edge[1] == 'v'
    )

    result.check("Rivières ajoutées", v_after > v_before, f"avant={v_before}, après={v_after}")
    print(f"  Arêtes 'v': {v_before} → {v_after}")

# ===========================================================================
# TEST 6 : ROUTES
# ===========================================================================
def test_add_routes(result, grid, seed=42):
    print(f"\n[TEST 6] add_routes (seed={seed})")
    h = len(grid)
    w = len(grid[0])

    # Compter les arêtes 'c' avant
    c_before = sum(
        1 for row in grid for cell in row
        if isinstance(cell, tuple) and len(cell) >= 3
        for edge in cell[2]
        if isinstance(edge, tuple) and len(edge) >= 2 and edge[1] == 'c'
    )

    GH.add_routes(grid, seed, num_routes=2)

    # Compter les arêtes 'c' après
    c_after = sum(
        1 for row in grid for cell in row
        if isinstance(cell, tuple) and len(cell) >= 3
        for edge in cell[2]
        if isinstance(edge, tuple) and len(edge) >= 2 and edge[1] == 'c'
    )

    result.check("Routes ajoutées", c_after >= c_before, f"avant={c_before}, après={c_after}")
    print(f"  Arêtes 'c': {c_before} → {c_after}")

# ===========================================================================
# TEST 7 : GÉNÉRATION TACTIQUE COMPLÈTE
# ===========================================================================
def test_generer_tactique(result, w=10, h=10, seed=42):
    print(f"\n[TEST 7] generer_tactique_hex ({w}x{w}, seed={seed})")
    start = time.time()

    grid, elev_map, biome_map = GH.generer_tactique_hex(
        w=w, h=h, seed=seed,
        num_rivers=2, num_routes=2, num_features=5,
        biome_dominant=None  # Whittaker libre pour le test
    )

    elapsed = time.time() - start
    result.check("Grid tactique créé", grid is not None)
    result.check("elev_map tactique créé", elev_map is not None)
    result.check("biome_map tactique créé", biome_map is not None)
    result.check(f"Généré en {elapsed:.1f}s", elapsed < 60)

    # Vérifier la cohérence biome/altitude
    errors = []
    for y in range(h):
        for x in range(w):
            cell = grid[y][x]
            if isinstance(cell, tuple) and len(cell) >= 1:
                fam = cell[0].get("fam", "PL")
                e = elev_map[y][x]
                if fam in GH.BIOME_ELEV_RANGE:
                    lo, hi = GH.BIOME_ELEV_RANGE[fam]
                    if not (lo - 0.01 <= e <= hi + 0.01):
                        errors.append(f"({x},{y}) {fam}: {e:.3f} hors [{lo}, {hi}]")

    result.check("Cohérence biome/altitude tactique", len(errors) == 0, f"{len(errors)} erreurs")

    # Vérifier les rivières
    v_count = sum(
        1 for row in grid for cell in row
        if isinstance(cell, tuple) and len(cell) >= 3
        for edge in cell[2]
        if isinstance(edge, tuple) and len(edge) >= 2 and edge[1] == 'v'
    )
    result.check("Rivières présentes", v_count > 0, f"{v_count} arêtes 'v'")
    print(f"  Arêtes 'v' (rivières): {v_count}")

    # Vérifier les routes
    c_count = sum(
        1 for row in grid for cell in row
        if isinstance(cell, tuple) and len(cell) >= 3
        for edge in cell[2]
        if isinstance(edge, tuple) and len(edge) >= 2 and edge[1] == 'c'
    )
    result.check("Routes présentes", c_count > 0, f"{c_count} arêtes 'c'")
    print(f"  Arêtes 'c' (routes): {c_count}")

    return grid, elev_map, biome_map

# ===========================================================================
# TEST 8 : TOPOLOGIE FLAT-TOP ODD-Q
# ===========================================================================
def test_topologie(result):
    print("\n[TEST 8] Topologie flat-top odd-q")

    # Vérifier EDGE_OFFSETS
    result.check("EDGE_OFFSETS existe", hasattr(GH, "EDGE_OFFSETS"))
    result.check("EDGE_OFFSETS[0]", 0 in GH.EDGE_OFFSETS)
    result.check("EDGE_OFFSETS[1]", 1 in GH.EDGE_OFFSETS)
    result.check("EDGE_OFFSETS[0] length", len(GH.EDGE_OFFSETS[0]) == 6)
    result.check("EDGE_OFFSETS[1] length", len(GH.EDGE_OFFSETS[1]) == 6)

    # Vérifier les voisins
    neighbors = GH.get_neighbors_hex(0, 0, 10, 10)
    result.check("get_neighbors_hex retourne une liste", isinstance(neighbors, list))
    result.check("get_neighbors_hex non vide", len(neighbors) > 0)
    result.check("get_neighbors_hex <= 6 voisins", len(neighbors) <= 6)

    # Vérifier get_edge_index
    idx = GH.get_edge_index(0, 0, 1, 0)
    result.check("get_edge_index retourne int", isinstance(idx, int))
    result.check("get_edge_index >= 0", idx >= 0)

    # Vérifier get_opposite_edge
    opp = GH.get_opposite_edge(0)
    result.check("get_opposite_edge(0) = 3", opp == 3)
    opp = GH.get_opposite_edge(1)
    result.check("get_opposite_edge(1) = 4", opp == 4)
    opp = GH.get_opposite_edge(2)
    result.check("get_opposite_edge(2) = 5", opp == 5)

# ===========================================================================
# TEST 9 : SÉRIALISATION
# ===========================================================================
def test_serialisation(result, grid):
    print("\n[TEST 9] Sérialisation/désérialisation")

    # Sérialiser
    data = GH.serialiser_grid_hex(grid)
    result.check("serialiser_grid_hex retourne list", isinstance(data, list))
    result.check("serialiser_grid_hex dimensions", len(data) == len(grid))

    # Désérialiser
    grid2 = GH.deserialiser_grid_hex(data)
    result.check("deserialiser_grid_hex retourne list", isinstance(grid2, list))
    result.check("deserialiser_grid_hex dimensions", len(grid2) == len(grid))

    # Vérifier l'égalité
    h = len(grid)
    w = len(grid[0])
    equal = True
    for y in range(h):
        for x in range(w):
            t1, k1, e1 = grid[y][x]
            t2, k2, e2 = grid2[y][x]
            if t1["id"] != t2["id"] or k1 != k2:
                equal = False
                break
    result.check("Grid sérialisé == désérialisé", equal)

# ===========================================================================
# TEST 10 : CATALOGUE
# ===========================================================================
def test_catalogue(result):
    print("\n[TEST 10] Catalogue hexagonal")

    result.check("CATALOGUE_HEX existe", hasattr(GH, "CATALOGUE_HEX"))
    result.check("CATALOGUE_HEX non vide", len(GH.CATALOGUE_HEX) > 0)
    print(f"  Tuiles dans le catalogue: {len(GH.CATALOGUE_HEX)}")

    # Vérifier la structure
    for tile in GH.CATALOGUE_HEX[:5]:
        result.check(f"Tile {tile['id']} structure", 
                    all(k in tile for k in ["id", "nom", "fam", "edges"]))
        result.check(f"Tile {tile['id']} edges tuple", isinstance(tile["edges"], tuple))
        result.check(f"Tile {tile['id']} 6 edges", len(tile["edges"]) == 6)

    # Vérifier les familles
    fams = set(t["fam"] for t in GH.CATALOGUE_HEX)
    result.check("Famille PL présente", "PL" in fams)
    result.check("Famille MO présente", "MO" in fams)
    result.check("Famille EA présente", "EA" in fams)
    print(f"  Familles: {sorted(fams)}")

# ===========================================================================
# MAIN
# ===========================================================================
def main():
    parser = argparse.ArgumentParser(description="Test d'intégration generateur_geomorphes_hex.py")
    parser.add_argument("--seed", type=int, default=42, help="Seed de test")
    parser.add_argument("--w", type=int, default=10, help="Largeur de test")
    parser.add_argument("--h", type=int, default=10, help="Hauteur de test")
    args = parser.parse_args()

    print("="*70)
    print("TEST D'INTÉGRATION — generateur_geomorphes_hex.py v2.9.25")
    print("="*70)
    print(f"Seed: {args.seed}, Dimensions: {args.w}x{args.h}")

    result = TestResult()

    # Exécuter les tests
    test_config(result)
    biome_map, elev_map = test_biome_map(result, args.w, args.h, args.seed)
    elev_reconciled = test_reconciliation(result, biome_map, elev_map)
    grid = test_generer_hex(result, args.w, args.h, args.seed, biome_map)
    test_add_rivers(result, grid, elev_reconciled, args.seed)
    test_add_routes(result, grid, args.seed + 1000)
    test_generer_tactique(result, args.w, args.h, args.seed + 2000)
    test_topologie(result)
    test_serialisation(result, grid)
    test_catalogue(result)

    # Résumé
    success = result.summary()
    sys.exit(0 if success else 1)

if __name__ == "__main__":
    main()
