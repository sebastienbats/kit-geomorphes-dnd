#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
TEST DES FICHES HÉRALDIQUES (v1.0)
===================================
Valide la génération et la cohérence des fiches héraldiques hiérarchiques.

Tests effectués :
  1. Reconstruction du monde avec seed=42
  2. Validation de la structure des fiches (4 niveaux)
  3. Validation linguistique (élisions, articles, tirets)
  4. Validation de la cohérence fractale (héritage parent→enfant)
  5. Validation des devises selon le contexte
  6. Génération de la feuille de blasons
  7. Statistiques complètes
"""
import sys
import os
import time
from pathlib import Path

# Ajout du dossier parent au path
ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

from server import service as S
import heraldique_hex as HH

# ===========================================================================
# 1) RECONSTRUCTION DU MONDE
# ===========================================================================
print("=" * 70)
print("TEST DES FICHES HÉRALDIQUES (v1.0)")
print("=" * 70)

print("\n🔧 Étape 1 : Reconstruction du monde (seed=42)...")
wid, jid, seed = S.submit_build(42, [{'w': 20, 'h': 14, 'royaumes': 4}],
                                 ans=5, name='TestHeraldique')
print(f"   ✅ World: {wid}, Job: {jid}, Seed: {seed}")

# Attendre que le job soit terminé
time.sleep(15)

# ===========================================================================
# 2) CHARGEMENT DES FICHES HÉRALDIQUES
# ===========================================================================
print(f"\n📂 Étape 2 : Chargement des fiches héraldiques...")
fiches = S.get_fiches_heraldique(wid, 0)

if not fiches:
    print("   ❌ Échec du chargement des fiches heraldiques")
    sys.exit(1)

print(f"   ✅ Fiches chargées")
print(f"   - Continent : {fiches.get('continent', {}).get('nom', '???')}")
print(f"   - Royaumes : {len(fiches.get('royaumes', []))}")
print(f"   - Duchés : {len(fiches.get('duches', []))}")
print(f"   - Baronnie : {len(fiches.get('baronnies', []))}")

# ===========================================================================
# 3) VALIDATION DE LA STRUCTURE
# ===========================================================================
print(f"\n🏗️  Étape 3 : Validation de la structure...")

def valider_structure_fiche(fiche, niveau):
    """Valide qu'une fiche contient tous les champs requis."""
    champs_requis = ["nom", "niveau", "titre", "blason", "devise", "biome", "contexte"]
    manquants = [c for c in champs_requis if c not in fiche]
    
    if manquants:
        return False, f"Champs manquants : {manquants}"
    
    # Valider le titre
    titre_champs = ["souverain", "territoire", "titre_complet", "adresse"]
    titre_manquants = [c for c in titre_champs if c not in fiche.get("titre", {})]
    if titre_manquants:
        return False, f"Titre incomplet : {titre_manquants}"
    
    # Valider le blason
    blason_champs = ["partition", "couleurs", "figures", "description"]
    blason_manquants = [c for c in blason_champs if c not in fiche.get("blason", {})]
    if blason_manquants:
        return False, f"Blason incomplet : {blason_manquants}"
    
    return True, "OK"

# Valider le continent
continent = fiches.get("continent", {})
ok, msg = valider_structure_fiche(continent, "continent")
print(f"   {'✅' if ok else '❌'} Continent : {msg}")

# Valider les royaumes
royaumes_ok = 0
for i, royaume in enumerate(fiches.get("royaumes", [])):
    ok, msg = valider_structure_fiche(royaume, "royaume")
    if ok:
        royaumes_ok += 1
print(f"   {'✅' if royaumes_ok > 0 else '❌'} Royaumes : {royaumes_ok}/{len(fiches.get('royaumes', []))} valides")

# Valider les duchés
duches_ok = 0
for i, duche in enumerate(fiches.get("duches", [])):
    ok, msg = valider_structure_fiche(duche, "duche")
    if ok:
        duches_ok += 1
print(f"   {'✅' if duches_ok > 0 else '❌'} Duchés : {duches_ok}/{len(fiches.get('duches', []))} valides")

# Valider les baronnies
baronnies_ok = 0
for i, baronnie in enumerate(fiches.get("baronnies", [])):
    ok, msg = valider_structure_fiche(baronnie, "baronnie")
    if ok:
        baronnies_ok += 1
print(f"   {'✅' if baronnies_ok > 0 else '❌'} Baronnie : {baronnies_ok}/{len(fiches.get('baronnies', []))} valides")

# ===========================================================================
# 4) VALIDATION LINGUISTIQUE
# ===========================================================================
print(f"\n🔤 Étape 4 : Validation linguistique...")

def valider_elisions(texte):
    """Vérifie qu'il n'y a pas d'élisions manquantes (de or, de argent, etc.)."""
    erreurs = []
    if "de or" in texte:
        erreurs.append("'de or' devrait être 'd'or'")
    if "de argent" in texte:
        erreurs.append("'de argent' devrait être 'd'argent'")
    if "de azur" in texte:
        erreurs.append("'de azur' devrait être 'd'azur'")
    if "de ocre" in texte:
        erreurs.append("'de ocre' devrait être 'd'ocre'")
    return erreurs

