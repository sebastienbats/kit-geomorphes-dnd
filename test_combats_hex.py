#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
TEST D'INTÉGRATION COMBATS HEXAGONAUX (v1.0)
==============================================
Valide le système de combat et son intégration.
"""
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

from server import service as S
import combats_hex as CB

print("=" * 70)
print("TEST D'INTÉGRATION COMBATS HEXAGONAUX (v1.0)")
print("=" * 70)

# 1. Création d'un monde
print("\n🔧 Création d'un monde...")
wid, jid, seed = S.submit_build(42, [{'w': 20, 'h': 14, 'royaumes': 4}], ans=5)
print(f"   ✅ World: {wid}")
time.sleep(20)

# 2. Chargement
W = S.load_world(wid, 0)
assert W is not None, "Monde non chargé"
print(f"   ✅ Monde chargé")

# 3. Monde dynamique
monde = S.get_monde_dynamique(wid, 0)
assert monde is not None, "Monde dynamique non disponible"
print(f"   ✅ Monde dynamique : {len(monde['regions'])} régions")

# 4. Simulation d'une bataille
print("\n⚔️  Simulation d'une bataille...")
region_ids = list(monde['regions'].keys())
if len(region_ids) >= 2:
    r1, r2 = region_ids[0], region_ids[1]
    resultat = S.simuler_bataille(wid, r1, r2, 0)
    
    assert "erreur" not in resultat, f"Erreur : {resultat.get('erreur')}"
    
    print(f"   Type : {resultat['type_nom']}")
    print(f"   {resultat['region_att_nom']} vs {resultat['region_def_nom']}")
    print(f"   Vainqueur : {resultat['vainqueur']}")
    print(f"   Pertes : {resultat['pertes_att']} / {resultat['pertes_def']}")
    print(f"   ✅ Bataille validée")
    
    # 5. Récits narratifs
    print("\n📜 Récits narratifs...")
    for style in ["annales_royales", "journal_paysan", "chant_barde", "lettre_marchand"]:
        texte = S.get_recit_bataille(wid, resultat['id'], 0, style)
        assert len(texte) > 50, f"Récit {style} trop court"
        print(f"   ✅ {style} : {len(texte)} caractères")
    
    # 6. Statistiques
    print("\n📊 Statistiques...")
    stats = S.get_statistiques_batailles(wid, 0)
    assert stats['total'] >= 1, "Pas de batailles enregistrées"
    print(f"   ✅ Total : {stats['total']} bataille(s)")
    print(f"   ✅ Pertes totales : {stats['pertes_totales']}")
    
    # 7. Bulletin
    print("\n📰 Bulletin...")
    bulletin = S.get_bulletin_batailles(wid, 0)
    assert len(bulletin) > 100, "Bulletin trop court"
    print(f"   ✅ Bulletin : {len(bulletin)} caractères")
    
    # 8. Occupation temporaire
    if resultat.get("victoire_decisive") and resultat.get("vainqueur") == "attaquant":
        region_def = monde['regions'].get(r2)
        if region_def and region_def.get("occupation"):
            print(f"\n🏴 Occupation temporaire détectée :")
            print(f"   {region_def['nom']} occupée par {region_def['occupation']['par_region_nom']}")
            print(f"   Jusqu'à l'an {region_def['occupation']['fin_annee']}")
            print(f"   ✅ Occupation validée")

# 9. Batailles automatiques
print("\n🎲 Batailles automatiques...")
monde_avant = len(monde.get("batailles", []))
# Simuler une année supplémentaire
S.simuler_annees_supplementaires(wid, 0, annees=1)
monde = S.get_monde_dynamique(wid, 0)
monde_apres = len(monde.get("batailles", []))
print(f"   Batailles avant : {monde_avant}")
print(f"   Batailles après : {monde_apres}")
print(f"   ✅ Batailles automatiques : {monde_apres - monde_avant} nouvelle(s)")

# 10. Résumé
print("\n" + "=" * 70)
print("✅ TEST COMBATS HEXAGONAUX RÉUSSI")
print("=" * 70)

sys.exit(0)
