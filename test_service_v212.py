#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
TEST GLOBAL SERVICE v2.12
==========================
Valide toutes les fonctions API de service.py v2.12,
avec focus sur la CORRECTION DU BUG "Région 1" :
  * Les régions reçoivent des noms fantasy (pas "Région 1")
  * Les souverains affichent le bon nom de territoire
  * La fonction _est_nom_par_defaut() détecte les noms génériques

Tests effectués :
  1. Création d'un monde
  2. Chargement du monde
  3. Monde dynamique (équilibre systémique)
  4. Cours royales (PNJ politiques)
  5. [NOUVEAU v2.12] Vérification des noms de régions
  6. [NOUVEAU v2.12] Souverain avec bon nom de territoire
  7. Chronique textuelle
  8. Quêtes avec PNJ donneurs
  9. Voyage enrichi
  10. Audit des modules
  11. [NOUVEAU v2.12] Test direct de _est_nom_par_defaut()
"""
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

from server import service as S

print("=" * 70)
print("TEST GLOBAL SERVICE v2.12 (CORRECTIF 'Région 1')")
print("=" * 70)

# ===========================================================================
# 1. CRÉATION D'UN MONDE
# ===========================================================================
print("\n🔧 Étape 1 : Création d'un monde...")
wid, jid, seed = S.submit_build(42, [{'w': 20, 'h': 14, 'royaumes': 4}], ans=5, name='TestV212')
print(f"   ✅ World: {wid}, Seed: {seed}")
time.sleep(20)

# ===========================================================================
# 2. CHARGEMENT DU MONDE
# ===========================================================================
print(f"\n📂 Étape 2 : Chargement...")
W = S.load_world(wid, 0)
assert W is not None, "Monde non chargé"
print(f"   ✅ Monde chargé")

# ===========================================================================
# 3. MONDE DYNAMIQUE (ÉQUILIBRE SYSTÉMIQUE)
# ===========================================================================
print(f"\n📊 Étape 3 : Monde dynamique...")
stats = S.get_statistiques_dynamique(wid, 0)
print(f"   Année : {stats['annee']}")
print(f"   Moral : {stats['moral_moyen']*100:.0f}%")
print(f"   Tension : {stats['tension_moyenne']*100:.0f}%")
print(f"   Guerres : {stats['nb_guerres']}")
assert 55 <= stats['moral_moyen']*100 <= 80, f"Moral hors cible : {stats['moral_moyen']*100:.0f}%"
assert 15 <= stats['tension_moyenne']*100 <= 35, f"Tension hors cible : {stats['tension_moyenne']*100:.0f}%"
print(f"   ✅ Équilibre validé")

# ===========================================================================
# 4. COURS ROYALES
# ===========================================================================
print(f"\n👑 Étape 4 : Cours royales...")
cours = S.get_cours_royales(wid, 0)
assert cours is not None, "Cours non disponibles"
print(f"   Royaumes : {cours['meta']['nb_royaumes']}")
print(f"   Duchés : {cours['meta']['nb_duches']}")
print(f"   Baronnie : {cours['meta']['nb_baronnies']}")

# ===========================================================================
# 5. [NOUVEAU v2.12] VÉRIFICATION DES NOMS DE RÉGIONS
# ===========================================================================
print(f"\n🏷️  Étape 5 : Vérification des noms de régions (CORRECTIF v2.12)...")

# 5.1 Vérifier les fiches héraldiques
fiches_heraldique = S.get_fiches_heraldique(wid, 0)
noms_invalides = []
noms_valides = []

for niveau in ["royaumes", "duches", "baronnies"]:
    for fiche in fiches_heraldique.get(niveau, []):
        nom = fiche.get("nom", "")
        if S._est_nom_par_defaut(nom):
            noms_invalides.append(f"{niveau}: {nom}")
        else:
            noms_valides.append(nom)

if noms_invalides:
    print(f"   ❌ Noms invalides détectés :")
    for nom in noms_invalides[:5]:
        print(f"      - {nom}")
    assert False, f"{len(noms_invalides)} noms de régions sont encore génériques"
else:
    print(f"   ✅ Tous les noms sont fantasy ({len(noms_valides)} noms valides)")
    print(f"   Exemples : {', '.join(noms_valides[:5])}")

# 5.2 Vérifier les régions du monde dynamique
monde_dyn = S.get_monde_dynamique(wid, 0)
noms_regions_invalides = []
noms_regions_valides = []

for rid, region in monde_dyn.get("regions", {}).items():
    nom = region.get("nom", "")
    if S._est_nom_par_defaut(nom):
        noms_regions_invalides.append(f"Région {rid}: {nom}")
    else:
        noms_regions_valides.append(nom)

if noms_regions_invalides:
    print(f"   ❌ Régions avec noms génériques :")
    for nom in noms_regions_invalides[:5]:
        print(f"      - {nom}")
    assert False, f"{len(noms_regions_invalides)} régions ont encore des noms génériques"
else:
    print(f"   ✅ Toutes les régions ont des noms fantasy ({len(noms_regions_valides)} régions)")

# ===========================================================================
# 6. [NOUVEAU v2.12] SOUVERAIN AVEC BON NOM DE TERRITOIRE
# ===========================================================================
print(f"\n👑 Étape 6 : Souverain avec bon nom de territoire (CORRECTIF v2.12)...")

if cours['royaumes']:
    nom_royaume = list(cours['royaumes'].keys())[0]
    
    # Vérifier que le nom du royaume n'est pas générique
    assert not S._est_nom_par_defaut(nom_royaume), f"Nom de royaume invalide : {nom_royaume}"
    print(f"   Nom du royaume : {nom_royaume}")
    
    souverain = S.get_souverain(wid, nom_royaume, "royaume", 0)
    if souverain:
        print(f"   {souverain['titre_complet']} ({souverain['race']})")
        
        # CORRECTIF v2.12 : vérifier que le dialogue contient le bon nom de territoire
        dialogue = souverain.get('dialogue_intro', '')
        assert nom_royaume in dialogue, f"Le dialogue ne contient pas le nom du royaume : {dialogue}"
        assert "Région" not in dialogue, f"Le dialogue contient 'Région' : {dialogue}"
        
        print(f"   💬 \"{dialogue[:100]}...\"")
        print(f"   ✅ Souverain validé (territoire : {nom_royaume})")
    else:
        print(f"   ⚠️  Aucun souverain trouvé pour {nom_royaume}")

# ===========================================================================
# 7. CHRONIQUE TEXTUELLE
# ===========================================================================
print(f"\n📜 Étape 7 : Chronique textuelle...")
texte = S.get_chronique_textuelle(wid, 0, style="annales_royales")
assert len(texte) > 100, "Chronique trop courte"
print(f"   ✅ {len(texte)} caractères")

# Vérifier que la chronique ne contient pas "Région 1", "Région 2", etc.
for i in range(1, 10):
    assert f"Région {i}" not in texte, f"La chronique contient 'Région {i}'"
print(f"   ✅ Aucun nom générique dans la chronique")

# ===========================================================================
# 8. QUÊTES AVEC PNJ DONNEURS
# ===========================================================================
print(f"\n📜 Étape 8 : Quêtes avec PNJ donneurs...")
quetes = S.get_quetes(wid, 0)
assert len(quetes) > 0, "Pas de quêtes"
print(f"   {len(quetes)} quêtes")

# Statistiques par race
stats_q = S.get_statistiques_quetes(wid, 0)
print(f"   Par race donneur : {stats_q.get('par_race_donneur', {})}")

# PNJ d'une quête
if quetes:
    q = S.get_quete_avec_pnj(wid, quetes[0]['id'], 0)
    pnj = q.get('pnj_donneur')
    if pnj:
        print(f"   🎭 {pnj['nom']} ({pnj['race']}) - {pnj['titre_donneur']}")
        
        # Vérifier que le dialogue du PNJ ne contient pas "Région X"
        dialogue = pnj.get('dialogue_quete', '')
        for i in range(1, 10):
            assert f"Région {i}" not in dialogue, f"Le dialogue du PNJ contient 'Région {i}'"
        
        print(f"   ✅ PNJ donneur validé (dialogue sans noms génériques)")

# ===========================================================================
# 9. VOYAGE ENRICHI
# ===========================================================================
print(f"\n🛤️  Étape 9 : Voyage enrichi...")
caps = W['pol_tactique']['caps']
if len(caps) >= 2:
    voyage = S.voyage_enrichi(wid, caps[0], caps[1], 0)
    if voyage:
        print(f"   Rencontres : {voyage['nb_rencontres']}")
        print(f"   PNJ : {voyage['nb_pnj']}")
        print(f"   Hostiles : {voyage['nb_hostiles']}")
        print(f"   ✅ Voyage validé")

# ===========================================================================
# 10. AUDIT DES MODULES
# ===========================================================================
print(f"\n🔍 Étape 10 : Audit...")
audit = S.audit()
print(f"   OK : {audit['ok']}")
print(f"   {audit['report']}")
assert audit['ok'], "Audit échoué"

# ===========================================================================
# 11. [NOUVEAU v2.12] TEST DIRECT DE _est_nom_par_defaut()
# ===========================================================================
print(f"\n🧪 Étape 11 : Test direct de _est_nom_par_defaut() (CORRECTIF v2.12)...")

# Noms qui DOIVENT être détectés comme par défaut
noms_par_defaut = [
    "Région 1", "Région 2", "Région 10",
    "Region 1", "Region 42",  # anglais
    "Zone 1", "Zone 5",
    "Secteur 1", "Secteur 10",
    "Territoire 1",
    "Hex 1", "Hex 42",
    "Cellule 1",
    "Tuile 1",
]

# Noms qui NE DOIVENT PAS être détectés comme par défaut
noms_fantasy = [
    "Cendrelune", "Nordchamp", "Valbois", "Zéphir",
    "la Rivière d'Argent", "les Champs d'Or",
    "Château-Gué", "Mont-Saint",
    "Nordheim", "Skyoria",
]

nb_tests_reussis = 0
nb_tests_total = len(noms_par_defaut) + len(noms_fantasy)

for nom in noms_par_defaut:
    if S._est_nom_par_defaut(nom):
        nb_tests_reussis += 1
    else:
        print(f"   ❌ '{nom}' devrait être détecté comme nom par défaut")

for nom in noms_fantasy:
    if not S._est_nom_par_defaut(nom):
        nb_tests_reussis += 1
    else:
        print(f"   ❌ '{nom}' ne devrait PAS être détecté comme nom par défaut")

print(f"   ✅ {nb_tests_reussis}/{nb_tests_total} tests de détection réussis")
assert nb_tests_reussis == nb_tests_total, "Certains tests de détection ont échoué"

# ===========================================================================
# RÉSUMÉ FINAL
# ===========================================================================
print(f"\n" + "=" * 70)
print("✅ TEST GLOBAL v2.12 RÉUSSI")
print("=" * 70)
print(f"   Monde dynamique : ✅")
print(f"   Cours royales : ✅")
print(f"   Noms de régions fantasy : ✅ (CORRECTIF v2.12)")
print(f"   Souverains avec bons territoires : ✅ (CORRECTIF v2.12)")
print(f"   Chroniques narratives : ✅")
print(f"   PNJ donneurs : ✅")
print(f"   Voyages enrichis : ✅")
print(f"   Audit : ✅")
print(f"   Détection noms par défaut : ✅ (CORRECTIF v2.12)")
print("=" * 70)
print("\n🎉 Le bug 'Région 1' est CORRIGÉ avec succès !")
print("=" * 70)

sys.exit(0)
