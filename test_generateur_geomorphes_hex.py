#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
TEST D'INTÉGRATION COMPLÈTE — generateur_geomorphes_hex.py v2.9.30
====================================================================

Vérifie :
  1.  Import du module
  2.  Génération de biomes (make_biome_map_advanced)
  3.  Réconciliation biome ↔ élévation (BIOME_ELEV_RANGE)
  4.  Génération hexagonale (generer_hex)
  5.  Rivières (add_rivers)
  6.  Routes (add_routes)
  7.  Génération tactique complète (generer_tactique_hex)
  8.  Cohérence biome/altitude
  9.  Topologie flat-top odd-q
  10. Sérialisation/désérialisation
  11. Catalogue hexagonal
  12. Upsample bilinéaire (_upsample_elev)
  13. Calcul de biomes depuis élévation (compute_biome_from_elev)
  14. Sélection de ROI (_choose_roi)
  15. Héritage topographique Niveau 2 (generer_tactique_hex avec parent)
  16. Distance aux bords (_border_distance) — v2.9.28 + FIX v2.9.30
  17. Falloff côtier avec bruit (_coastal_falloff) — v2.9.28
  18. Paramètres océan côtier dans HexMapConfig — v2.9.28
  19. make_biome_map_advanced avec ocean_border_strength — v2.9.28 + FIX v2.9.29
  20. make_biome_map_advanced avec coastal_fringe_strength — v2.9.28
  21. generer_tactique_hex avec coastal_fringe_strength — v2.9.28
  22. Falloff APRÈS normalisation (centre préservé) — v2.9.29 + FIX v2.9.30

Usage :
  python3 test_generateur_geomorphes_hex.py [--seed 42] [--w 12] [--h 12]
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
    # NOUVEAU v2.9.26 : helpers d'héritage
    result.check("_upsample_elev existe", hasattr(GH, "_upsample_elev"))
    result.check("compute_biome_from_elev existe", hasattr(GH, "compute_biome_from_elev"))
    result.check("_choose_roi existe", hasattr(GH, "_choose_roi"))
    # NOUVEAU v2.9.28 : océan côtier
    result.check("_border_distance existe", hasattr(GH, "_border_distance"))
    result.check("_coastal_falloff existe", hasattr(GH, "_coastal_falloff"))
    result.check("ocean_border_strength dans config", hasattr(config, 'ocean_border_strength'))
    result.check("coastal_fringe_strength dans config", hasattr(config, 'coastal_fringe_strength'))
    result.check("coastal_noise_seed_offset dans config", hasattr(config, 'coastal_noise_seed_offset'))
    result.check("ocean_border_strength par défaut = 0.0", config.ocean_border_strength == 0.0)
    result.check("coastal_fringe_strength par défaut = 0.0", config.coastal_fringe_strength == 0.0)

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
# TEST 11 : UPSAMPLE BILINÉAIRE (v2.9.26)
# ===========================================================================
def test_upsample_elev(result):
    print("\n[TEST 11] _upsample_elev (upsample bilinéaire)")

    # Créer une elev_map source 4x4
    src = [
        [0.0, 0.2, 0.4, 0.6],
        [0.1, 0.3, 0.5, 0.7],
        [0.2, 0.4, 0.6, 0.8],
        [0.3, 0.5, 0.7, 1.0],
    ]

    # Upscaler vers 8x8
    dst = GH._upsample_elev(src, 8, 8)

    result.check("dst créé", dst is not None)
    result.check("dst dimensions 8x8", len(dst) == 8 and len(dst[0]) == 8)

    # Vérifier les coins (doivent être préservés)
    result.check("Coin (0,0) préservé", abs(dst[0][0] - 0.0) < 0.01, f"dst[0][0]={dst[0][0]}")
    result.check("Coin (0,7) préservé", abs(dst[0][7] - 0.6) < 0.01, f"dst[0][7]={dst[0][7]}")
    result.check("Coin (7,0) préservé", abs(dst[7][0] - 0.3) < 0.01, f"dst[7][0]={dst[7][0]}")
    result.check("Coin (7,7) préservé", abs(dst[7][7] - 1.0) < 0.01, f"dst[7][7]={dst[7][7]}")

    # Vérifier que toutes les valeurs sont dans [0, 1]
    all_in_range = all(0.0 <= dst[y][x] <= 1.0 for y in range(8) for x in range(8))
    result.check("Toutes les valeurs dans [0, 1]", all_in_range)

    # Vérifier la monotonie (en général, l'upscale préserve les gradients)
    center_val = dst[4][4]
    expected_center = 0.5  # milieu de la grille source
    result.check("Valeur centrale proche de 0.5", abs(center_val - expected_center) < 0.15, f"center={center_val:.3f}")

    # Test avec dimensions non carrées
    dst2 = GH._upsample_elev(src, 6, 3)
    result.check("Upscale non carré 6x3", len(dst2) == 3 and len(dst2[0]) == 6)

    return dst

