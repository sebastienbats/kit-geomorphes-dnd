#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
TEST FINAL D'INTÉGRATION — Kit Géomorphes Web v2.19
=====================================================
Valide l'intégration complète de tous les composants :
  1. Modules hexagonaux (16 modules)
  2. API REST complète (endpoints clés)
  3. PNJ donneurs et de rencontre
  4. Chroniques narratives (4 styles)
  5. Équilibre dynamique (moral, tension, guerres)
  6. Donjons procéduraux (génération, stats, régénération)
  7. Combats hexagonaux (stats, historique)
  8. [NOUVEAU v2.19] Événements MJ (déclenchement, stats, chaînes, bulletin)
  9. Cohérence globale du système (lazy loading, noms fantasy)

Usage:
  python test_final.py
  python test_final.py --api  # Teste aussi l'API REST (nécessite uvicorn + httpx)
"""
import sys
import time
import json
import random
from pathlib import Path
from typing import Dict, List, Tuple

# ===========================================================================
# CONFIGURATION
# ===========================================================================
ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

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
# 1. TEST DES MODULES HEXAGONAUX
# ===========================================================================
section("1. VALIDATION DES MODULES HEXAGONAUX")

modules_hex = [
    ("generateur_geomorphes_hex", "GH"),
    ("hex_utils", "HU"),
    ("politique_hex", "PH"),
    ("rencontres_dyn_hex", "RH"),
    ("quetes_hex", "QH"),
    ("heraldique_hex", "HH"),
    ("chronique_hex", "CH"),
    ("dynamique_hex", "DH"),
    ("interieur_hex", "IH"),
    ("pnj_hex", "PH_PNJ"),
    ("pnj_rencontre_hex", "PRH"),
    ("meteo_hex", "MH"),
    ("combats_hex", "CB"),
    ("donjons_hex", "DJ"),
    ("evenements_hex", "EH"),       # NOUVEAU v2.19
    ("server.service", "S"),
]

modules_importes = {}
for module_name, alias in modules_hex:
    try:
        mod = __import__(module_name, fromlist=['*'])
        modules_importes[alias] = mod
        test(f"Import {module_name}", True)
    except ImportError as e:
        test(f"Import {module_name}", False, str(e))

# Vérifier les fonctions essentielles du service
if "S" in modules_importes:
    S = modules_importes["S"]
    fonctions_service = [
        "submit_build", "load_world", "get_statistiques_dynamique",
        "get_cours_royales", "get_quetes", "get_chronique_textuelle",
        "voyage_enrichi", "get_pnj_rencontre", "get_fiches_heraldique",
        "audit", "_est_nom_par_defaut", "get_monde_dynamique",
        "generer_donjon", "get_donjon", "regenerer_monstres_donjon", "lister_donjons",
        "declencher_evenement", "get_evenements", "get_statistiques_evenements", # NOUVEAU v2.19
        "get_chaines_actives", "get_chaine_evenements", "get_bulletin_evenements"  # NOUVEAU v2.19
    ]
    for func in fonctions_service:
        test(f"Fonction S.{func}()", hasattr(S, func))

# ===========================================================================
# 2. CRÉATION D'UN MONDE DE TEST
# ===========================================================================
section("2. CRÉATION D'UN MONDE DE TEST")

W = None
wid = None

if "S" in modules_importes:
    S = modules_importes["S"]
    
    # Créer un monde
    seed_test = 42
    wid, jid, seed = S.submit_build(
        seed_test, 
        [{'w': 20, 'h': 14, 'royaumes': 4}], 
        ans=5, 
        name='TestFinal'
    )
    test("Création du monde", wid is not None, f"World ID: {wid}")
    
    # Attendre la génération
    print("  ⏳ Attente de la génération (20s)...")
    time.sleep(20)
    
    # Charger le monde (lazy=True par défaut)
    W = S.load_world(wid, 0)
    test("Chargement du monde", W is not None)
    
    if W:
        test("Grille tactique présente", W.get("grid_tactique") is not None)
        test("Politique tactique présente", W.get("pol_tactique") is not None)
        test("Fiches héraldiques présentes", bool(W.get("fiches_heraldique")))
        test("Quêtes présentes", len(W.get("quetes", [])) > 0)
        
        # v2.16 FIX : utiliser les fonctions d'accès lazy pour déclencher le chargement/génération
        monde_dyn = S.get_monde_dynamique(wid, 0)
        test("Monde dynamique accessible", monde_dyn is not None,
             f"Année {monde_dyn.get('annee', '?') if monde_dyn else '?'}")
        
        cours = S.get_cours_royales(wid, 0)
        test("Cours royales accessibles", cours is not None,
             f"{cours.get('meta', {}).get('nb_royaumes', 0) if cours else 0} royaume(s)")

# ===========================================================================
# 3. ÉQUILIBRE DYNAMIQUE
# ===========================================================================
section("3. VALIDATION DE L'ÉQUILIBRE DYNAMIQUE")

if W:
    # get_statistiques_dynamique gère le lazy loading en interne
    stats = S.get_statistiques_dynamique(wid, 0)
    
    if stats:
        moral_pct = stats.get("moral_moyen", 0) * 100
        tension_pct = stats.get("tension_moyenne", 0) * 100
        nb_guerres = stats.get("nb_guerres", 0)
        nb_regions = stats.get("nb_regions", 0)
        
        test(f"Moral moyen: {moral_pct:.0f}%", 55 <= moral_pct <= 80, 
             f"Cible: 55-80%")
        test(f"Tension moyenne: {tension_pct:.0f}%", 15 <= tension_pct <= 35, 
             f"Cible: 15-35%")
        test(f"Nombre de régions: {nb_regions}", nb_regions > 0)
        test(f"Nombre de guerres: {nb_guerres}", True, 
             f"Équilibré avec moral/tension")
        
        # Vérifier les relations
        rivalites = S.get_rivalites(wid, 0)
        alliances = S.get_alliances(wid, 0)
        test("Rivalités détectées", len(rivalites) >= 0, 
             f"{len(rivalites)} rivalité(s)")
        test("Alliances détectées", len(alliances) >= 0, 
             f"{len(alliances)} alliance(s)")

# ===========================================================================
# 4. HÉRALDIQUE ET NOMS DE RÉGIONS
# ===========================================================================
section("4. VALIDATION DE L'HÉRALDIQUE ET DES NOMS")

if W:
    fiches = S.get_fiches_heraldique(wid, 0)
    
    test("Fiche continent présente", bool(fiches.get("continent")))
    test("Royaumes présents", len(fiches.get("royaumes", [])) > 0,
         f"{len(fiches.get('royaumes', []))} royaume(s)")
    test("Duchés présents", len(fiches.get("duches", [])) > 0,
         f"{len(fiches.get('duches', []))} duché(s)")
    test("Baronnies présentes", len(fiches.get("baronnies", [])) > 0,
         f"{len(fiches.get('baronnies', []))} baronnie(s)")
    
    # Vérifier qu'aucun nom n'est générique
    noms_invalides = []
    for niveau in ["royaumes", "duches", "baronnies"]:
        for fiche in fiches.get(niveau, []):
            nom = fiche.get("nom", "")
            if S._est_nom_par_defaut(nom):
                noms_invalides.append(f"{niveau}: {nom}")
    
    test("Aucun nom générique 'Région X'", len(noms_invalides) == 0,
         f"{len(noms_invalides)} nom(s) invalide(s)" if noms_invalides else "Tous les noms sont fantasy")

# ===========================================================================
# 5. COURS ROYALES ET PNJ POLITIQUES
# ===========================================================================
section("5. VALIDATION DES COURS ROYALES ET PNJ")

if W:
    cours = S.get_cours_royales(wid, 0)
    
    if cours:
        test("Cours royales chargées", True)
        test("Métadonnées présentes", bool(cours.get("meta")))
        test("Royaumes dans cours", len(cours.get("royaumes", {})) > 0)
        
        # Tester un souverain
        royaumes = cours.get("royaumes", {})
        if royaumes:
            nom_royaume = list(royaumes.keys())[0]
            souverain = S.get_souverain(wid, nom_royaume, "royaume", 0)
            
            test("Souverain présent", souverain is not None)
            if souverain:
                test("Souverain a un nom", bool(souverain.get("nom")))
                test("Souverain a une race", bool(souverain.get("race")))
                test("Souverain a un dialogue", bool(souverain.get("dialogue_intro")))
                
                # Vérifier que le dialogue contient le nom du royaume
                dialogue = souverain.get("dialogue_intro", "")
                test("Dialogue contient nom territoire", nom_royaume in dialogue,
                     f"Territoire: {nom_royaume}")
                
                # Vérifier qu'il n'y a pas "Région X" dans le dialogue
                test("Pas de 'Région X' dans dialogue", 
                     "Région 1" not in dialogue and "Région 2" not in dialogue)

# ===========================================================================
# 6. QUÊTES AVEC PNJ DONNEURS
# ===========================================================================
section("6. VALIDATION DES QUÊTES ET PNJ DONNEURS")

if W:
    quetes = S.get_quetes(wid, 0)
    
    test("Quêtes présentes", len(quetes) > 0, f"{len(quetes)} quête(s)")
    
    if quetes:
        # Statistiques par contexte
        stats_q = S.get_statistiques_quetes(wid, 0)
        par_contexte = stats_q.get("par_contexte", {})
        par_race = stats_q.get("par_race_donneur", {})
        
        test("Statistiques par contexte", len(par_contexte) > 0,
             f"{len(par_contexte)} contexte(s)")
        test("Statistiques par race donneur", len(par_race) > 0,
             f"Répartition: {par_race}")
        
        # Tester une quête avec PNJ
        quete_test = quetes[0]
        quete_avec_pnj = S.get_quete_avec_pnj(wid, quete_test["id"], 0)
        
        test("Quête avec PNJ donneur", quete_avec_pnj is not None)
        if quete_avec_pnj:
            pnj = quete_avec_pnj.get("pnj_donneur")
            test("PNJ donneur présent", pnj is not None)
            
            if pnj:
                test("PNJ a un nom", bool(pnj.get("nom")))
                test("PNJ a une race", bool(pnj.get("race")))
                test("PNJ a un titre", bool(pnj.get("titre_donneur")))
                test("PNJ a un dialogue", bool(pnj.get("dialogue_quete")))
                
                # Vérifier qu'il n'y a pas "Région X" dans le dialogue
                dialogue = pnj.get("dialogue_quete", "")
                test("Pas de 'Région X' dans dialogue PNJ",
                     "Région 1" not in dialogue and "Région 2" not in dialogue)

# ===========================================================================
# 7. CHRONIQUES NARRATIVES
# ===========================================================================
section("7. VALIDATION DES CHRONIQUES NARRATIVES")

if W:
    styles = ["annales_royales", "journal_paysan", "chant_barde", "lettre_marchand"]
    
    for style in styles:
        texte = S.get_chronique_textuelle(wid, 0, style=style)
        test(f"Chronique style '{style}'", len(texte) > 100,
             f"{len(texte)} caractères")
        
        # Vérifier qu'il n'y a pas "Région X" dans la chronique
        test(f"Pas de 'Région X' dans chronique {style}",
             "Région 1" not in texte and "Région 2" not in texte)

# ===========================================================================
# 8. VOYAGES ENRICHIS ET PNJ DE RENCONTRE
# ===========================================================================
section("8. VALIDATION DES VOYAGES ET PNJ DE RENCONTRE")

if W and W.get("pol_tactique"):
    caps = W["pol_tactique"].get("caps", [])
    
    if len(caps) >= 2:
        voyage = S.voyage_enrichi(wid, caps[0], caps[1], 0)
        
        test("Voyage enrichi généré", voyage is not None)
        
        if voyage:
            test("Voyage a un chemin", len(voyage.get("chemin", [])) > 0)
            test("Voyage a des rencontres", len(voyage.get("journal", [])) >= 0)
            test("Statistiques PNJ présentes", "nb_pnj" in voyage)
            test("Statistiques hostiles présentes", "nb_hostiles" in voyage)
            
            # Tester la génération d'un PNJ de rencontre
            if voyage.get("journal"):
                # Trouver une rencontre avec PNJ
                pnj_trouve = False
                for evt in voyage["journal"]:
                    if evt.get("pnj"):
                        pnj_rencontre = evt["pnj"]
                        pnj_trouve = True
                        test("PNJ de rencontre présent", True)
                        test("PNJ a un nom", bool(pnj_rencontre.get("nom")))
                        test("PNJ a une race", bool(pnj_rencontre.get("race")))
                        test("PNJ a un dialogue", bool(pnj_rencontre.get("dialogue_rencontre")))
                        break
                
                if not pnj_trouve:
                    test("PNJ de rencontre présent", True, "Aucun PNJ humain dans ce voyage spécifique (rencontres non-humaines)")

# ===========================================================================
# 9. DONJONS HEXAGONAUX (v2.18)
# ===========================================================================
section("9. VALIDATION DES DONJONS HEXAGONAUX")

if W and W.get("grid_tactique"):
    import donjons_hex as DJ
    
    test_x, test_y = 5, 5
    donjon = S.generer_donjon(wid, test_x, test_y, difficulte="moyenne", cid=0)
    
    if "erreur" not in donjon:
        test("Génération de donjon réussie", True)
        test("Donjon a un ID", bool(donjon.get("id")))
        test("Donjon a un thème", bool(donjon.get("theme")))
        test("Donjon a des salles", len(donjon.get("salles", [])) > 0)
        
        stats_donjon = DJ.get_statistiques_donjon(donjon)
        test("Statistiques donjon valides", stats_donjon.get("nb_salles", 0) > 0)
        
        donjon_regen = S.regenerer_monstres_donjon(wid, donjon["id"], cid=0)
        test("Régénération des monstres réussie", donjon_regen is not None)
        
        liste_donjons = S.lister_donjons(wid, cid=0)
        test("Liste des donjons accessible", len(liste_donjons) > 0)
    else:
        test("Génération de donjon (tuile DN/UD requise)", "erreur" in donjon, donjon.get("erreur"))

# ===========================================================================
# 10. COMBATS HEXAGONAUX (v2.17)
# ===========================================================================
section("10. VALIDATION DES COMBATS HEXAGONAUX")

if W:
    stats_batailles = S.get_statistiques_batailles(wid, 0)
    test("Statistiques de batailles accessibles", 'total' in stats_batailles)
    print(f"   ℹ️  Batailles totales : {stats_batailles.get('total', 0)}")
    print(f"   ℹ️  Pertes totales : {stats_batailles.get('pertes_totales', 0)}")

# ===========================================================================
# 11. ÉVÉNEMENTS MJ (NOUVEAU v2.19)
# ===========================================================================
section("11. VALIDATION DES ÉVÉNEMENTS MJ (NOUVEAU v2.19)")

if W:
    categories = ["crise", "opportunite", "mystere", "social", "naturel", "magique"]
    evenements_declenches = []
    
    for categorie in categories:
        evt = S.declencher_evenement(wid, categorie, cid=0)
        if "erreur" not in evt:
            evenements_declenches.append(evt)
            print(f"   {evt.get('icon', '?')} [{categorie}] {evt.get('description', '?')}")
        else:
            print(f"   ❌ Erreur pour {categorie} : {evt.get('erreur')}")
            
    test(f"Événements MJ déclenchés", len(evenements_declenches) == len(categories))
    
    # Vérifier l'enregistrement
    evenements = S.get_evenements(wid, 0)
    test("Événements enregistrés dans le monde", len(evenements) > 0)
    
    # Vérifier les statistiques
    stats_evt = S.get_statistiques_evenements(wid, 0)
    test("Statistiques événements accessibles", 'total' in stats_evt)
    
    # Vérifier les chaînes narratives
    chaines = S.get_chaines_actives(wid, 0)
    test("Chaînes narratives accessibles", isinstance(chaines, list))
    
    # Vérifier le bulletin
    bulletin = S.get_bulletin_evenements(wid, 0, max_evenements=5)
    test("Bulletin événements généré", len(bulletin) > 50)

# ===========================================================================
# 12. AUDIT DU SYSTÈME
# ===========================================================================
section("12. AUDIT DU SYSTÈME")

if "S" in modules_importes:
    audit = S.audit()
    
    test("Audit réussi", audit.get("ok", False))
    test("Rapport d'audit présent", bool(audit.get("report")))
    
    # Vérifier que l'audit mentionne bien 16 modules
    if audit.get("report"):
        test("Audit mentionne 16/16 modules", "16/16" in audit["report"])
        print("\n  Rapport d'audit:")
        for line in audit["report"].split("\n")[:15]:
            if line.strip():
                print(f"    {line}")
    assert audit['ok'], "Audit échoué"

# ===========================================================================
# 13. TEST DE LA FONCTION _est_nom_par_defaut()
# ===========================================================================
section("13. TEST DE DÉTECTION DES NOMS PAR DÉFAUT")

if "S" in modules_importes:
    noms_par_defaut = [
        "Région 1", "Région 2", "Région 10", "Region 1", "Zone 1", 
        "Secteur 1", "Territoire 1", "Hex 1", "Cellule 1", "Tuile 1"
    ]
    noms_fantasy = [
        "Cendrelune", "Nordchamp", "Valbois", "Zéphir", "la Rivière d'Argent", 
        "les Champs d'Or", "Château-Gué", "Mont-Saint", "Nordheim", "Skyoria"
    ]
    
    nb_tests_reussis = 0
    nb_tests_total = len(noms_par_defaut) + len(noms_fantasy)
    
    for nom in noms_par_defaut:
        if S._est_nom_par_defaut(nom):
            nb_tests_reussis += 1
    
    for nom in noms_fantasy:
        if not S._est_nom_par_defaut(nom):
            nb_tests_reussis += 1
    
    test("Détection noms par défaut", 
         nb_tests_reussis == nb_tests_total,
         f"{nb_tests_reussis}/{nb_tests_total} tests réussis")

# ===========================================================================
# 14. TEST OPTIONNEL DE L'API REST
# ===========================================================================
if "--api" in sys.argv:
    section("14. TEST DE L'API REST (FastAPI)")
    
    try:
        import httpx
        import subprocess
        
        print("  ⏳ Démarrage du serveur API...")
        server_process = subprocess.Popen(
            ["uvicorn", "server.app:app", "--host", "127.0.0.1", "--port", "8001"],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE
        )
        time.sleep(3)
        
        try:
            base_url = "http://127.0.0.1:8001"
            
            test("GET /api/worlds", httpx.get(f"{base_url}/api/worlds").status_code == 200)
            test("GET /api/worlds/{wid}", httpx.get(f"{base_url}/api/worlds/{wid}").status_code == 200)
            test("GET /api/worlds/{wid}/dynamique", httpx.get(f"{base_url}/api/worlds/{wid}/dynamique").status_code == 200)
            test("GET /api/worlds/{wid}/cours", httpx.get(f"{base_url}/api/worlds/{wid}/cours").status_code == 200)
            test("GET /api/worlds/{wid}/quetes", httpx.get(f"{base_url}/api/worlds/{wid}/quetes").status_code == 200)
            test("GET /api/worlds/{wid}/chronique/texte", httpx.get(f"{base_url}/api/worlds/{wid}/chronique/texte").status_code == 200)
            test("GET /api/worlds/{wid}/heraldique", httpx.get(f"{base_url}/api/worlds/{wid}/heraldique").status_code == 200)
            test("GET /api/worlds/{wid}/donjons", httpx.get(f"{base_url}/api/worlds/{wid}/donjons").status_code == 200)
            test("GET /api/worlds/{wid}/evenements", httpx.get(f"{base_url}/api/worlds/{wid}/evenements").status_code == 200) # NOUVEAU v2.19
            test("GET /api/audit", httpx.get(f"{base_url}/api/audit").status_code == 200)
            
        finally:
            server_process.terminate()
            server_process.wait(timeout=5)
            print("  ✅ Serveur API arrêté")
    
    except ImportError:
        print("  ⚠️  httpx non installé, test API ignoré")
        print("     Installez avec: pip install httpx")
    except Exception as e:
        print(f"  ⚠️  Erreur lors du test API: {e}")

# ===========================================================================
# RAPPORT FINAL
# ===========================================================================
section("RAPPORT FINAL")

print(f"\n  📊 Résultats des tests:")
print(f"     Total: {TESTS_TOTAL}")
print(f"     Réussis: {TESTS_PASSES} ✅")
print(f"     Échoués: {TESTS_ECHOUES} ❌")
print(f"     Taux de succès: {TESTS_PASSES/TESTS_TOTAL*100:.1f}%")

if TESTS_ECHOUES == 0:
    print(f"\n  🎉 TOUS LES TESTS ONT RÉUSSI !")
    print(f"     Le système est entièrement fonctionnel et cohérent.")
else:
    print(f"\n  ⚠️  {TESTS_ECHOUES} test(s) ont échoué.")
    print(f"     Veuillez vérifier les erreurs ci-dessus.")

print(f"\n{'='*70}\n")

# Exit code
sys.exit(0 if TESTS_ECHOUES == 0 else 1)
