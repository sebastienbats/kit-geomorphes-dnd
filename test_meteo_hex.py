#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
TEST D'INTÉGRATION MÉTÉO HEXAGONALE (v1.0)
============================================
Valide la génération de météo dynamique.
"""
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

from server import service as S
import meteo_hex as MH

print("=" * 70)
print("TEST D'INTÉGRATION MÉTÉO HEXAGONALE (v1.0)")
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

# 3. Test météo à une position
print("\n🌦️  Test météo à (5, 5)...")
meteo = S.get_meteo_actuelle(wid, 5, 5, 0)
assert meteo is not None, "Météo non disponible"
print(f"   {meteo['icon']} {meteo['condition']} ({meteo['saison']}, {meteo['mois']})")
print(f"   ✅ Météo validée")

# 4. Test prévisions
print("\n📅 Test prévisions (3 mois)...")
previsions = S.get_prevision_meteo(wid, 5, 5, 3, 0)
assert len(previsions) == 3, "Prévisions incomplètes"
for p in previsions:
    print(f"   {p['icon']} {p['mois']:12s} : {p['condition']}")
print(f"   ✅ Prévisions validées")

# 5. Test bulletin
print("\n📋 Test bulletin météo...")
bulletin = S.get_bulletin_meteo(wid, 0)
assert len(bulletin) > 100, "Bulletin trop court"
print(f"   ✅ Bulletin : {len(bulletin)} caractères")

# 6. Test narration
print("\n📜 Test narration...")
description = MH.generer_description_meteo(meteo, "Cendrelune")
assert len(description) > 20, "Description trop courte"
print(f"   💬 {description}")
print(f"   ✅ Narration validée")

# 7. Test simulation sur 12 mois
print("\n📆 Simulation sur 12 mois...")
for mois in range(12):
    m = MH.get_meteo_actuelle(
        W["grid_tactique"], W["pol_tactique"],
        5, 5, mois, seed
    )
    if m:
        print(f"   {m['icon']} {m['mois']:12s} : {m['condition']}")

print("\n" + "=" * 70)
print("✅ TEST MÉTÉO RÉUSSI")
print("=" * 70)
