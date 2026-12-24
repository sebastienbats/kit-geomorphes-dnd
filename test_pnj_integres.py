#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
TEST D'INTÉGRATION PNJ (Options 2 + 3) - v1.1
================================================
Valide :
  - PNJ donneurs de quêtes automatiques
  - PNJ de rencontre lors des voyages
  - Cohérence entre tous les modules
  - Gestion correcte des rencontres non-humaines (v1.1)

CORRECTIF v1.1 :
  * Affichage des rencontres non-humaines dans l'aperçu du voyage
  * Validation explicite que pnj=None est géré correctement
  * Statistiques séparées : PNJ vs non-humains
"""
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

from server import service as S
import pnj_hex as PH
import pnj_rencontre_hex as PRH
import quetes_hex as QH
import dynamique_hex as DH
import rencontres_dyn_hex as RH

print("=" * 70)
print("TEST D'INTÉGRATION PNJ (Options 2 + 3) - v1.1")
print("=" * 70)

# 1. Reconstruction du monde
print("\n🔧 Étape 1 : Reconstruction du monde (seed=42)...")
wid, jid, seed = S.submit_build(42, [{'w': 20, 'h': 14, 'royaumes': 4}], ans=5, name='TestPNJ')
print(f"   ✅ World: {wid}, Seed: {seed}")
time.sleep(15)

# 2. Chargement
print(f"\n📂 Étape 2 : Chargement du monde...")
W = S.load_world(wid, 0)
P = RH.precompute_hex(W['grid_tactique'], W['pol_tactique'], seed=W['seed'])

# 3. Construction du monde dynamique
print(f"\n🏗️  Étape 3 : Monde dynamique...")
monde = DH.construire_monde_hex(W['pol_tactique'], W.get('fiches_heraldique', {}), seed=W['seed'])
DH.chronique_hex(monde, annees=5, seed=W['seed'], P=P)
print(f"   ✅ {len(monde['regions'])} régions, année {monde['annee']}")

# 4. Test Option B : PNJ donneurs de quêtes
print(f"\n🎭 Étape 4 : PNJ DONNEURS DE QUÊTES (Option B)")
print("-" * 70)

quetes = QH.generer_lot_quetes(
    W['grid_tactique'], P, nombre=10, seed=W['seed'],
    monde_dynamique=monde
)

nb_quetes_avec_pnj = 0
for quete in quetes[:8]:  # Limiter à 8 pour lisibilité
    pnj = quete.get("pnj_donneur")
    if pnj:
        nb_quetes_avec_pnj += 1
        print(f"\n   📜 {quete['nom']} ({quete['type_contexte']})")
        print(f"      Donneur : {pnj['titre_donneur']} - {pnj['nom']} ({pnj['race']})")
        print(f"      Humeur : {pnj['humeur']}")
        print(f"      💬 \"{pnj['dialogue_quete'][:100]}...\"")

print(f"\n   ✅ {nb_quetes_avec_pnj}/{len(quetes)} quêtes avec PNJ donneur")

# 5. Test Option C : PNJ de rencontre (v1.1 : affichage amélioré)
print(f"\n🛤️  Étape 5 : PNJ DE RENCONTRE (Option 3) - v1.1")
print("-" * 70)

# Simuler un voyage
caps = P['caps_list']
if len(caps) >= 2:
    import random
    rng = random.Random(W['seed'] + 777)
    tables, _ = RH.tables_regionales_dyn_hex(W['grid_tactique'], P)
    chemin, journal = RH.voyage_hex(W['grid_tactique'], P, tables, caps[0], caps[1], rng)
    
    print(f"   Voyage de {caps[0]} à {caps[1]} : {len(chemin)} étapes, {len(journal)} rencontres")
    
    # Enrichir avec PNJ
    voyage_enrichi = PRH.enrichir_journal_voyage(
        chemin, journal, monde, seed=W['seed']
    )
    
    # v1.1 : Statistiques détaillées
    nb_pnj = voyage_enrichi['nb_pnj']
    nb_non_humain = voyage_enrichi['nb_rencontres'] - nb_pnj
    
    print(f"   ✅ PNJ générés : {nb_pnj}/{voyage_enrichi['nb_rencontres']}")
    print(f"   🐾 Rencontres non-humaines : {nb_non_humain}/{voyage_enrichi['nb_rencontres']}")
    print(f"   ⚔️  Rencontres hostiles : {voyage_enrichi['nb_hostiles']}")
    print(f"   🌍 Races rencontrées : {voyage_enrichi['races_rencontrees']}")
    
    # v1.1 : Afficher TOUTES les rencontres (PNJ et non-humains)
    print(f"\n   Aperçu du voyage (toutes les rencontres) :")
    for evt in voyage_enrichi['journal'][:5]:  # Limiter à 5 pour lisibilité
        pnj = evt.get('pnj')
        type_rencontre = evt.get('rencontre', '?')
        
        if pnj is not None:
            # v1.1 : PNJ humain/humanoïde
            hostile = "⚔️" if pnj.get("hostile") else "🤝"
            print(f"      {hostile} Étape {evt['etape']} : {pnj['titre_rencontre']} - {pnj['nom']} ({pnj['race']})")
            print(f"         💬 \"{pnj['dialogue_rencontre'][:70]}...\"")
        else:
            # v1.1 : Rencontre non-humaine (animal/monstre/objet/lieu)
            print(f"      🐾 Étape {evt['etape']} : {type_rencontre} (non-humain)")
    
    if len(voyage_enrichi['journal']) > 5:
        print(f"      ... et {len(voyage_enrichi['journal']) - 5} autre(s) rencontre(s)")

# 6. Résumé
print(f"\n" + "=" * 70)
print("RÉSUMÉ")
print("=" * 70)
print(f"✅ Quêtes générées : {len(quetes)}")
print(f"✅ Quêtes avec PNJ donneur : {nb_quetes_avec_pnj}")
print(f"✅ PNJ de rencontre générés : {voyage_enrichi['nb_pnj']}")
print(f"✅ Rencontres non-humaines : {nb_non_humain}")
print(f"✅ Races représentées : {len(voyage_enrichi['races_rencontrees'])}")
print("=" * 70)

# v1.1 : Validation explicite
if nb_quetes_avec_pnj == len(quetes):
    print(f"\n✅ Option B validée : toutes les quêtes ont un PNJ donneur")
else:
    print(f"\n⚠️  {len(quetes) - nb_quetes_avec_pnj} quête(s) sans PNJ donneur")

if voyage_enrichi['nb_rencontres'] == len(journal):
    print(f"✅ Option 3 validée : toutes les rencontres traitées (PNJ + non-humains)")
else:
    print(f"❌ Problème détecté dans le traitement des rencontres")

sys.exit(0)
