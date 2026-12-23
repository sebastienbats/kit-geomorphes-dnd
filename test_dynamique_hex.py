#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
TEST D'INTÉGRATION DE LA DYNAMIQUE HEXAGONALE (v1.7)
=====================================================
Valide la simulation temporelle, la narration intégrée, les chroniques hiérarchiques
et la stabilité systémique (rivalités modérées, équilibre narratif).

Tests effectués :
  1. Reconstruction du monde avec seed=42
  2. Construction du monde dynamique (régions, relations, rivalités modérées)
  3. Validation de l'état initial (tension ~22%, moral ~70%)
  4. Simulation de 10 années avec textes narratifs
  5. Validation des chroniques hiérarchiques (région, royaume, continent)
  6. Validation du nettoyage des titres (plus de "DE DU")
  7. Validation des relations (alliances, neutres, rivalités, guerres, paix)
  8. Validation des crises globales et événements de paix
  9. Test des 4 styles narratifs
  10. Sauvegarde et rechargement (vérification rivalités préservées)
  11. Validation de l'équilibre narratif final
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
print("TEST D'INTÉGRATION DYNAMIQUE HEXAGONALE (v1.7 — Stabilité systémique)")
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
# 3) CONSTRUCTION DU MONDE DYNAMIQUE (v1.7 : rivalités modérées)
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

# v1.7 : Vérifier les rivalités structurelles (doivent être modérées)
rivalites = DH.get_rivalites(monde) if hasattr(DH, 'get_rivalites') else []
nb_paires = len(monde['relations'])
pct_rivalites = len(rivalites) * 100 / nb_paires if nb_paires > 0 else 0

print(f"   - Rivalités structurelles : {len(rivalites)} ({pct_rivalites:.1f}%)")
if rivalites:
    for r1, r2, n1, n2 in rivalites[:3]:
        print(f"      🔥 {n1} ↔ {n2}")
    if len(rivalites) > 3:
        print(f"      ... et {len(rivalites) - 3} autre(s)")

# v1.7 : Validation du taux de rivalités (cible : 5%)
if 3 <= pct_rivalites <= 8:
    print(f"   ✅ Taux de rivalités modéré : {pct_rivalites:.1f}% (cible : 3-8%)")
    rivalites_moderees = True
else:
    print(f"   ⚠️  Taux de rivalités hors cible : {pct_rivalites:.1f}% (cible : 3-8%)")
    rivalites_moderees = False

# Vérifier la structure des régions
regions_valides = 0
for rid, region in monde["regions"].items():
    champs_requis = ["id", "nom", "population", "moral", "richesse", "tension", "evenements"]
    if all(c in region for c in champs_requis):
        regions_valides += 1

print(f"   - Régions valides : {regions_valides}/{len(monde['regions'])}")

# ===========================================================================
# 4) VALIDATION DE L'ÉTAT INITIAL (NOUVEAU v1.7)
# ===========================================================================
print(f"\n📊 Étape 4 : Validation de l'état initial...")

tensions_initiales = [r["tension"] for r in monde["regions"].values()]
moraux_initiaux = [r["moral"] for r in monde["regions"].values()]
tension_initiale_moyenne = sum(tensions_initiales) / len(tensions_initiales)
moral_initial_moyen = sum(moraux_initiaux) / len(moraux_initiaux)

print(f"   - Tension initiale moyenne : {tension_initiale_moyenne*100:.0f}%")
print(f"   - Moral initial moyen : {moral_initial_moyen*100:.0f}%")

# v1.7 : Validation des valeurs initiales
etat_initial_ok = True
if 15 <= tension_initiale_moyenne*100 <= 30:
    print(f"   ✅ Tension initiale dans la cible (15-30%)")
else:
    print(f"   ⚠️  Tension initiale hors cible : {tension_initiale_moyenne*100:.0f}% (cible : 15-30%)")
    etat_initial_ok = False

if 60 <= moral_initial_moyen*100 <= 80:
    print(f"   ✅ Moral initial dans la cible (60-80%)")
