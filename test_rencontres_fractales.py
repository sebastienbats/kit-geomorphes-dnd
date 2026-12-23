#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
TEST DES RENCONTRES FRACTALES (v2.4)
=====================================
Reconstruit un monde (seed=42) et vérifie que les rencontres sont bien
contextuelles (biome + politique + zones de guerre réalistes).

CORRECTIFS v2.4 :
  * MAX_CONFLITS = 3 : maximum 3 guerres simultanées dans le monde
  * Tri par score de tension décroissant pour sélectionner les conflits les plus probables
  * Vérification du réalisme : alerte si > 20% de la carte est en guerre
  * Vérification du nombre de conflits : doit être ≤ MAX_CONFLITS

Tests effectués :
  1. Reconstruction du monde avec seed=42
  2. Vérification des contextes politiques (intérieur/frontière/péage/capitale/zone_guerre)
  3. Comparaison des tables de rencontres selon le contexte
  4. Voyage avec rencontres fractales
  5. Cohérence fractale de la politique
  6. Statistiques des zones de guerre (réalisme v2.4)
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
print("TEST DES RENCONTRES FRACTALES (v2.4 — Réalisme géopolitique)")
print("=" * 70)
print(f"MAX_CONFLITS = {RH.MAX_CONFLITS} (maximum de guerres simultanées)")
print(f"TAUX_ZONE_GUERRE = {RH.TAUX_ZONE_GUERRE} (seuil de tension minimum)")
print(f"RAYON_ZONE_GUERRE = {RH.RAYON_ZONE_GUERRE} (rayon d'influence)")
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
print(f"   - Quêtes : {len(W.get('quetes', []))}")

# ===========================================================================
# 3) PRÉCALCUL DES CONTEXTES
# ===========================================================================
print(f"\n📊 Étape 3 : Précalcul des contextes politiques...")
P = RH.precompute_hex(W['grid_tactique'], W['pol_tactique'], seed=W['seed'])

print(f"   ✅ Contexte précalculé")
print(f"   - Régions : {len(P['dominant_biome'])}")
print(f"   - Péages (sous-échantillon) : {len(P['peages_list'])}")
print(f"   - Capitales : {len(P['caps_list'])}")

# Statistiques zones de guerre (v2.4 : réalisme géopolitique)
war_stats = RH.get_war_zones_stats(P)
print(f"   - ⚔️ Zones de guerre : {war_stats['total_war_cells']} hexagones ({war_stats['pourcentage']:.1f}%)")

# CORRECTIF v2.4 : vérification du réalisme
pourcentage_guerre = war_stats['pourcentage']
if pourcentage_guerre > 20:
    print(f"   ⚠️  ATTENTION : {pourcentage_guerre:.1f}% de la carte est en guerre (trop élevé !)")
    print(f"      → Vérifiez TAUX_ZONE_GUERRE, RAYON_ZONE_GUERRE et MAX_CONFLITS dans rencontres_dyn_hex.py")
elif pourcentage_guerre > 0:
    print(f"   ✅ Réalisme : {pourcentage_guerre:.1f}% de la carte en guerre (conflits localisés)")
else:
    print(f"   ℹ️  Aucun conflit actif pour ce seed (normal avec TAUX=0.15)")

regions_guerre = RH.get_regions_en_guerre(P)
if regions_guerre:
    print(f"   - Conflits actifs : {len(regions_guerre)} paire(s) (max {RH.MAX_CONFLITS})")
    for r1, r2, n1, n2 in regions_guerre:
        print(f"     ⚔️  {n1} ↔ {n2}")
else:
    print(f"   - Aucun conflit actif (seed={W['seed']})")

# ===========================================================================
# 4) TEST DES CONTEXTES LOCAUX (v2.4 : 5 contextes)
# ===========================================================================
print(f"\n🎯 Étape 4 : Test des contextes locaux...")

grid_tact = W['grid_tactique']
h = len(grid_tact)
w = len(grid_tact[0])

contextes_count = {
    "interieur_royaume": 0,
    "frontiere": 0,
    "peage": 0,
    "capitale_proche": 0,
    "zone_guerre": 0,
}
for y in range(h):
    for x in range(w):
        ctx = RH.get_contexte_hex(P, x, y)
        ctx_type = ctx["contexte_type"]
        if ctx_type in contextes_count:
            contextes_count[ctx_type] += 1