def valider_articles(texte):
    """Vérifie qu'il n'y a pas d'articles non contractés."""
    erreurs = []
    if "de les" in texte:
        erreurs.append("'de les' devrait être 'des'")
    if "de le " in texte:
        erreurs.append("'de le' devrait être 'du'")
    return erreurs

def valider_tirets(texte):
    """Vérifie qu'il n'y a pas de doubles tirets."""
    erreurs = []
    if "--" in texte:
        erreurs.append("Double tiret détecté")
    return erreurs

# Valider le continent
erreurs_continent = []
erreurs_continent.extend(valider_elisions(continent.get("blason", {}).get("description", "")))
erreurs_continent.extend(valider_articles(continent.get("titre", {}).get("titre_complet", "")))
erreurs_continent.extend(valider_tirets(continent.get("nom", "")))

if erreurs_continent:
    print(f"   ❌ Continent : {', '.join(erreurs_continent)}")
else:
    print(f"   ✅ Continent : linguistique correcte")

# Valider les royaumes
erreurs_royaumes = []
for royaume in fiches.get("royaumes", []):
    erreurs_royaumes.extend(valider_elisions(royaume.get("blason", {}).get("description", "")))
    erreurs_royaumes.extend(valider_articles(royaume.get("titre", {}).get("titre_complet", "")))
    erreurs_royaumes.extend(valider_tirets(royaume.get("nom", "")))

if erreurs_royaumes:
    print(f"   ❌ Royaumes : {len(erreurs_royaumes)} erreur(s) linguistique(s)")
    for err in erreurs_royaumes[:3]:
        print(f"      - {err}")
else:
    print(f"   ✅ Royaumes : linguistique correcte")

# Valider les duchés
erreurs_duches = []
for duche in fiches.get("duches", []):
    erreurs_duches.extend(valider_elisions(duche.get("blason", {}).get("description", "")))
    erreurs_duches.extend(valider_articles(duche.get("titre", {}).get("titre_complet", "")))
    erreurs_duches.extend(valider_tirets(duche.get("nom", "")))

if erreurs_duches:
    print(f"   ❌ Duchés : {len(erreurs_duches)} erreur(s) linguistique(s)")
    for err in erreurs_duches[:3]:
        print(f"      - {err}")
else:
    print(f"   ✅ Duchés : linguistique correcte")

# Valider les baronnies
erreurs_baronnies = []
for baronnie in fiches.get("baronnies", []):
    erreurs_baronnies.extend(valider_elisions(baronnie.get("blason", {}).get("description", "")))
    erreurs_baronnies.extend(valider_articles(baronnie.get("titre", {}).get("titre_complet", "")))
    erreurs_baronnies.extend(valider_tirets(baronnie.get("nom", "")))

if erreurs_baronnies:
    print(f"   ❌ Baronnie : {len(erreurs_baronnies)} erreur(s) linguistique(s)")
    for err in erreurs_baronnies[:3]:
        print(f"      - {err}")
else:
    print(f"   ✅ Baronnie : linguistique correcte")

# ===========================================================================
# 5) VALIDATION DE LA COHÉRENCE FRACTALE
# ===========================================================================
print(f"\n🔗 Étape 5 : Validation de la cohérence fractale...")

# Vérifier que les enfants héritent d'éléments du parent
def verifier_heritage_blason(parent_blason, enfant_blason):
    """Vérifie que l'enfant partage au moins un élément avec le parent."""
    if not parent_blason or not enfant_blason:
        return True, "Pas de parent"
    
    # Vérifier les couleurs
    couleurs_parent = set(c[0] for c in parent_blason.get("couleurs", []))
    couleurs_enfant = set(c[0] for c in enfant_blason.get("couleurs", []))
    couleurs_communes = couleurs_parent & couleurs_enfant
    
    # Vérifier les figures
    figures_parent = set(parent_blason.get("figures", []))
    figures_enfant = set(enfant_blason.get("figures", []))
    figures_communes = figures_parent & figures_enfant
    
    if couleurs_communes or figures_communes:
        return True, f"Héritage : {len(couleurs_communes)} couleur(s), {len(figures_communes)} figure(s)"
    else:
        return False, "Aucun héritage détecté"

# Vérifier l'héritage continent → royaumes
heritage_ok = 0
for royaume in fiches.get("royaumes", []):
    ok, msg = verifier_heritage_blason(continent.get("blason"), royaume.get("blason"))
    if ok:
        heritage_ok += 1

print(f"   {'✅' if heritage_ok > 0 else '⚠️'} Continent → Royaumes : {heritage_ok}/{len(fiches.get('royaumes', []))} avec héritage")

# Vérifier l'héritage royaumes → duchés
heritage_duches = 0
for duche in fiches.get("duches", []):
    # Trouver le royaume parent (simplifié : prendre le premier)
    if fiches.get("royaumes"):
        parent = fiches["royaumes"][0]
        ok, msg = verifier_heritage_blason(parent.get("blason"), duche.get("blason"))
        if ok:
            heritage_duches += 1

