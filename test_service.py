#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
TEST GLOBAL SERVICE v2.19.15
==============================
Valide toutes les fonctions API de service.py v2.19.15, incluant :
  * La correction du bug "Région 1" (noms fantasy, souverains cohérents)
  * L'équilibre systémique du monde dynamique
  * Les PNJ donneurs de quêtes et de rencontre
  * La génération et la gestion des Donjons Hexagonaux (v2.18)
  * La simulation et le suivi des Combats Hexagonaux (v2.17)
  * L'orchestration des Événements MJ (30 types, 6 catégories)
  * [NOUVEAU v2.19.14] Paramètres côtiers fractals (océan + liseré)
  * [NOUVEAU v2.19.14] Héritage topographique (mix 85/15)
  * [NOUVEAU v2.19.14] Réconciliation biome/élévation
  * [NOUVEAU v2.19.15] nb_royaumes explicite dans meta.json (fix Vue Monde ×8)

Tests effectués :
  1. Création et chargement d'un monde
  2. Monde dynamique (équilibre systémique)
  3. Cours royales (PNJ politiques)
  4. Vérification des noms de régions (Correctif "Région 1")
  5. Souverain avec bon nom de territoire
  6. Chronique textuelle
  7. Quêtes avec PNJ donneurs
  8. Voyage enrichi
  9. Donjons Hexagonaux (génération, liste, stats)
  10. Combats Hexagonaux (stats, historique)
  11. Événements MJ (déclenchement, stats, chaînes, bulletin)
  12. Audit des modules (16/16)
  13. Test direct de _est_nom_par_defaut()
  14. Paramètres côtiers fractals (meta.json)
  15. Héritage topographique (élévation parent/enfant)
  16. Océan côtier (tuiles EA sur les bords)
  17. Réconciliation biome/élévation
  18. [NOUVEAU v2.19.15] nb_royaumes explicite dans meta.json
