#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
EXPORT FOUNDRY VTT — Kit Géomorphes Web v2.19
=============================================
Génère des structures JSON compatibles Foundry VTT :
- JournalEntry (Régions, PNJ, Lore)
- RollTable (Tables de rencontres dynamiques)
"""
import sys
import json
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

from server import service as S

def generate_foundry_uuid():
    return str(uuid.uuid4())

def export_to_foundry(wid: str, output_dir: str):
    print(f"🎲 Génération de l'export Foundry VTT pour le monde {wid}...")
    
    W = S.load_world(wid, 0)
    if not W:
        print("❌ Monde introuvable.")
        return

    out_path = Path(output_dir)
    out_path.mkdir(parents=True, exist_ok=True)

    journals = []
    roll_tables = []

    # 1. JOURNAUX : Régions et Héraldique
    fiches = S.get_fiches_heraldique(wid, 0)
    for niveau in ["royaumes", "duches", "baronnies"]:
        for fiche in fiches.get(niveau, []):
            nom = fiche.get("nom", "Inconnu")
            devise = fiche.get("devise", "")
            blason = fiche.get("blason", {}).get("description", "")
            
            content = f"<h2>{nom}</h2><p><em>\"{devise}\"</em></p><h3>Blason</h3><p>{blason}</p>"
            
            # Ajouter le souverain si disponible
            if niveau == "royaumes":
                souverain = S.get_souverain(wid, nom, "royaume", 0)
                if souverain:
                    content += f"<h3>Souverain</h3><p><strong>{souverain.get('nom')}</strong> ({souverain.get('race')})</p>"
                    content += f"<blockquote>{souverain.get('dialogue_intro', '')}</blockquote>"

            journal_entry = {
                "name": nom,
                "type": "entry",
                "_id": generate_foundry_uuid(),
                "folder": None, # Peut être lié à un dossier parent
                "sort": 0,
                "content": content,
                "flags": {}
            }
            journals.append(journal_entry)

    # 2. JOURNAUX : Chronique
    chronique = S.get_chronique_textuelle(wid, 0, style="annales_royales")
    chronique_entry = {
        "name": "Chronique du Monde",
        "type": "entry",
        "_id": generate_foundry_uuid(),
        "content": f"<pre>{chronique}</pre>",
        "flags": {}
    }
    journals.append(chronique_entry)

    # 3. TABLES DE RENCONTRES (Événements)
    evenements = S.get_evenements(wid, 0)
    if evenements:
        table_results = []
        for evt in evenements:
            table_results.append({
                "type": "text",
                "text": f"<strong>[An {evt.get('annee')}] {evt.get('description')}</strong><br><em>{evt.get('region_nom')}</em>",
                "weight": 1,
                "range": [0, 0], # Foundry calculera les ranges à l'import ou on peut les définir
                "drawn": False,
                "_id": generate_foundry_uuid()
            })
        
        # Ajuster les ranges pour Foundry
        for i, res in enumerate(table_results):
            res["range"] = [i + 1, i + 1]

        roll_table = {
            "name": "Événements Dynamiques du Monde",
            "type": "table", # 'table' pour RollTable dans Foundry v11+
            "_id": generate_foundry_uuid(),
            "formula": f"1d{len(table_results)}",
            "replacement": False,
            "results": table_results,
            "flags": {}
        }
        roll_tables.append(roll_table)

    # Sauvegarde des fichiers JSON
    # Format Foundry : un fichier par type d'entité ou un dossier d'import
    with open(out_path / "JournalEntry.json", "w", encoding="utf-8") as f:
        json.dump(journals, f, indent=2, ensure_ascii=False)
        
    with open(out_path / "RollTable.json", "w", encoding="utf-8") as f:
        json.dump(roll_tables, f, indent=2, ensure_ascii=False)

    print(f"✅ Export Foundry VTT réussi dans : {out_path.absolute()}")
    print("💡 Conseil Foundry : Utilisez le module 'Import Data' ou glissez-déposez ces fichiers dans la sidebar de Foundry.")

if __name__ == "__main__":
    worlds = S.list_worlds()
    if worlds:
        test_wid = worlds[0]["id"]
        export_to_foundry(test_wid, ROOT / "data" / "exports" / f"foundry_{test_wid}")
    else:
        print("⚠️ Aucun monde trouvé.")
