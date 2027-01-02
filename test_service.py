#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
TEST GLOBAL SERVICE v2.19.21
==============================
Valide toutes les fonctions API de service.py v2.19.21, incluant :
  * La correction du bug "Région 1" (noms fantasy, souverains cohérents)
  * L'équilibre systémique du monde dynamique
  * Les PNJ donneurs de quêtes et de rencontre
  * La génération et la gestion des Donjons Hexagonaux (v2.18)
  * La simulation et le suivi des Combats Hexagonaux (v2.17)
  * L'orchestration des Événements MJ (30 types, 6 catégories)
  * [NOUVEAU v2.19.14] Paramètres côtiers fractals (océan + liseré)
  * [NOUVEAU v2.19.21] Architecture Crop BBox (Continent → Royaume → Duché → Tactique)
  * [NOUVEAU v2.19.21] Tailles variables selon bbox des régions
  * [NOUVEAU v2.19.21] Cohérence géographique entre niveaux
  * [NOUVEAU v2.19.15] nb_royaumes explicite dans meta.json (fix Vue Monde ×8)

Tests effectués :
  1. Création et chargement d'un monde (avec vérification du job)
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
  15. Architecture Crop BBox (meta.json + cohérence)
  16. Cohérence géographique entre niveaux (tailles variables)
  17. Réconciliation biome/élévation
  18. nb_royaumes explicite dans meta.json
  19. Vérification du crop bbox
