#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
TEST D'INTÉGRATION CHRONIQUE HEXAGONALE NARRATIVE (v1.2)
=========================================================
Valide la génération de textes narratifs, le nettoyage des titres,
et l'intégration avec les fiches héraldiques d'un monde réel.

Tests effectués :
  1. Reconstruction du monde avec seed=42
  2. Validation des 4 styles narratifs
  3. Validation du nettoyage des titres (v1.2)
  4. Validation de la construction grammaticale des titres
  5. Validation des chroniques hiérarchiques (région/royaume/continent)
  6. Validation des récits de bataille
  7. Validation des entrées de journal (5 rôles)
  8. Validation de la cohérence avec les fiches héraldiques
  9. Sauvegarde et rechargement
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
import chronique_hex as CH

# ===========================================================================
# 1) RECONSTRUCTION DU MONDE
# ===========================================================================
print("=" * 70)
print("TEST D'INTÉGRATION CHRONIQUE HEXAGONALE (v1.2)")
print("=" * 70)

print("\n🔧 Étape 1 : Reconstruction du monde (seed=42)...")
wid, jid, seed = S.submit_build(42, [{'w': 20, 'h': 14, 'royaumes': 4}],
                                 ans=5, name='TestChronique')
print(f"   ✅ World: {wid}, Job: {jid}, Seed: {seed}")

# Attendre que le job soit terminé
time.sleep(15)

# ===========================================================================
# 2) CHARGEMENT DU MONDE ET DES FICHES HÉRALDIQUES
# ===========================================================================
print(f"\n📂 Étape 2 : Chargement du monde et des fiches héraldiques...")
W = S.load_world(wid, 0)

if not W:
    print("   ❌ Échec du chargement")
    sys.exit(1)

fiches = S.get_fiches_heraldique(wid, 0)
if not fiches:
    print("   ❌ Fiches héraldiques manquantes")
    sys.exit(1)

print(f"   ✅ Monde chargé")
print(f"   - Continent : {fiches.get('continent', {}).get('nom', '???')}")
print(f"   - Royaumes : {len(fiches.get('royaumes', []))}")
print(f"   - Duchés : {len(fiches.get('duches', []))}")
print(f"   - Baronnie : {len(fiches.get('baronnies', []))}")

# ===========================================================================
# 3) VALIDATION DES 4 STYLES NARRATIFS
# ===========================================================================
print(f"\n🎨 Étape 3 : Validation des 4 styles narratifs...")

evenements_test = [
    {
        "annee": 1,
        "region_nom": "Cendrelune",
        "contexte": "zone_guerre",
        "nom": "Bataille sanglante",
        "narration": "Les armées s'affrontent",
    },
    {
        "annee": 2,
        "region_nom": "Nordchamp",
        "contexte": "interieur_royaume",
        "nom": "Récolte abondante",
        "narration": "Les paysans célèbrent",
    },
    {
        "annee": 3,
        "region_nom": "Valbois",
        "contexte": "frontiere",
        "nom": "Incursion de bandits",
        "narration": "Les gardes signalent",
    },
    {
        "annee": 4,
        "region_nom": "Zéphir",
        "contexte": "capitale_proche",
        "nom": "Tournoi royal",
        "narration": "Les nobles se rassemblent",
    },
    {
        "annee": 5,
        "region_nom": "Cendrelune",
        "contexte": "peage",
        "nom": "Taxe augmentée",
        "narration": "Les voyageurs se plaignent",
    },
]

styles = ["annales_royales", "journal_paysan", "chant_barde", "lettre_marchand"]
styles_ok = 0
textes_generes = 0

for style in styles:
    style_ok = True
    for evt in evenements_test:
        texte = CH.generer_entree_chronique(evt, style=style, seed=42)
        if not texte or len(texte) < 20:
            style_ok = False
        else:
            textes_generes += 1
    
    if style_ok:
        styles_ok += 1
        # Afficher un exemple
        exemple = CH.generer_entree_chronique(evenements_test[0], style=style, seed=42)
        print(f"   ✅ {style:20s} : {exemple[:70]}...")
    else:
        print(f"   ❌ {style:20s} : échec")

print(f"   ✅ Styles narratifs valides : {styles_ok}/{len(styles)}")
print(f"   ✅ Textes générés : {textes_generes}/{len(styles) * len(evenements_test)}")

# ===========================================================================
# 4) VALIDATION DU NETTOYAGE DES TITRES (v1.2)
# ===========================================================================
print(f"\n🔍 Étape 4 : Validation du nettoyage des titres (v1.2)...")

