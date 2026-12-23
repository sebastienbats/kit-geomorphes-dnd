#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
TEST DES RENCONTRES FRACTALES (v2.0)
=====================================
Reconstruit le monde 0462ba2f52 (seed=42) et vérifie que les rencontres
sont bien contextuelles (biome + politique).

Tests effectués :
  1. Reconstruction du monde avec seed=42
  2. Vérification des contextes politiques (intérieur/frontière/péage/capitale)
  3. Comparaison des tables de rencontres selon le contexte
  4. Voyage avec rencontres fractales
  5. Cohérence fractale de la politique
"""
import sys
import os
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
print("TEST DES RENCONTRES FRACTALES (v2.0)")
print("=" * 70)

print("\n🔧 Étape 1 : Reconstruction du monde 0462ba2f52 (seed=42)...")
wid, jid, seed = S.submit_build(42, [{'w': 20, 'h': 14, 'royaumes': 4}], ans=5, name='TestFractal')
print(f"   ✅ World: {wid}, Job: {jid}, Seed: {seed}")

# Attendre que le job soit terminé
import time
time.sleep(10)  # Ajuster selon la vitesse de génération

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
# 3) PRÉCALCUL DES CONTEXTES
# ===========================================================================
print(f"\n📊 Étape 3 : Précalcul des contextes politiques...")
P = RH.precompute_hex(W['grid_tactique'], W['pol_tactique'])

print(f"   ✅ Contexte précalculé")
print(f"   - Régions : {len(P['dominant_biome'])}")
print(f"   - Péages : {len(P['peages_list'])}")
print(f"   - Capitales : {len(P['caps_list'])}")

# ===========================================================================
# 4) TEST DES CONTEXTES LOCAUX
# ===========================================================================
print(f"\n🎯 Étape 4 : Test des contextes locaux...")

# Trouver des hexagones représentatifs
grid_tact = W['grid_tactique']
h = len(grid_tact)
w = len(grid_tact[0])

# Chercher un hexagone près d'une capitale
hex_capitale = None
for y in range(h):
    for x in range(w):
        if P['dist_capitale'][y][x] <= RH.SEUIL_CAPITALE:
            hex_capitale = (x, y)
            break
    if hex_capitale:
        break

# Chercher un hexagone sur une frontière
hex_frontiere = None
for y in range(h):
    for x in range(w):
        if P['is_frontiere'][y][x]:
            hex_frontiere = (x, y)
            break
    if hex_frontiere:
        break

# Chercher un hexagone sur un péage
hex_peage = None
for y in range(h):
    for x in range(w):
        if P['is_peage'][y][x]:
            hex_peage = (x, y)
            break
    if hex_peage:
        break

# Chercher un hexagone en intérieur de royaume
hex_interieur = None
for y in range(h):
    for x in range(w):
        if (not P['is_frontiere'][y][x] and 
            not P['is_peage'][y][x] and 
            P['dist_capitale'][y][x] > RH.SEUIL_CAPITALE):
            hex_interieur = (x, y)
            break
    if hex_interieur:
        break

# Afficher les contextes
test_points = [
    ("Capitale proche", hex_capitale),
    ("Frontière", hex_frontiere),
    ("Péage", hex_peage),
    ("Intérieur royaume", hex_interieur),
]

print(f"\n{'Contexte':<20} {'Position':<12} {'Région':<20} {'Type contexte'}")
print("-" * 70)

for nom, pos in test_points:
    if pos:
        x, y = pos
        contexte = RH.get_contexte_hex(P, x, y)
        table = RH.table_locale_hex(grid_tact, P, x, y)
        
        print(f"{nom:<20} ({x:2},{y:2})      {contexte['region_nom']:<20} {contexte['contexte_type']}")
        
        # Afficher les 3 premières rencontres
        if table:
            top3 = table[:3]
            print(f"   → Top 3 rencontres : {', '.join(f'{nom} ({prob*100:.0f}%)' for nom, prob in top3)}")
    else:
        print(f"{nom:<20} ❌ Non trouvé")

# ===========================================================================
# 5) COMPARAISON DES TABLES SELON LE CONTEXTE
# ===========================================================================
print(f"\n📈 Étape 5 : Comparaison des tables selon le contexte...")

if hex_interieur and hex_frontiere:
    x_int, y_int = hex_interieur
    x_fro, y_fro = hex_frontiere
    
    table_int = RH.table_locale_hex(grid_tact, P, x_int, y_int)
    table_fro = RH.table_locale_hex(grid_tact, P, x_fro, y_fro)
    
    print(f"\n   Intérieur de royaume ({x_int},{y_int}) :")
    for nom, prob in table_int[:5]:
        print(f"     - {nom:25s} {prob*100:5.1f}%")
    
    print(f"\n   Frontière ({x_fro},{y_fro}) :")
    for nom, prob in table_fro[:5]:
        print(f"     - {nom:25s} {prob*100:5.1f}%")
    
    # Vérifier que les tables sont différentes
    noms_int = set(nom for nom, _ in table_int)
    noms_fro = set(nom for nom, _ in table_fro)
    
    if noms_int != noms_fro:
        print(f"\n   ✅ Les tables sont DIFFÉRENTES (contexte fractal actif)")
        diff = noms_fro - noms_int
        if diff:
            print(f"   → Rencontres uniques aux frontières : {', '.join(diff)}")
    else:
        print(f"\n   ⚠️  Les tables sont IDENTIQUES (contexte fractal inactif ?)")

# ===========================================================================
# 6) VOYAGE AVEC RENCONTRES FRACTALES
# ===========================================================================
print(f"\n🚶 Étape 6 : Voyage avec rencontres fractales...")

# Utiliser deux capitales comme points de départ/arrivée
if len(P['caps_list']) >= 2:
    dep = P['caps_list'][0]
    arr = P['caps_list'][1]
    
    print(f"\n   Départ : {dep} (Capitale 1)")
    print(f"   Arrivée : {arr} (Capitale 2)")
    
    rng = __import__('random').Random(42)
    tables, fam_sit = RH.tables_regionales_dyn_hex(grid_tact, P)
    chemin, journal = RH.voyage_hex(grid_tact, P, tables, dep, arr, rng)
    
    print(f"\n   Chemin : {len(chemin)} étapes")
    print(f"   Rencontres : {len(journal)} événements")
    
    if journal:
        print(f"\n   {'Étape':<6} {'Position':<12} {'Rencontre':<25} {'Contexte'}")
        print("   " + "-" * 66)
        for evt in journal[:10]:  # Afficher les 10 premières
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
print(f"✅ Contextes politiques détectés : {sum(1 for _, pos in test_points if pos)}/4")

if hex_interieur and hex_frontiere and noms_int != noms_fro:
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

print(f"\n" + "=" * 70)
print("TEST TERMINÉ")
print("=" * 70)