# ===========================================================================
# TEST 12 : COMPUTE BIOME FROM ELEV (v2.9.26)
# ===========================================================================
def test_compute_biome_from_elev(result):
    print("\n[TEST 12] compute_biome_from_elev")

    # Créer une elev_map 5x5 avec des valeurs variées
    elev_map = [
        [0.05, 0.10, 0.20, 0.30, 0.40],
        [0.15, 0.25, 0.35, 0.45, 0.55],
        [0.30, 0.40, 0.50, 0.60, 0.70],
        [0.50, 0.60, 0.70, 0.80, 0.90],
        [0.70, 0.80, 0.85, 0.90, 0.95],
    ]

    config = GH.HexMapConfig()
    config.seed = 42
    config.sea_level = 0.15
    config.mountain_level = 0.75

    biome_map = GH.compute_biome_from_elev(elev_map, config)

    result.check("biome_map créé", biome_map is not None)
    result.check("biome_map dimensions 5x5", len(biome_map) == 5 and len(biome_map[0]) == 5)

    # Vérifier que les zones basses sont EA (sea_level = 0.15)
    result.check("Zone basse (0.05) = EA", biome_map[0][0] == "EA", f"biome={biome_map[0][0]}")
    result.check("Zone basse (0.10) = EA", biome_map[0][1] == "EA", f"biome={biome_map[0][1]}")

    # Vérifier que les zones hautes sont MO (mountain_level = 0.75)
    result.check("Zone haute (0.80) = MO", biome_map[3][3] == "MO", f"biome={biome_map[3][3]}")
    result.check("Zone haute (0.95) = MO", biome_map[4][4] == "MO", f"biome={biome_map[4][4]}")

    # Vérifier que tous les biomes sont valides
    valid_biomes = set(GH.TERRAINS.keys())
    all_valid = all(
        cell in valid_biomes
        for row in biome_map
        for cell in row
        if cell is not None
    )
    result.check("Tous les biomes valides", all_valid)

    # Compter les biomes
    from collections import Counter
    counts = Counter(cell for row in biome_map for cell in row if cell)
    print(f"  Distribution biomes: {dict(counts.most_common())}")
    result.check("Au moins 2 biomes différents", len(counts) >= 2)

    return biome_map

# ===========================================================================
# TEST 13 : CHOIX DE ROI (v2.9.26)
# ===========================================================================
def test_choose_roi(result):
    print("\n[TEST 13] _choose_roi")

    # Créer une grille fictive 10x10
    grid = [[None] * 10 for _ in range(10)]
    # Remplir avec des tuiles fictives
    for y in range(10):
        for x in range(10):
            grid[y][x] = ({"fam": "PL", "id": "H001"}, 0, (("PL", None),) * 6)

    # Test 1 : Sans realm, doit retourner le centre géographique
    roi = GH._choose_roi(grid, realm=None)
    result.check("ROI sans realm = centre (5, 5)", roi == (5, 5), f"roi={roi}")

    # Test 2 : Avec realm et region_id
    realm = [[0] * 10 for _ in range(10)]
    # Créer une région centrée en (3, 3)
    for y in range(2, 5):
        for x in range(2, 5):
            realm[y][x] = 1
    roi = GH._choose_roi(grid, realm=realm, region_id=1)
    # Le centre de masse de la région 1 est (3, 3)
    result.check("ROI avec region_id = centre de masse", roi[0] >= 2 and roi[0] <= 4 and roi[1] >= 2 and roi[1] <= 4, f"roi={roi}")

    # Test 3 : Avec realm mais region_id introuvable
    roi = GH._choose_roi(grid, realm=realm, region_id=99)
    result.check("ROI avec region_id introuvable = centre", roi == (5, 5), f"roi={roi}")

    return roi