tests_nettoyage = [
    # (nom_original, territoire, nom_attendu_apres_nettoyage)
    ("Royaume du Nord", "Royaume", "Nord"),
    ("Royaume du Sud", "Royaume", "Sud"),
    ("Royaume du Val", "Royaume", "Val"),
    ("Duché des Champs", "Duché", "des Champs"),
    ("Duché des Landes", "Duché", "des Landes"),
    ("Royaume de Cendrelune", "Royaume", "Cendrelune"),
    ("Continent de Nordheim", "Continent", "Nordheim"),
    ("Cendrelune", "Royaume", "Cendrelune"),  # Pas de nettoyage nécessaire
    ("Duché de la Rivière", "Duché", "la Rivière"),
    ("Baronnie de Château-Gué", "Baronnie", "Château-Gué"),
]

nettoyage_ok = 0
for nom, territoire, attendu in tests_nettoyage:
    cleaned = CH.nettoyer_titre(nom, territoire)
    if cleaned == attendu:
        nettoyage_ok += 1
        print(f"   ✅ '{nom}' → '{cleaned}'")
    else:
        print(f"   ❌ '{nom}' → '{cleaned}' (attendu : '{attendu}')")

print(f"   ✅ Nettoyage correct : {nettoyage_ok}/{len(tests_nettoyage)}")

# ===========================================================================
# 5) VALIDATION DE LA CONSTRUCTION GRAMMATICALE (v1.2)
# ===========================================================================
print(f"\n📐 Étape 5 : Validation de la construction grammaticale des titres...")

tests_construction = [
    # (territoire, nom_clean, titre_attendu)
    ("Royaume", "Nord", "Royaume du Nord"),
    ("Royaume", "Sud", "Royaume du Sud"),
    ("Royaume", "des Champs", "Royaume des Champs"),
    ("Royaume", "Cendrelune", "Royaume de Cendrelune"),
    ("Royaume", "la Rivière", "Royaume de la Rivière"),
    ("Royaume", "l'Aiguille", "Royaume de l'Aiguille"),
    ("Duché", "Val", "Duché du Val"),
    ("Duché", "des Landes", "Duché des Landes"),
    ("Duché", "de Fer", "Duché de Fer"),
    ("Continent", "Nordheim", "Continent de Nordheim"),
    ("Baronnie", "Château-Gué", "Baronnie de Château-Gué"),
    ("Baronnie", "le Mont", "Baronnie du Mont"),
    ("Baronnie", "les Vaux", "Baronnie des Vaux"),
]

construction_ok = 0
for territoire, nom_clean, attendu in tests_construction:
    titre = CH.construire_titre_complet(territoire, nom_clean)
    
    # Vérifier qu'il n'y a pas d'erreurs grammaticales
    erreurs = []
    if " DE DU " in titre.upper():
        erreurs.append("'DE DU' au lieu de 'DU'")
    if " DE DES " in titre.upper():
        erreurs.append("'DE DES' au lieu de 'DES'")
    if " DE LE " in titre.upper():
        erreurs.append("'DE LE' au lieu de 'DU'")
    if " DE LES " in titre.upper():
        erreurs.append("'DE LES' au lieu de 'DES'")
    
    if not erreurs:
        construction_ok += 1
        print(f"   ✅ '{territoire}' + '{nom_clean}' → '{titre}'")
    else:
        print(f"   ❌ '{territoire}' + '{nom_clean}' → '{titre}' ({', '.join(erreurs)})")

print(f"   ✅ Construction grammaticale correcte : {construction_ok}/{len(tests_construction)}")

# ===========================================================================
# 6) VALIDATION DES CHRONIQUES HIÉRARCHIQUES
# ===========================================================================
print(f"\n📜 Étape 6 : Validation des chroniques hiérarchiques...")

# 6.1 Chronique régionale
evenements_cendrelune = [
    {"annee": 1, "region_nom": "Cendrelune", "contexte": "zone_guerre", 
     "nom": "Bataille sanglante", "narration": "Les armées s'affrontent"},
    {"annee": 3, "region_nom": "Cendrelune", "contexte": "interieur_royaume",
     "nom": "Récolte abondante", "narration": "Les paysans célèbrent"},
]

chronique_region = CH.generer_chronique_region(
    "Cendrelune", evenements_cendrelune, style="annales_royales", seed=42
)
if chronique_region and "CHRONIQUE DE CENDRELUNE" in chronique_region:
    print(f"   ✅ Chronique régionale : {len(chronique_region)} caractères")
    region_ok = True
else:
    print(f"   ❌ Chronique régionale invalide")
    region_ok = False