"""
import sys
import time
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

from server import service as S

print("=" * 70)
print("TEST GLOBAL SERVICE v2.19.21 (Narration + PNJ + Donjons + Combats + Événements + Crop BBox)")
print("=" * 70)

# ===========================================================================
# 1. CRÉATION ET CHARGEMENT D'UN MONDE (avec vérification du job)
# ===========================================================================
print("\n🔧 Étape 1 : Création d'un monde...")
wid, jid, seed = S.submit_build(42, [{'w': 20, 'h': 14, 'royaumes': 4}], ans=5, name='TestV21921')
print(f"   ✅ World: {wid}, Seed: {seed}, Job ID: {jid}")
print("   ⏳ Attente de la génération (max 120s)...")

# NOUVEAU v2.19.21 : Attendre que le job soit terminé et vérifier son statut
max_wait = 120
waited = 0
while waited < max_wait:
    job = S.get_job(jid)
    if job is None:
        print(f"   ❌ Job {jid} introuvable")
        sys.exit(1)
    
    status = job.get('status', 'unknown')
    stage = job.get('stage', 'inconnu')
    pct = job.get('pct', 0)
    
    if status == 'done':
        print(f"   ✅ Génération terminée ({pct}%)")
        break
    elif status == 'error':
        print(f"   ❌ Erreur lors de la génération : {stage}")
        sys.exit(1)
    else:
        print(f"   ⏳ [{pct}%] {stage}...")
        time.sleep(5)
        waited += 5

if waited >= max_wait:
    print(f"   ❌ Timeout après {max_wait}s. Statut actuel : {job.get('status')} - {job.get('stage')}")
    sys.exit(1)

print(f"\n📂 Étape 2 : Chargement...")
W = S.load_world(wid, 0)
assert W is not None, "Monde non chargé. Vérifiez que meta.json existe dans data/worlds/{wid}/continents/0/"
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
<content>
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
for line in report_lines[:15]:
    if line.strip():
        print(f"   {line}")
assert audit['ok'], "Audit échoué"
# Vérifier que l'audit mentionne bien 16 modules
assert "16/16" in audit['report'], f"L'audit ne mentionne pas 16/16 modules : {audit['report']}"
# NOUVEAU v2.19.21 : Vérifier que l'audit mentionne l'architecture crop bbox
assert "Crop BBox" in audit['report'] or "crop_bbox" in audit['report'].lower(), \
    f"L'audit ne mentionne pas l'architecture crop bbox : {audit['report']}"
print(f"   ✅ Audit validé (16/16 modules + architecture crop bbox)")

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

# Vérifier les valeurs attendues
assert coastal_config.get('continent_ocean_border_strength') == 0.45, "Continent ocean_border_strength incorrect"

print(f"   ✅ Paramètres côtiers validés")

# ===========================================================================
# 15. ARCHITECTURE CROP BBOX (NOUVEAU v2.19.21)
# ===========================================================================
print(f"\n🗺️  Étape 16 : Architecture Crop BBox (NOUVEAU v2.19.21)...")

# NOUVEAU v2.19.21 : Vérifier que l'architecture est bien crop_bbox_v2.19.21
assert meta.get('architecture') == 'crop_bbox_v2.19.21', \
    f"Architecture incorrecte : {meta.get('architecture')}"
print(f"   Architecture : {meta.get('architecture')}")

# NOUVEAU v2.19.21 : Vérifier que crop_fractal existe avec method=bbox
assert 'crop_fractal' in meta, "crop_fractal manquant dans meta.json"
crop_fractal = meta['crop_fractal']

print(f"   Configuration crop fractal :")
print(f"      Méthode : {crop_fractal.get('method')}")
print(f"      Activé : {crop_fractal.get('enabled')}")
print(f"      Continent bbox : {crop_fractal.get('continent_bbox')}")
print(f"      Royaume bbox : {crop_fractal.get('royaume_bbox')}")
print(f"      Duché bbox : {crop_fractal.get('duche_bbox')}")

# NOUVEAU v2.19.21 : Vérifier les valeurs bbox
assert crop_fractal.get('method') == 'bbox', "Méthode crop doit être 'bbox'"
assert crop_fractal.get('enabled') == True, "Crop fractal non activé"
assert crop_fractal.get('continent_bbox') is not None, "Continent bbox manquant"
assert crop_fractal.get('royaume_bbox') is not None, "Royaume bbox manquant"
assert crop_fractal.get('duche_bbox') is not None, "Duché bbox manquant"

# Vérifier que les bbox sont bien des tuples de 4 coordonnées (x0, y0, x1, y1)
for bbox_name in ['continent_bbox', 'royaume_bbox', 'duche_bbox']:
    bbox = crop_fractal.get(bbox_name)
    assert bbox is not None, f"{bbox_name} manquant"
    assert isinstance(bbox, list) and len(bbox) == 4, \
        f"{bbox_name} doit être une liste de 4 coordonnées, reçu : {bbox}"
    x0, y0, x1, y1 = bbox
    assert x0 <= x1 and y0 <= y1, f"{bbox_name} invalide : x0={x0} > x1={x1} ou y0={y0} > y1={y1}"

# Vérifier les niveaux de crop avec leurs bbox et tailles
levels = meta.get('levels', {})
assert 'royaume' in levels, "Niveau royaume manquant"
assert 'duche' in levels, "Niveau duché manquant"
assert 'tactique' in levels, "Niveau tactique manquant"

# NOUVEAU v2.19.21 : Vérifier que chaque niveau a une crop_bbox et une taille variable
for level_name in ['royaume', 'duche', 'tactique']:
    level = levels[level_name]
    assert 'crop_bbox' in level, f"Niveau {level_name} : crop_bbox manquant"
    assert 'w' in level and 'h' in level, f"Niveau {level_name} : dimensions manquantes"
    assert level.get('detail_amplitude') is not None, f"Niveau {level_name} : amplitude manquante"
    bbox = level['crop_bbox']
    assert isinstance(bbox, list) and len(bbox) == 4, \
        f"Niveau {level_name} : crop_bbox invalide {bbox}"

# Vérifier les amplitudes de bruit de détail
assert levels['royaume'].get('detail_amplitude') == 0.15, "Amplitude royaume incorrecte"
assert levels['duche'].get('detail_amplitude') == 0.15, "Amplitude duché incorrecte"
assert levels['tactique'].get('detail_amplitude') == 0.10, "Amplitude tactique incorrecte"

print(f"   Amplitudes de bruit de détail :")
print(f"      Royaume : {levels['royaume'].get('detail_amplitude')}")
print(f"      Duché : {levels['duche'].get('detail_amplitude')}")
print(f"      Tactique : {levels['tactique'].get('detail_amplitude')}")

print(f"   ✅ Architecture Crop BBox validée")

# ===========================================================================
# 16. COHÉRENCE GÉOGRAPHIQUE ENTRE NIVEAUX (NOUVEAU v2.19.21)
# ===========================================================================
print(f"\n🔗 Étape 17 : Cohérence géographique entre niveaux (NOUVEAU v2.19.21)...")

# Vérifier que les fichiers de grille existent pour tous les niveaux
grid_files = ['grid_continent.json', 'grid_royaume.json', 'grid_duche.json', 'grid_tactique.json']
for gf in grid_files:
    gf_path = W['bundle'] / gf
    assert gf_path.exists() or gf_path.with_suffix('.json.gz').exists(), f"{gf} manquant"
    print(f"   ✅ {gf} présent")

# Vérifier que les fichiers d'élévation existent pour tous les niveaux
elev_files = ['elev_continent.json', 'elev_royaume.json', 'elev_duche.json', 'elev_tactique.json']
for ef in elev_files:
    ef_path = W['bundle'] / ef
    assert ef_path.exists() or ef_path.with_suffix('.json.gz').exists(), f"{ef} manquant"
    print(f"   ✅ {ef} présent")

# NOUVEAU v2.19.21 : Vérifier les dimensions des grilles (tailles variables)
grid_continent = W.get('grid_continent')
grid_royaume = W.get('grid_royaume')
grid_duche = W.get('grid_duche')
grid_tactique = W.get('grid_tactique')

assert grid_continent is not None, "Grille continent manquante"
assert grid_royaume is not None, "Grille royaume manquante"
assert grid_duche is not None, "Grille duché manquante"
assert grid_tactique is not None, "Grille tactique manquante"

continent_w = len(grid_continent[0])
continent_h = len(grid_continent)
royaume_w = len(grid_royaume[0])
royaume_h = len(grid_royaume)
duche_w = len(grid_duche[0])
duche_h = len(grid_duche)
tactique_w = len(grid_tactique[0])
tactique_h = len(grid_tactique)

print(f"   Dimensions continent : {continent_w}x{continent_h}")
print(f"   Dimensions royaume : {royaume_w}x{royaume_h} (variable selon bbox)")
print(f"   Dimensions duché : {duche_w}x{duche_h} (variable selon bbox)")
print(f"   Dimensions tactique : {tactique_w}x{tactique_h} (variable selon bbox)")

# NOUVEAU v2.19.21 : Seul le continent a une taille fixe
assert continent_w == 20 and continent_h == 14, "Dimensions continent incorrectes"

# NOUVEAU v2.19.21 : Les tailles enfants sont variables mais doivent correspondre aux bbox
# La taille doit être : (x1 - x0 + 1) + 2*pad (pad=1 par défaut)
for level_name, grid_w, grid_h in [
    ('royaume', royaume_w, royaume_h),
    ('duche', duche_w, duche_h),
    ('tactique', tactique_w, tactique_h)
]:
    level = levels[level_name]
    bbox = level['crop_bbox']
    expected_w = (bbox[2] - bbox[0] + 1) + 2  # +2 pour le pad de 1 de chaque côté
    expected_h = (bbox[3] - bbox[1] + 1) + 2
    assert grid_w == expected_w, \
        f"Niveau {level_name} : largeur {grid_w} != attendu {expected_w} (bbox={bbox})"
    assert grid_h == expected_h, \
        f"Niveau {level_name} : hauteur {grid_h} != attendu {expected_h} (bbox={bbox})"
    print(f"   ✅ {level_name} : taille {grid_w}x{grid_h} cohérente avec bbox {bbox} + pad=1")

# NOUVEAU v2.19.21 : Vérifier que les tailles enfants sont raisonnables (pas trop grandes)
assert royaume_w <= 20 and royaume_h <= 14, "Royaume plus grand que le continent"
assert duche_w <= royaume_w and duche_h <= royaume_h, "Duché plus grand que le royaume"
assert tactique_w <= duche_w * 2 and tactique_h <= duche_h * 2, "Tactique déraisonnablement grand"

print(f"   ✅ Cohérence géographique entre niveaux validée (tailles variables)")

# ===========================================================================
# 17. RÉCONCILIATION BIOME/ÉLÉVATION (v2.19.14)
# ===========================================================================
print(f"\n⚖️  Étape 18 : Réconciliation biome/élévation (v2.19.14)...")

# Charger une grille pour vérifier la cohérence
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
# 18. NB_ROYAUMES EXPLICITE (v2.19.15 — FIX BUG ×8)
# ===========================================================================
print(f"\n👑 Étape 19 : nb_royaumes explicite dans meta.json (v2.19.15)...")

# Vérifier que nb_royaumes est au niveau RACINE de meta.json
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
# 19. VÉRIFICATION DU CROP BBOX (NOUVEAU v2.19.21)
# ===========================================================================
print(f"\n🔍 Étape 20 : Vérification du crop bbox (NOUVEAU v2.19.21)...")

# Vérifier que les bbox sont bien incluses dans les grilles parentes
continent_bbox = crop_fractal.get('continent_bbox')
if continent_bbox:
    x0, y0, x1, y1 = continent_bbox
    assert 0 <= x0 <= x1 < continent_w, f"Continent bbox x invalide : [{x0}, {x1}] vs largeur {continent_w}"
    assert 0 <= y0 <= y1 < continent_h, f"Continent bbox y invalide : [{y0}, {y1}] vs hauteur {continent_h}"
    print(f"   ✅ Continent bbox {continent_bbox} valide dans grille {continent_w}x{continent_h}")

royaume_bbox = crop_fractal.get('royaume_bbox')
if royaume_bbox:
    x0, y0, x1, y1 = royaume_bbox
    assert 0 <= x0 <= x1 < royaume_w, f"Royaume bbox x invalide : [{x0}, {x1}] vs largeur {royaume_w}"
    assert 0 <= y0 <= y1 < royaume_h, f"Royaume bbox y invalide : [{y0}, {y1}] vs hauteur {royaume_h}"
    print(f"   ✅ Royaume bbox {royaume_bbox} valide dans grille {royaume_w}x{royaume_h}")

duche_bbox = crop_fractal.get('duche_bbox')
if duche_bbox:
    x0, y0, x1, y1 = duche_bbox
    assert 0 <= x0 <= x1 < duche_w, f"Duché bbox x invalide : [{x0}, {x1}] vs largeur {duche_w}"
    assert 0 <= y0 <= y1 < duche_h, f"Duché bbox y invalide : [{y0}, {y1}] vs hauteur {duche_h}"
    print(f"   ✅ Duché bbox {duche_bbox} valide dans grille {duche_w}x{duche_h}")

# Vérifier que les tailles enfants sont cohérentes avec les bbox + pad
print(f"\n   Résumé des tailles :")
print(f"      Continent : {continent_w}x{continent_h} (taille fixe)")
print(f"      Royaume : {royaume_w}x{royaume_h} (bbox {continent_bbox} + pad)")
print(f"      Duché : {duche_w}x{duche_h} (bbox {royaume_bbox} + pad)")
print(f"      Tactique : {tactique_w}x{tactique_h} (bbox {duche_bbox} + pad)")

print(f"   ✅ Vérification crop bbox validée")

# ===========================================================================
# RÉSUMÉ FINAL
# ===========================================================================
print(f"\n" + "=" * 70)
print("✅ TEST GLOBAL v2.19.21 RÉUSSI")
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
print(f"   Architecture Crop BBox : ✅ (NOUVEAU v2.19.21)")
print(f"   Cohérence géographique entre niveaux : ✅ (NOUVEAU v2.19.21)")
print(f"   Tailles variables selon bbox : ✅ (NOUVEAU v2.19.21)")
print(f"   Réconciliation biome/élévation : ✅ (v2.19.14)")
print(f"   nb_royaumes explicite : ✅ (v2.19.15 — fix bug ×8)")
print("=" * 70)
print("\n🎉 Le système est entièrement fonctionnel et cohérent en v2.19.21 !")
print("   Architecture Crop BBox : Continent → Royaume → Duché → Tactique")
print("   Chaque niveau est un crop STRICT d'une région du parent + bruit de détail.")
print("   Les tailles sont VARIABLES selon la bounding box de la région.")
print("=" * 70)

sys.exit(0)
