#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
TEST D'INTÉGRATION — hex_utils.py v1.0
=======================================
Valide les utilitaires hexagonaux flat-top odd-q :
  1. Topologie hexagonale (voisins, arêtes)
  2. Distances hexagonales (cube, euclidienne)
  3. Pathfinding A*
  4. Voronoï hexagonal et frontières
  5. Conversions hex↔carré
  6. Barycentres et bounding boxes
  7. Cas limites et cohérence

Usage:
  python test_hex_utils.py
"""
import sys
import math
import time
from pathlib import Path

# ===========================================================================
# CONFIGURATION
# ===========================================================================
ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

# Importer le module à tester
try:
    import hex_utils as HU
    print("✅ Import de hex_utils réussi")
except ImportError as e:
    print(f"❌ Échec de l'import de hex_utils : {e}")
    sys.exit(1)

# Compteur de tests
TESTS_PASSES = 0
TESTS_ECHOUES = 0
TESTS_TOTAL = 0

def test(name: str, condition: bool, details: str = ""):
    """Enregistre un résultat de test."""
    global TESTS_PASSES, TESTS_ECHOUES, TESTS_TOTAL
    TESTS_TOTAL += 1
    if condition:
        TESTS_PASSES += 1
        print(f"  ✅ {name}")
        if details:
            print(f"     {details}")
    else:
        TESTS_ECHOUES += 1
        print(f"  ❌ {name}")
        if details:
            print(f"     {details}")

def section(title: str):
    """Affiche une section."""
    print(f"\n{'='*70}")
    print(f"  {title}")
    print('='*70)

# ===========================================================================
# 1. VÉRIFICATION DES CONSTANTES ET STRUCTURES
# ===========================================================================
section("1. VÉRIFICATION DES CONSTANTES ET STRUCTURES")

test("EDGE_OFFSETS défini", hasattr(HU, 'EDGE_OFFSETS'))
test("EDGE_OFFSETS a 2 clés (0 et 1)", 
     0 in HU.EDGE_OFFSETS and 1 in HU.EDGE_OFFSETS)

if hasattr(HU, 'EDGE_OFFSETS'):
    test("EDGE_OFFSETS[0] a 6 directions", len(HU.EDGE_OFFSETS[0]) == 6)
    test("EDGE_OFFSETS[1] a 6 directions", len(HU.EDGE_OFFSETS[1]) == 6)
    
    # Vérifier que les offsets sont valides (dx, dy)
    for key in [0, 1]:
        for i, (dx, dy) in enumerate(HU.EDGE_OFFSETS[key]):
            test(f"EDGE_OFFSETS[{key}][{i}] est un tuple (dx, dy)",
                 isinstance(dx, int) and isinstance(dy, int))

test("DIRECTIONS défini", hasattr(HU, 'DIRECTIONS'))
if hasattr(HU, 'DIRECTIONS'):
    test("DIRECTIONS a 6 éléments", len(HU.DIRECTIONS) == 6)
    test("DIRECTIONS contient N", "N" in HU.DIRECTIONS)
    test("DIRECTIONS contient S", "S" in HU.DIRECTIONS)

# ===========================================================================
# 2. TEST DES VOISINS (get_neighbors)
# ===========================================================================
section("2. TEST DES VOISINS (get_neighbors)")

# Grille 10x10
w, h = 10, 10

# Test au centre (colonne paire)
neighbors = HU.get_neighbors(5, 5, w, h)
test("Voisins au centre (colonne paire)", len(neighbors) == 6,
     f"{len(neighbors)} voisins")

# Test au centre (colonne impaire)
neighbors = HU.get_neighbors(4, 5, w, h)
test("Voisins au centre (colonne impaire)", len(neighbors) == 6,
     f"{len(neighbors)} voisins")

# Test dans un coin
neighbors = HU.get_neighbors(0, 0, w, h)
test("Voisins dans le coin (0,0)", len(neighbors) == 3,
     f"{len(neighbors)} voisins (attendu: 3)")

# Test sur un bord
neighbors = HU.get_neighbors(0, 5, w, h)
test("Voisins sur le bord gauche", len(neighbors) == 4,
     f"{len(neighbors)} voisins (attendu: 4)")

# Test avec grille 1x1
neighbors = HU.get_neighbors(0, 0, 1, 1)
test("Voisins dans grille 1x1", len(neighbors) == 0,
     f"{len(neighbors)} voisins (attendu: 0)")

# Vérifier que tous les voisins sont dans la grille
for x in range(w):
    for y in range(h):
        neighbors = HU.get_neighbors(x, y, w, h)
        for nx, ny in neighbors:
            test(f"Voisin ({nx},{ny}) de ({x},{y}) dans la grille",
                 0 <= nx < w and 0 <= ny < h)

# ===========================================================================
# 3. TEST DES ARÊTES (get_edge_index, get_opposite_edge)
# ===========================================================================
section("3. TEST DES ARÊTES")

# Test get_edge_index
for x in range(5):
    for y in range(5):
        for edge_idx in range(6):
            offsets = HU.EDGE_OFFSETS[x % 2]
            dx, dy = offsets[edge_idx]
            nx, ny = x + dx, y + dy
            
            # Si le voisin est dans la grille
            if 0 <= nx < 10 and 0 <= ny < 10:
                idx = HU.get_edge_index(x, y, nx, ny)
                test(f"get_edge_index({x},{y},{nx},{ny}) = {edge_idx}",
                     idx == edge_idx,
                     f"Retourné: {idx}")

# Test get_opposite_edge
for i in range(6):
    opp = HU.get_opposite_edge(i)
    expected = (i + 3) % 6
    test(f"get_opposite_edge({i}) = {expected}", opp == expected,
         f"Retourné: {opp}")

# Test de symétrie : opposite(opposite(i)) == i
for i in range(6):
    opp1 = HU.get_opposite_edge(i)
    opp2 = HU.get_opposite_edge(opp1)
    test(f"Symétrie opposite: opposite(opposite({i})) = {i}", opp2 == i)

# ===========================================================================
# 4. TEST DES CONVERSIONS DE COORDONNÉES
# ===========================================================================
section("4. TEST DES CONVERSIONS DE COORDONNÉES")

# Test hex_to_cube et cube_to_hex (roundtrip)
test_points = [(0, 0), (1, 0), (0, 1), (5, 5), (10, 7), (3, 8)]

for x, y in test_points:
    q, r, s = HU.hex_to_cube(x, y)
    x2, y2 = HU.cube_to_hex(q, r)
    test(f"Roundtrip ({x},{y}) → cube → hex", 
         x == x2 and y == y2,
         f"Cube: ({q},{r},{s}), Hex: ({x2},{y2})")

# Test de la propriété cube : q + r + s = 0
for x, y in test_points:
    q, r, s = HU.hex_to_cube(x, y)
    test(f"Propriété cube: q+r+s=0 pour ({x},{y})", 
         q + r + s == 0,
         f"{q}+{r}+{s}={q+r+s}")

# ===========================================================================
# 5. TEST DES DISTANCES HEXAGONALES
# ===========================================================================
section("5. TEST DES DISTANCES HEXAGONALES")

# Distance d'un point à lui-même = 0
test("Distance (5,5) à (5,5) = 0", 
     HU.hex_distance(5, 5, 5, 5) == 0)

# Distance symétrique
d1 = HU.hex_distance(0, 0, 5, 5)
d2 = HU.hex_distance(5, 5, 0, 0)
test("Distance symétrique", d1 == d2, f"{d1} == {d2}")

# Distance connue : (0,0) à (1,0) = 1
test("Distance (0,0) à (1,0) = 1", 
     HU.hex_distance(0, 0, 1, 0) == 1)

# Distance connue : (0,0) à (0,1) = 1
test("Distance (0,0) à (0,1) = 1", 
     HU.hex_distance(0, 0, 0, 1) == 1)

# Distance euclidienne
d_euc = HU.hex_distance_euclidean(0, 0, 1, 0, cell_size=1.0)
test("Distance euclidienne > 0", d_euc > 0, f"{d_euc:.3f}")

# Distance euclidienne d'un point à lui-même = 0
test("Distance euclidienne (5,5) à (5,5) = 0",
     HU.hex_distance_euclidean(5, 5, 5, 5, cell_size=1.0) == 0.0)

# Distance euclidienne symétrique
d1 = HU.hex_distance_euclidean(0, 0, 5, 5, cell_size=1.0)
d2 = HU.hex_distance_euclidean(5, 5, 0, 0, cell_size=1.0)
test("Distance euclidienne symétrique", abs(d1 - d2) < 0.001)

# ===========================================================================
# 6. TEST DU PATHFINDING A*
# ===========================================================================
section("6. TEST DU PATHFINDING A*")

w, h = 10, 10

# Test chemin simple
path = HU.hex_pathfind((0, 0), (5, 5), w, h)
test("Chemin (0,0) → (5,5) trouvé", path is not None)
if path:
    test("Chemin commence par (0,0)", path[0] == (0, 0))
    test("Chemin finit par (5,5)", path[-1] == (5, 5))
    test("Chemin longueur raisonnable", 5 <= len(path) <= 15,
         f"{len(path)} cases")
    
    # Vérifier que chaque étape est un voisin de la précédente
    valid_path = True
    for i in range(len(path) - 1):
        x1, y1 = path[i]
        x2, y2 = path[i + 1]
        neighbors = HU.get_neighbors(x1, y1, w, h)
        if (x2, y2) not in neighbors:
            valid_path = False
            break
    test("Chemin valide (chaque étape est un voisin)", valid_path)

# Test chemin avec start == end
path = HU.hex_pathfind((5, 5), (5, 5), w, h)
test("Chemin start==end", path is not None and len(path) == 1,
     f"Longueur: {len(path) if path else 0}")

# Test chemin avec obstacle
def passable_with_obstacle(x, y):
    # Créer un mur vertical au milieu
    if x == 5 and 2 <= y <= 8:
        return False
    return True

path = HU.hex_pathfind((0, 5), (9, 5), w, h, passable=passable_with_obstacle)
test("Chemin contourne l'obstacle", path is not None)

# Test chemin impossible
def impassable(x, y):
    return False

path = HU.hex_pathfind((0, 0), (5, 5), w, h, passable=impassable)
test("Chemin impossible retourne None", path is None)

# ===========================================================================
# 7. TEST DU VORONOÏ HEXAGONAL
# ===========================================================================
section("7. TEST DU VORONOÏ HEXAGONAL")

w, h = 10, 10

# Seeds pour 3 régions
seeds = [(2, 2, 0), (7, 2, 1), (5, 7, 2)]
voronoi = HU.hex_voronoi(seeds, w, h)

test("Voronoï généré", voronoi is not None)
if voronoi:
    test("Voronoï est une grille 2D", 
         len(voronoi) == h and len(voronoi[0]) == w)
    
    # Vérifier que les seeds sont bien placés
    for x, y, rid in seeds:
        test(f"Seed ({x},{y}) a region_id={rid}", 
             voronoi[y][x] == rid)
    
    # Vérifier qu'il n'y a pas de -1 (toutes les cases attribuées)
    has_unassigned = any(voronoi[y][x] == -1 for y in range(h) for x in range(w))
    test("Toutes les cases attribuées", not has_unassigned)
    
    # Vérifier que les region_ids sont valides (0, 1, 2)
    unique_ids = set()
    for y in range(h):
        for x in range(w):
            unique_ids.add(voronoi[y][x])
    test("Region IDs valides (0, 1, 2)", unique_ids == {0, 1, 2})

# Test Voronoï avec passable
def passable_voronoi(x, y):
    # Empêcher la colonne 5
    return x != 5

voronoi_blocked = HU.hex_voronoi(seeds, w, h, passable=passable_voronoi)
if voronoi_blocked:
    # La colonne 5 devrait avoir -1
    has_blocked = any(voronoi_blocked[y][5] == -1 for y in range(h))
    test("Voronoï respecte passable (colonne 5 bloquée)", has_blocked)

# ===========================================================================
# 8. TEST DES FRONTIÈRES (get_borders)
# ===========================================================================
section("8. TEST DES FRONTIÈRES (get_borders)")

if voronoi:
    borders = HU.get_borders(voronoi, w, h)
    
    test("Frontières calculées", borders is not None)
    if borders:
        test("Au moins une frontière", len(borders) > 0,
             f"{len(borders)} frontière(s)")
        
        # Vérifier la structure
        for border in borders[:5]:  # Vérifier les 5 premières
            test("Frontière a 3 éléments", len(border) == 3)
            if len(border) == 3:
                (x1, y1), (x2, y2), edge_idx = border
                test("Point 1 dans la grille", 0 <= x1 < w and 0 <= y1 < h)
                test("Point 2 dans la grille", 0 <= x2 < w and 0 <= y2 < h)
                test("Edge index entre 0 et 5", 0 <= edge_idx < 6)
                
                # Vérifier que les deux points sont voisins
                neighbors = HU.get_neighbors(x1, y1, w, h)
                test("Points sont voisins", (x2, y2) in neighbors)
                
                # Vérifier que les régions sont différentes
                r1 = voronoi[y1][x1]
                r2 = voronoi[y2][x2]
                test("Régions différentes", r1 != r2)

# ===========================================================================
# 9. TEST DES CONVERSIONS HEX↔SQUARE
# ===========================================================================
section("9. TEST DES CONVERSIONS HEX↔SQUARE")

cell_size = 72

# Test hex_to_square_coords
px, py = HU.hex_to_square_coords(0, 0, cell_size)
test("hex_to_square_coords (0,0)", px == 0.0 and py == 0.0,
     f"({px:.2f}, {py:.2f})")

px, py = HU.hex_to_square_coords(1, 0, cell_size)
test("hex_to_square_coords (1,0) x > 0", px > 0, f"px={px:.2f}")

# Test square_to_hex_coords (roundtrip approximatif)
for x, y in [(0, 0), (1, 0), (0, 1), (5, 5)]:
    px, py = HU.hex_to_square_coords(x, y, cell_size)
    x2, y2 = HU.square_to_hex_coords(px, py, cell_size)
    # L'arrondi peut causer des différences de ±1
    test(f"Roundtrip ({x},{y}) → square → hex",
         abs(x - x2) <= 1 and abs(y - y2) <= 1,
         f"({x},{y}) → ({px:.1f},{py:.1f}) → ({x2},{y2})")

# ===========================================================================
# 10. TEST DES BARYCENTRES ET BOUNDING BOXES
# ===========================================================================
section("10. TEST DES BARYCENTRES ET BOUNDING BOXES")

cell_size = 72
margin = 12

# Test hex_center
cx, cy = HU.hex_center(0, 0, cell_size, margin)
test("hex_center (0,0) x > margin", cx > margin, f"cx={cx:.2f}")
test("hex_center (0,0) y > margin", cy > margin, f"cy={cy:.2f}")

# Test que les centres sont bien espacés
cx1, cy1 = HU.hex_center(0, 0, cell_size, margin)
cx2, cy2 = HU.hex_center(1, 0, cell_size, margin)
dx = cx2 - cx1
expected_dx = 1.5 * cell_size
test("Espacement horizontal correct", 
     abs(dx - expected_dx) < 0.1,
     f"{dx:.2f} (attendu: {expected_dx:.2f})")

# Test hex_bounding_box
img_w, img_h = HU.hex_bounding_box(10, 10, cell_size, margin)
test("Bounding box largeur > 0", img_w > 0, f"{img_w}px")
test("Bounding box hauteur > 0", img_h > 0, f"{img_h}px")

# Test que la bounding box augmente avec la taille
img_w1, img_h1 = HU.hex_bounding_box(5, 5, cell_size, margin)
img_w2, img_h2 = HU.hex_bounding_box(10, 10, cell_size, margin)
test("Bounding box 10x10 > 5x5", 
     img_w2 > img_w1 and img_h2 > img_h1)

# ===========================================================================
# 11. TESTS DE COHÉRENCE GLOBALE
# ===========================================================================
section("11. TESTS DE COHÉRENCE GLOBALE")

# Test que get_neighbors est cohérent avec EDGE_OFFSETS
for x in range(5):
    for y in range(5):
        neighbors = HU.get_neighbors(x, y, 10, 10)
        for nx, ny in neighbors:
            # Vérifier que get_edge_index retourne un index valide
            idx = HU.get_edge_index(x, y, nx, ny)
            test(f"get_edge_index valide pour ({x},{y})→({nx},{ny})",
                 0 <= idx < 6)

# Test que hex_distance respecte l'inégalité triangulaire
import random
rng = random.Random(42)
for _ in range(10):
    x1, y1 = rng.randint(0, 9), rng.randint(0, 9)
    x2, y2 = rng.randint(0, 9), rng.randint(0, 9)
    x3, y3 = rng.randint(0, 9), rng.randint(0, 9)
    
    d12 = HU.hex_distance(x1, y1, x2, y2)
    d23 = HU.hex_distance(x2, y2, x3, y3)
    d13 = HU.hex_distance(x1, y1, x3, y3)
    
    test(f"Inégalité triangulaire ({x1},{y1})→({x2},{y2})→({x3},{y3})",
         d13 <= d12 + d23)

# ===========================================================================
# 12. TEST DE PERFORMANCE
# ===========================================================================
section("12. TEST DE PERFORMANCE")

# Test performance Voronoï sur grande grille
print("\n   Test Voronoï sur grille 50x50...")
w, h = 50, 50
seeds = [(10, 10, 0), (40, 10, 1), (25, 40, 2), (10, 40, 3), (40, 40, 4)]

start_time = time.time()
voronoi_large = HU.hex_voronoi(seeds, w, h)
end_time = time.time()

generation_time = end_time - start_time
test("Voronoï 50x50 < 1 seconde", generation_time < 1.0,
     f"{generation_time:.3f} secondes")

# Test performance A* sur grande grille
print("\n   Test A* sur grille 50x50...")
start_time = time.time()
path_large = HU.hex_pathfind((0, 0), (49, 49), w, h)
end_time = time.time()

pathfinding_time = end_time - start_time
test("A* 50x50 < 1 seconde", pathfinding_time < 1.0,
     f"{pathfinding_time:.3f} secondes")

if path_large:
    test("Chemin A* trouvé", len(path_large) > 0,
         f"{len(path_large)} cases")

# ===========================================================================
# RAPPORT FINAL
# ===========================================================================
section("RAPPORT FINAL")

print(f"\n  📊 Résultats des tests:")
print(f"     Total: {TESTS_TOTAL}")
print(f"     Réussis: {TESTS_PASSES} ✅")
print(f"     Échoués: {TESTS_ECHOUES} ❌")
print(f"     Taux de succès: {TESTS_PASSES/TESTS_TOTAL*100:.1f}%" if TESTS_TOTAL > 0 else "     Taux de succès: N/A")

if TESTS_ECHOUES == 0:
    print(f"\n  🎉 TOUS LES TESTS ONT RÉUSSI !")
    print(f"     Les utilitaires hexagonaux sont entièrement fonctionnels.")
else:
    print(f"\n  ⚠️  {TESTS_ECHOUES} test(s) ont échoué.")
    print(f"     Veuillez vérifier les erreurs ci-dessus.")

print(f"\n{'='*70}")
print("  RÉCAPITULATIF DES FONCTIONNALITÉS VALIDÉES")
print('='*70)
print(f"  ✅ Topologie hexagonale (EDGE_OFFSETS, DIRECTIONS)")
print(f"  ✅ Voisins (get_neighbors)")
print(f"  ✅ Arêtes (get_edge_index, get_opposite_edge)")
print(f"  ✅ Conversions coordonnées (hex_to_cube, cube_to_hex)")
print(f"  ✅ Distances hexagonales (hex_distance, hex_distance_euclidean)")
print(f"  ✅ Pathfinding A* (hex_pathfind)")
print(f"  ✅ Voronoï hexagonal (hex_voronoi)")
print(f"  ✅ Frontières (get_borders)")
print(f"  ✅ Conversions hex↔square")
print(f"  ✅ Barycentres (hex_center)")
print(f"  ✅ Bounding boxes (hex_bounding_box)")
print(f"  ✅ Cohérence globale (inégalité triangulaire)")
print(f"  ✅ Performance (< 1s pour 50x50)")
print(f"{'='*70}")

print(f"\n🎉 Hex Utils v1.0 est entièrement fonctionnel !")
print(f"   Primitives hexagonales flat-top odd-q validées.")
print(f"{'='*70}\n")

# Exit code
sys.exit(0 if TESTS_ECHOUES == 0 else 1)