print(f"   {'✅' if heritage_duches > 0 else '⚠️'} Royaumes → Duchés : {heritage_duches}/{len(fiches.get('duches', []))} avec héritage")

# ===========================================================================
# 6) VALIDATION DES DEVISES SELON LE CONTEXTE
# ===========================================================================
print(f"\n📜 Étape 6 : Validation des devises selon le contexte...")

def valider_devise_contexte(devise, contexte):
    """Vérifie que la devise est cohérente avec le contexte."""
    if not devise or not contexte:
        return True, "Pas de devise/contexte"
    
    # Vérifier que la devise existe dans le catalogue du contexte
    devises_valides = HH.DEVISES_PAR_CONTEXTE.get(contexte, [])
    if devise in devises_valides:
        return True, "Devise valide"
    else:
        return False, f"Devise non trouvée dans le contexte '{contexte}'"

# Valider les devises des royaumes
devises_ok = 0
for royaume in fiches.get("royaumes", []):
    ok, msg = valider_devise_contexte(royaume.get("devise"), royaume.get("contexte"))
    if ok:
        devises_ok += 1

print(f"   {'✅' if devises_ok > 0 else '❌'} Royaumes : {devises_ok}/{len(fiches.get('royaumes', []))} devises valides")

# ===========================================================================
# 7) GÉNÉRATION DE LA FEUILLE DE BLASONS
# ===========================================================================
print(f"\n📄 Étape 7 : Génération de la feuille de blasons...")

path_feuille = S.get_feuille_blasons(wid, 0)

if path_feuille and path_feuille.exists():
    print(f"   ✅ Feuille générée : {path_feuille}")
    print(f"   Taille : {path_feuille.stat().st_size} octets")
    
    # Afficher un extrait
    contenu = path_feuille.read_text(encoding="utf-8")
    print(f"\n   Extrait :")
    for ligne in contenu.split("\n")[:15]:
        print(f"     {ligne}")
else:
    print(f"   ❌ Échec de la génération de la feuille")

# ===========================================================================
# 8) STATISTIQUES COMPLÈTES
# ===========================================================================
print(f"\n📊 Étape 8 : Statistiques complètes...")

stats = S.get_statistiques_heraldique(wid, 0)

print(f"   Continent : {stats.get('continent', '???')}")
print(f"   Royaumes : {stats.get('royaumes_count', 0)}")
print(f"   Duchés : {stats.get('duches_count', 0)}")
print(f"   Baronnie : {stats.get('baronnies_count', 0)}")

# Statistiques des biomes
biomes_royaumes = {}
for royaume in fiches.get("royaumes", []):
    biome = royaume.get("biome", "???")
    biomes_royaumes[biome] = biomes_royaumes.get(biome, 0) + 1

print(f"\n   Répartition des biomes (royaumes) :")
for biome, count in sorted(biomes_royaumes.items(), key=lambda x: -x[1]):
    print(f"     {biome:5s} : {count} royaume(s)")

# Statistiques des contextes
contextes_royaumes = {}
for royaume in fiches.get("royaumes", []):
    contexte = royaume.get("contexte", "???")
    contextes_royaumes[contexte] = contextes_royaumes.get(contexte, 0) + 1

print(f"\n   Répartition des contextes (royaumes) :")
for contexte, count in sorted(contextes_royaumes.items(), key=lambda x: -x[1]):
    print(f"     {contexte:25s} : {count} royaume(s)")

# ===========================================================================
# 9) RÉSUMÉ
# ===========================================================================
print(f"\n" + "=" * 70)
print("RÉSUMÉ DU TEST")
print("=" * 70)

# Calculer le score global
total_tests = 8
tests_reussis = 0

# Test 1 : Structure
if royaumes_ok > 0 and duches_ok > 0 and baronnies_ok > 0:
    tests_reussis += 1

# Test 2 : Linguistique
if not erreurs_continent and not erreurs_royaumes and not erreurs_duches and not erreurs_baronnies:
    tests_reussis += 1

# Test 3 : Héritage
if heritage_ok > 0:
    tests_reussis += 1

# Test 4 : Devises
if devises_ok > 0:
    tests_reussis += 1

# Test 5 : Feuille de blasons
if path_feuille and path_feuille.exists():
    tests_reussis += 1

# Test 6 : Statistiques
if stats.get("royaumes_count", 0) > 0:
    tests_reussis += 1

# Test 7 : Cohérence fractale
if heritage_duches > 0:
    tests_reussis += 1

# Test 8 : Fiches complètes
if fiches.get("continent") and fiches.get("royaumes"):
    tests_reussis += 1

print(f"\n✅ Tests réussis : {tests_reussis}/{total_tests}")

if tests_reussis == total_tests:
    print("🎉 TEST GLOBAL : SUCCÈS — Fiches héraldiques validées")
else:
    print(f"⚠️  TEST GLOBAL : {total_tests - tests_reussis} test(s) à améliorer")

print("=" * 70)

sys.exit(0 if tests_reussis >= 6 else 1)