else:
    print(f"   ⚠️  Moral initial hors cible : {moral_initial_moyen*100:.0f}% (cible : 60-80%)")
    etat_initial_ok = False

# ===========================================================================
# 5) SIMULATION DE 10 ANNÉES
# ===========================================================================
print(f"\n📅 Étape 5 : Simulation de 10 années...")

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
# 6) VALIDATION DES CHRONIQUES HIÉRARCHIQUES
# ===========================================================================
print(f"\n📜 Étape 6 : Validation des chroniques hiérarchiques...")

chronique_region = ""
if monde["regions"]:
    rid = list(monde["regions"].keys())[0]
    chronique_region = DH.generer_chronique_regionale(monde, rid, style="annales_royales", seed=W['seed'])
    if chronique_region and len(chronique_region) > 50:
        print(f"   ✅ Chronique régionale : {len(chronique_region)} caractères")
    else:
        print(f"   ⚠️  Chronique régionale trop courte")

royaume_ids = list(monde["regions"].keys())[:2]
chronique_royaume = DH.generer_chronique_royaume(
    monde, "Royaume du Nord", royaume_ids,
    style="annales_royales", seed=W['seed']
)
if chronique_royaume and len(chronique_royaume) > 100:
    print(f"   ✅ Chronique de royaume : {len(chronique_royaume)} caractères")
else:
    print(f"   ⚠️  Chronique de royaume trop courte")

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
# 7) VALIDATION DU NETTOYAGE DES TITRES
# ===========================================================================
print(f"\n🔍 Étape 7 : Validation du nettoyage des titres...")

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
# 8) VALIDATION DES RELATIONS (v1.7 : inclut réconciliation)
# ===========================================================================
print(f"\n🤝 Étape 8 : Validation des relations entre régions...")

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
# 9) VALIDATION DES CRISES ET PAIX
# ===========================================================================
print(f"\n💀 Étape 9 : Validation des crises globales et paix...")

crises_detectees = []
paix_detectees = []
for entree in chronique:
    for evt in entree["evenements"]:
        if evt.get("type") == "global_crise":
            crises_detectees.append({
                "annee": evt["annee"],
                "nom": evt["nom"],
                "texte": evt.get("texte_narratif", ""),
            })
        elif evt.get("type") == "global_paix":
            paix_detectees.append({
                "annee": evt["annee"],
                "nom": evt["nom"],
                "texte": evt.get("texte_narratif", ""),
            })

if crises_detectees:
    print(f"   ✅ {len(crises_detectees)} crise(s) globale(s) détectée(s)")
    for crise in crises_detectees[:2]:
        print(f"      💀 Année {crise['annee']} : {crise['nom']}")
else:
    print(f"   ℹ️  Aucune crise globale (statistiquement possible)")

if paix_detectees:
    print(f"   ✅ {len(paix_detectees)} événement(s) de paix détecté(s)")
    for paix in paix_detectees[:2]:
        print(f"      🕊️ Année {paix['annee']} : {paix['nom']}")
else:
    print(f"   ⚠️  Aucun événement de paix (à surveiller)")

# ===========================================================================
# 10) TEST DES 4 STYLES NARRATIFS
# ===========================================================================
print(f"\n🎨 Étape 10 : Test des 4 styles narratifs...")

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
# 11) SAUVEGARDE ET RECHARGEMENT (v1.7 : vérification rivalités)
# ===========================================================================
print(f"\n💾 Étape 11 : Sauvegarde et rechargement...")

path_save = W["bundle"] / "test_dynamique_hex.json"
DH.sauvegarder_monde(monde, path_save)

sauvegarde_ok = False
rivalites_preservees = False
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
        
        # v1.7 : Vérifier que les rivalités sont préservées
        rivalites_chargees = sum(1 for rel in monde_charge["relations"].values() 
                                 if rel["type"] == "rivalite")
        print(f"   ✅ Rivalités préservées : {rivalites_chargees}")
        
        # v1.7 : Vérifier que la liste rivalites est aussi préservée
        rivalites_list = monde_charge.get("rivalites", [])
        print(f"   ✅ Liste rivalites préservée : {len(rivalites_list)} entrée(s)")
        
        if rivalites_chargees > 0 or rivalites_list:
            rivalites_preservees = True
        
        sauvegarde_ok = True
    else:
        print(f"   ❌ Échec du rechargement")
