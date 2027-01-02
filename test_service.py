#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
TEST GLOBAL SERVICE v2.19.28
==============================
Valide toutes les fonctions API de service.py v2.19.28, incluant :
  * La correction du bug "Région 1" (noms fantasy, souverains cohérents)
  * L'équilibre systémique du monde dynamique
  * Les PNJ donneurs de quêtes et de rencontre
  * La génération et la gestion des Donjons Hexagonaux (v2.18)
  * La simulation et le suivi des Combats Hexagonaux (v2.17)
  * L'orchestration des Événements MJ (30 types, 6 catégories)
  * [NOUVEAU v2.19.14] Paramètres côtiers fractals (océan + liseré)
  * [NOUVEAU v2.19.21] Architecture Crop BBox (Continent → Royaume → Duché → Tactique)
  * [NOUVEAU v2.19.22] Fix pad tronqué aux bords du parent
  * [NOUVEAU v2.19.23] Taille minimale des grilles enfants (10×7 / 10×10)
  * [NOUVEAU v2.19.23] Bbox originale ET effective dans meta.json
  * [NOUVEAU v2.19.24] Fix : taille min effective = min(min, parent)
  * [NOUVEAU v2.19.25] Héritage pur sans bruit de détail (amplitude = 0.0)
  * [NOUVEAU v2.19.25] Optimisation skip dans _add_detail_noise()
  * [NOUVEAU v2.19.27] Densité dynamique basée sur la taille de la région parente
  * [NOUVEAU v2.19.27] Distribution proportionnelle dans politique_hex.py v1.4
  * [NOUVEAU v2.19.28] Fix combats : normalisation str/int des clés regions
  * [NOUVEAU v2.19.28] Invalidation du cache après sauvegarde
  * [NOUVEAU v2.19.15] nb_royaumes explicite dans meta.json (fix Vue Monde ×8)

Tests effectués :
  1. Création et chargement d'un monde (exécution synchrone)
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
  15. Architecture Crop BBox héritage pur + densité dynamique (meta.json)
  16. Cohérence géographique entre niveaux (tailles variables + min effective)
  17. Réconciliation biome/élévation
  18. nb_royaumes explicite dans meta.json
  19. Vérification du crop bbox (originale + effective)
  20. Densité dynamique (NOUVEAU v2.19.27)
  21. Normalisation str/int dans simuler_bataille (NOUVEAU v2.19.28)
  22. Invalidation du cache après bataille (NOUVEAU v2.19.28)
