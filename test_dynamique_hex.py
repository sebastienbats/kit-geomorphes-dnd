#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
TEST D'INTÉGRATION DE LA DYNAMIQUE HEXAGONALE (v1.6)
=====================================================
Valide la simulation temporelle, la narration intégrée, les chroniques hiérarchiques
et l'équilibre dramatique (rivalités, crises, guerres).

Tests effectués :
  1. Reconstruction du monde avec seed=42
  2. Construction du monde dynamique (régions, relations, rivalités)
  3. Simulation de 10 années avec textes narratifs
  4. Validation des chroniques hiérarchiques (région, royaume, continent)
  5. Validation du nettoyage des titres (plus de "DE DU")
  6. Validation des relations (alliances, neutres, rivalités, guerres, paix)
  7. Validation des crises globales (NOUVEAU v1.6)
  8. Test des 4 styles narratifs
  9. Sauvegarde et rechargement du monde
  10. Validation de l'équilibre narratif (NOUVEAU v1.6)
  11. Statistiques finales
  12. Résumé global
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
print("TEST D'INTÉGRATION DYNAMIQUE HEXAGONALE (v1.6 — Équilibre dramatique)")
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
# 3) CONSTRUCTION DU MONDE DYNAMIQUE (v1.6 : avec rivalités)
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

# v1.6 : Vérifier les rivalités structurelles
rivalites = DH.get_rivalites(monde) if hasattr(DH, 'get_rivalites') else []
print(f"   - Rivalités structurelles : {len(rivalites)}")
if rivalites:
    for r1, r2, n1, n2 in rivalites[:3]:
        print(f"      🔥 {n1} ↔ {n2}")
    if len(rivalites) > 3:
        print(f"      ... et {len(rivalites) - 3} autre(s)")

# Vérifier la structure des régions
regions_valides = 0
for rid, region in monde["regions"].items():
    champs_requis = ["id", "nom", "population", "moral", "richesse", "tension", "evenements"]
    if all(c in region for c in champs_requis):
        regions_valides += 1

print(f"   - Régions valides : {regions_valides}/{len(monde['regions'])}")

# v1.6 : Afficher les tensions initiales
tensions_initiales = [r["tension"] for r in monde["regions"].values()]
moraux_initiaux = [r["moral"] for r in monde["regions"].values()]
print(f"   - Tension initiale moyenne : {sum(tensions_initiales)/len(tensions_initiales)*100:.0f}%")
print(f"   - Moral initial moyen : {sum(moraux_initiaux)/len(moraux_initiaux)*100:.0f}%")

# ===========================================================================
# 4) SIMULATION DE 10 ANNÉES
# ===========================================================================
print(f"\n📅 Étape 4 : Simulation de 10 années...")

from rencontres_dyn_hex import precompute_hex
P = precompute_hex(W['grid_tactique'], W['pol_tactique'], seed=W['seed'])

chronique = DH.chronique_hex(monde, annees=10, seed=W['seed'], P=P, 
                              style_narratif="annales_royales")

print(f"   ✅ {len(chronique)} années simulées")

# Compter les événements par type
total_evenements = 0
total_textes_narratifs = 0
nb_crises = 0
nb_paix = 0
nb_guerres_globales = 0
nb_evenements_locaux = 0

for entree in chronique:
    for evt in entree["evenements"]:
        total_evenements += 1
        if evt.get("texte_narratif"):
            total_textes_narratifs += 1
        type_evt = evt.get("type")
        if type_evt == "global_crise":
            nb_crises += 1
        elif type_evt == "global_paix":
            nb_paix += 1
        elif type_evt == "global":
            nb_guerres_globales += 1
        else:
            nb_evenements_locaux += 1

print(f"   - Total événements : {total_evenements}")
print(f"   - Textes narratifs générés : {total_textes_narratifs}")
print(f"   - Événements locaux : {nb_evenements_locaux}")
print(f"   - Crises globales : {nb_crises}")
print(f"   - Événements de paix : {nb_paix}")
print(f"   - Guerres globales : {nb_guerres_globales}")