print(f"\n   Répartition des contextes sur la grille {w}×{h} :")
total = w * h
for ctx, count in contextes_count.items():
    if ctx == "zone_guerre":
        emoji = "⚔️"
    elif ctx == "interieur_royaume":
        emoji = "🏡"
    elif ctx == "capitale_proche":
        emoji = "👑"
    elif ctx == "peage":
        emoji = "🛂"
    else:
        emoji = "🗺️"
    print(f"     {emoji} {ctx:25s} : {count:3d} hexagones ({count*100/total:.1f}%)")

# CORRECTIF v2.4 : vérification de l'équilibre
print(f"\n   📊 Analyse d'équilibre :")
if contextes_count["interieur_royaume"] > total * 0.3:
    print(f"   ✅ Intérieur de royaume dominant ({contextes_count['interieur_royaume']*100/total:.1f}%)")
else:
    print(f"   ⚠️  Intérieur de royaume sous-représenté ({contextes_count['interieur_royaume']*100/total:.1f}%)")

if 0 < contextes_count["zone_guerre"] <= total * 0.15:
    print(f"   ✅ Zones de guerre localisées ({contextes_count['zone_guerre']*100/total:.1f}%)")
elif contextes_count["zone_guerre"] > total * 0.15:
    print(f"   ⚠️  Zones de guerre trop étendues ({contextes_count['zone_guerre']*100/total:.1f}%)")
else:
    print(f"   ℹ️  Aucune zone de guerre pour ce seed")

# CORRECTIF v2.4 : vérification du nombre de conflits
if len(regions_guerre) <= RH.MAX_CONFLITS:
    print(f"   ✅ Nombre de conflits respecté ({len(regions_guerre)} ≤ {RH.MAX_CONFLITS})")
else:
    print(f"   ⚠️  Trop de conflits ({len(regions_guerre)} > {RH.MAX_CONFLITS})")

# Chercher des représentants de chaque contexte
hex_capitale = None
hex_frontiere = None
hex_peage = None
hex_interieur = None
hex_guerre = None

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
        elif t == "zone_guerre" and hex_guerre is None:
            hex_guerre = (x, y)

test_points = [
    ("👑 Capitale proche", hex_capitale),
    ("🗺️ Frontière", hex_frontiere),
    ("🛂 Péage", hex_peage),
    ("🏡 Intérieur royaume", hex_interieur),
    ("⚔️ Zone de guerre", hex_guerre),
]

print(f"\n{'Contexte':<22} {'Position':<12} {'Région':<25} {'Type contexte'}")
print("-" * 85)

for nom, pos in test_points:
    if pos:
        x, y = pos
        contexte = RH.get_contexte_hex(P, x, y)
        table = RH.table_locale_hex(grid_tact, P, x, y)
        print(f"{nom:<22} ({x:2},{y:2})      {contexte['region_nom']:<25} {contexte['contexte_type']}")
        print(f"   dist_fro={contexte['dist_frontiere']}, dist_cap={contexte['dist_capitale']}")
        if table:
            top3 = table[:3]
            print(f"   → Top 3 : {', '.join(f'{n} ({p*100:.0f}%)' for n, p in top3)}")
    else:
        print(f"{nom:<22} ❌ Non trouvé")

# ===========================================================================
# 5) COMPARAISON DES TABLES SELON LE CONTEXTE (v2.4)
# ===========================================================================
print(f"\n📈 Étape 5 : Comparaison des tables selon le contexte...")

noms_int = set()
noms_war = set()
noms_fro = set()
tables_differentes = False

