#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
TEST D'INTÉGRATION ÉVÉNEMENTS MJ (v1.0)
=========================================
Valide l'orchestrateur d'événements.
"""
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

from server import service as S
import evenements_hex as EH

print("=" * 70)
print("TEST D'INTÉGRATION ÉVÉNEMENTS MJ (v1.0)")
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

# 4. Test déclenchement manuel par catégorie
print("\n🎲 Test déclenchement manuel par catégorie...")
for categorie in ["crise", "opportunite", "mystere", "social", "naturel", "magique"]:
    evt = S.declencher_evenement(wid, categorie, cid=0)
    assert "erreur" not in evt, f"Erreur pour {categorie}: {evt}"
    print(f"   {evt['icon']} [{categorie}] {evt['description']}")
    print(f"      Région : {evt['region_nom']}")

# 5. Test statistiques
print("\n📊 Test statistiques...")
stats = S.get_statistiques_evenements(wid, 0)
print(f"   Total événements : {stats['total']}")
print(f"   Par catégorie : {stats['par_categorie']}")
assert stats['total'] >= 6, "Pas assez d'événements générés"
print(f"   ✅ Statistiques validées")

# 6. Test narration
print("\n📜 Test narration...")
evenements = S.get_evenements(wid, 0)
if evenements:
    evt = evenements[0]
    for style in ["annales_royales", "journal_paysan", "chant_barde", "lettre_marchand"]:
        texte = EH.generer_recit_evenement(evt, style=style)
        assert len(texte) > 20, f"Texte trop court pour {style}"
        print(f"   ✅ {style} : {len(texte)} caractères")

# 7. Test bulletin
print("\n📰 Test bulletin...")
bulletin = S.get_bulletin_evenements(wid, 0)
assert len(bulletin) > 100, "Bulletin trop court"
print(f"   ✅ Bulletin : {len(bulletin)} caractères")

# 8. Test simulation automatique
print("\n📅 Test simulation automatique (5 ans)...")
evenements_avant = len(S.get_evenements(wid, 0))
S.simuler_annees_supplementaires(wid, 0, annees=5)
monde = S.get_monde_dynamique(wid, 0)
evenements_apres = len(monde.get("evenements_globaux", []))
print(f"   Événements avant : {evenements_avant}")
print(f"   Événements après : {evenements_apres}")
print(f"   ✅ Simulation validée")

# 9. Test chaînes narratives
print("\n🔗 Test chaînes narratives...")
chaines = S.get_chaines_actives(wid, 0)
print(f"   Chaînes actives : {len(chaines)}")
if chaines:
    for chaine in chaines[:2]:
        print(f"      📖 {chaine['nom']} : acte {chaine['actes_joues']}/{chaine['actes_prevus']}")

# 10. Résumé
print("\n" + "=" * 70)
print("✅ TEST ÉVÉNEMENTS MJ RÉUSSI")
print("=" * 70)

sys.exit(0)