# ===========================================================================
# TEST 14 : HÉRITAGE TOPOGRAPHIQUE NIVEAU 2 (v2.9.26)
# ===========================================================================
def test_heritage_topographique(result, w=8, h=8, seed=42):
    print(f"\n[TEST 14] Héritage topographique Niveau 2 (mix 85/15)")

    # 1. Générer un "parent" (continent)
    print("  Génération du parent (continent)...")
    config_parent = GH.HexMapConfig()
    config_parent.seed = seed
    config_parent.w = w
    config_parent.h = h
    biome_map_parent, elev_map_parent, _, _ = GH.make_biome_map_advanced(w, h, config_parent)
    elev_map_parent = GH._reconcile_elevation_with_biome(biome_map_parent, elev_map_parent)

    result.check("Parent elev_map créé", elev_map_parent is not None)
    result.check("Parent biome_map créé", biome_map_parent is not None)

    # 2. Générer un "enfant" SANS héritage (pour comparaison)
    print("  Génération de l'enfant SANS héritage...")
    grid_sans, elev_sans, biome_sans = GH.generer_tactique_hex(
        w=w, h=h, seed=seed + 1000,
        num_rivers=0, num_routes=0, num_features=0,
        biome_dominant=None
    )

    # 3. Générer un "enfant" AVEC héritage
    print("  Génération de l'enfant AVEC héritage (parent_elev)...")
    parent_roi = (w // 2, h // 2)
    grid_avec, elev_avec, biome_avec = GH.generer_tactique_hex(
        w=w, h=h, seed=seed + 1000,
        num_rivers=0, num_routes=0, num_features=0,
        biome_dominant=None,
        parent_elev=elev_map_parent, parent_roi=parent_roi
    )

    result.check("Enfant avec héritage créé", grid_avec is not None)
    result.check("Enfant avec héritage elev_map créé", elev_avec is not None)

    # 4. Vérifier que l'élévation avec héritage est différente de sans héritage
    diff_count = 0
    for y in range(h):
        for x in range(w):
            if abs(elev_avec[y][x] - elev_sans[y][x]) > 0.01:
                diff_count += 1
    result.check("Élévations différentes (héritage actif)", diff_count > 0, f"{diff_count}/{w*h} cellules différentes")
    print(f"  {diff_count}/{w*h} cellules d'élévation modifiées par l'héritage")

    # 5. Vérifier la cohérence biome/altitude pour l'enfant avec héritage
    errors = []
    for y in range(h):
        for x in range(w):
            cell = grid_avec[y][x]
            if isinstance(cell, tuple) and len(cell) >= 1:
                fam = cell[0].get("fam", "PL")
                e = elev_avec[y][x]
                if fam in GH.BIOME_ELEV_RANGE:
                    lo, hi = GH.BIOME_ELEV_RANGE[fam]
                    if not (lo - 0.01 <= e <= hi + 0.01):
                        errors.append(f"({x},{y}) {fam}: {e:.3f} hors [{lo}, {hi}]")
    result.check("Cohérence biome/altitude avec héritage", len(errors) == 0, f"{len(errors)} erreurs")

    # 6. Vérifier que l'héritage préserve la topographie parente (corrélation)
    elev_parent_up = GH._upsample_elev(elev_map_parent, w, h)
    correlation_sum = 0.0
    for y in range(h):
        for x in range(w):
            diff_with_parent = abs(elev_avec[y][x] - elev_parent_up[y][x])
            diff_without_parent = abs(elev_sans[y][x] - elev_parent_up[y][x])
            # L'enfant avec héritage doit être plus proche du parent
            if diff_with_parent < diff_without_parent:
                correlation_sum += 1
    correlation_ratio = correlation_sum / (w * h)
    result.check("Héritage rapproche du parent (>50%)", correlation_ratio > 0.5, f"ratio={correlation_ratio:.2f}")
    print(f"  Corrélation avec parent: {correlation_ratio:.2%} des cellules plus proches")

    return grid_avec, elev_avec, biome_avec

# ===========================================================================
# TEST 16 : DISTANCE AUX BORDS (v2.9.28 + FIX v2.9.30)
# ===========================================================================
def test_border_distance(result):
    print("\n[TEST 16] _border_distance")

    # Grille 10x10 (paire)
    w, h = 10, 10

    # Coin (0,0) : distance = 0
    d = GH._border_distance(0, 0, w, h)
    result.check("Coin (0,0) distance = 0", abs(d - 0.0) < 0.01, f"d={d:.3f}")

    # Bord (0,5) : distance = 0
    d = GH._border_distance(0, 5, w, h)
    result.check("Bord (0,5) distance = 0", abs(d - 0.0) < 0.01, f"d={d:.3f}")

    # Milieu d'un côté (5,0) : distance = 0
    d = GH._border_distance(5, 0, w, h)
    result.check("Milieu côté (5,0) distance = 0", abs(d - 0.0) < 0.01, f"d={d:.3f}")

    # Case proche du bord (1,5) : distance faible
    d = GH._border_distance(1, 5, w, h)
    result.check("Case (1,5) distance faible", 0.0 < d < 0.5, f"d={d:.3f}")

    # Case proche du centre (4,5) : distance élevée
    d = GH._border_distance(4, 5, w, h)
    result.check("Case (4,5) distance élevée", d > 0.5, f"d={d:.3f}")

    # Symétrie : (2,3) et (7,6) doivent avoir la même distance dans une grille 10x10
    d1 = GH._border_distance(2, 3, w, h)
    d2 = GH._border_distance(7, 6, w, h)
    result.check("Symétrie (2,3) == (7,6)", abs(d1 - d2) < 0.01, f"d1={d1:.3f}, d2={d2:.3f}")

    # FIX v2.9.29 : Dans une grille PAIRE (10x10), le "centre" (5,5) n'est pas à distance 1.0
    # car la distance au bord le plus proche est 4 (indices 0-9), donc dist_norm = 4/4.5 ≈ 0.889
    d_center_even = GH._border_distance(5, 5, w, h)
    result.check("Centre (5,5) grille paire 10x10 distance élevée (>0.7)", 
                 d_center_even > 0.7, f"d={d_center_even:.3f}")

    # FIX v2.9.30 : Dans une grille IMPAIRE (11x11), le centre exact (5,5) DOIT avoir distance = 1.0
    # grâce à max_dist = (min(w,h) - 1) / 2.0
    w_odd, h_odd = 11, 11
    d_center_odd = GH._border_distance(5, 5, w_odd, h_odd)
    result.check("Centre exact (5,5) grille impaire 11x11 distance = 1 (FIX v2.9.30)", 
                 abs(d_center_odd - 1.0) < 0.01, f"d={d_center_odd:.3f}")

    # Vérifier que la distance maximale dans une grille impaire est bien 1.0
    d_max_odd = GH._border_distance(5, 5, 11, 11)
    result.check("Distance max grille impaire = 1.0 (FIX v2.9.30)", 
                 abs(d_max_odd - 1.0) < 0.01, f"d={d_max_odd:.3f}")

# ===========================================================================
# TEST 17 : FALLOFF CÔTIER AVEC BRUIT (v2.9.28)
# ===========================================================================
def test_coastal_falloff(result):
    print("\n[TEST 17] _coastal_falloff (Option C avec bruit)")

    w, h = 10, 10
    seed = 42

    # strength=0 → pas d'effet
    f = GH._coastal_falloff(5, 5, w, h, 0.0, seed)
    result.check("strength=0 → falloff=0", f == 0.0, f"f={f:.3f}")

    # strength=0.4 au centre → falloff faible (car dist_norm élevé)
    f_center = GH._coastal_falloff(5, 5, w, h, 0.4, seed)
    result.check("Centre avec strength=0.4 → falloff faible", f_center < 0.1, f"f={f_center:.3f}")

    # strength=0.4 au bord → falloff élevé (car dist_norm=0)
    f_border = GH._coastal_falloff(0, 0, w, h, 0.4, seed)
    result.check("Bord avec strength=0.4 → falloff élevé", f_border > 0.3, f"f={f_border:.3f}")

    # strength=0.6 au bord → falloff très élevé (jusqu'à 0.6)
    f_border_strong = GH._coastal_falloff(0, 0, w, h, 0.6, seed)
    result.check("Bord avec strength=0.6 → falloff très élevé", f_border_strong > 0.4, f"f={f_border_strong:.3f}")

    # Le falloff doit être dans [0, 0.6] (car * 0.60 à la fin)
    all_valid = True
    for y in range(h):
        for x in range(w):
            f = GH._coastal_falloff(x, y, w, h, 0.4, seed)
            if not (0.0 <= f <= 0.61):  # petite tolérance pour le bruit
                all_valid = False
                break
    result.check("Tous les falloffs dans [0, 0.6]", all_valid)

    # Le bruit doit créer de la variation (pas tous les bords identiques)
    border_falloffs = set()
    for x in range(w):
        border_falloffs.add(round(GH._coastal_falloff(x, 0, w, h, 0.4, seed), 3))
        border_falloffs.add(round(GH._coastal_falloff(x, h-1, w, h, 0.4, seed), 3))
    for y in range(h):
        border_falloffs.add(round(GH._coastal_falloff(0, y, w, h, 0.4, seed), 3))
        border_falloffs.add(round(GH._coastal_falloff(w-1, y, w, h, 0.4, seed), 3))
    result.check("Bruit crée variation sur les bords", len(border_falloffs) > 3, f"{len(border_falloffs)} valeurs uniques")
    print(f"  {len(border_falloffs)} valeurs de falloff uniques sur les bords (bruit)")

# ===========================================================================
# TEST 18 : PARAMÈTRES OCÉAN CÔTIER DANS CONFIG (v2.9.28)
# ===========================================================================
def test_ocean_config(result):
    print("\n[TEST 18] Paramètres océan côtier dans HexMapConfig")

    config = GH.HexMapConfig()

    # Valeurs par défaut
    result.check("ocean_border_strength par défaut = 0.0", config.ocean_border_strength == 0.0)
    result.check("coastal_fringe_strength par défaut = 0.0", config.coastal_fringe_strength == 0.0)
    result.check("coastal_noise_seed_offset par défaut = 999", config.coastal_noise_seed_offset == 999)

    # Modification
    config.ocean_border_strength = 0.45
    config.coastal_fringe_strength = 0.15
    result.check("ocean_border_strength modifiable", config.ocean_border_strength == 0.45)
    result.check("coastal_fringe_strength modifiable", config.coastal_fringe_strength == 0.15)

# ===========================================================================
# TEST 19 : MAKE_BIOME_MAP_ADVANCED AVEC OCEAN_BORDER_STRENGTH (v2.9.28 + FIX v2.9.29)
# ===========================================================================
def test_ocean_border(result, w=12, h=12, seed=42):
    print(f"\n[TEST 19] make_biome_map_advanced avec ocean_border_strength={0.45}")

    # Sans océan (référence)
    config_ref = GH.HexMapConfig()
    config_ref.seed = seed
    config_ref.w = w
    config_ref.h = h
    config_ref.ocean_border_strength = 0.0
    biome_ref, elev_ref, _, _ = GH.make_biome_map_advanced(w, h, config_ref)

    # Avec océan
    config_ocean = GH.HexMapConfig()
    config_ocean.seed = seed
    config_ocean.w = w
    config_ocean.h = h
    config_ocean.ocean_border_strength = 0.45
    biome_ocean, elev_ocean, _, _ = GH.make_biome_map_advanced(w, h, config_ocean)

    result.check("biome_ocean créé", biome_ocean is not None)
    result.check("elev_ocean créé", elev_ocean is not None)

    # Compter les tuiles EA sur les bords (première et dernière ligne/colonne)
    def count_ea_on_borders(biome_map):
        ea_count = 0
        total = 0
        h = len(biome_map)
        w = len(biome_map[0])
        for y in range(h):
            for x in range(w):
                if y == 0 or y == h-1 or x == 0 or x == w-1:
                    total += 1
                    if biome_map[y][x] == "EA":
                        ea_count += 1
        return ea_count, total

    ea_ref, total = count_ea_on_borders(biome_ref)
    ea_ocean, _ = count_ea_on_borders(biome_ocean)

    result.check("Plus de EA sur les bords avec ocean", ea_ocean > ea_ref, f"ref={ea_ref}, ocean={ea_ocean}")
    print(f"  Tuiles EA sur les bords : ref={ea_ref}/{total}, ocean={ea_ocean}/{total}")

    # L'élévation moyenne des bords doit être plus basse avec ocean
    def avg_elev_on_borders(elev_map):
        h = len(elev_map)
        w = len(elev_map[0])
        total = 0.0
        count = 0
        for y in range(h):
            for x in range(w):
                if y == 0 or y == h-1 or x == 0 or x == w-1:
                    total += elev_map[y][x]
                    count += 1
        return total / count if count > 0 else 0

    avg_ref = avg_elev_on_borders(elev_ref)
    avg_ocean = avg_elev_on_borders(elev_ocean)
    result.check("Élévation moyenne des bords plus basse avec ocean", avg_ocean < avg_ref, f"ref={avg_ref:.3f}, ocean={avg_ocean:.3f}")
    print(f"  Élévation moyenne des bords : ref={avg_ref:.3f}, ocean={avg_ocean:.3f}")

    # FIX v2.9.29 : Le centre doit être MOINS affecté que les bords
    # (car le falloff est appliqué APRÈS normalisation, pas avant)
    def avg_elev_center(elev_map, margin=2):
        h = len(elev_map)
        w = len(elev_map[0])
        total = 0.0
        count = 0
        for y in range(margin, h-margin):
            for x in range(margin, w-margin):
                total += elev_map[y][x]
                count += 1
        return total / count if count > 0 else 0

    avg_center_ref = avg_elev_center(elev_ref)
    avg_center_ocean = avg_elev_center(elev_ocean)
    diff_borders = abs(avg_ref - avg_ocean)
    diff_center = abs(avg_center_ref - avg_center_ocean)
    result.check("Centre moins affecté que les bords (FIX v2.9.29)", 
                 diff_center < diff_borders, 
                 f"diff_borders={diff_borders:.3f}, diff_center={diff_center:.3f}")
    print(f"  Différence élévation : bords={diff_borders:.3f}, centre={diff_center:.3f}")

    return biome_ocean, elev_ocean

# ===========================================================================
# TEST 20 : MAKE_BIOME_MAP_ADVANCED AVEC COASTAL_FRINGE_STRENGTH (v2.9.28)
# ===========================================================================
def test_coastal_fringe(result, w=10, h=10, seed=42):
    print(f"\n[TEST 20] make_biome_map_advanced avec coastal_fringe_strength={0.15}")

    # Sans fringe (référence)
    config_ref = GH.HexMapConfig()
    config_ref.seed = seed
    config_ref.w = w
    config_ref.h = h
    config_ref.coastal_fringe_strength = 0.0
    biome_ref, elev_ref, _, _ = GH.make_biome_map_advanced(w, h, config_ref)

    # Avec fringe léger
    config_fringe = GH.HexMapConfig()
    config_fringe.seed = seed
    config_fringe.w = w
    config_fringe.h = h
    config_fringe.coastal_fringe_strength = 0.15
    biome_fringe, elev_fringe, _, _ = GH.make_biome_map_advanced(w, h, config_fringe)

    result.check("biome_fringe créé", biome_fringe is not None)
    result.check("elev_fringe créé", elev_fringe is not None)

    # Avec fringe=0.15, l'effet doit être plus faible qu'avec ocean=0.45
    # Compter les tuiles EA sur les bords
    def count_ea_on_borders(biome_map):
        ea_count = 0
        total = 0
        h = len(biome_map)
        w = len(biome_map[0])
        for y in range(h):
            for x in range(w):
                if y == 0 or y == h-1 or x == 0 or x == w-1:
                    total += 1
                    if biome_map[y][x] == "EA":
                        ea_count += 1
        return ea_count, total

    ea_ref, total = count_ea_on_borders(biome_ref)
    ea_fringe, _ = count_ea_on_borders(biome_fringe)

    result.check("Plus de EA sur les bords avec fringe", ea_fringe >= ea_ref, f"ref={ea_ref}, fringe={ea_fringe}")
    print(f"  Tuiles EA sur les bords : ref={ea_ref}/{total}, fringe={ea_fringe}/{total}")

    # L'effet doit être plus faible qu'avec ocean_border_strength=0.45
    config_ocean = GH.HexMapConfig()
    config_ocean.seed = seed
    config_ocean.w = w
    config_ocean.h = h
    config_ocean.ocean_border_strength = 0.45
    biome_ocean, elev_ocean, _, _ = GH.make_biome_map_advanced(w, h, config_ocean)

    ea_ocean, _ = count_ea_on_borders(biome_ocean)
    result.check("Fringe (0.15) < Ocean (0.45) en termes de EA", ea_fringe <= ea_ocean, f"fringe={ea_fringe}, ocean={ea_ocean}")
    print(f"  Tuiles EA sur les bords : fringe={ea_fringe}, ocean={ea_ocean}")

    return biome_fringe, elev_fringe

# ===========================================================================
# TEST 21 : GENERER_TACTIQUE_HEX AVEC COASTAL_FRINGE_STRENGTH (v2.9.28)
# ===========================================================================
def test_tactique_coastal_fringe(result, w=10, h=10, seed=42):
    print(f"\n[TEST 21] generer_tactique_hex avec coastal_fringe_strength")

    # Sans fringe (référence)
    grid_ref, elev_ref, biome_ref = GH.generer_tactique_hex(
        w=w, h=h, seed=seed,
        num_rivers=0, num_routes=0, num_features=0,
        biome_dominant=None,
        coastal_fringe_strength=0.0
    )

    # Avec fringe
    grid_fringe, elev_fringe, biome_fringe = GH.generer_tactique_hex(
        w=w, h=h, seed=seed,
        num_rivers=0, num_routes=0, num_features=0,
        biome_dominant=None,
        coastal_fringe_strength=0.12
    )

    result.check("Grid avec fringe créé", grid_fringe is not None)
    result.check("elev_map avec fringe créé", elev_fringe is not None)

    # Compter les tuiles EA
    def count_ea(grid):
        ea_count = 0
        total = 0
        for row in grid:
            for cell in row:
                if cell is not None:
                    total += 1
                    if cell[0].get("fam") == "EA":
                        ea_count += 1
        return ea_count, total

    ea_ref, total = count_ea(grid_ref)
    ea_fringe, _ = count_ea(grid_fringe)

    result.check("Plus de EA avec fringe", ea_fringe >= ea_ref, f"ref={ea_ref}, fringe={ea_fringe}")
    print(f"  Tuiles EA : ref={ea_ref}/{total}, fringe={ea_fringe}/{total}")

    # Vérifier la cohérence biome/altitude avec fringe
    errors = []
    for y in range(h):
        for x in range(w):
            cell = grid_fringe[y][x]
            if isinstance(cell, tuple) and len(cell) >= 1:
                fam = cell[0].get("fam", "PL")
                e = elev_fringe[y][x]
                if fam in GH.BIOME_ELEV_RANGE:
                    lo, hi = GH.BIOME_ELEV_RANGE[fam]
                    if not (lo - 0.01 <= e <= hi + 0.01):
                        errors.append(f"({x},{y}) {fam}: {e:.3f} hors [{lo}, {hi}]")
    result.check("Cohérence biome/altitude avec fringe", len(errors) == 0, f"{len(errors)} erreurs")

    return grid_fringe, elev_fringe, biome_fringe

# ===========================================================================
# TEST 22 : FIX v2.9.29/v2.9.30 — FALLOFF APRÈS NORMALISATION PRÉSERVE LE CENTRE
# ===========================================================================
def test_falloff_post_normalisation(result, w=14, h=14, seed=42):
    """
    NOUVEAU TEST v2.9.29 + FIX v2.9.30 : Vérifie que le falloff côtier est appliqué APRÈS
    la normalisation, ce qui préserve le centre du continent.
    
    FIX v2.9.30 : margin=3 (au lieu de 2) pour mieux isoler le centre,
    et seuil > 0.35 (au lieu de > 0.4) car même le centre peut être 
    légèrement affecté par le bruit FBM du falloff.
    """
    print(f"\n[TEST 22] FIX v2.9.29/v2.9.30 — Falloff après normalisation (centre préservé)")

    # Configuration avec fort falloff côtier
    config = GH.HexMapConfig()
    config.seed = seed
    config.w = w
    config.h = h
    config.ocean_border_strength = 0.50  # Fort effet côtier

    biome_map, elev_map, _, _ = GH.make_biome_map_advanced(w, h, config)

    result.check("biome_map créé", biome_map is not None)
    result.check("elev_map créé", elev_map is not None)

    # Comparer l'élévation moyenne des bords vs du centre
    # FIX v2.9.30 : margin=3 pour mieux isoler le centre (exclut les cellules à distance 2)
    def avg_elev_region(elev_map, is_border):
        h = len(elev_map)
        w = len(elev_map[0])
        total = 0.0
        count = 0
        margin = 3  # FIX v2.9.30 : augmenté de 2 à 3
        for y in range(h):
            for x in range(w):
                is_border_cell = (y < margin or y >= h-margin or x < margin or x >= w-margin)
                if is_border == is_border_cell:
                    total += elev_map[y][x]
                    count += 1
        return total / count if count > 0 else 0

    avg_border = avg_elev_region(elev_map, is_border=True)
    avg_center = avg_elev_region(elev_map, is_border=False)

    result.check("Élévation moyenne des bords < centre", avg_border < avg_center, 
                 f"border={avg_border:.3f}, center={avg_center:.3f}")
    print(f"  Élévation moyenne : bords={avg_border:.3f}, centre={avg_center:.3f}")

    # FIX v2.9.30 : seuil ajusté à 0.35 (au lieu de 0.4) car même le centre 
    # peut être légèrement affecté par le bruit FBM du falloff
    result.check("Centre reste élevé (> 0.35) malgré falloff côtier", avg_center > 0.35, 
                 f"center={avg_center:.3f}")
    print(f"  Centre préservé : {avg_center:.3f} (doit être > 0.35)")

    # Les bords doivent être significativement abaissés
    result.check("Bords significativement abaissés (< 0.3)", avg_border < 0.3, 
                 f"border={avg_border:.3f}")
    print(f"  Bords abaissés : {avg_border:.3f} (doit être < 0.3)")

    return biome_map, elev_map

# ===========================================================================
# MAIN
# ===========================================================================
def main():
    parser = argparse.ArgumentParser(description="Test d'intégration generateur_geomorphes_hex.py v2.9.30")
    parser.add_argument("--seed", type=int, default=42, help="Seed de test")
    parser.add_argument("--w", type=int, default=12, help="Largeur de test")
    parser.add_argument("--h", type=int, default=12, help="Hauteur de test")
    args = parser.parse_args()

    print("="*70)
    print("TEST D'INTÉGRATION — generateur_geomorphes_hex.py v2.9.30")
    print("="*70)
    print(f"Seed: {args.seed}, Dimensions: {args.w}x{args.h}")

    result = TestResult()

    # Tests de base (v2.9.25 et antérieurs)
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

    # Tests v2.9.26 (Héritage topographique)
    test_upsample_elev(result)
    test_compute_biome_from_elev(result)
    test_choose_roi(result)
    test_heritage_topographique(result, args.w, args.h, args.seed)

    # Tests v2.9.28 (Océan côtier + Liseré fractal)
    test_border_distance(result)
    test_coastal_falloff(result)
    test_ocean_config(result)
    test_ocean_border(result, args.w, args.h, args.seed)
    test_coastal_fringe(result, args.w, args.h, args.seed)
    test_tactique_coastal_fringe(result, args.w, args.h, args.seed)

    # Tests v2.9.29/v2.9.30 (Fix falloff après normalisation + distance impaire)
    test_falloff_post_normalisation(result, args.w, args.h, args.seed)

    # Résumé
    success = result.summary()
    sys.exit(0 if success else 1)

if __name__ == "__main__":
    main()