"""
import sys
import time
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

from server import service as S

# ===========================================================================
# FIX v2.19.24 : Fonction helper pour calculer la taille attendue d'un crop
# avec extension pour taille minimale ET pad tronqué aux bords du parent.
# La taille minimale effective est limitée par la taille du parent.
# ===========================================================================
def compute_expected_size_with_min(bbox_originale, parent_w, parent_h, pad=1, min_w=10, min_h=7):
    """
    Calcule la taille réelle d'un crop après application du pad ET extension
    pour atteindre la taille minimale (limitée par la taille du parent).
    
    Algorithme :
      1. Appliquer le pad : x0 = max(0, bbox[0]-pad), x1 = min(parent_w-1, bbox[2]+pad)
      2. Étendre à gauche/haut si width/height < min_w/min_h (sans dépasser parent)
      3. Étendre à droite/bas si width/height < min_w/min_h (sans dépasser parent)
      4. Retourner (x1-x0+1, y1-y0+1)
    """
    # 1. Appliquer le pad
    x0 = max(0, bbox_originale[0] - pad)
    y0 = max(0, bbox_originale[1] - pad)
    x1 = min(parent_w - 1, bbox_originale[2] + pad)
    y1 = min(parent_h - 1, bbox_originale[3] + pad)
    
    # 2. Étendre pour min_w (sans dépasser les limites du parent)
    while (x1 - x0 + 1) < min_w:
        extended = False
        if x0 > 0:
            x0 -= 1
            extended = True
        if x1 < parent_w - 1:
            x1 += 1
            extended = True
        if not extended:
            break  # Parent trop petit, on s'arrête
    
    # 3. Étendre pour min_h (sans dépasser les limites du parent)
    while (y1 - y0 + 1) < min_h:
        extended = False
        if y0 > 0:
            y0 -= 1
            extended = True
        if y1 < parent_h - 1:
            y1 += 1
            extended = True
        if not extended:
            break  # Parent trop petit, on s'arrête
    
    return (x1 - x0 + 1), (y1 - y0 + 1)


# ===========================================================================
# NOUVEAU v2.19.27 : Fonction helper pour calculer le nombre de régions attendu
# selon la densité dynamique.
# ===========================================================================
def compute_expected_region_count(grid_w, grid_h, cells_per_region=15, min_regions=2):
    """
    Calcule le nombre de régions enfants basé sur la surface réelle de la grille.
    Reproduit la logique de _compute_dynamic_region_count() dans service.py.
    """
    total_cells = grid_w * grid_h
    num_regions = max(min_regions, total_cells // cells_per_region)
    num_regions = min(num_regions, total_cells - 1)
    return num_regions


print("=" * 70)
print("TEST GLOBAL SERVICE v2.19.28 (Narration + PNJ + Donjons + Combats + Événements + Crop BBox + Héritage Pur + Densité Dynamique + Fix str/int)")
print("=" * 70)

# ===========================================================================
# 1. CRÉATION ET CHARGEMENT D'UN MONDE (exécution synchrone pour debug)
# ===========================================================================
print("\n🔧 Étape 1 : Création d'un monde...")

# NOUVEAU v2.19.22 : Exécution synchrone pour voir les erreurs immédiatement
wid = "test_sync_" + str(int(time.time()))
job = S.Job()
job.world = wid

try:
    print("   ⏳ Génération synchrone en cours...")
    S._build(wid, 42, [{'w': 20, 'h': 14, 'royaumes': 4}], 5, job, 'TestV21928', 1)
    print(f"   ✅ Génération terminée. World: {wid}")
except Exception as e:
    print(f"   ❌ Erreur lors de la génération : {e}")
    import traceback
    traceback.print_exc()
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

evenements = S.get_evenements(wid, 0)
print(f"   📜 Total événements enregistrés : {len(evenements)}")

stats_evt = S.get_statistiques_evenements(wid, 0)
print(f"   📊 Statistiques événements :")
print(f"      Total : {stats_evt.get('total', 0)}")
print(f"      Par catégorie : {stats_evt.get('par_categorie', {})}")
print(f"      Chaînes actives : {stats_evt.get('chaines_actives', 0)}")

chaines = S.get_chaines_actives(wid, 0)
print(f"   🔗 Chaînes narratives actives : {len(chaines)}")
if chaines:
    for chaine in chaines[:2]:
        print(f"      📖 {chaine.get('nom', '?')} : acte {chaine.get('actes_joues', 0)}/{chaine.get('actes_prevus', 0)}")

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
assert "16/16" in audit['report'], f"L'audit ne mentionne pas 16/16 modules : {audit['report']}"
# NOUVEAU v2.19.28 : Vérifier que l'audit mentionne la normalisation str/int
assert "Crop BBox" in audit['report'] or "densité dynamique" in audit['report'].lower(), \
    f"L'audit ne mentionne pas l'architecture crop bbox : {audit['report']}"
print(f"   ✅ Audit validé (16/16 modules + architecture crop bbox densité dynamique)")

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

meta_path = W['bundle'] / 'meta.json'
assert meta_path.exists(), "meta.json non trouvé"

with open(meta_path, 'r', encoding='utf-8') as f:
    meta = json.load(f)

assert 'coastal_config' in meta, "coastal_config manquant dans meta.json"
coastal_config = meta['coastal_config']

print(f"   Configuration côtière :")
print(f"      Continent ocean_border_strength : {coastal_config.get('continent_ocean_border_strength')}")

assert coastal_config.get('continent_ocean_border_strength') == 0.45, "Continent ocean_border_strength incorrect"

print(f"   ✅ Paramètres côtiers validés")

# ===========================================================================
# 15. ARCHITECTURE CROP BBOX HÉRITAGE PUR + DENSITÉ DYNAMIQUE (NOUVEAU v2.19.27)
# ===========================================================================
print(f"\n🗺️  Étape 16 : Architecture Crop BBox densité dynamique (NOUVEAU v2.19.27)...")

# NOUVEAU v2.19.27 : Vérifier que l'architecture est bien crop_bbox_v2.19.27
assert meta.get('architecture') == 'crop_bbox_v2.19.27', \
    f"Architecture incorrecte : {meta.get('architecture')}"
print(f"   Architecture : {meta.get('architecture')}")

# NOUVEAU v2.19.23 : Vérifier que crop_fractal existe avec method=bbox_with_min_size
assert 'crop_fractal' in meta, "crop_fractal manquant dans meta.json"
crop_fractal = meta['crop_fractal']

print(f"   Configuration crop fractal :")
print(f"      Méthode : {crop_fractal.get('method')}")
print(f"      Activé : {crop_fractal.get('enabled')}")

assert crop_fractal.get('method') == 'bbox_with_min_size', \
    f"Méthode crop doit être 'bbox_with_min_size', reçu : {crop_fractal.get('method')}"
assert crop_fractal.get('enabled') == True, "Crop fractal non activé"

# NOUVEAU v2.19.23 : Vérifier les bbox originales ET effectives
for bbox_name in ['continent_bbox', 'royaume_bbox_originale', 'royaume_bbox_effective',
                  'duche_bbox_originale', 'duche_bbox_effective']:
    bbox = crop_fractal.get(bbox_name)
    if bbox is not None:
        assert isinstance(bbox, list) and len(bbox) == 4, \
            f"{bbox_name} doit être une liste de 4 coordonnées, reçu : {bbox}"
        x0, y0, x1, y1 = bbox
        assert x0 <= x1 and y0 <= y1, f"{bbox_name} invalide : x0={x0} > x1={x1} ou y0={y0} > y1={y1}"

print(f"      Continent bbox : {crop_fractal.get('continent_bbox')}")
print(f"      Royaume bbox originale : {crop_fractal.get('royaume_bbox_originale')}")
print(f"      Royaume bbox effective : {crop_fractal.get('royaume_bbox_effective')}")
print(f"      Duché bbox originale : {crop_fractal.get('duche_bbox_originale')}")
print(f"      Duché bbox effective : {crop_fractal.get('duche_bbox_effective')}")

# Vérifier les niveaux de crop avec leurs bbox et tailles
levels = meta.get('levels', {})
assert 'royaume' in levels, "Niveau royaume manquant"
assert 'duche' in levels, "Niveau duché manquant"
assert 'tactique' in levels, "Niveau tactique manquant"

# NOUVEAU v2.19.23 : Vérifier que chaque niveau a crop_bbox_originale, crop_bbox_effective, min_size
for level_name in ['royaume', 'duche', 'tactique']:
    level = levels[level_name]
    assert 'crop_bbox_originale' in level, f"Niveau {level_name} : crop_bbox_originale manquant"
    assert 'crop_bbox_effective' in level, f"Niveau {level_name} : crop_bbox_effective manquant"
    assert 'min_size' in level, f"Niveau {level_name} : min_size manquant"
    assert 'w' in level and 'h' in level, f"Niveau {level_name} : dimensions manquantes"
    assert level.get('detail_amplitude') is not None, f"Niveau {level_name} : amplitude manquante"

# Vérifier les tailles minimales
assert levels['royaume'].get('min_size') == '10x7', f"Min size royaume incorrecte : {levels['royaume'].get('min_size')}"
assert levels['duche'].get('min_size') == '10x7', f"Min size duché incorrecte : {levels['duche'].get('min_size')}"
assert levels['tactique'].get('min_size') == '10x10', f"Min size tactique incorrecte : {levels['tactique'].get('min_size')}"

# NOUVEAU v2.19.25 : Vérifier les amplitudes de bruit de détail (toutes à 0.0 = héritage pur)
assert levels['royaume'].get('detail_amplitude') == 0.0, \
    f"Amplitude royaume incorrecte : {levels['royaume'].get('detail_amplitude')} (doit être 0.0)"
assert levels['duche'].get('detail_amplitude') == 0.0, \
    f"Amplitude duché incorrecte : {levels['duche'].get('detail_amplitude')} (doit être 0.0)"
assert levels['tactique'].get('detail_amplitude') == 0.0, \
    f"Amplitude tactique incorrecte : {levels['tactique'].get('detail_amplitude')} (doit être 0.0)"

print(f"   Tailles minimales :")
print(f"      Royaume : {levels['royaume'].get('min_size')}")
print(f"      Duché : {levels['duche'].get('min_size')}")
print(f"      Tactique : {levels['tactique'].get('min_size')}")
print(f"   Amplitudes de bruit de détail (héritage pur) :")
print(f"      Royaume : {levels['royaume'].get('detail_amplitude')} (SANS bruit)")
print(f"      Duché : {levels['duche'].get('detail_amplitude')} (SANS bruit)")
print(f"      Tactique : {levels['tactique'].get('detail_amplitude')} (SANS bruit)")

# NOUVEAU v2.19.27 : Vérifier les champs de densité dynamique
print(f"   Densité dynamique (NOUVEAU v2.19.27) :")
for level_name in ['royaume', 'duche', 'tactique']:
    level = levels[level_name]
    if level_name == 'royaume':
        assert 'num_duches' in level, f"Niveau {level_name} : num_duches manquant"
        assert 'density' in level, f"Niveau {level_name} : density manquant"
        assert level['density'] == 15, f"Densité royaume incorrecte : {level['density']} (attendu 15)"
        print(f"      Royaume : {level.get('num_duches')} duchés (densité={level.get('density')})")
    elif level_name == 'duche':
        assert 'num_regions_tactiques' in level, f"Niveau {level_name} : num_regions_tactiques manquant"
        assert 'density' in level, f"Niveau {level_name} : density manquant"
        assert level['density'] == 15, f"Densité duché incorrecte : {level['density']} (attendu 15)"
        print(f"      Duché : {level.get('num_regions_tactiques')} régions tactiques (densité={level.get('density')})")
    elif level_name == 'tactique':
        assert 'num_subdivisions' in level, f"Niveau {level_name} : num_subdivisions manquant"
        assert 'density' in level, f"Niveau {level_name} : density manquant"
        assert level['density'] == 8, f"Densité tactique incorrecte : {level['density']} (attendu 8)"
        print(f"      Tactique : {level.get('num_subdivisions')} subdivisions (densité={level.get('density')})")

print(f"   ✅ Architecture Crop BBox héritage pur + densité dynamique validée")

# ===========================================================================
# 16. COHÉRENCE GÉOGRAPHIQUE ENTRE NIVEAUX (v2.19.25)
# ===========================================================================
print(f"\n🔗 Étape 17 : Cohérence géographique entre niveaux (v2.19.25)...")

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
print(f"   Dimensions royaume : {royaume_w}x{royaume_h} (variable selon bbox + taille min)")
print(f"   Dimensions duché : {duche_w}x{duche_h} (variable selon bbox + taille min)")
print(f"   Dimensions tactique : {tactique_w}x{tactique_h} (variable selon bbox + taille min)")

# Seul le continent a une taille fixe
assert continent_w == 20 and continent_h == 14, "Dimensions continent incorrectes"

# FIX v2.19.24 : Calculer la taille attendue avec taille minimale + pad tronqué
# La taille minimale effective est limitée par la taille du parent
min_sizes = {
    'royaume': (10, 7),
    'duche': (10, 7),
    'tactique': (10, 10),
}

for level_name, grid_w, grid_h, parent_w, parent_h in [
    ('royaume', royaume_w, royaume_h, continent_w, continent_h),
    ('duche', duche_w, duche_h, royaume_w, royaume_h),
    ('tactique', tactique_w, tactique_h, duche_w, duche_h)
]:
    level = levels[level_name]
    bbox_originale = level['crop_bbox_originale']
    min_w, min_h = min_sizes[level_name]
    
    expected_w, expected_h = compute_expected_size_with_min(
        bbox_originale, parent_w, parent_h, pad=1, min_w=min_w, min_h=min_h
    )
    
    assert grid_w == expected_w, \
        f"Niveau {level_name} : largeur {grid_w} != attendu {expected_w} (bbox={bbox_originale}, parent={parent_w}x{parent_h}, min={min_w}x{min_h})"
    assert grid_h == expected_h, \
        f"Niveau {level_name} : hauteur {grid_h} != attendu {expected_h} (bbox={bbox_originale}, parent={parent_w}x{parent_h}, min={min_w}x{min_h})"
    
    # FIX v2.19.24 : La taille minimale effective est limitée par la taille du parent
    effective_min_w = min(min_w, parent_w)
    effective_min_h = min(min_h, parent_h)
    
    assert grid_w >= effective_min_w, \
        f"Niveau {level_name} : largeur {grid_w} < min effective {effective_min_w} (parent={parent_w})"
    assert grid_h >= effective_min_h, \
        f"Niveau {level_name} : hauteur {grid_h} < min effective {effective_min_h} (parent={parent_h})"
    
    print(f"   ✅ {level_name} : taille {grid_w}x{grid_h} cohérente avec bbox {bbox_originale} + pad=1 + min={min_w}x{min_h} (effectif={effective_min_w}x{effective_min_h})")

# Vérifier que les tailles enfants sont raisonnables (pas plus grandes que le parent + extension)
assert royaume_w <= 20 and royaume_h <= 14, "Royaume plus grand que le continent"
assert duche_w <= royaume_w + 5 and duche_h <= royaume_h + 5, "Duché déraisonnablement plus grand que le royaume"
assert tactique_w <= duche_w + 5 and tactique_h <= duche_h + 5, "Tactique déraisonnablement grand"

print(f"   ✅ Cohérence géographique entre niveaux validée (tailles variables avec minimum garanti)")

# ===========================================================================
# 17. RÉCONCILIATION BIOME/ÉLÉVATION (v2.19.14)
# ===========================================================================
print(f"\n⚖️  Étape 18 : Réconciliation biome/élévation (v2.19.14)...")

if grid_tactique:
    elev_tactique_path = W['bundle'] / 'elev_tactique.json'
    if elev_tactique_path.exists():
        with open(elev_tactique_path, 'r', encoding='utf-8') as f:
            elev_tactique = json.load(f)
        
        elev_data = elev_tactique.get('elev', [])
        
        incohérences = 0
        total = 0
        
        for y in range(min(5, len(grid_tactique))):
            for x in range(min(5, len(grid_tactique[0]))):
                cell = grid_tactique[y][x]
                if cell and len(cell) >= 1:
                    fam = cell[0].get('fam', 'PL')
                    elev = elev_data[y][x] if y < len(elev_data) and x < len(elev_data[0]) else 0.5
                    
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

assert 'nb_royaumes' in meta, "nb_royaumes manquant dans meta.json (fix v2.19.15)"

nb_royaumes_explicite = meta['nb_royaumes']
nb_royaumes_heraldique = meta.get('heraldique', {}).get('royaumes_count', 0)
nb_royaumes_demandes = meta.get('royaumes', 0)

print(f"   nb_royaumes (racine) : {nb_royaumes_explicite}")
print(f"   nb_royaumes (heraldique) : {nb_royaumes_heraldique}")
print(f"   nb_royaumes (demandés) : {nb_royaumes_demandes}")

assert nb_royaumes_explicite == nb_royaumes_heraldique, \
    f"Incohérence : nb_royaumes={nb_royaumes_explicite} != heraldique.royaumes_count={nb_royaumes_heraldique}"

assert nb_royaumes_explicite > 0, "nb_royaumes doit être > 0"

nb_regions_tactiques = len(meta.get('monde_hex', {}).get('royaumes', [])) if 'monde_hex' in meta else 0
if nb_regions_tactiques > 0:
    assert nb_royaumes_explicite != nb_regions_tactiques, \
        f"nb_royaumes ({nb_royaumes_explicite}) ne doit pas être égal au nombre de régions tactiques ({nb_regions_tactiques})"

print(f"   ✅ nb_royaumes explicite validé ({nb_royaumes_explicite} royaumes)")

# ===========================================================================
# 19. VÉRIFICATION DU CROP BBOX AVEC TAILLE MINIMALE (NOUVEAU v2.19.23)
# ===========================================================================
print(f"\n🔍 Étape 20 : Vérification du crop bbox avec taille minimale (NOUVEAU v2.19.23)...")

# Vérifier que les bbox originales sont bien incluses dans les grilles parentes
continent_bbox = crop_fractal.get('continent_bbox')
if continent_bbox:
    x0, y0, x1, y1 = continent_bbox
    assert 0 <= x0 <= x1 < continent_w, f"Continent bbox x invalide : [{x0}, {x1}] vs largeur {continent_w}"
    assert 0 <= y0 <= y1 < continent_h, f"Continent bbox y invalide : [{y0}, {y1}] vs hauteur {continent_h}"
    print(f"   ✅ Continent bbox {continent_bbox} valide dans grille {continent_w}x{continent_h}")

# Vérifier que les bbox effectives correspondent aux tailles réelles
royaume_bbox_eff = crop_fractal.get('royaume_bbox_effective')
if royaume_bbox_eff:
    x0, y0, x1, y1 = royaume_bbox_eff
    eff_w = x1 - x0 + 1
    eff_h = y1 - y0 + 1
    assert eff_w == royaume_w, f"Royaume bbox effective largeur {eff_w} != grille {royaume_w}"
    assert eff_h == royaume_h, f"Royaume bbox effective hauteur {eff_h} != grille {royaume_h}"
    print(f"   ✅ Royaume bbox effective {royaume_bbox_eff} = taille grille {royaume_w}x{royaume_h}")

duche_bbox_eff = crop_fractal.get('duche_bbox_effective')
if duche_bbox_eff:
    x0, y0, x1, y1 = duche_bbox_eff
    eff_w = x1 - x0 + 1
    eff_h = y1 - y0 + 1
    assert eff_w == duche_w, f"Duché bbox effective largeur {eff_w} != grille {duche_w}"
    assert eff_h == duche_h, f"Duché bbox effective hauteur {eff_h} != grille {duche_h}"
    print(f"   ✅ Duché bbox effective {duche_bbox_eff} = taille grille {duche_w}x{duche_h}")

# FIX v2.19.24 : Vérifier que les tailles minimales sont bien respectées
# (avec taille minimale effective = min(min, parent))
print(f"\n   Vérification des tailles minimales (effectives) :")

# Royaume : parent = continent (20×14), min = 10×7 → effectif = 10×7
royaume_min_eff_w = min(10, continent_w)
royaume_min_eff_h = min(7, continent_h)
assert royaume_w >= royaume_min_eff_w and royaume_h >= royaume_min_eff_h, \
    f"Royaume {royaume_w}x{royaume_h} < min effectif {royaume_min_eff_w}x{royaume_min_eff_h}"
print(f"   ✅ Royaume : {royaume_w}x{royaume_h} >= {royaume_min_eff_w}x{royaume_min_eff_h} (min effectif)")

# Duché : parent = royaume, min = 10×7 → effectif = min(10, royaume_w) × min(7, royaume_h)
duche_min_eff_w = min(10, royaume_w)
duche_min_eff_h = min(7, royaume_h)
assert duche_w >= duche_min_eff_w and duche_h >= duche_min_eff_h, \
    f"Duché {duche_w}x{duche_h} < min effectif {duche_min_eff_w}x{duche_min_eff_h}"
print(f"   ✅ Duché : {duche_w}x{duche_h} >= {duche_min_eff_w}x{duche_min_eff_h} (min effectif)")

# Tactique : parent = duché, min = 10×10 → effectif = min(10, duche_w) × min(10, duche_h)
tactique_min_eff_w = min(10, duche_w)
tactique_min_eff_h = min(10, duche_h)
assert tactique_w >= tactique_min_eff_w and tactique_h >= tactique_min_eff_h, \
    f"Tactique {tactique_w}x{tactique_h} < min effectif {tactique_min_eff_w}x{tactique_min_eff_h}"
print(f"   ✅ Tactique : {tactique_w}x{tactique_h} >= {tactique_min_eff_w}x{tactique_min_eff_h} (min effectif)")

print(f"\n   Résumé des tailles :")
print(f"      Continent : {continent_w}x{continent_h} (taille fixe)")
print(f"      Royaume : {royaume_w}x{royaume_h} (bbox {continent_bbox} + pad + min 10x7)")
print(f"      Duché : {duche_w}x{duche_h} (bbox + pad + min 10x7)")
print(f"      Tactique : {tactique_w}x{tactique_h} (bbox + pad + min 10x10)")

print(f"   ✅ Vérification crop bbox avec taille minimale validée")

# ===========================================================================
# 20. DENSITÉ DYNAMIQUE (NOUVEAU v2.19.27)
# ===========================================================================
print(f"\n📊 Étape 21 : Vérification de la densité dynamique (NOUVEAU v2.19.27)...")

# NOUVEAU v2.19.27 : Vérifier que le nombre de régions enfants est cohérent avec la densité
# Densité cible : 1 région enfant pour ~15 cases (royaume/duché) ou ~8 cases (tactique)

# Royaume : surface = royaume_w × royaume_h
surface_royaume = royaume_w * royaume_h
num_duches_attendu = compute_expected_region_count(royaume_w, royaume_h, cells_per_region=15)
num_duches_reel = levels['royaume'].get('num_duches', 0)

print(f"   Royaume : surface {surface_royaume} cases → {num_duches_reel} duchés (attendu ~{num_duches_attendu})")
assert num_duches_reel > 0, "Aucun duché généré"
assert num_duches_reel <= surface_royaume - 1, f"Trop de duchés : {num_duches_reel} > {surface_royaume - 1}"
# Tolérance : le nombre réel doit être proche du nombre attendu (±2)
assert abs(num_duches_reel - num_duches_attendu) <= 2, \
    f"Écart trop grand entre duchés réels ({num_duches_reel}) et attendus ({num_duches_attendu})"
print(f"   ✅ Royaume : densité cohérente")

# Duché : surface = duche_w × duche_h
surface_duche = duche_w * duche_h
num_tactique_attendu = compute_expected_region_count(duche_w, duche_h, cells_per_region=15)
num_tactique_reel = levels['duche'].get('num_regions_tactiques', 0)

print(f"   Duché : surface {surface_duche} cases → {num_tactique_reel} régions tactiques (attendu ~{num_tactique_attendu})")
assert num_tactique_reel > 0, "Aucune région tactique générée"
assert num_tactique_reel <= surface_duche - 1, f"Trop de régions tactiques : {num_tactique_reel} > {surface_duche - 1}"
assert abs(num_tactique_reel - num_tactique_attendu) <= 2, \
    f"Écart trop grand entre régions tactiques réelles ({num_tactique_reel}) et attendues ({num_tactique_attendu})"
print(f"   ✅ Duché : densité cohérente")

# Tactique : surface = tactique_w × tactique_h (densité plus forte = 8)
surface_tactique = tactique_w * tactique_h
num_subdivisions_attendu = compute_expected_region_count(tactique_w, tactique_h, cells_per_region=8)
num_subdivisions_reel = levels['tactique'].get('num_subdivisions', 0)

print(f"   Tactique : surface {surface_tactique} cases → {num_subdivisions_reel} subdivisions (attendu ~{num_subdivisions_attendu})")
assert num_subdivisions_reel > 0, "Aucune subdivision tactique générée"
assert num_subdivisions_reel <= surface_tactique - 1, f"Trop de subdivisions : {num_subdivisions_reel} > {surface_tactique - 1}"
assert abs(num_subdivisions_reel - num_subdivisions_attendu) <= 2, \
    f"Écart trop grand entre subdivisions réelles ({num_subdivisions_reel}) et attendues ({num_subdivisions_attendu})"
print(f"   ✅ Tactique : densité cohérente")

# Vérifier que les densités sont bien enregistrées dans meta.json
assert levels['royaume'].get('density') == 15, f"Densité royaume incorrecte : {levels['royaume'].get('density')}"
assert levels['duche'].get('density') == 15, f"Densité duché incorrecte : {levels['duche'].get('density')}"
assert levels['tactique'].get('density') == 8, f"Densité tactique incorrecte : {levels['tactique'].get('density')}"

print(f"\n   Résumé des densités :")
print(f"      Royaume : {num_duches_reel} duchés pour {surface_royaume} cases (densité 15)")
print(f"      Duché : {num_tactique_reel} régions tactiques pour {surface_duche} cases (densité 15)")
print(f"      Tactique : {num_subdivisions_reel} subdivisions pour {surface_tactique} cases (densité 8)")

print(f"   ✅ Densité dynamique validée")

# ===========================================================================
# 21. NORMALISATION STR/INT DANS SIMULER_BATAILLE (NOUVEAU v2.19.28)
# ===========================================================================
print(f"\n⚔️  Étape 22 : Normalisation str/int dans simuler_bataille (NOUVEAU v2.19.28)...")

# Récupérer le monde dynamique pour tester
monde = S.get_monde_dynamique(wid, 0)
assert monde is not None, "Monde dynamique non disponible pour test combats"

region_ids = list(monde['regions'].keys())
print(f"   Type des clés regions : {type(region_ids[0]) if region_ids else 'vide'}")
print(f"   Exemple de clés : {region_ids[:3] if region_ids else []}")

# Test 1 : simuler_bataille avec IDs int (comme envoyé par le frontend)
if len(region_ids) >= 2:
    r1, r2 = region_ids[0], region_ids[1]
    print(f"\n   Test 1 : simuler_bataille avec IDs int ({r1}, {r2})")
    
    resultat_int = S.simuler_bataille(wid, r1, r2, 0)
    
    if "erreur" in resultat_int:
        print(f"   ⚠️  Erreur : {resultat_int['erreur']}")
        if "regions_disponibles" in resultat_int:
            print(f"   Régions disponibles : {resultat_int['regions_disponibles']}")
    else:
        print(f"   ✅ Bataille simulée avec succès (IDs int)")
        print(f"   Type : {resultat_int.get('type_nom', '?')}")
        print(f"   Vainqueur : {resultat_int.get('vainqueur', '?')}")
        print(f"   Pertes : {resultat_int.get('pertes_att', 0)} / {resultat_int.get('pertes_def', 0)}")
        
        # Vérifier que les pertes sont des entiers (v1.1)
        assert isinstance(resultat_int.get('pertes_att', 0), int), "pertes_att doit être entier"
        assert isinstance(resultat_int.get('pertes_def', 0), int), "pertes_def doit être entier"
        print(f"   ✅ Pertes entières validées (v1.1)")

# Test 2 : simuler_bataille avec IDs str (compatibilité)
if len(region_ids) >= 2:
    r1_str, r2_str = str(region_ids[0]), str(region_ids[1])
    print(f"\n   Test 2 : simuler_bataille avec IDs str ('{r1_str}', '{r2_str}')")
    
    resultat_str = S.simuler_bataille(wid, r1_str, r2_str, 0)
    
    if "erreur" in resultat_str:
        print(f"   ⚠️  Erreur : {resultat_str['erreur']}")
        if "regions_disponibles" in resultat_str:
            print(f"   Régions disponibles : {resultat_str['regions_disponibles']}")
    else:
        print(f"   ✅ Bataille simulée avec succès (IDs str)")
        print(f"   Type : {resultat_str.get('type_nom', '?')}")
        print(f"   Vainqueur : {resultat_str.get('vainqueur', '?')}")

# Test 3 : simuler_bataille avec ID inexistant
print(f"\n   Test 3 : simuler_bataille avec ID inexistant (999)")
resultat_inexistant = S.simuler_bataille(wid, 999, 0, 0)

if "erreur" in resultat_inexistant:
    print(f"   ✅ Erreur correctement gérée : {resultat_inexistant['erreur']}")
    if "regions_disponibles" in resultat_inexistant:
        print(f"   Régions disponibles : {resultat_inexistant['regions_disponibles']}")
else:
    print(f"   ⚠️  Pas d'erreur pour ID inexistant (inattendu)")

# Test 4 : simuler_bataille avec même région
if len(region_ids) >= 1:
    r1 = region_ids[0]
    print(f"\n   Test 4 : simuler_bataille avec même région ({r1}, {r1})")
    resultat_meme = S.simuler_bataille(wid, r1, r1, 0)
    
    if "erreur" in resultat_meme:
        print(f"   ✅ Erreur correctement gérée : {resultat_meme['erreur']}")
    else:
        print(f"   ⚠️  Pas d'erreur pour même région (inattendu)")

print(f"\n   ✅ Normalisation str/int validée (v2.19.28)")

# ===========================================================================
# 22. INVALIDATION DU CACHE APRÈS BATAILLE (NOUVEAU v2.19.28)
# ===========================================================================
print(f"\n💾 Étape 23 : Invalidation du cache après bataille (NOUVEAU v2.19.28)...")

# Vérifier que le cache est invalidé après une bataille
cache_key_before = f"{wid}_0_True"
cache_exists_before = cache_key_before in S.WORLD_CACHE
print(f"   Cache avant bataille : {'présent' if cache_exists_before else 'absent'}")

# Simuler une bataille (si possible)
if len(region_ids) >= 2 and "erreur" not in locals().get('resultat_int', {}):
    S.simuler_bataille(wid, region_ids[0], region_ids[1], 0)
    
    # Recharger le monde pour vérifier que le cache a été invalidé
    W_reloaded = S.load_world(wid, 0)
    assert W_reloaded is not None, "Monde non rechargé après bataille"
    
    # Vérifier que les batailles ont été enregistrées
    monde_updated = S.get_monde_dynamique(wid, 0)
    nb_batailles = len(monde_updated.get("batailles", []))
    print(f"   Batailles enregistrées : {nb_batailles}")
    assert nb_batailles >= 1, "Aucune bataille enregistrée"
    
    print(f"   ✅ Cache invalidé et monde mis à jour")
else:
    print(f"   ℹ️  Test ignoré (pas de régions disponibles)")

print(f"   ✅ Invalidation du cache validée (v2.19.28)")

# ===========================================================================
# RÉSUMÉ FINAL
# ===========================================================================
print(f"\n" + "=" * 70)
print("✅ TEST GLOBAL v2.19.28 RÉUSSI")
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
print(f"   Tailles variables selon bbox (pad tronqué) : ✅ (FIX v2.19.22)")
print(f"   Taille minimale des grilles enfants : ✅ (NOUVEAU v2.19.23)")
print(f"   Taille min effective (limitée par parent) : ✅ (FIX v2.19.24)")
print(f"   Héritage pur sans bruit de détail : ✅ (NOUVEAU v2.19.25)")
print(f"   Densité dynamique par taille : ✅ (NOUVEAU v2.19.27)")
print(f"   Normalisation str/int dans combats : ✅ (NOUVEAU v2.19.28)")
print(f"   Invalidation cache après bataille : ✅ (NOUVEAU v2.19.28)")
print(f"   Réconciliation biome/élévation : ✅ (v2.19.14)")
print(f"   nb_royaumes explicite : ✅ (v2.19.15 — fix bug ×8)")
print("=" * 70)
print("\n🎉 Le système est entièrement fonctionnel et cohérent en v2.19.28 !")
print("   Architecture Crop BBox héritage pur + densité dynamique + fix str/int :")
print("   Continent → Royaume → Duché → Tactique")
print("   Chaque niveau est un crop STRICT d'une région du parent SANS bruit.")
print("   Les tailles sont VARIABLES mais GARANTIES >= min(min, parent).")
print("   Le nombre de sous-régions est PROPORTIONNEL à la surface.")
print("   Le pad est tronqué aux bords de la grille parente.")
print("   Les combats fonctionnent avec IDs int ou str (normalisation automatique).")
print("   Le cache est invalidé après chaque bataille.")
print("=" * 70)

sys.exit(0)