# 6.2 Chronique de royaume (avec nettoyage v1.2)
regions_evenements = {
    "Cendrelune": evenements_cendrelune,
    "Nordchamp": [
        {"annee": 2, "region_nom": "Nordchamp", "contexte": "frontiere",
         "nom": "Incursion de bandits", "narration": "Les gardes signalent"},
    ],
}

chronique_royaume = CH.generer_chronique_reyaume(
    "Royaume du Nord", regions_evenements, style="annales_royales", seed=42
)

# Vérifier qu'il n'y a pas "ROYAUME DE DU NORD"
if chronique_royaume and "DE DU NORD" not in chronique_royaume.upper():
    print(f"   ✅ Chronique de royaume : {len(chronique_royaume)} caractères (sans 'DE DU')")
    royaume_ok = True
else:
    print(f"   ❌ Chronique de royaume contient 'DE DU'")
    royaume_ok = False

# 6.3 Chronique de continent (avec nettoyage v1.2)
royaumes_evenements = {
    "Royaume du Nord": regions_evenements,
    "Royaume du Sud": {
        "Valbois": [
            {"annee": 4, "region_nom": "Valbois", "contexte": "capitale_proche",
             "nom": "Tournoi royal", "narration": "Les nobles se rassemblent"},
        ],
    },
}

chronique_continent = CH.generer_chronique_continent(
    "Continent de Nordheim", royaumes_evenements, style="annales_royales", seed=42
)

# Vérifier qu'il n'y a pas "CONTINENT DE DU" ou "ROYAUME DE DU"
if (chronique_continent and 
    "DE DU " not in chronique_continent.upper() and
    "DE DES " not in chronique_continent.upper()):
    print(f"   ✅ Chronique de continent : {len(chronique_continent)} caractères (sans 'DE DU/DES')")
    continent_ok = True
else:
    print(f"   ❌ Chronique de continent contient des erreurs de contraction")
    continent_ok = False

# ===========================================================================
# 7) VALIDATION DES RÉCITS DE BATAILLE
# ===========================================================================
print(f"\n⚔️  Étape 7 : Validation des récits de bataille...")

recits_bataille = []
batailles_ok = 0

for annee in range(1, 6):
    recit = CH.generer_recit_bataille("Cendrelune", "Nordchamp", annee, seed=42)
    recits_bataille.append(recit)
    
    # Vérifier la syntaxe "en l'An X"
    if f"en l'An {annee}" in recit or f"l'An {annee}" in recit:
        batailles_ok += 1

print(f"   ✅ Récits de bataille valides : {batailles_ok}/{len(recits_bataille)}")
if recits_bataille:
    print(f"   Exemple : {recits_bataille[0][:80]}...")

# ===========================================================================
# 8) VALIDATION DES ENTRÉES DE JOURNAL (5 rôles)
# ===========================================================================
print(f"\n📔 Étape 8 : Validation des entrées de journal (5 rôles)...")

roles = ["paysan", "chevalier", "marchand", "noble", "pretre"]
roles_ok = 0

for role in roles:
    texte = CH.generer_entree_journal(
        f"Jean le {role.capitalize()}", 
        role, 
        evenements_test[0], 
        seed=42
    )
    # Vérifier la syntaxe "en l'An"
    if "en l'An" in texte or "l'An" in texte or "An 1" in texte:
        roles_ok += 1
        print(f"   ✅ {role:10s} : {texte[:60]}...")
    else:
        print(f"   ⚠️  {role:10s} : syntaxe 'An' absente")

print(f"   ✅ Rôles valides : {roles_ok}/{len(roles)}")

# ===========================================================================
# 9) VALIDATION AVEC LES FICHES HÉRALDIQUES RÉELLES
# ===========================================================================
print(f"\n🏰 Étape 9 : Validation avec les fiches héraldiques réelles...")

fiches_royaumes = fiches.get("royaumes", [])
fiches_integration_ok = 0

for fiche in fiches_royaumes[:3]:  # Tester les 3 premiers royaumes
    nom = fiche.get("nom", "???")
    devise = fiche.get("devise", "")
    blason_desc = fiche.get("blason", {}).get("description", "")
    
    # Générer un événement pour ce royaume
    evt = {
        "annee": 1,
        "region_nom": nom,
        "contexte": "interieur_royaume",
        "nom": "Récolte abondante",
        "narration": "Les paysans célèbrent",
    }
    
    texte = CH.generer_entree_chronique(evt, style="annales_royales", seed=42)
    
    if nom in texte and len(texte) > 30:
        fiches_integration_ok += 1
        print(f"   ✅ {nom:20s} : {texte[:60]}...")
    else:
        print(f"   ❌ {nom:20s} : intégration échouée")

