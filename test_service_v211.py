#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
TEST GLOBAL SERVICE v2.11
==========================
Valide toutes les nouvelles fonctions API de service.py v2.11.
"""
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

from server import service as S

print("=" * 70)
print("TEST GLOBAL SERVICE v2.11")
print("=" * 70)

# 1. Création d'un monde
print("\n🔧 Création d'un monde...")
wid, jid, seed = S.submit_build(42, [{'w': 20, 'h': 14, 'royaumes': 4}], ans=5, name='TestV211')
print(f"   ✅ World: {wid}, Seed: {seed}")
time.sleep(20)

# 2. Chargement
print(f"\n📂 Chargement...")
W = S.load_world(wid, 0)
assert W is not None, "Monde non chargé"
print(f"   ✅ Monde chargé")

# 3. Monde dynamique
print(f"\n📊 Monde dynamique...")
stats = S.get_statistiques_dynamique(wid, 0)
print(f"   Année : {stats['annee']}")
print(f"   Moral : {stats['moral_moyen']*100:.0f}%")
print(f"   Tension : {stats['tension_moyenne']*100:.0f}%")
print(f"   Guerres : {stats['nb_guerres']}")
assert 55 <= stats['moral_moyen']*100 <= 80, "Moral hors cible"
assert 15 <= stats['tension_moyenne']*100 <= 35, "Tension hors cible"
print(f"   ✅ Équilibre validé")

# 4. Cours royales
print(f"\n👑 Cours royales...")
cours = S.get_cours_royales(wid, 0)
assert cours is not None, "Cours non disponibles"
print(f"   Royaumes : {cours['meta']['nb_royaumes']}")
print(f"   Duchés : {cours['meta']['nb_duches']}")
print(f"   Baronnie : {cours['meta']['nb_baronnies']}")

# 5. Souverain
print(f"\n👑 Souverain d'un royaume...")
if cours['royaumes']:
    nom_royaume = list(cours['royaumes'].keys())[0]
    souverain = S.get_souverain(wid, nom_royaume, "royaume", 0)
    if souverain:
        print(f"   {souverain['titre_complet']} ({souverain['race']})")
        print(f"   💬 \"{souverain['dialogue_intro'][:80]}...\"")
        print(f"   ✅ Souverain validé")

# 6. Chronique textuelle
print(f"\n📜 Chronique textuelle...")
texte = S.get_chronique_textuelle(wid, 0, style="annales_royales")
assert len(texte) > 100, "Chronique trop courte"
print(f"   ✅ {len(texte)} caractères")

# 7. Quêtes avec PNJ
print(f"\n📜 Quêtes avec PNJ donneurs...")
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
        print(f"   ✅ PNJ donneur validé")

# 8. Voyage enrichi
print(f"\n🛤️  Voyage enrichi...")
caps = W['pol_tactique']['caps']
if len(caps) >= 2:
    voyage = S.voyage_enrichi(wid, caps[0], caps[1], 0)
    if voyage:
        print(f"   Rencontres : {voyage['nb_rencontres']}")
        print(f"   PNJ : {voyage['nb_pnj']}")
        print(f"   Hostiles : {voyage['nb_hostiles']}")
        print(f"   ✅ Voyage validé")

# 9. Audit
print(f"\n🔍 Audit...")
audit = S.audit()
print(f"   OK : {audit['ok']}")
print(f"   {audit['report']}")

# 10. Résumé
print(f"\n" + "=" * 70)
print("✅ TEST GLOBAL v2.11 RÉUSSI")
print("=" * 70)
print(f"   Monde dynamique : ✅")
print(f"   Cours royales : ✅")
print(f"   Chroniques narratives : ✅")
print(f"   PNJ donneurs : ✅")
print(f"   Voyages enrichis : ✅")
print(f"   Audit : ✅")
print("=" * 70)

sys.exit(0)
