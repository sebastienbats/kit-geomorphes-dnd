#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
EXPORT MARKDOWN — Kit Géomorphes Web v2.19
==========================================
Génère un document Markdown complet pour les Maîtres du Jeu.
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

from server import service as S

def export_markdown(wid: str, output_path: str):
    print(f"📝 Génération de l'export Markdown pour le monde {wid}...")
    
    W = S.load_world(wid, 0)
    if not W:
        print("❌ Monde introuvable.")
        return

    md = []
    meta = W.get("meta", {})
    
    # --- COUVERTURE ---
    md.append(f"# 🌍 {meta.get('name', 'Monde sans nom')}\n")
    md.append(f"*Seed de génération : `{meta.get('seed')}`*\n")
    md.append("---\n")

    # --- CHRONIQUE RÉCENTE ---
    md.append("## 📜 Chronique Récente\n")
    chronique = S.get_chronique_textuelle(wid, 0, style="annales_royales")
    md.append(f"```\n{chronique[:1500]}...\n```\n")
    md.append("---\n")

    # --- RÉGIONS ET HÉRALDIQUE ---
    md.append("## 🏰 Régions et Héraldique\n")
    fiches = S.get_fiches_heraldique(wid, 0)
    
    for niveau in ["royaumes", "duches", "baronnies"]:
        md.append(f"### {niveau.capitalize()}\n")
        for fiche in fiches.get(niveau, []):
            nom = fiche.get("nom", "Inconnu")
            titre = fiche.get("titre", {}).get("titre_complet", "")
            devise = fiche.get("devise", "")
            blason = fiche.get("blason", {}).get("description", "Aucune description")
            
            md.append(f"#### **{nom}** ({titre})\n")
            md.append(f"> *\"{devise}\"*\n")
            md.append(f"- **Blason** : {blason}\n")
            
            # Ajouter le souverain si c'est un royaume
            if niveau == "royaumes":
                souverain = S.get_souverain(wid, nom, "royaume", 0)
                if souverain:
                    md.append(f"- **Souverain** : {souverain.get('nom')} ({souverain.get('race')})\n")
                    md.append(f"  > *\"{souverain.get('dialogue_intro', '')[:100]}...\"*\n")
            md.append("\n")

    # --- TABLES DE RENCONTRES ---
    md.append("## 🎲 Tables de Rencontres Dynamiques\n")
    evenements = S.get_evenements(wid, 0)
    if evenements:
        md.append("### Événements Récents du Monde\n")
        md.append("| Année | Type | Région | Description |\n")
        md.append("|---|---|---|---|\n")
        for evt in evenements[-10:]: # 10 derniers
            annee = evt.get("annee", "?")
            cat = evt.get("categorie", "inconnu")
            reg = evt.get("region_nom", "Monde")
            desc = evt.get("description", "???")
            md.append(f"| {annee} | {cat} | {reg} | {desc} |\n")
    else:
        md.append("*Aucun événement enregistré pour le moment.*\n")

    # --- SAUVEGARDE ---
    path = Path(output_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(md))
    
    print(f"✅ Export Markdown réussi : {path.absolute()}")

if __name__ == "__main__":
    # Test avec le dernier monde généré ou un ID en dur
    worlds = S.list_worlds()
    if worlds:
        test_wid = worlds[0]["id"]
        export_markdown(test_wid, ROOT / "data" / "exports" / f"monde_{test_wid}.md")
    else:
        print("⚠️ Aucun monde trouvé. Générez d'abord un monde.")