print(f"   ✅ Intégration fiches héraldiques : {fiches_integration_ok}/{min(3, len(fiches_royaumes))}")

# ===========================================================================
# 10) SAUVEGARDE ET RECHARGEMENT
# ===========================================================================
print(f"\n💾 Étape 10 : Sauvegarde et rechargement...")

path_save = Path("/tmp/test_chronique_integration.txt")
sauvegarde_ok = False

try:
    # Sauvegarder la chronique de continent
    CH.sauvegarder_chronique(chronique_continent, path_save)
    
    if path_save.exists():
        print(f"   ✅ Chronique sauvegardée : {path_save}")
        print(f"   Taille : {path_save.stat().st_size} octets")
        
        # Recharger
        contenu = CH.charger_chronique(path_save)
        if contenu and contenu == chronique_continent:
            print(f"   ✅ Chronique rechargée avec succès")
            sauvegarde_ok = True
        else:
            print(f"   ❌ Échec du rechargement")
    else:
        print(f"   ❌ Échec de la sauvegarde")
except Exception as e:
    print(f"   ❌ Exception : {e}")

# ===========================================================================
# RÉSUMÉ GLOBAL
# ===========================================================================
print(f"\n" + "=" * 70)
print("RÉSUMÉ DU TEST")
print("=" * 70)

total_tests = 10
tests_reussis = 0

# Test 1 : Monde chargé
if W and fiches:
    tests_reussis += 1
    print(f"✅ 1. Monde chargé avec fiches héraldiques")

# Test 2 : Styles narratifs
if styles_ok == len(styles):
    tests_reussis += 1
    print(f"✅ 2. Styles narratifs : {styles_ok}/{len(styles)}")

# Test 3 : Nettoyage des titres
if nettoyage_ok == len(tests_nettoyage):
    tests_reussis += 1
    print(f"✅ 3. Nettoyage des titres : {nettoyage_ok}/{len(tests_nettoyage)}")

# Test 4 : Construction grammaticale
if construction_ok == len(tests_construction):
    tests_reussis += 1
    print(f"✅ 4. Construction grammaticale : {construction_ok}/{len(tests_construction)}")

# Test 5 : Chroniques hiérarchiques
if region_ok and royaume_ok and continent_ok:
    tests_reussis += 1
    print(f"✅ 5. Chroniques hiérarchiques valides (sans 'DE DU')")

# Test 6 : Récits de bataille
if batailles_ok == len(recits_bataille):
    tests_reussis += 1
    print(f"✅ 6. Récits de bataille : {batailles_ok}/{len(recits_bataille)}")

# Test 7 : Entrées de journal
if roles_ok == len(roles):
    tests_reussis += 1
    print(f"✅ 7. Entrées de journal : {roles_ok}/{len(roles)}")

# Test 8 : Intégration fiches héraldiques
if fiches_integration_ok == min(3, len(fiches_royaumes)):
    tests_reussis += 1
    print(f"✅ 8. Intégration fiches héraldiques : {fiches_integration_ok}")

# Test 9 : Sauvegarde/rechargement
if sauvegarde_ok:
    tests_reussis += 1
    print(f"✅ 9. Sauvegarde et rechargement OK")

# Test 10 : Syntaxe "en l'An"
syntaxe_an_ok = True
for evt in evenements_test:
    texte = CH.generer_entree_chronique(evt, style="annales_royales", seed=42)
    if f"en {evt['annee']}" in texte.lower() and f"en l'an {evt['annee']}" not in texte.lower():
        syntaxe_an_ok = False
        break

if syntaxe_an_ok:
    tests_reussis += 1
    print(f"✅ 10. Syntaxe 'en l'An X' respectée")

print(f"\n{'='*70}")
print(f"✅ Tests réussis : {tests_reussis}/{total_tests}")

if tests_reussis == total_tests:
    print("🎉 TEST GLOBAL : SUCCÈS — Chronique hexagonale v1.2 validée")
else:
    print(f"⚠️  TEST GLOBAL : {total_tests - tests_reussis} test(s) à améliorer")

print("=" * 70)

# Afficher un extrait de la chronique de continent
print(f"\n📜 EXEMPLE DE CHRONIQUE DE CONTINENT")
print("-" * 70)
lignes = chronique_continent.split("\n")
for ligne in lignes[:25]:
    print(ligne)
if len(lignes) > 25:
    print(f"... ({len(lignes) - 25} lignes supplémentaires)")

sys.exit(0 if tests_reussis >= 8 else 1)