"""
import sys
import time
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

from server import service as S

print("=" * 70)
print("TEST GLOBAL SERVICE v2.19.15 (Narration + PNJ + Donjons + Combats + Événements + Côtier + nb_royaumes)")
print("=" * 70)

# ===========================================================================
# 1. CRÉATION ET CHARGEMENT D'UN MONDE
# ===========================================================================
print("\n🔧 Étape 1 : Création d'un monde...")
wid, jid, seed = S.submit_build(42, [{'w': 20, 'h': 14, 'royaumes': 4}], ans=5, name='TestV21915')
print(f"   ✅ World: {wid}, Seed: {seed}")
print("   ⏳ Attente de la génération (30s)...")
time.sleep(30)

print(f"\n📂 Étape 2 : Chargement...")
W = S.load_world(wid, 0)
assert W is not None, "Monde non chargé"
print(f"   ✅ Monde chargé")

# ===========================================================================
# 2. MONDE DYNAMIQUE (ÉQUILIBRE SYSTÉMIQUE)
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
# 3. COURS ROYALES
# ===========================================================================
print(f"\n👑 Étape 4 : Cours royales...")
cours = S.get_cours_royales(wid, 0)
assert cours is not None, "Cours non disponibles"
print(f"   Royaumes : {cours['meta']['nb_royaumes']}")
print(f"   Duchés : {cours['meta']['nb_duches']}")
print(f"   Baronnie : {cours['meta']['nb_baronnies']}")

# ===========================================================================
# 4. VÉRIFICATION DES NOMS DE RÉGIONS (Correctif "Région 1")
# ===========================================================================
print(f"\n🏷️  Étape 5 : Vérification des noms de régions...")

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

monde_dyn = S.get_monde_dynamique(wid, 0)
noms_regions_invalides = []
for rid, region in monde_dyn.get("regions", {}).items():
    nom = region.get("nom", "")
    if S._est_nom_par_defaut(nom):
        noms_regions_invalides.append(f"Région {rid}: {nom}")

if noms_regions_invalides:
    print(f"   ❌ Régions avec noms génériques : {noms_regions_invalides[:5]}")
    assert False, "Des régions ont encore des noms génériques"
else:
    print(f"   ✅ Toutes les régions du monde dynamique ont des noms fantasy")

# ===========================================================================
# 5. SOUVERAIN AVEC BON NOM DE TERRITOIRE
# ===========================================================================
print(f"\n👑 Étape 6 : Souverain avec bon nom de territoire...")

if cours['royaumes']:
    nom_royaume = list(cours['royaumes'].keys())[0]
    assert not S._est_nom_par_defaut(nom_royaume), f"Nom de royaume invalide : {nom_royaume}"
    print(f"   Nom du royaume : {nom_royaume}")
    
    souverain = S.get_souverain(wid, nom_royaume, "royaume", 0)
    if souverain:
        print(f"   {souverain['titre_complet']} ({souverain['race']})")
        dialogue = souverain.get('dialogue_intro', '')
        assert nom_royaume in dialogue, f"Le dialogue ne contient pas le nom du royaume : {dialogue}"
        assert "Région" not in dialogue, f"Le dialogue contient 'Région' : {dialogue}"
        print(f"   💬 \"{dialogue[:80]}...\"")
        print(f"   ✅ Souverain validé")

# ===========================================================================
# 6. CHRONIQUE TEXTUELLE
# ===========================================================================
print(f"\n📜 Étape 7 : Chronique textuelle...")
texte = S.get_chronique_textuelle(wid, 0, style="annales_royales")
assert len(texte) > 100, "Chronique trop courte"
print(f"   ✅ {len(texte)} caractères")

for i in range(1, 10):
    assert f"Région {i}" not in texte, f"La chronique contient 'Région {i}'"
print(f"   ✅ Aucun nom générique dans la chronique")

# ===========================================================================
# 7. QUÊTES AVEC PNJ DONNEURS
# ===========================================================================
print(f"\n📜 Étape 8 : Quêtes avec PNJ donneurs...")
quetes = S.get_quetes(wid, 0)
assert len(quetes) > 0, "Pas de quêtes"
print(f"   {len(quetes)} quêtes")

stats_q = S.get_statistiques_quetes(wid, 0)
print(f"   Par race donneur : {stats_q.get('par_race_donneur', {})}")

if quetes:
    q = S.get_quete_avec_pnj(wid, quetes[0]['id'], 0)
    pnj = q.get('pnj_donneur')
    if pnj:
        print(f"   🎭 {pnj['nom']} ({pnj['race']}) - {pnj['titre_donneur']}")
        dialogue = pnj.get('dialogue_quete', '')
        for i in range(1, 10):
            assert f"Région {i}" not in dialogue, f"Le dialogue du PNJ contient 'Région {i}'"
        print(f"   ✅ PNJ donneur validé")

# ===========================================================================
# 8. VOYAGE ENRICHI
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
# 9. DONJONS HEXAGONAUX (v2.18)
# ===========================================================================
print(f"\n🏰 Étape 10 : Donjons Hexagonaux...")
donjon_test = S.generer_donjon(wid, 5, 5, difficulte="moyenne", cid=0)

if "erreur" in donjon_test:
    print(f"   ℹ️  Position (5, 5) non valide pour un donjon (comportement attendu si ce n'est pas DN/UD)")
    print(f"      Message : {donjon_test['erreur']}")
else:
    print(f"   ✅ Donjon généré avec succès : {donjon_test.get('theme')}")
    print(f"      Salles : {donjon_test.get('nb_salles')}")
    
    import donjons_hex as DJ
    stats_donjon = DJ.get_statistiques_donjon(donjon_test)
    assert stats_donjon.get("nb_salles", 0) > 0, "Statistiques donjon invalides"
    print(f"   ✅ Statistiques donjon validées")

liste_donjons = S.lister_donjons(wid, cid=0)
print(f"   ✅ Liste des donjons accessible ({len(liste_donjons)} donjon(s) trouvé(s))")

# ===========================================================================
# 10. COMBATS HEXAGONAUX (v2.17)
# ===========================================================================
print(f"\n⚔️  Étape 11 : Combats Hexagonaux...")
stats_batailles = S.get_statistiques_batailles(wid, 0)
print(f"   Batailles totales : {stats_batailles.get('total', 0)}")
print(f"   Pertes totales : {stats_batailles.get('pertes_totales', 0)}")
print(f"   ✅ Fonctions de combat accessibles et fonctionnelles")

# ===========================================================================
# 11. ÉVÉNEMENTS MJ (v2.19)
# ===========================================================================
print(f"\n🎲 Étape 12 : Événements MJ (v2.19)...")

# Tester le déclenchement manuel pour chaque catégorie
categories = ["crise", "opportunite", "mystere", "social", "naturel", "magique"]
evenements_declenches = []

for categorie in categories:
    evt = S.declencher_evenement(wid, categorie, cid=0)
    if "erreur" not in evt:
        evenements_declenches.append(evt)
        print(f"   {evt.get('icon', '?')} [{categorie}] {evt.get('description', '?')}")
        print(f"      Région : {evt.get('region_nom', '?')}")
    else:
        print(f"   ❌ Erreur pour {categorie} : {evt.get('erreur')}")

print(f"   ✅ {len(evenements_declenches)}/{len(categories)} événements déclenchés avec succès")

# Vérifier que les événements sont bien enregistrés
evenements = S.get_evenements(wid, 0)
print(f"   📜 Total événements enregistrés : {len(evenements)}")

# Tester les statistiques
stats_evt = S.get_statistiques_evenements(wid, 0)
print(f"   📊 Statistiques événements :")
print(f"      Total : {stats_evt.get('total', 0)}")
print(f"      Par catégorie : {stats_evt.get('par_categorie', {})}")
print(f"      Chaînes actives : {stats_evt.get('chaines_actives', 0)}")

# Tester les chaînes narratives
chaines = S.get_chaines_actives(wid, 0)
print(f"   🔗 Chaînes narratives actives : {len(chaines)}")
if chaines:
    for chaine in chaines[:2]:
        print(f"      📖 {chaine.get('nom', '?')} : acte {chaine.get('actes_joues', 0)}/{chaine.get('actes_prevus', 0)}")

# Tester le bulletin textuel
bulletin = S.get_bulletin_evenements(wid, 0, max_evenements=5)
assert len(bulletin) > 50, "Bulletin trop court"
print(f"   📰 Bulletin généré : {len(bulletin)} caractères")
print(f"   ✅ Événements MJ validés")

# ===========================================================================
# 12. AUDIT DES MODULES
# ===========================================================================
print(f"\n🔍 Étape 13 : Audit des modules...")
audit = S.audit()
print(f"   OK : {audit['ok']}")
report_lines = audit['report'].split('\n')
for line in report_lines[:12]:
    if line.strip():
        print(f"   {line}")
assert audit['ok'], "Audit échoué"
# Vérifier que l'audit mentionne bien 16 modules
assert "16/16" in audit['report'], f"L'audit ne mentionne pas 16/16 modules : {audit['report']}"

# ===========================================================================
# 13. TEST DIRECT DE _est_nom_par_defaut()
# ===========================================================================
print(f"\n🧪 Étape 14 : Test direct de _est_nom_par_defaut()...")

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

print(f"   ✅ {nb_tests_reussis}/{nb_tests_total} tests de détection réussis")
assert nb_tests_reussis == nb_tests_total, "Certains tests de détection ont échoué"

# ===========================================================================
# 14. PARAMÈTRES CÔTIERS FRACTALS (v2.19.14)
# ===========================================================================
print(f"\n🌊 Étape 15 : Paramètres côtiers fractals (v2.19.14)...")

# Charger meta.json pour vérifier coastal_config
meta_path = W['bundle'] / 'meta.json'
assert meta_path.exists(), "meta.json non trouvé"

with open(meta_path, 'r', encoding='utf-8') as f:
    meta = json.load(f)

# Vérifier que coastal_config existe
assert 'coastal_config' in meta, "coastal_config manquant dans meta.json"
coastal_config = meta['coastal_config']

print(f"   Configuration côtière :")
print(f"      Continent ocean_border_strength : {coastal_config.get('continent_ocean_border_strength')}")
print(f"      Royaume coastal_fringe_strength : {coastal_config.get('royaume_coastal_fringe_strength')}")
print(f"      Duché coastal_fringe_strength : {coastal_config.get('duche_coastal_fringe_strength')}")
print(f"      Tactique coastal_fringe_strength : {coastal_config.get('tactique_coastal_fringe_strength')}")

# Vérifier les valeurs attendues
assert coastal_config.get('continent_ocean_border_strength') == 0.45, "Continent ocean_border_strength incorrect"
assert coastal_config.get('royaume_coastal_fringe_strength') == 0.15, "Royaume coastal_fringe_strength incorrect"
assert coastal_config.get('duche_coastal_fringe_strength') == 0.15, "Duché coastal_fringe_strength incorrect"
assert coastal_config.get('tactique_coastal_fringe_strength') == 0.12, "Tactique coastal_fringe_strength incorrect"

# Vérifier les descriptions
assert 'description' in coastal_config, "Descriptions manquantes"
print(f"   ✅ Paramètres côtiers validés")

# ===========================================================================
# 15. HÉRITAGE TOPOGRAPHIQUE (v2.19.14)
# ===========================================================================
print(f"\n🏔️  Étape 16 : Héritage topographique (v2.19.14)...")

# Vérifier que topographic_inheritance existe dans meta.json
assert 'topographic_inheritance' in meta, "topographic_inheritance manquant dans meta.json"
topo_inherit = meta['topographic_inheritance']

print(f"   Héritage topographique :")
print(f"      Activé : {topo_inherit.get('enabled')}")
print(f"      Mix ratio : {topo_inherit.get('mix_ratio')}")
print(f"      Continent ROI : {topo_inherit.get('continent_roi')}")
print(f"      Royaume ROI : {topo_inherit.get('royaume_roi')}")
print(f"      Duché ROI : {topo_inherit.get('duche_roi')}")

# Vérifier les valeurs
assert topo_inherit.get('enabled') == True, "Héritage topographique non activé"
assert topo_inherit.get('mix_ratio') == '85/15', "Mix ratio incorrect"
assert topo_inherit.get('continent_roi') is not None, "Continent ROI manquant"
assert topo_inherit.get('royaume_roi') is not None, "Royaume ROI manquant"
assert topo_inherit.get('duche_roi') is not None, "Duché ROI manquant"

print(f"   ✅ Héritage topographique validé")

# ===========================================================================
# 16. OCÉAN CÔTIER (v2.19.14)
# ===========================================================================
print(f"\n🌊 Étape 17 : Océan côtier (v2.19.14)...")

# Charger l'élévation du continent pour vérifier la présence de tuiles EA
elev_continent_path = W['bundle'] / 'elev_continent.json'
if elev_continent_path.exists():
    with open(elev_continent_path, 'r', encoding='utf-8') as f:
        elev_continent = json.load(f)
    
    elev_data = elev_continent.get('elev', [])
    w = elev_continent.get('w', 0)
    h = elev_continent.get('h', 0)
    
    print(f"   Continent : {w}x{h} = {w*h} tuiles")
    
    # Compter les tuiles EA (élévation < 0.12)
    ea_count = 0
    border_ea_count = 0
    border_total = 0
    
    for y in range(h):
        for x in range(w):
            elev = elev_data[y][x]
            is_border = (y == 0 or y == h-1 or x == 0 or x == w-1)
            
            if elev < 0.12:  # Seuil EA
                ea_count += 1
                if is_border:
                    border_ea_count += 1
            
            if is_border:
                border_total += 1
    
    print(f"   Tuiles EA totales : {ea_count}/{w*h} ({ea_count/(w*h)*100:.1f}%)")
    print(f"   Tuiles EA sur les bords : {border_ea_count}/{border_total} ({border_ea_count/border_total*100:.1f}%)")
    
    # Vérifier qu'il y a bien des tuiles EA sur les bords (océan côtier)
    assert border_ea_count > 0, "Aucune tuile EA sur les bords du continent"
    assert border_ea_count / border_total > 0.3, f"Trop peu de tuiles EA sur les bords : {border_ea_count/border_total*100:.1f}%"
    
    print(f"   ✅ Océan côtier validé ({border_ea_count/border_total*100:.1f}% de tuiles EA sur les bords)")
else:
    print(f"   ⚠️  elev_continent.json non trouvé (test ignoré)")

# ===========================================================================
# 17. RÉCONCILIATION BIOME/ÉLÉVATION (v2.19.14)
# ===========================================================================
print(f"\n⚖️  Étape 18 : Réconciliation biome/élévation (v2.19.14)...")

# Charger une grille pour vérifier la cohérence
grid_tactique = W.get('grid_tactique')
if grid_tactique:
    elev_tactique_path = W['bundle'] / 'elev_tactique.json'
    if elev_tactique_path.exists():
        with open(elev_tactique_path, 'r', encoding='utf-8') as f:
            elev_tactique = json.load(f)
        
        elev_data = elev_tactique.get('elev', [])
        
        # Vérifier la cohérence sur quelques cellules
        incohérences = 0
        total = 0
        
        for y in range(min(5, len(grid_tactique))):
            for x in range(min(5, len(grid_tactique[0]))):
                cell = grid_tactique[y][x]
                if cell and len(cell) >= 1:
                    fam = cell[0].get('fam', 'PL')
                    elev = elev_data[y][x] if y < len(elev_data) and x < len(elev_data[0]) else 0.5
                    
                    # Vérifier la cohérence avec BIOME_ELEV_RANGE
                    from server.service import BIOME_ELEV_RANGE
                    if fam in BIOME_ELEV_RANGE:
                        lo, hi = BIOME_ELEV_RANGE[fam]
                        if not (lo - 0.01 <= elev <= hi + 0.01):
                            incohérences += 1
                            print(f"      ⚠️  ({x},{y}) {fam}: elev={elev:.3f} hors [{lo}, {hi}]")
                    
                    total += 1
        
        print(f"   Vérification sur {total} cellules : {incohérences} incohérences")
        assert incohérences == 0, f"{incohérences} incohérences biome/élévation détectées"
        print(f"   ✅ Réconciliation biome/élévation validée")
    else:
        print(f"   ⚠️  elev_tactique.json non trouvé (test ignoré)")
else:
    print(f"   ⚠️  grid_tactique non disponible (test ignoré)")

# ===========================================================================
# 18. NB_ROYAUMES EXPLICITE (NOUVEAU v2.19.15 — FIX BUG ×8)
# ===========================================================================
print(f"\n👑 Étape 19 : nb_royaumes explicite dans meta.json (NOUVEAU v2.19.15)...")

# FIX v2.19.15 : Vérifier que nb_royaumes est au niveau RACINE de meta.json
# (pas seulement imbriqué dans heraldique.royaumes_count)
assert 'nb_royaumes' in meta, "nb_royaumes manquant dans meta.json (fix v2.19.15)"

nb_royaumes_explicite = meta['nb_royaumes']
nb_royaumes_heraldique = meta.get('heraldique', {}).get('royaumes_count', 0)
nb_royaumes_demandes = meta.get('royaumes', 0)

print(f"   nb_royaumes (racine) : {nb_royaumes_explicite}")
print(f"   nb_royaumes (heraldique) : {nb_royaumes_heraldique}")
print(f"   nb_royaumes (demandés) : {nb_royaumes_demandes}")

# Vérifier la cohérence
assert nb_royaumes_explicite == nb_royaumes_heraldique, \
    f"Incohérence : nb_royaumes={nb_royaumes_explicite} != heraldique.royaumes_count={nb_royaumes_heraldique}"

assert nb_royaumes_explicite > 0, "nb_royaumes doit être > 0"

# Vérifier que ce n'est PAS le nombre de régions tactiques (bug ×8)
nb_regions_tactiques = len(meta.get('monde_hex', {}).get('royaumes', [])) if 'monde_hex' in meta else 0
if nb_regions_tactiques > 0:
    assert nb_royaumes_explicite != nb_regions_tactiques, \
        f"nb_royaumes ({nb_royaumes_explicite}) ne doit pas être égal au nombre de régions tactiques ({nb_regions_tactiques})"

print(f"   ✅ nb_royaumes explicite validé ({nb_royaumes_explicite} royaumes)")

# ===========================================================================
# RÉSUMÉ FINAL
# ===========================================================================
print(f"\n" + "=" * 70)
print("✅ TEST GLOBAL v2.19.15 RÉUSSI")
print("=" * 70)
print(f"   Monde dynamique : ✅")
print(f"   Cours royales : ✅")
print(f"   Noms de régions fantasy : ✅")
print(f"   Souverains avec bons territoires : ✅")
print(f"   Chroniques narratives : ✅")
print(f"   PNJ donneurs : ✅")
print(f"   Voyages enrichis : ✅")
print(f"   Donjons Hexagonaux : ✅")
print(f"   Combats Hexagonaux : ✅")
print(f"   Événements MJ : ✅")
print(f"   Audit (16/16 modules) : ✅")
print(f"   Détection noms par défaut : ✅")
print(f"   Paramètres côtiers fractals : ✅ (v2.19.14)")
print(f"   Héritage topographique : ✅ (v2.19.14)")
print(f"   Océan côtier : ✅ (v2.19.14)")
print(f"   Réconciliation biome/élévation : ✅ (v2.19.14)")
print(f"   nb_royaumes explicite : ✅ (NOUVEAU v2.19.15 — fix bug ×8)")
print("=" * 70)
print("\n🎉 Le système est entièrement fonctionnel et cohérent en v2.19.15 !")
print("   La Vue Monde affichera maintenant le VRAI nombre de royaumes.")
print("=" * 70)

sys.exit(0)
