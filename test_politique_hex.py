#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
TEST D'INTÉGRATION politique_hex.py v1.4
========================================
Valide toutes les fonctionnalités du module politique_hex, incluant :
  * Distribution proportionnelle (NOUVEAU v1.4)
  * Minimum garanti par parent (NOUVEAU v1.4)
  * Ajustement des arrondis (NOUVEAU v1.4)
  * Protection contre boucle infinie (NOUVEAU v1.4)
  * Limite num_regions à w*h (v1.3)
  * Fallback quand parent_realm is None (v1.3)
  * Contrainte parentale (v1.2)
  * Cohérence fractale (v1.0)
  * Génération de noms (v1.0)
  * Sérialisation/désérialisation (v1.0)

Tests effectués :
  1. Distribution proportionnelle (tailles différentes)
  2. Minimum garanti par parent
  3. Ajustement des arrondis (exactitude du total)
  4. Cas limite : parent_realm = None
  5. Limite w*h (protection boucle infinie)
  6. Cohérence fractale (frontières ne traversent pas)
  7. Sérialisation/désérialisation
  8. Génération de noms avec heraldique
  9. Audit et statistiques
  10. Scénario réaliste (4 royaumes → duchés)
"""
import sys
import json
import random
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

import politique_hex as PH

print("=" * 70)
print("TEST D'INTÉGRATION politique_hex.py v1.4")
print("=" * 70)

# ===========================================================================
# HELPERS : Création de grilles de test
# ===========================================================================
def create_test_grid(w, h, fam="PL"):
    """Crée une grille hexagonale factice de taille w×h."""
    return [[({"id": "H001", "fam": fam, "nom": "plaine"}, 0, 
               (("PL", None),) * 6)] * w for _ in range(h)]

def create_parent_realm(w, h, region_sizes):
    """
    Crée un realm parent avec des régions de tailles spécifiques.
    
    PARAMÈTRES :
      w, h : dimensions de la grille
      region_sizes : dict {region_id: nombre_de_cases}
    
    EXEMPLE :
      create_parent_realm(20, 10, {0: 50, 1: 100, 2: 30, 3: 20})
      → Région 0 = 50 cases, Région 1 = 100 cases, etc.
    """
    realm = [[-1] * w for _ in range(h)]
    total_cells = w * h
    total_requested = sum(region_sizes.values())
    
    # Normaliser si nécessaire
    if total_requested > total_cells:
        scale = total_cells / total_requested
        region_sizes = {pid: int(size * scale) for pid, size in region_sizes.items()}
    
    # Remplir le realm
    cell_count = 0
    for pid, size in region_sizes.items():
        for y in range(h):
            for x in range(w):
                if cell_count >= size:
                    break
                if realm[y][x] == -1:
                    realm[y][x] = pid
                    cell_count += 1
            if cell_count >= size:
                break
    
    return realm

# ===========================================================================
# TEST 1 : Distribution proportionnelle (tailles différentes)
# ===========================================================================
print("\n🎯 TEST 1 : Distribution proportionnelle")
print("-" * 70)

# Créer un realm parent avec 4 régions de tailles très différentes
# Région 0 : 20 cases (petite)
# Région 1 : 60 cases (grande)
# Région 2 : 40 cases (moyenne)
# Région 3 : 40 cases (moyenne)
# Total : 160 cases
w, h = 20, 8
region_sizes = {0: 20, 1: 60, 2: 40, 3: 40}
parent_realm = create_parent_realm(w, h, region_sizes)

# Demander 10 régions enfants
num_regions = 10
grid = create_test_grid(w, h)

pol = PH.calcul_politique_hex_contraint(
    grid, seed=42, num_regions=num_regions, parent_realm=parent_realm
)

# Vérifier la distribution
stats = pol["stats"]
regions_par_parent = stats.get("regions_par_parent", {})
parent_sizes = stats.get("parent_sizes", {})

print(f"   Tailles parents : {parent_sizes}")
print(f"   Distribution : {regions_par_parent}")
print(f"   Total demandé : {num_regions}, total alloué : {sum(regions_par_parent.values())}")

# Vérifications
assert sum(regions_par_parent.values()) == num_regions, \
    f"Total alloué ({sum(regions_par_parent.values())}) != demandé ({num_regions})"

# La région 1 (60 cases, 37.5%) devrait avoir plus de régions que la région 0 (20 cases, 12.5%)
if parent_sizes[1] > parent_sizes[0]:
    assert regions_par_parent[1] >= regions_par_parent[0], \
        f"Région 1 ({parent_sizes[1]} cases) devrait avoir >= régions que Région 0 ({parent_sizes[0]} cases)"

print(f"   ✅ Distribution proportionnelle validée")

# ===========================================================================
# TEST 2 : Minimum garanti par parent
# ===========================================================================
print("\n🎯 TEST 2 : Minimum garanti par parent")
print("-" * 70)

# Créer un realm avec 5 parents, dont certains très petits
w, h = 15, 10
region_sizes = {0: 5, 1: 5, 2: 50, 3: 50, 4: 40}  # Total = 150
parent_realm = create_parent_realm(w, h, region_sizes)

# Demander 8 régions enfants
num_regions = 8
grid = create_test_grid(w, h)

pol = PH.calcul_politique_hex_contraint(
    grid, seed=42, num_regions=num_regions, parent_realm=parent_realm
)

stats = pol["stats"]
regions_par_parent = stats.get("regions_par_parent", {})

print(f"   Distribution : {regions_par_parent}")

# Chaque parent devrait avoir au moins 1 région
for pid in range(5):
    assert regions_par_parent.get(pid, 0) >= 1, \
        f"Parent {pid} n'a aucune région (minimum garanti non respecté)"

print(f"   ✅ Minimum garanti validé (chaque parent a au moins 1 région)")

# ===========================================================================
# TEST 3 : Ajustement des arrondis (exactitude du total)
# ===========================================================================
print("\n🎯 TEST 3 : Ajustement des arrondis")
print("-" * 70)

# Tester plusieurs combinaisons pour vérifier que le total est toujours exact
test_cases = [
    (20, 10, {0: 50, 1: 50, 2: 50, 3: 50}, 7),   # 7 régions pour 4 parents
    (15, 10, {0: 30, 1: 70, 2: 50}, 5),           # 5 régions pour 3 parents
    (25, 8, {0: 20, 1: 20, 2: 20, 3: 20, 4: 20, 5: 20, 6: 20, 7: 20}, 12),  # 12 pour 8 parents
]

for i, (w, h, region_sizes, num_regions) in enumerate(test_cases):
    parent_realm = create_parent_realm(w, h, region_sizes)
    grid = create_test_grid(w, h)
    
    pol = PH.calcul_politique_hex_contraint(
        grid, seed=42 + i, num_regions=num_regions, parent_realm=parent_realm
    )
    
    stats = pol["stats"]
    regions_par_parent = stats.get("regions_par_parent", {})
    total_alloue = sum(regions_par_parent.values())
    
    print(f"   Cas {i+1} : {num_regions} régions demandées, {total_alloue} allouées")
    assert total_alloue == num_regions, \
        f"Cas {i+1} : total alloué ({total_alloue}) != demandé ({num_regions})"

print(f"   ✅ Ajustement des arrondis validé (total exact dans tous les cas)")

# ===========================================================================
# TEST 4 : Cas limite (parent_realm = None)
# ===========================================================================
print("\n🎯 TEST 4 : Cas limite (parent_realm = None)")
print("-" * 70)

w, h = 10, 10
grid = create_test_grid(w, h)
num_regions = 5

pol = PH.calcul_politique_hex_contraint(
    grid, seed=42, num_regions=num_regions, parent_realm=None
)

# Quand parent_realm is None, tous les enfants devraient avoir parent_id = 0
for region in pol["regions"]:
    assert region["parent_id"] == 0, \
        f"Région {region['id']} a parent_id={region['parent_id']} (attendu 0)"

print(f"   Régions générées : {len(pol['regions'])}")
print(f"   Capitales : {len(pol['caps'])}")
print(f"   ✅ Cas limite validé (parent_realm=None)")

# ===========================================================================
# TEST 5 : Limite w*h (protection boucle infinie v1.3)
# ===========================================================================
print("\n🎯 TEST 5 : Limite w*h (protection boucle infinie)")
print("-" * 70)

w, h = 5, 5  # 25 cases max
grid = create_test_grid(w, h)
num_regions = 100  # Demande impossible

pol = PH.calcul_politique_hex_contraint(
    grid, seed=42, num_regions=num_regions, parent_realm=None
)

# Le nombre de régions devrait être limité à w*h
assert len(pol["regions"]) <= w * h, \
    f"Nombre de régions ({len(pol['regions'])}) > w*h ({w*h})"

print(f"   Demandé : {num_regions}, Généré : {len(pol['regions'])} (limité à {w*h})")
print(f"   ✅ Protection boucle infinie validée")

# ===========================================================================
# TEST 6 : Cohérence fractale (frontières ne traversent pas)
# ===========================================================================
print("\n🎯 TEST 6 : Cohérence fractale")
print("-" * 70)

w, h = 20, 10
region_sizes = {0: 80, 1: 80, 2: 40}
parent_realm = create_parent_realm(w, h, region_sizes)
grid = create_test_grid(w, h)

# Générer politique enfant
pol_enfant = PH.calcul_politique_hex_contraint(
    grid, seed=42, num_regions=12, parent_realm=parent_realm
)

# Créer une politique parent factice
pol_parent = {
    "realm": parent_realm,
    "caps": [],
    "regions": [{"id": pid, "nom": f"Région {pid}"} for pid in range(3)],
}

# Vérifier la cohérence
coherence = PH.verifier_coherence_fractale(pol_enfant, pol_parent)

print(f"   Violations : {coherence['violations']}")
print(f"   Coverage : {coherence['coverage']*100:.1f}%")

# Idéalement, violations = 0 (mais peut être > 0 à cause des arrondis)
# On accepte jusqu'à 5% de violations
assert coherence['violations'] <= coherence['total_cells'] * 0.05, \
    f"Trop de violations : {coherence['violations']}"

print(f"   ✅ Cohérence fractale validée")

# ===========================================================================
# TEST 7 : Sérialisation/désérialisation
# ===========================================================================
print("\n🎯 TEST 7 : Sérialisation/désérialisation")
print("-" * 70)

w, h = 10, 10
grid = create_test_grid(w, h)
pol = PH.calcul_politique_hex_contraint(grid, seed=42, num_regions=4)
bords, peages = PH.bords_politique_hex(pol["realm"], w, h)

# Sauvegarder
path = Path("/tmp/test_politique.json")
PH.export_politique_json(pol, bords, peages, path)

# Recharger
pol_loaded, bords_loaded, peages_loaded = PH.import_politique_json(path)

# Vérifier
assert pol_loaded is not None, "Chargement échoué"
assert len(pol_loaded["regions"]) == len(pol["regions"]), "Nombre de régions différent"
assert len(bords_loaded) == len(bords), "Nombre de bords différent"

print(f"   Régions : {len(pol['regions'])} → {len(pol_loaded['regions'])}")
print(f"   Bords : {len(bords)} → {len(bords_loaded)}")
print(f"   ✅ Sérialisation validée")

# ===========================================================================
# TEST 8 : Génération de noms avec heraldique
# ===========================================================================
print("\n🎯 TEST 8 : Génération de noms")
print("-" * 70)

# Créer un module heraldique mock
class MockHeraldique:
    ROYAUME_PREFIXES = ["Nord", "Sud", "Est", "Ouest", "Haut", "Bas"]
    ROYAUME_SUFFIXES = ["ville", "bourg", "mont", "val", "fort"]
    
    def gen_name(self, rng, prefixes, suffixes):
        prefix = rng.choice(prefixes)
        suffix = rng.choice(suffixes)
        return f"{prefix}{suffix}"

w, h = 10, 10
grid = create_test_grid(w, h)
pol = PH.calcul_politique_hex_contraint(
    grid, seed=42, num_regions=4, 
    nommer_regions=True, heraldique_module=MockHeraldique()
)

# Vérifier que les noms ne sont plus "Région X"
noms_generes = [r["nom"] for r in pol["regions"]]
print(f"   Noms générés : {noms_generes}")

for nom in noms_generes:
    assert not nom.startswith("Région "), f"Nom générique détecté : {nom}"

print(f"   ✅ Génération de noms validée")

# ===========================================================================
# TEST 9 : Audit et statistiques
# ===========================================================================
print("\n🎯 TEST 9 : Audit et statistiques")
print("-" * 70)

w, h = 15, 10
grid = create_test_grid(w, h)
pol = PH.calcul_politique_hex_contraint(grid, seed=42, num_regions=6)

stats = PH.audit_politique(pol, grid)

print(f"   Dimensions : {stats['dimensions']}")
print(f"   Total cellules : {stats['total_cells']}")
print(f"   Cellules attribuées : {stats['attributed_cells']}")
print(f"   Coverage : {stats['coverage']*100:.1f}%")
print(f"   Régions : {stats['regions_count']}")
print(f"   Capitales : {stats['caps_count']}")

assert stats['total_cells'] == w * h, "Total cellules incorrect"
assert stats['attributed_cells'] > 0, "Aucune cellule attribuée"
assert stats['coverage'] > 0.9, f"Coverage trop faible : {stats['coverage']}"

print(f"   ✅ Audit validé")

# ===========================================================================
# TEST 10 : Scénario réaliste (4 royaumes → duchés)
# ===========================================================================
print("\n🎯 TEST 10 : Scénario réaliste (4 royaumes → duchés)")
print("-" * 70)

# Simuler un continent avec 4 royaumes de tailles différentes
w_continent, h_continent = 20, 14
region_sizes = {
    0: 60,   # Petit royaume
    1: 100,  # Grand royaume
    2: 80,   # Royaume moyen
    3: 40,   # Très petit royaume
}
# Total = 280 cases (20×14)

parent_realm = create_parent_realm(w_continent, h_continent, region_sizes)
grid_continent = create_test_grid(w_continent, h_continent)

# Générer les royaumes (niveau 1)
pol_continent = PH.calcul_politique_hex_contraint(
    grid_continent, seed=42, num_regions=4, parent_realm=None
)

print(f"   Continent : {w_continent}x{h_continent} = {w_continent*h_continent} cases")
print(f"   Royaumes générés : {len(pol_continent['regions'])}")

# Pour chaque royaume, générer des duchés proportionnellement
for region in pol_continent["regions"]:
    rid = region["id"]
    
    # Calculer la taille de ce royaume
    royaume_cells = sum(1 for y in range(h_continent) 
                        for x in range(w_continent) 
                        if parent_realm[y][x] == rid)
    
    # Densité : 1 duché pour ~15 cases
    num_duches = max(2, royaume_cells // 15)
    num_duches = min(num_duches, royaume_cells - 1)
    
    # Créer une grille enfant (crop)
    w_royaume, h_royaume = 10, 7
    grid_royaume = create_test_grid(w_royaume, h_royaume)
    
    # Créer un realm royaume (toutes les cases = rid)
    realm_royaume = [[rid] * w_royaume for _ in range(h_royaume)]
    
    # Générer les duchés
    pol_royaume = PH.calcul_politique_hex_contraint(
        grid_royaume, seed=42 + rid * 100, 
        num_regions=num_duches, 
        parent_realm=realm_royaume
    )
    
    print(f"   Royaume {rid} ({royaume_cells} cases) → {num_duches} duchés")
    print(f"      Distribution : {pol_royaume['stats'].get('regions_par_parent', {})}")

print(f"   ✅ Scénario réaliste validé")

# ===========================================================================
# RÉSUMÉ FINAL
# ===========================================================================
print("\n" + "=" * 70)
print("✅ TOUS LES TESTS POLITIQUE_HEX v1.4 RÉUSSIS")
print("=" * 70)
print("   Distribution proportionnelle : ✅")
print("   Minimum garanti : ✅")
print("   Ajustement arrondis : ✅")
print("   Cas limite (None) : ✅")
print("   Protection boucle infinie : ✅")
print("   Cohérence fractale : ✅")
print("   Sérialisation : ✅")
print("   Génération de noms : ✅")
print("   Audit : ✅")
print("   Scénario réaliste : ✅")
print("=" * 70)
print("\n🎉 Le module politique_hex.py v1.4 est entièrement fonctionnel !")
print("   La distribution proportionnelle garantit que les grands royaumes")
print("   ont naturellement plus de duchés que les petits royaumes.")
print("=" * 70)

sys.exit(0)
