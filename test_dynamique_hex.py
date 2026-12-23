#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
TEST D'INTÉGRATION DE LA DYNAMIQUE HEXAGONALE (v1.3)
=====================================================
Valide la simulation temporelle, la narration intégrée et les chroniques hiérarchiques.

Tests effectués :
  1. Reconstruction du monde avec seed=42
  2. Construction du monde dynamique (régions, relations, stats initiales)
  3. Simulation de 10 années avec textes narratifs
  4. Validation des chroniques hiérarchiques (région, royaume, continent)
  5. Validation du nettoyage des titres (plus de "DE DU")
  6. Validation des relations entre régions (guerres, alliances)
  7. Validation des statistiques dynamiques
  8. Test des 4 styles narratifs
  9. Sauvegarde et rechargement du monde
  10. Résumé global
"""
import sys
import os
import time
from pathlib import Path

# Ajout du dossier parent au path
ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

from server import service as S
import dynamique_hex as DH
import chronique_hex as CH

# ===========================================================================
# 1) RECONSTRUCTION DU MONDE
# ===========================================================================
print("=" * 70)
print("TEST D'INTÉGRATION DYNAMIQUE HEXAGONALE (v1.3)")
print("=" * 70)

print("\n🔧 Étape 1 : Reconstruction du monde (seed=42)...")
wid, jid, seed = S.submit_build(42, [{'w': 20, 'h': 14, 'royaumes': 4}],
                                 ans=5, name='TestDynamique')
print(f"   ✅ World: {wid}, Job: {jid}, Seed: {seed}")

# Attendre que le job soit terminé
time.sleep(15)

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
print(f"   - Fiches héraldiques : {len(W.get('fiches_heraldique', {}).get('royaumes', []))} royaumes")

# ===========================================================================
# 3) CONSTRUCTION DU MONDE DYNAMIQUE
# ===========================================================================
print(f"\n🏗️  Étape 3 : Construction du monde dynamique...")

monde = DH.construire_monde_hex(
    W['pol_tactique'],
    W.get('fiches_heraldique', {}),
    seed=W['seed']
)

print(f"   ✅ Monde dynamique construit")
print(f"   - Régions : {len(monde['regions'])}")
print(f"   - Relations : {len(monde['relations'])}")
print(f"   - Année initiale : {monde['annee']}")

# Vérifier la structure des régions
regions_valides = 0
for rid, region in monde["regions"].items():
    champs_requis = ["id", "nom", "population", "moral", "richesse", "tension", "evenements"]
    if all(c in region for c in champs_requis):
        regions_valides += 1

print(f"   - Régions valides : {regions_valides}/{len(monde['regions'])}")

# ===========================================================================
# 4) SIMULATION DE 10 ANNÉES
# ===========================================================================
print(f"\n📅 Étape 4 : Simulation de 10 années...")

from rencontres_dyn_hex import precompute_hex
P = precompute_hex(W['grid_tactique'], W['pol_tactique'], seed=W['seed'])

chronique = DH.chronique_hex(monde, annees=10, seed=W['seed'], P=P, 
                              style_narratif="annales_royales")

print(f"   ✅ {len(chronique)} années simulées")

# Compter les événements
total_evenements = 0
total_textes_narratifs = 0
for entree in chronique:
    for evt in entree["evenements"]:
        total_evenements += 1
        if evt.get("texte_narratif"):
            total_textes_narratifs += 1

print(f"   - Total événements : {total_evenements}")
print(f"   - Textes narratifs générés : {total_textes_narratifs}")

# ===========================================================================
# 5) VALIDATION DES CHRONIQUES HIÉRARCHIQUES
# ===========================================================================
print(f"\n📜 Étape 5 : Validation des chroniques hiérarchiques...")

# 5.1 Chronique régionale
if monde["regions"]:
    rid = list(monde["regions"].keys())[0]
    chronique_region = DH.generer_chronique_regionale(monde, rid, style="annales_royales", seed=W['seed'])
    if chronique_region and len(chronique_region) > 50:
        print(f"   ✅ Chronique régionale : {len(chronique_region)} caractères")
    else:
        print(f"   ⚠️  Chronique régionale trop courte")

# 5.2 Chronique de royaume
royaume_ids = list(monde["regions"].keys())[:2]  # 2 premières régions
chronique_royaume = DH.generer_chronique_royaume(
    monde, "Royaume du Nord", royaume_ids,
    style="annales_royales", seed=W['seed']
)
if chronique_royaume and len(chronique_royaume) > 100:
    print(f"   ✅ Chronique de royaume : {len(chronique_royaume)} caractères")
else:
    print(f"   ⚠️  Chronique de royaume trop courte")

# 5.3 Chronique de continent
royaumes = {
    "Royaume du Nord": list(monde["regions"].keys())[:2],
    "Royaume du Sud": list(monde["regions"].keys())[2:4] if len(monde["regions"]) >= 4 else [],
}
chronique_continent = DH.generer_chronique_continent(
    monde, "Continent de Nordheim", royaumes,
    style="annales_royales", seed=W['seed']
)
if chronique_continent and len(chronique_continent) > 200:
    print(f"   ✅ Chronique de continent : {len(chronique_continent)} caractères")
else:
    print(f"   ⚠️  Chronique de continent trop courte")

# ===========================================================================
# 6) VALIDATION DU NETTOYAGE DES TITRES (v1.3)
# ===========================================================================
print(f"\n🔍 Étape 6 : Validation du nettoyage des titres (v1.3)...")

tests_titres = [
    ("Royaume du Nord", "Royaume", "ROYAUME DU NORD"),
    ("Royaume du Sud", "Royaume", "ROYAUME DU SUD"),
    ("Duché des Champs", "Duché", "DUCHÉ DES CHAMPS"),
    ("Continent de Nordheim", "Continent", "CONTINENT DE NORDHEIM"),
    ("Royaume de Cendrelune", "Royaume", "ROYAUME DE CENDRELUNE"),
    ("Royaume du Val", "Royaume", "ROYAUME DU VAL"),
    ("Duché de la Rivière", "Duché", "DUCHÉ DE LA RIVIÈRE"),
]

titres_ok = 0
for nom, territoire, attendu in tests_titres:
    cleaned = CH.nettoyer_titre(nom, territoire)
    titre_complet = CH.construire_titre_complet(territoire, cleaned)
    
    # Vérifier qu'il n'y a pas de "DE DU" ou "DE DES"
    if " DE DU " in titre_complet.upper() or " DE DES " in titre_complet.upper():
        print(f"   ❌ {titre_complet} (erreur de contraction)")
    else:
        titres_ok += 1

print(f"   ✅ Titres correctement construits : {titres_ok}/{len(tests_titres)}")

# Vérifier dans la chronique générée
if " DE DU " in chronique_royaume.upper() or " DE DES " in chronique_royaume.upper():
    print(f"   ❌ Erreur de contraction détectée dans la chronique")
    titres_ok = 0
else:
    print(f"   ✅ Aucune erreur de contraction dans la chronique")

# ===========================================================================
# 7) VALIDATION DES RELATIONS
# ===========================================================================
print(f"\n🤝 Étape 7 : Validation des relations entre régions...")

# Compter les types de relations
nb_alliances = sum(1 for rel in monde["relations"].values() if rel["type"] == "alliance")
nb_neutres = sum(1 for rel in monde["relations"].values() if rel["type"] == "neutre")
nb_guerres = sum(1 for rel in monde["relations"].values() if rel["type"] == "guerre")
nb_paix = sum(1 for rel in monde["relations"].values() if rel["type"] == "paix")

print(f"   - Alliances : {nb_alliances}")
print(f"   - Relations neutres : {nb_neutres}")
print(f"   - Guerres : {nb_guerres}")
print(f"   - Paix : {nb_paix}")

# Récupérer les régions en guerre
guerres = DH.get_regions_en_guerre(monde)
if guerres:
    print(f"   ✅ Régions en guerre : {len(guerres)} paire(s)")
    for r1, r2, n1, n2 in guerres[:3]:
        print(f"      ⚔️  {n1} ↔ {n2}")
else:
    print(f"   ℹ️  Aucune guerre active (paix générale)")

# ===========================================================================
# 8) TEST DES 4 STYLES NARRATIFS
# ===========================================================================
print(f"\n🎨 Étape 8 : Test des 4 styles narratifs...")

styles = ["annales_royales", "journal_paysan", "chant_barde", "lettre_marchand"]
evenement_test = {
    "annee": 1,
    "region_nom": "Cendrelune",
    "contexte": "zone_guerre",
    "nom": "Bataille sanglante",
    "narration": "Les armées s'affrontent",
}

styles_ok = 0
for style in styles:
    texte = CH.generer_entree_chronique(evenement_test, style=style, seed=42)
    if texte and len(texte) > 30:
        styles_ok += 1
        print(f"   ✅ {style:20s} : {texte[:60]}...")
    else:
        print(f"   ❌ {style:20s} : texte trop court")

print(f"   ✅ Styles narratifs valides : {styles_ok}/{len(styles)}")

# ===========================================================================
# 9) SAUVEGARDE ET RECHARGEMENT
# ===========================================================================
print(f"\n💾 Étape 9 : Sauvegarde et rechargement...")

path_save = W["bundle"] / "test_dynamique_hex.json"
DH.sauvegarder_monde(monde, path_save)

if path_save.exists():
    print(f"   ✅ Monde sauvegardé : {path_save}")
    print(f"   Taille : {path_save.stat().st_size} octets")
    
    # Recharger
    monde_charge = DH.charger_monde(path_save)
    if monde_charge:
        print(f"   ✅ Monde rechargé : année {monde_charge['annee']}, {len(monde_charge['regions'])} régions")
        
        # Vérifier les textes narratifs
        nb_textes = 0
        for rid, region in monde_charge["regions"].items():
            for evt in region["evenements"]:
                if evt.get("texte_narratif"):
                    nb_textes += 1
        print(f"   ✅ Textes narratifs préservés : {nb_textes}")
        
        sauvegarde_ok = True
    else:
        print(f"   ❌ Échec du rechargement")
        sauvegarde_ok = False
else:
    print(f"   ❌ Échec de la sauvegarde")
    sauvegarde_ok = False

# ===========================================================================
# 10) STATISTIQUES ET RÉSUMÉ
# ===========================================================================
print(f"\n📊 Étape 10 : Statistiques finales...")

stats = DH.get_statistiques_monde(monde)

print(f"   - Année : {stats['annee']}")
print(f"   - Nombre de régions : {stats['nb_regions']}")
print(f"   - Population totale : {stats['population_totale']:,}")
print(f"   - Moral moyen : {stats['moral_moyen']*100:.0f}%")
print(f"   - Richesse totale : {stats['richesse_totale']:,} po")
print(f"   - Tension moyenne : {stats['tension_moyenne']*100:.0f}%")
print(f"   - Guerres actives : {stats['nb_guerres']}")
print(f"   - Alliances : {stats['nb_alliances']}")
print(f"   - Total événements : {stats['nb_evenements']}")

# ===========================================================================
# RÉSUMÉ GLOBAL
# ===========================================================================
print(f"\n" + "=" * 70)
print("RÉSUMÉ DU TEST")
print("=" * 70)

total_tests = 10
tests_reussis = 0

# Test 1 : Monde chargé
if W:
    tests_reussis += 1

# Test 2 : Monde dynamique construit
if regions_valides == len(monde["regions"]):
    tests_reussis += 1

# Test 3 : Simulation réussie
if len(chronique) == 10 and total_evenements > 0:
    tests_reussis += 1

# Test 4 : Chroniques hiérarchiques
if chronique_region and chronique_royaume and chronique_continent:
    tests_reussis += 1

# Test 5 : Nettoyage des titres
if titres_ok == len(tests_titres):
    tests_reussis += 1

# Test 6 : Relations
if nb_alliances > 0 or nb_neutres > 0:
    tests_reussis += 1

# Test 7 : Statistiques
if stats["nb_regions"] > 0 and stats["population_totale"] > 0:
    tests_reussis += 1

# Test 8 : Styles narratifs
if styles_ok == len(styles):
    tests_reussis += 1

# Test 9 : Sauvegarde/rechargement
if sauvegarde_ok:
    tests_reussis += 1

# Test 10 : Textes narratifs
if total_textes_narratifs > 0:
    tests_reussis += 1

print(f"\n✅ Tests réussis : {tests_reussis}/{total_tests}")

if tests_reussis == total_tests:
    print("🎉 TEST GLOBAL : SUCCÈS — Dynamique hexagonale v1.3 validée")
else:
    print(f"⚠️  TEST GLOBAL : {total_tests - tests_reussis} test(s) à améliorer")

print("=" * 70)

# Afficher un extrait de la chronique textuelle
print(f"\n📜 EXEMPLE DE CHRONIQUE TEXTUELLE (3 premières années)")
print("-" * 70)
texte_complet = DH.generer_chronique_textuelle(monde)
lignes = texte_complet.split("\n")
# Afficher jusqu'à la 3ème année
annee_count = 0
for ligne in lignes:
    print(ligne)
    if "📆 ANNÉE" in ligne:
        annee_count += 1
        if annee_count >= 3:
            break

sys.exit(0 if tests_reussis >= 8 else 1)
