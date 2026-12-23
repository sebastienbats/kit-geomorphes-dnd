#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Test de récupération des quêtes après génération."""
from server import service as S

# ⚠️ Remplacez par l'ID affiché lors de la génération :
WID = "65ca4968fc" 

print(f"🔍 Test de récupération des quêtes pour le monde {WID}...")

# 1. Charger toutes les quêtes
quetes = S.get_quetes(WID, cid=0)
print(f"✅ {len(quetes)} quêtes chargées")

# 2. Statistiques globales
stats = S.get_statistiques_quetes(WID, cid=0)
print(f"\n📊 Statistiques :")
print(f"   Total : {stats['total']}")
print(f"   Par contexte : {stats['par_contexte']}")
print(f"   Par difficulté : {stats['par_difficulte']}")

# 3. Filtrer par contexte
quetes_frontiere = S.get_quetes(WID, type_contexte='frontiere')
print(f"\n⚔️  {len(quetes_frontiere)} quêtes de frontière")

quetes_faciles = S.get_quetes(WID, difficulte='facile')
print(f"🌱 {len(quetes_faciles)} quêtes faciles")

# 4. Afficher une quête en détail
if quetes:
    q = quetes[0]
    print(f"\n📜 Exemple de quête :")
    print(f"   ID : {q['id']}")
    print(f"   Nom : {q['nom']}")
    print(f"   Contexte : {q['type_contexte']}")
    print(f"   Région : {q['region_nom']}")
    print(f"   Donneur : {q['donneur']}")
    print(f"   Objectif : {q['objectif']}")
    print(f"   Récompense : {q['recompense']} po")
    print(f"   Difficulté : {q['difficulte']}")
    if q.get('chemin'):
        print(f"   🗺️  Voyage : {len(q['chemin'])} hexagones, {len(q['journal_obstacles'])} obstacles")

# 5. Quêtes par région
print(f"\n🗺️  Quêtes par région :")
quetes_par_region = S.get_quetes_par_region(WID)
for rid, qs in sorted(quetes_par_region.items()):
    print(f"   Région {rid} ({qs[0]['region_nom'] if qs else '???'}) : {len(qs)} quête(s)")