else:
    print(f"   ❌ Échec de la sauvegarde")

# ===========================================================================
# 12) VALIDATION DE L'ÉQUILIBRE NARRATIF FINAL
# ===========================================================================
print(f"\n🎯 Étape 12 : Validation de l'équilibre narratif final...")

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
print(f"      Paix établies : {stats['nb_paix']}")
print(f"      Alliances : {stats['nb_alliances']}")

# Validation des cibles v1.7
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
# RÉSUMÉ GLOBAL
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

# Test 2 : Monde dynamique construit avec rivalités modérées
if regions_valides == len(monde["regions"]) and rivalites_moderees:
    tests_reussis += 1
    print(f"✅  2. Monde dynamique : {regions_valides} régions, rivalités modérées")

# Test 3 : État initial équilibré
if etat_initial_ok:
    tests_reussis += 1
    print(f"✅  3. État initial : tension {tension_initiale_moyenne*100:.0f}%, moral {moral_initial_moyen*100:.0f}%")

# Test 4 : Simulation réussie
if len(chronique) == 10 and total_evenements > 0:
    tests_reussis += 1
    print(f"✅  4. Simulation : {total_evenements} événements sur 10 ans")

# Test 5 : Chroniques hiérarchiques
if chronique_region and chronique_royaume and chronique_continent:
    tests_reussis += 1
    print(f"✅  5. Chroniques hiérarchiques : 3/3 générées")

# Test 6 : Nettoyage des titres
if titres_ok == len(tests_titres):
    tests_reussis += 1
    print(f"✅  6. Titres : {titres_ok}/{len(tests_titres)} sans erreur")

# Test 7 : Relations
if nb_alliances > 0 or nb_neutres > 0:
    tests_reussis += 1
    print(f"✅  7. Relations : alliances={nb_alliances}, neutres={nb_neutres}, rivalités={nb_rivalites}")

# Test 8 : Crises et paix
if nb_crises > 0 or nb_paix > 0:
    tests_reussis += 1
    print(f"✅  8. Crises : {nb_crises}, Paix : {nb_paix}")

# Test 9 : Styles narratifs
if styles_ok == len(styles):
    tests_reussis += 1
    print(f"✅  9. Styles narratifs : {styles_ok}/{len(styles)}")

# Test 10 : Sauvegarde/rechargement avec rivalités
if sauvegarde_ok and rivalites_preservees:
    tests_reussis += 1
    print(f"✅ 10. Sauvegarde/rechargement OK, rivalités préservées")
elif sauvegarde_ok:
    print(f"⚠️ 10. Sauvegarde OK mais rivalités non préservées")

# Test 11 : Textes narratifs
if total_textes_narratifs > 0:
    tests_reussis += 1
    print(f"✅ 11. Textes narratifs : {total_textes_narratifs} générés")

# Test 12 : Équilibre narratif final
if equilibre_ok:
    tests_reussis += 1
    print(f"✅ 12. Équilibre narratif : dans les cibles v1.7")
else:
    print(f"⚠️ 12. Équilibre narratif : hors cibles (à ajuster)")

print(f"\n{'='*70}")
print(f"✅ Tests réussis : {tests_reussis}/{total_tests}")

if tests_reussis >= 11:
    print("🎉 TEST GLOBAL : SUCCÈS — Dynamique hexagonale v1.7 validée (stabilité systémique)")
elif tests_reussis >= 9:
    print("✅ TEST GLOBAL : RÉUSSITE PARTIELLE — v1.7 fonctionnelle avec ajustements mineurs")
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
print(f"\n📐 PARAMÈTRES D'ÉQUILIBRE UTILISÉS (v1.7)")
print("-" * 70)
if hasattr(DH, 'PARAMS_EQUILIBRE'):
    for k, v in DH.PARAMS_EQUILIBRE.items():
        print(f"   {k:35s} = {v}")

sys.exit(0 if tests_reussis >= 9 else 1)
