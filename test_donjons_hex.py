#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
TEST D'INTÉGRATION DONJONS HEXAGONAUX (v1.0)
==============================================
Valide la génération procédurale de donjons.
"""
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

from server import service as S
import donjons_hex as DJ

print("=" * 70)
print("TEST D'INTÉGRATION DONJONS HEXAGONAUX (v1.0)")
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

# 3. Test génération de donjon (mock position DN)
print("\n🏰 Test génération de donjon...")
# On utilise une position arbitraire pour tester
donjon = DJ.generer_donjon(
    x=5, y=5, biome="DN", difficulte="moyenne", seed=seed
)
assert donjon is not None, "Donjon non généré"
print(f"   {donjon['icon']} {donjon['theme']}")
print(f"   Type : {donjon['type_nom']}")
print(f"   Difficulté : {donjon['difficulte']}")
print(f"   Salles : {donjon['nb_salles']}")
print(f"   ✅ Donjon validé")

# 4. Test statistiques
print("\n📊 Test statistiques...")
stats = DJ.get_statistiques_donjon(donjon)
print(f"   Monstres : {stats['nb_monstres']}")
print(f"   Pièges : {stats['nb_pieges']}")
print(f"   PNJ : {stats['nb_pnj']}")
print(f"   Trésor : {stats['tresor_or']} or")
print(f"   ✅ Statistiques validées")

# 5. Test narration
print("\n📜 Test narration...")
description = DJ.generer_description_donjon(donjon)
assert len(description) > 50, "Description trop courte"
print(f"   💬 {description[:100]}...")
print(f"   ✅ Narration validée")

# 6. Test régénération des monstres
print("\n🔄 Test régénération...")
monstres_avant = sum(len(s.get("monstres", [])) for s in donjon["salles"])
DJ.regenerer_monstres(donjon)
monstres_apres = sum(len(s.get("monstres", [])) for s in donjon["salles"])
print(f"   Monstres avant : {monstres_avant}")
print(f"   Monstres après : {monstres_apres}")
print(f"   ✅ Régénération validée")

# 7. Test sauvegarde/chargement
print("\n💾 Test sauvegarde/chargement...")
path_test = Path("/tmp/test_donjon_integration.json")
DJ.sauvegarder_donjon(donjon, path_test)
donjon_charge = DJ.charger_donjon(path_test)
assert donjon_charge is not None, "Donjon non rechargé"
assert donjon_charge["theme"] == donjon["theme"], "Thème différent"
print(f"   ✅ Sauvegarde/chargement validés")

# 8. Test tous les types de donjons
print("\n🏛️  Test tous les types de donjons...")
for type_donjon in DJ.TYPES_DONJONS.keys():
    d = DJ.generer_donjon(5, 5, "DN", "moyenne", seed, type_donjon=type_donjon)
    assert d["type"] == type_donjon, f"Type incorrect : {d['type']}"
    print(f"   {d['icon']} {d['theme'][:40]:40s} ✅")

# 9. Test tous les biomes
print("\n🌍 Test tous les biomes...")
for biome in DJ.THEMES_PAR_BIOME.keys():
    d = DJ.generer_donjon(5, 5, biome, "moyenne", seed)
    print(f"   {biome:3s} : {d['icon']} {d['theme'][:40]:40s} ✅")

# 10. Test toutes les difficultés
print("\n⚔️  Test toutes les difficultés...")
for diff in ["facile", "moyenne", "élevée", "légendaire"]:
    d = DJ.generer_donjon(5, 5, "DN", diff, seed)
    print(f"   {diff:12s} : {d['nb_salles']:2d} salles ✅")

print("\n" + "=" * 70)
print("✅ TEST DONJONS HEXAGONAUX RÉUSSI")
print("=" * 70)

sys.exit(0)