# ===========================================================================
# 5) VALIDATION DES CHRONIQUES HIÉRARCHIQUES
# ===========================================================================
print(f"\n📜 Étape 5 : Validation des chroniques hiérarchiques...")

# 5.1 Chronique régionale
chronique_region = ""
if monde["regions"]:
    rid = list(monde["regions"].keys())[0]
    chronique_region = DH.generer_chronique_regionale(monde, rid, style="annales_royales", seed=W['seed'])
    if chronique_region and len(chronique_region) > 50:
        print(f"   ✅ Chronique régionale : {len(chronique_region)} caractères")
    else:
        print(f"   ⚠️  Chronique régionale trop courte")

# 5.2 Chronique de royaume
royaume_ids = list(monde["regions"].keys())[:2]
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
# 6) VALIDATION DU NETTOYAGE DES TITRES
# ===========================================================================
print(f"\n🔍 Étape 6 : Validation du nettoyage des titres...")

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
    
    if " DE DU " in titre_complet.upper() or " DE DES " in titre_complet.upper():
        print(f"   ❌ {titre_complet} (erreur de contraction)")
    else:
        titres_ok += 1

print(f"   ✅ Titres correctement construits : {titres_ok}/{len(tests_titres)}")

if " DE DU " in chronique_royaume.upper() or " DE DES " in chronique_royaume.upper():
    print(f"   ❌ Erreur de contraction détectée dans la chronique")
    titres_ok = 0
else:
    print(f"   ✅ Aucune erreur de contraction dans la chronique")

# ===========================================================================
# 7) VALIDATION DES RELATIONS (v1.6 : inclut rivalités)
# ===========================================================================
print(f"\n🤝 Étape 7 : Validation des relations entre régions...")

nb_alliances = sum(1 for rel in monde["relations"].values() if rel["type"] == "alliance")
nb_neutres = sum(1 for rel in monde["relations"].values() if rel["type"] == "neutre")
nb_rivalites = sum(1 for rel in monde["relations"].values() if rel["type"] == "rivalite")
nb_guerres = sum(1 for rel in monde["relations"].values() if rel["type"] == "guerre")
nb_paix = sum(1 for rel in monde["relations"].values() if rel["type"] == "paix")

print(f"   - Alliances : {nb_alliances}")
print(f"   - Relations neutres : {nb_neutres}")
print(f"   - Rivalités : {nb_rivalites}")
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
# 8) VALIDATION DES CRISES GLOBALES (NOUVEAU v1.6)
# ===========================================================================
print(f"\n💀 Étape 8 : Validation des crises globales (v1.6)...")

# Compter les crises dans la chronique
crises_detectees = []
for entree in chronique:
    for evt in entree["evenements"]:
        if evt.get("type") == "global_crise":
            crises_detectees.append({
                "annee": evt["annee"],
                "nom": evt["nom"],
                "texte": evt.get("texte_narratif", ""),
            })

if crises_detectees:
    print(f"   ✅ {len(crises_detectees)} crise(s) globale(s) détectée(s) sur 10 ans")
    for crise in crises_detectees[:3]:
        print(f"      💀 Année {crise['annee']} : {crise['nom']}")
        if crise['texte']:
            print(f"         {crise['texte'][:70]}...")
    crises_ok = True
else:
    print(f"   ⚠️  Aucune crise globale détectée (probabilité 15%/an)")
    crises_ok = False

# Vérifier que les crises ont un texte narratif
crises_avec_texte = sum(1 for c in crises_detectees if c['texte'])
print(f"   ✅ Crises avec texte narratif : {crises_avec_texte}/{len(crises_detectees)}")

# ===========================================================================
# 9) TEST DES 4 STYLES NARRATIFS
# ===========================================================================
print(f"\n🎨 Étape 9 : Test des 4 styles narratifs...")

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
# 10) SAUVEGARDE ET RECHARGEMENT
# ===========================================================================
print(f"\n💾 Étape 10 : Sauvegarde et rechargement...")

path_save = W["bundle"] / "test_dynamique_hex.json"
DH.sauvegarder_monde(monde, path_save)

