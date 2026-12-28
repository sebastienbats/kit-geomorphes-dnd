#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
EXPORT ATLAS PDF — Kit Géomorphes Web v2.19
===========================================
Génère un livre de monde complet en PDF (Cartes, Blasons, Chroniques, PNJ).
Nécessite : pip install reportlab
"""
import sys
from pathlib import Path

# Vérification de la dépendance
try:
    from reportlab.lib.pagesizes import A4
    from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, PageBreak, Table, TableStyle
    from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
    from reportlab.lib import colors
    from reportlab.lib.units import inch
except ImportError:
    print("❌ Erreur : Le module 'reportlab' est requis. Installez-le via : pip install reportlab")
    sys.exit(1)

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

from server import service as S

def generate_pdf_atlas(wid: str, output_path: str):
    print(f"📕 Génération de l'Atlas PDF pour le monde {wid}...")
    
    W = S.load_world(wid, 0)
    if not W:
        print("❌ Monde introuvable.")
        return

    path = Path(output_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    
    doc = SimpleDocTemplate(str(path), pagesize=A4, rightMargin=72, leftMargin=72, topMargin=72, bottomMargin=18)
    styles = getSampleStyleSheet()
    story = []

    # --- Styles personnalisés ---
    title_style = ParagraphStyle(name='CustomTitle', parent=styles['Title'], fontSize=24, spaceAfter=30, textColor=colors.darkred)
    h1_style = ParagraphStyle(name='CustomH1', parent=styles['Heading1'], fontSize=18, spaceAfter=12, textColor=colors.darkblue)
    h2_style = ParagraphStyle(name='CustomH2', parent=styles['Heading2'], fontSize=14, spaceAfter=8, textColor=colors.darkgreen)
    quote_style = ParagraphStyle(name='CustomQuote', parent=styles['Normal'], fontSize=10, leftIndent=20, rightIndent=20, textColor=colors.grey, fontStyle='italic')

    # --- Page de garde ---
    meta = W.get("meta", {})
    story.append(Spacer(1, 2*inch))
    story.append(Paragraph(f"ATLAS DU MONDE", title_style))
    story.append(Paragraph(f"{meta.get('name', 'Monde sans nom')}", styles['Heading2']))
    story.append(Paragraph(f"Seed de génération : {meta.get('seed')}", styles['Normal']))
    story.append(PageBreak())

    # --- Chronique ---
    story.append(Paragraph("📜 Chronique Récente", h1_style))
    chronique = S.get_chronique_textuelle(wid, 0, style="annales_royales")
    # Découper la chronique en paragraphes pour le PDF
    for line in chronique.split('\n'):
        if line.strip():
            story.append(Paragraph(line, styles['Normal']))
    story.append(PageBreak())

    # --- Régions et Héraldique ---
    story.append(Paragraph("🏰 Régions et Héraldique", h1_style))
    fiches = S.get_fiches_heraldique(wid, 0)
    
    for niveau in ["royaumes", "duches", "baronnies"]:
        story.append(Paragraph(niveau.capitalize(), h2_style))
        
        for fiche in fiches.get(niveau, []):
            nom = fiche.get("nom", "Inconnu")
            titre = fiche.get("titre", {}).get("titre_complet", "")
            devise = fiche.get("devise", "")
            blason = fiche.get("blason", {}).get("description", "Aucune description")
            
            story.append(Paragraph(f"<b>{nom}</b> <i>({titre})</i>", styles['Normal']))
            if devise:
                story.append(Paragraph(f'"{devise}"', quote_style))
            story.append(Paragraph(f"<b>Blason :</b> {blason}", styles['Normal']))
            
            if niveau == "royaumes":
                souverain = S.get_souverain(wid, nom, "royaume", 0)
                if souverain:
                    story.append(Paragraph(f"<b>Souverain :</b> {souverain.get('nom')} ({souverain.get('race')})", styles['Normal']))
            
            story.append(Spacer(1, 12))
            
    story.append(PageBreak())

    # --- Tables de Rencontres ---
    story.append(Paragraph("🎲 Journal des Événements Dynamiques", h1_style))
    evenements = S.get_evenements(wid, 0)
    
    if evenements:
        data = [["Année", "Type", "Région", "Description"]]
        for evt in evenements[-15:]: # 15 derniers événements
            data.append([
                str(evt.get("annee", "?")),
                evt.get("categorie", "inconnu").capitalize(),
                evt.get("region_nom", "Monde"),
                evt.get("description", "???")
            ])
        
        tbl = Table(data, colWidths=[0.5*inch, 1*inch, 1.5*inch, 3*inch])
        tbl.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), colors.grey),
            ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
            ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
            ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
            ('BOTTOMPADDING', (0, 0), (-1, 0), 12),
            ('BACKGROUND', (0, 1), (-1, -1), colors.beige),
            ('GRID', (0, 0), (-1, -1), 1, colors.black)
        ]))
        story.append(tbl)
    else:
        story.append(Paragraph("Aucun événement enregistré pour le moment.", styles['Normal']))

    # --- Génération du PDF ---
    print("🖨️  Compilation du PDF...")
    doc.build(story)
    print(f"✅ Atlas PDF généré avec succès : {path.absolute()}")

if __name__ == "__main__":
    worlds = S.list_worlds()
    if worlds:
        test_wid = worlds[0]["id"]
        generate_pdf_atlas(test_wid, ROOT / "data" / "exports" / f"atlas_{test_wid}.pdf")
    else:
        print("⚠️ Aucun monde trouvé. Générez d'abord un monde.")
