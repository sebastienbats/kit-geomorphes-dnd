#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
TEST DES RENCONTRES FRACTALES (v2.1)
=====================================
Reconstruit un monde (seed=42) et vérifie que les rencontres sont bien
contextuelles (biome + politique) avec la v2.1 :
  - Péages = sous-échantillon (1 par paire de régions)
  - dist_frontiere / dist_capitale via BFS
  - "Intérieur royaume" = loin des frontières ET des capitales

Tests effectués :
  1. Reconstruction du monde avec seed=42
  2. Vérification des contextes politiques (intérieur/frontière/péage/capitale)
  3. Comparaison des tables de rencontres selon le contexte
  4. Voyage avec rencontres fractales
  5. Cohérence fractale de la politique
"""
import sys
import os
import time
import random
from pathlib import Path

# Ajout du dossier parent au path
ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

from server import service as S
from politique_hex import verifier_coherence_fractale
import rencontres_dyn_hex as RH

# ===========================================================================
# 1) RECONSTRUCTION DU MONDE
# ===========================================================================
print("=" * 70)
print("TEST DES RENCONTRES FRACTALES (v2.1)")
print("=" * 70)

print("\n🔧 Étape 1 : Reconstruction du monde (seed=42)...")
wid, jid, seed = S.submit_build(42, [{'w': 20, 'h': 14, 'royaumes': 4}],
                                 ans=5, name='TestFractal')
print(f"   ✅ World: {wid}, Job: {jid}, Seed: {seed}")

# Attendre que le job soit terminé
time.sleep(10)

# ===========================================================================
# 2) CHARGEMENT DU MONDE
# ===========================================================================
print(f"\n📂 Étape 2 : Chargement du monde {wid}...")
W = S.load_world(wid, 0)

if not W:
    print("   ❌ Échec du chargement")
    sys.exit(1)

print(f"   ✅ Monde chargé")
print(f"   - Grille tactique : {len(W['grid_tactique'][0])}×{len(W['grid_tactique'])}")
print(f"   - Politique tactique : {len(W['pol_tactique']['regions'])} régions")
print(f"   - Capitales : {len(W['pol_tactique']['caps'])}")

# ===========================================================================
# 3) PRÉCALCUL DES CONTEXTES (v2.1 : BFS distances + péages sous-échantillonnés)
# ===========================================================================
print(f"\n📊 Étape 3 : Précalcul des contextes politiques...")
P = RH.precompute_hex(W['grid_tactique'], W['pol_tactique'])

print(f"   ✅ Contexte précalculé")
print(f"   - Régions : {len(P['dominant_biome'])}")
print(f"   - Péages (sous-échantillon) : {len(P['peages_list'])}")
print(f"   - Capitales : {len(P['caps_list'])}")

# ===========================================================================
# 4) TEST DES CONTEXTES LOCAUX (v2.1 : utilise frontier_cells, peage_cells,
#    dist_frontiere, dist_capitale)
# ===========================================================================
print(f"\n🎯 Étape 4 : Test des contextes locaux...")

grid_tact = W['grid_tactique']
h = len(grid_tact)
w = len(grid_tact[0])

# Statistiques des contextes sur toute la grille
contextes_count = {
    "interieur_royaume": 0,
    "frontiere": 0,
    "peage": 0,
    "capitale_proche": 0,
}
for y in range(h):
    for x in range(w):
        ctx = RH.get_contexte_hex(P, x, y)
        contextes_count[ctx["contexte_type"]] += 1

print(f"\n   Répartition des contextes sur la grille {w}×{h} :")
total = w * h
for ctx, count in contextes_count.items():
    print(f"     {ctx:25s} : {count:3d} hexagones ({count*100/total:.1f}%)")

# Chercher des représentants de chaque contexte
hex_capitale = None
hex_frontiere = None
hex_peage = None
hex_interieur = None

for y in range(h):
    for x in range(w):
        ctx = RH.get_contexte_hex(P, x, y)
        t = ctx["contexte_type"]
        if t == "capitale_proche" and hex_capitale is None:
            hex_capitale = (x, y)
        elif t == "frontiere" and hex_frontiere is None:
            hex_frontiere = (x, y)
        elif t == "peage" and hex_peage is None:
            hex_peage = (x, y)
        elif t == "interieur_royaume" and hex_interieur is None:
            hex_interieur = (x, y)

test_points = [
    ("Capitale proche", hex_capitale),
    ("Frontière", hex_frontiere),
    ("Péage", hex_peage),
    ("Intérieur royaume", hex_interieur),
]

print(f"\n{'Contexte':<20} {'Position':<12} {'Région':<25} {'Type contexte'}")
print("-" * 80)

for nom, pos in test_points:
    if pos:
        x, y = pos
        contexte = RH.get_contexte_hex(P, x, y)
        table = RH.table_locale_hex(grid_tact, P, x, y)
        print(f"{nom:<20} ({x:2},{y:2})      {contexte['region_nom']:<25} {contexte['contexte_type']}")
        print(f"   dist_frontiere={contexte['dist_frontiere']}, dist_capitale={contexte['dist_capitale']}")
        if table:
            top3 = table[:3]
            print(f"   → Top 3 : {', '.join(f'{n} ({p*100:.0f}%)' for n, p in top3)}")
    else:
        print(f"{nom:<20} ❌ Non trouvé")

# ===========================================================================
# 5) COMPARAISON DES TABLES SELON LE CONTEXTE (v2.1)
# ===========================================================================
print(f"\n📈 Étape 5 : Comparaison des tables selon le contexte...")

noms_int = set()
noms_fro = set()

if hex_interieur and hex_frontiere:
    x_int, y_int = hex_interieur
    x_fro, y_fro = hex_frontiere

    table_int = RH.table_locale_hex(grid_tact, P, x_int, y_int)
    table_fro = RH.table_locale_hex(grid_tact, P, x_fro, y_fro)

    print(f"\n   Intérieur de royaume ({x_int},{y_int}) - dist_fro={P['dist_frontiere'][y_int][x_int]} :")
    for nom, prob in table_int[:5]:
        print(f"     - {nom:25s} {prob*100:5.1f}%")

    print(f"\n   Frontière ({x_fro},{y_fro}) - dist_fro={P['dist_frontiere'][y_fro][x_fro]} :")
    for nom, prob in table_fro[:5]:
        print(f"     - {nom:25s} {prob*100:5.1f}%")

    noms_int = set(nom for nom, _ in table_int)
    noms_fro = set(nom for nom, _ in table_fro)

    if noms_int != noms_fro:
        print(f"\n   ✅ Les tables sont DIFFÉRENTES (contexte fractal actif)")
        diff_fro = noms_fro - noms_int
        diff_int = noms_int - noms_fro
        if diff_fro:
            print(f"   → Rencontres uniques aux frontières : {', '.join(diff_fro)}")
        if diff_int:
            print(f"   → Rencontres uniques à l'intérieur : {', '.join(diff_int)}")
    else:
        print(f"\n   ⚠️  Les tables sont IDENTIQUES")
else:
    print(f"\n   ⚠️  Impossible de comparer (hex_interieur ou hex_frontiere manquant)")

# ===========================================================================
# 6) VOYAGE AVEC RENCONTRES FRACTALES
# ===========================================================================
print(f"\n🚶 Étape 6 : Voyage avec rencontres fractales...")

journal = []
chemin = []

if len(P['caps_list']) >= 2:
    dep = P['caps_list'][0]
    arr = P['caps_list'][1]

    print(f"\n   Départ : {dep} (Capitale 1)")
    print(f"   Arrivée : {arr} (Capitale 2)")

    rng = random.Random(42)
    tables, fam_sit = RH.tables_regionales_dyn_hex(grid_tact, P)
    chemin, journal = RH.voyage_hex(grid_tact, P, tables, dep, arr, rng)

    print(f"\n   Chemin : {len(chemin)} étapes")
    print(f"   Rencontres : {len(journal)} événements")

    if journal:
        print(f"\n   {'Étape':<6} {'Position':<12} {'Rencontre':<25} {'Contexte'}")
        print("   " + "-" * 66)
        for evt in journal[:10]:
            x, y = evt['position']
            print(f"   {evt['etape']:<6} ({x:2},{y:2})      {evt['rencontre']:<25} {evt['contexte']}")

        # Statistiques des contextes
        contextes = {}
        for evt in journal:
            ctx = evt['contexte']
            contextes[ctx] = contextes.get(ctx, 0) + 1

        print(f"\n   Répartition des contextes :")
        for ctx, count in sorted(contextes.items(), key=lambda x: -x[1]):
            print(f"     - {ctx:25s} {count} rencontre(s)")
    else:
        print(f"   ⚠️  Aucune rencontre générée")
else:
    print(f"   ❌ Pas assez de capitales pour le test")

# ===========================================================================
# 7) COHÉRENCE FRACTALE DE LA POLITIQUE
# ===========================================================================
print(f"\n🔗 Étape 7 : Vérification de la cohérence fractale...")

tests = [
    ('Royaume → Continent', W['pol_royaume'], W['pol_continent']),
    ('Duché → Royaume', W['pol_duche'], W['pol_royaume']),
    ('Tactique → Duché', W['pol_tactique'], W['pol_duche']),
]

print(f"\n{'Transition':<25} {'Statut':<10} {'Coverage'}")
print("-" * 50)

for nom, enfant, parent in tests:
    if enfant and parent:
        r = verifier_coherence_fractale(enfant, parent)
        status = '✅ OK' if r['ok'] else f"❌ {r['violations']} violations"
        print(f"{nom:<25} {status:<10} {r['coverage']*100:.1f}%")
    else:
        print(f"{nom:<25} ⚠️  données manquantes")

# ===========================================================================
# 8) RÉSUMÉ
# ===========================================================================
print(f"\n" + "=" * 70)
print("RÉSUMÉ DU TEST")
print("=" * 70)

print(f"\n✅ Monde reconstruit : {wid}")
nb_contextes_ok = sum(1 for _, pos in test_points if pos)
print(f"✅ Contextes politiques détectés : {nb_contextes_ok}/4")

tables_differentes = (hex_interieur and hex_frontiere and noms_int != noms_fro)
if tables_differentes:
    print(f"✅ Rencontres fractales : tables différentes selon contexte")
else:
    print(f"⚠️  Rencontres fractales : tables identiques (à vérifier)")

if journal:
    contextes_uniques = len(set(evt['contexte'] for evt in journal))
    print(f"✅ Voyage fractal : {contextes_uniques} contextes différents rencontrés")
else:
    print(f"⚠️  Voyage fractal : aucune rencontre")

coherence_ok = all(
    verifier_coherence_fractale(enfant, parent)['ok']
    for nom, enfant, parent in tests
    if enfant and parent
)
if coherence_ok:
    print(f"✅ Cohérence fractale : 100% des transitions valides")
else:
    print(f"❌ Cohérence fractale : violations détectées")

# Critère de succès global
print(f"\n" + "=" * 70)
succes = (nb_contextes_ok >= 3 and tables_differentes and len(journal) > 0 and coherence_ok)
if succes:
    print("🎉 TEST GLOBAL : SUCCÈS — Rencontres fractales validées")
else:
    print("⚠️  TEST GLOBAL : À AMÉLIORER")
print("=" * 70)

sys.exit(0 if succes else 1)