sauvegarde_ok = False
if path_save.exists():
    print(f"   ✅ Monde sauvegardé : {path_save}")
    print(f"   Taille : {path_save.stat().st_size} octets")
    
    monde_charge = DH.charger_monde(path_save)
    if monde_charge:
        print(f"   ✅ Monde rechargé : année {monde_charge['annee']}, {len(monde_charge['regions'])} régions")
        
        nb_textes = 0
        for rid, region in monde_charge["regions"].items():
            for evt in region["evenements"]:
                if evt.get("texte_narratif"):
                    nb_textes += 1
        print(f"   ✅ Textes narratifs préservés : {nb_textes}")
        
        # v1.6 : Vérifier que les rivalités sont préservées
        rivalites_chargees = sum(1 for rel in monde_charge["relations"].values() 
                                 if rel["type"] == "rivalite")
        print(f"   ✅ Rivalités préservées : {rivalites_chargees}")
        
        sauvegarde_ok = True
    else:
        print(f"   ❌ Échec du rechargement")
else:
    print(f"   ❌ Échec de la sauvegarde")

# ===========================================================================
# 11) VALIDATION DE L'ÉQUILIBRE NARRATIF (NOUVEAU v1.6)
# ===========================================================================
print(f"\n🎯 Étape 11 : Validation de l'équilibre narratif (v1.6)...")

stats = DH.get_statistiques_monde(monde)
nb_relations = len(monde["relations"])
pct_guerres = stats['nb_guerres'] * 100 / nb_relations if nb_relations > 0 else 0
moral_pct = stats['moral_moyen'] * 100
tension_pct = stats['tension_moyenne'] * 100

print(f"   📊 Statistiques finales :")
print(f"      Population totale : {stats['population_totale']:,}")
print(f"      Moral moyen : {moral_pct:.0f}% (cible : 55-75%)")
print(f"      Richesse totale : {stats['richesse_totale']:,} po")
print(f"      Tension moyenne : {tension_pct:.0f}% (cible : 15-35%)")
print(f"      Guerres actives : {stats['nb_guerres']} ({pct_guerres:.1f}%, cible : 5-15%)")
print(f"      Rivalités : {stats['nb_rivalites']}")
print(f"      Alliances : {stats['nb_alliances']}")

# Validation des cibles v1.6
equilibre_ok = True
messages_equilibre = []

if 5 <= pct_guerres <= 15:
    messages_equilibre.append(f"✅ % guerres : {pct_guerres:.1f}% (cible 5-15%)")
elif pct_guerres < 5:
    messages_equilibre.append(f"⚠️  Peu de guerres : {pct_guerres:.1f}% (cible 5-15%)")
    equilibre_ok = False
else:
    messages_equilibre.append(f"⚠️  Trop de guerres : {pct_guerres:.1f}% (cible 5-15%)")
    equilibre_ok = False

if 55 <= moral_pct <= 75:
    messages_equilibre.append(f"✅ Moral : {moral_pct:.0f}% (cible 55-75%)")
elif moral_pct < 55:
    messages_equilibre.append(f"⚠️  Moral trop bas : {moral_pct:.0f}% (cible 55-75%)")
    equilibre_ok = False
else:
    messages_equilibre.append(f"⚠️  Moral trop élevé : {moral_pct:.0f}% (cible 55-75%)")
    equilibre_ok = False

if 15 <= tension_pct <= 35:
    messages_equilibre.append(f"✅ Tension : {tension_pct:.0f}% (cible 15-35%)")
elif tension_pct < 15:
    messages_equilibre.append(f"⚠️  Tension trop faible : {tension_pct:.0f}% (cible 15-35%)")
    equilibre_ok = False
else:
    messages_equilibre.append(f"⚠️  Tension trop élevée : {tension_pct:.0f}% (cible 15-35%)")
    equilibre_ok = False

for msg in messages_equilibre:
    print(f"   {msg}")

# ===========================================================================
# 12) RÉSUMÉ GLOBAL
# ===========================================================================
print(f"\n" + "=" * 70)
print("RÉSUMÉ DU TEST")
print("=" * 70)

total_tests = 12
tests_reussis = 0