if hex_interieur and hex_guerre:
    x_int, y_int = hex_interieur
    x_war, y_war = hex_guerre
    
    table_int = RH.table_locale_hex(grid_tact, P, x_int, y_int)
    table_war = RH.table_locale_hex(grid_tact, P, x_war, y_war)
    
    print(f"\n   🏡 Intérieur de royaume ({x_int},{y_int}) - dist_fro={P['dist_frontiere'][y_int][x_int]} :")
    for nom, prob in table_int[:5]:
        print(f"     - {nom:25s} {prob*100:5.1f}%")
    
    print(f"\n   ⚔️  Zone de guerre ({x_war},{y_war}) - dist_fro={P['dist_frontiere'][y_war][x_war]} :")
    for nom, prob in table_war[:5]:
        print(f"     - {nom:25s} {prob*100:5.1f}%")
    
    noms_int = set(nom for nom, _ in table_int)
    noms_war = set(nom for nom, _ in table_war)
    
    if noms_int != noms_war:
        print(f"\n   ✅ Les tables sont DIFFÉRENTES (contexte fractal actif)")
        diff_war = noms_war - noms_int
        diff_int = noms_int - noms_war
        if diff_war:
            print(f"   → Rencontres uniques aux zones de guerre : {', '.join(diff_war)}")
        if diff_int:
            print(f"   → Rencontres uniques à l'intérieur : {', '.join(diff_int)}")
        tables_differentes = True
    else:
        print(f"\n   ⚠️  Les tables sont IDENTIQUES")
elif hex_interieur and hex_frontiere:
    # Fallback si pas de zone de guerre
    x_int, y_int = hex_interieur
    x_fro, y_fro = hex_frontiere
    
    table_int = RH.table_locale_hex(grid_tact, P, x_int, y_int)
    table_fro = RH.table_locale_hex(grid_tact, P, x_fro, y_fro)
    
    print(f"\n   🏡 Intérieur de royaume ({x_int},{y_int}) :")
    for nom, prob in table_int[:5]:
        print(f"     - {nom:25s} {prob*100:5.1f}%")
    
    print(f"\n   🗺️  Frontière ({x_fro},{y_fro}) :")
    for nom, prob in table_fro[:5]:
        print(f"     - {nom:25s} {prob*100:5.1f}%")
    
    noms_int = set(nom for nom, _ in table_int)
    noms_fro = set(nom for nom, _ in table_fro)
    
    if noms_int != noms_fro:
        print(f"\n   ✅ Les tables sont DIFFÉRENTES (contexte fractal actif)")
        tables_differentes = True
    else:
        print(f"\n   ⚠️  Les tables sont IDENTIQUES")
else:
    print(f"\n   ⚠️  Impossible de comparer (hexagones manquants)")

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
        print("   " + "-" * 70)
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
            if ctx == "zone_guerre":
                emoji = "⚔️"
            elif ctx == "interieur_royaume":
                emoji = "🏡"
            elif ctx == "capitale_proche":
                emoji = "👑"
            elif ctx == "peage":
                emoji = "🛂"
            else:
                emoji = "🗺️"
            print(f"     {emoji} {ctx:25s} {count} rencontre(s)")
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
print(f"✅ Contextes politiques détectés : {nb_contextes_ok}/5")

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

# CORRECTIF v2.4 : vérification du réalisme des zones de guerre
realisme_ok = pourcentage_guerre <= 20 or pourcentage_guerre == 0
if realisme_ok:
    print(f"✅ Réalisme zones de guerre : {pourcentage_guerre:.1f}% (≤ 20%)")
else:
    print(f"⚠️  Réalisme zones de guerre : {pourcentage_guerre:.1f}% (> 20%, trop élevé)")

# CORRECTIF v2.4 : vérification du nombre de conflits
conflits_ok = len(regions_guerre) <= RH.MAX_CONFLITS
if conflits_ok:
    print(f"✅ Nombre de conflits : {len(regions_guerre)} (≤ {RH.MAX_CONFLITS})")
else:
    print(f"⚠️  Nombre de conflits : {len(regions_guerre)} (> {RH.MAX_CONFLITS}, trop élevé)")

# Critère de succès global
print(f"\n" + "=" * 70)
succes = (nb_contextes_ok >= 3 and tables_differentes and len(journal) > 0 
          and coherence_ok and realisme_ok and conflits_ok)
if succes:
    print("🎉 TEST GLOBAL : SUCCÈS — Rencontres fractales v2.4 validées (réalisme géopolitique)")
else:
    print("⚠️  TEST GLOBAL : À AMÉLIORER")
print("=" * 70)

sys.exit(0 if succes else 1)