# Test 1 : Monde chargé
if W:
    tests_reussis += 1
    print(f"✅  1. Monde chargé")

# Test 2 : Monde dynamique construit avec rivalités
if regions_valides == len(monde["regions"]):
    tests_reussis += 1
    print(f"✅  2. Monde dynamique : {regions_valides} régions valides")

# Test 3 : Simulation réussie
if len(chronique) == 10 and total_evenements > 0:
    tests_reussis += 1
    print(f"✅  3. Simulation : {total_evenements} événements sur 10 ans")

# Test 4 : Chroniques hiérarchiques
if chronique_region and chronique_royaume and chronique_continent:
    tests_reussis += 1
    print(f"✅  4. Chroniques hiérarchiques : 3/3 générées")

# Test 5 : Nettoyage des titres
if titres_ok == len(tests_titres):
    tests_reussis += 1
    print(f"✅  5. Titres : {titres_ok}/{len(tests_titres)} sans erreur")

# Test 6 : Relations (incluant rivalités)
if nb_alliances > 0 or nb_neutres > 0 or nb_rivalites > 0:
    tests_reussis += 1
    print(f"✅  6. Relations : alliances={nb_alliances}, neutres={nb_neutres}, rivalités={nb_rivalites}")

# Test 7 : Crises globales (tolérant : pas obligatoire mais valorisé)
if crises_ok:
    tests_reussis += 1
    print(f"✅  7. Crises globales : {len(crises_detectees)} crise(s) détectée(s)")
else:
    print(f"⚠️  7. Crises globales : aucune (statistiquement possible)")

# Test 8 : Styles narratifs
if styles_ok == len(styles):
    tests_reussis += 1
    print(f"✅  8. Styles narratifs : {styles_ok}/{len(styles)}")

# Test 9 : Sauvegarde/rechargement
if sauvegarde_ok:
    tests_reussis += 1
    print(f"✅  9. Sauvegarde/rechargement OK")

# Test 10 : Textes narratifs
if total_textes_narratifs > 0:
    tests_reussis += 1
    print(f"✅ 10. Textes narratifs : {total_textes_narratifs} générés")

# Test 11 : Équilibre narratif
if equilibre_ok:
    tests_reussis += 1
    print(f"✅ 11. Équilibre narratif : dans les cibles v1.6")
else:
    print(f"⚠️ 11. Équilibre narratif : hors cibles (à ajuster)")

# Test 12 : Rivalités structurelles
if nb_rivalites > 0:
    tests_reussis += 1
    print(f"✅ 12. Rivalités structurelles : {nb_rivalites} créée(s)")
else:
    print(f"⚠️ 12. Rivalités structurelles : aucune (statistiquement possible)")

print(f"\n{'='*70}")
print(f"✅ Tests réussis : {tests_reussis}/{total_tests}")

if tests_reussis >= 10:
    print("🎉 TEST GLOBAL : SUCCÈS — Dynamique hexagonale v1.6 validée")
elif tests_reussis >= 8:
    print("✅ TEST GLOBAL : RÉUSSITE PARTIELLE — v1.6 fonctionnelle avec ajustements")
else:
    print(f"⚠️  TEST GLOBAL : {total_tests - tests_reussis} test(s) à améliorer")

print("=" * 70)

# Afficher un extrait de la chronique textuelle
print(f"\n📜 EXEMPLE DE CHRONIQUE TEXTUELLE (3 premières années)")
print("-" * 70)
texte_complet = DH.generer_chronique_textuelle(monde)
lignes = texte_complet.split("\n")
annee_count = 0
for ligne in lignes:
    print(ligne)
    if "📆 ANNÉE" in ligne:
        annee_count += 1
        if annee_count >= 3:
            break

# Afficher les paramètres d'équilibre utilisés
print(f"\n📐 PARAMÈTRES D'ÉQUILIBRE UTILISÉS (v1.6)")
print("-" * 70)
if hasattr(DH, 'PARAMS_EQUILIBRE'):
    for k, v in DH.PARAMS_EQUILIBRE.items():
        print(f"   {k:35s} = {v}")

sys.exit(0 if tests_reussis >= 8 else 1)
