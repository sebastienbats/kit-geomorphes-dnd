#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""ATLAS PDF « PRÊT À JOUER » — livret paginé (Pillow multi-pages) : couverture, charte, duché hex
numérotés + index, royaume dynamique, continent, tables dynamiques, armorial+devises, chronique,
voyage type & usage en session.
CORRECTIFS v1.2 :
  * Polices : NotoSans (texte) + CrimsonText (titres) + DejaVuSans (fallback)
  * Dossier fonts/ à la racine du projet
  * K.G.CHARTE, K.G.TERRAINS, K.G.FAM_COLORS (références via le socle)
  * Devises auto-injectées si absentes
CLI : python atlas_pdf.py --seed 7 --ans 8 --royaumes 4 --out atlas.pdf [--pages-dir pages/]"""
import random, os, argparse, math, textwrap
from collections import Counter
from pathlib import Path
import kit_extensions as K
import dynamique as D
import heraldique as H
import chronique as C
import rencontres_dyn as R
from PIL import Image, ImageDraw, ImageFont

# ---------------------------------------------------------------------------
# Polices : dossier fonts/ à la racine du projet, puis fallbacks système
# ---------------------------------------------------------------------------
FONT_DIR = Path(__file__).parent / "fonts"

def _try_font(path, size):
    """Tente de charger une police. Retourne None en cas d'échec."""
    try:
        return ImageFont.truetype(str(path), size)
    except Exception:
        return None

def F(size, bold=False):
    """Police pour le texte courant : NotoSans → DejaVuSans → système → défaut."""
    candidates = (
        [FONT_DIR / "NotoSans-Bold.ttf",
         FONT_DIR / "DejaVuSans-Bold.ttf",
         "DejaVuSans-Bold.ttf", "arialbd.ttf", "Helvetica-Bold.ttf"]
        if bold
        else [FONT_DIR / "NotoSans-Regular.ttf",
              FONT_DIR / "DejaVuSans.ttf",
              "DejaVuSans.ttf", "arial.ttf", "Helvetica.ttf"]
    )
    for c in candidates:
        f = _try_font(c, size)
        if f: return f
    return ImageFont.load_default()

def F_titre(size, bold=True):
    """Police pour les titres (style atlas fantasy) : CrimsonText → NotoSans → DejaVuSans."""
    candidates = [
        FONT_DIR / "CrimsonText-Bold.ttf" if bold else FONT_DIR / "CrimsonText-Regular.ttf",
        FONT_DIR / "NotoSans-Bold.ttf" if bold else FONT_DIR / "NotoSans-Regular.ttf",
        FONT_DIR / "DejaVuSans-Bold.ttf" if bold else FONT_DIR / "DejaVuSans.ttf",
        "DejaVuSans-Bold.ttf" if bold else "DejaVuSans.ttf",
        "arialbd.ttf" if bold else "arial.ttf",
    ]
    for c in candidates:
        f = _try_font(c, size)
        if f: return f
    return ImageFont.load_default()

# ---------------------------------------------------------------------------
# Constantes de mise en page
# ---------------------------------------------------------------------------
W, Hh, M = 1240, 1750, 90
PARCH = (240, 230, 205)

def center(d, y, txt, font, fill):
    w = d.textbbox((0, 0), txt, font=font)[2]
    d.text(((W - w) / 2, y), txt, font=font, fill=fill)

def hexpts(cx, cy, r):
    return [(cx + r * math.cos(math.radians(60 * k - 30)),
             cy + r * math.sin(math.radians(60 * k - 30))) for k in range(6)]

# ---------------------------------------------------------------------------
# Classe Page
# ---------------------------------------------------------------------------
class Page:
    def __init__(s):
        s.img = Image.new("RGB", (W, Hh), PARCH)
        s.d = ImageDraw.Draw(s.img)
        s.y = M
        s.d.rectangle([M - 45, M - 45, W - M + 45, Hh - M + 45], outline=(120, 90, 50), width=3)

    def titre(s, t):
        # CORRECTIF v1.2 : CrimsonText pour les titres
        center(s.d, s.y, t, F_titre(46, bold=True), (50, 30, 10))
        s.y += 80

    def st(s, t):
        # CORRECTIF v1.2 : CrimsonText pour les sous-titres
        s.d.text((M, s.y), t, font=F_titre(30, bold=True), fill=(70, 40, 15))
        s.y += 46

    def txt(s, t, size=17):
        f = F(size)  # NotoSans pour le texte courant
        lw = int((W - 2 * M) / (size * 0.55))
        for par in t.split("\n"):
            for line in textwrap.wrap(par, lw) or [""]:
                s.d.text((M, s.y), line, font=f, fill=(40, 30, 20))
                s.y += size + 9
        s.y += 12

    def imgc(s, im, maxh=980):
        r = min((W - 2 * M) / im.width, maxh / im.height)
        im2 = im.resize((int(im.width * r), int(im.height * r)))
        s.img.paste(im2, ((W - im2.width) // 2, s.y))
        s.y += im2.height + 24

    def libre(s, hneed):
        return s.y < Hh - M - hneed

# ---------------------------------------------------------------------------
# Icônes
# ---------------------------------------------------------------------------
def ico_chateau(d, x, y):
    d.rectangle([x - 10, y - 8, x + 10, y + 8], fill=(150, 140, 130), outline=(40, 40, 40))
    for i in (-1, 1):
        d.rectangle([x + i * 10 - 4, y - 14, x + i * 10 + 4, y - 6], fill=(150, 140, 130), outline=(40, 40, 40))
    d.polygon([(x, y - 20), (x + 7, y - 16), (x, y - 12)], fill=(170, 30, 40))

def ico_crane(d, x, y):
    d.ellipse([x - 7, y - 8, x + 7, y + 6], fill=(245, 245, 240), outline=(40, 40, 40))
    d.ellipse([x - 4, y - 3, x - 1, y], fill=(40, 40, 40))
    d.ellipse([x + 1, y - 3, x + 4, y], fill=(40, 40, 40))

def ico_peage(d, x, y):
    d.rectangle([x - 2, y - 9, x + 2, y + 6], fill=(90, 60, 30))
    d.polygon([(x + 2, y - 9), (x + 10, y - 6), (x + 2, y - 3)], fill=(170, 30, 40))

def ico_ancre(d, x, y):
    d.line([(x, y - 8), (x, y + 5)], fill=(40, 60, 110), width=3)
    d.line([(x - 5, y - 4), (x + 5, y - 4)], fill=(40, 60, 110), width=3)
    d.arc([x - 6, y, x + 6, y + 10], 0, 180, fill=(40, 60, 110), width=3)

# ---------------------------------------------------------------------------
# Pages
# ---------------------------------------------------------------------------
def page_couverture(seed, fiches):
    p = Page()
    p.titre("ATLAS D'AELORIA")
    center(p.d, p.y, "Kit prêt à jouer — seed %d" % seed, F(24), (90, 60, 30))
    p.y += 70
    center(p.d, p.y, "« Ni or ni peur »", F(20), (110, 80, 40))
    p.y += 90
    for i, f in enumerate(fiches[:6]):
        H.dessine_ecu(p.d, W // 2 + (i - 2.5) * 170, p.y, 120, f["rgb"], f["charge"], f["teinte"])
    p.y += 140
    p.txt("Duchés, royaumes et continent — hex numérotés, tables de rencontres dynamiques, "
          "armorial, devises et chronique. Tout est généré depuis la même graine.", 18)
    return p

def page_charte():
    p = Page()
    p.titre("Charte graphique & légende")
    d = p.d
    y0 = p.y
    d.line([(M, y0 + 10), (M + 140, y0 + 10)], fill=(122, 74, 31), width=6)
    d.line([(M, y0 + 10), (M + 140, y0 + 10)], fill=(200, 160, 110), width=2)
    d.text((M + 160, y0), font=F(17), fill=(40, 30, 20), text="Route / caravanière (double trait brun)")
    for i in range(0, 140, 16):
        d.line([(M + i, y0 + 45), (M + i + 8, y0 + 45)], fill=(160, 110, 60), width=3)
    d.text((M + 160, y0 + 35), font=F(17), fill=(40, 30, 20), text="Chemin / piste (tirets bruns)")
    for i in range(0, 140, 16):
        d.line([(M + i, y0 + 80), (M + i + 8, y0 + 80)], fill=(40, 80, 160), width=3)
    ico_ancre(d, M + 150, y0 + 80)
    d.text((M + 160, y0 + 70), font=F(17), fill=(40, 30, 20), text="Voie maritime (tirets bleus entre ancres)")
    ico_chateau(d, M + 40, y0 + 125)
    d.text((M + 160, y0 + 115), font=F(17), fill=(40, 30, 20), text="Château / ville fortifiée")
    ico_crane(d, M + 40, y0 + 165)
    d.text((M + 160, y0 + 155), font=F(17), fill=(40, 30, 20), text="Donjon / nécropole")
    ico_peage(d, M + 40, y0 + 205)
    d.text((M + 160, y0 + 195), font=F(17), fill=(40, 30, 20), text="Péage — franc si drapeau blanc")
    p.y = y0 + 250
    for c in K.G.CHARTE:
        p.txt("• " + c, 16)
    p.txt("Règle géomorphe : arêtes compatibles = même code (terrain, traversée) + paire dans matrice. "
          "Hex duché = 2×2 cases tactiques ; tuile DN/VI/CD → plan Intérieur (P22).", 16)
    return p

def page_duche(grid, pol, monde):
    p = Page()
    p.titre("Duché — hexcrawl numéroté")
    d = p.d
    HC, HR, r = 9, 7, 62
    dx = math.sqrt(3) * r
    x0 = (W - (HC + 0.5) * dx) / 2
    y0 = p.y + 40
    caps = pol["caps"]
    peages = {(q["x"], q["y"]): q for q in monde["peages"]}
    index = []
    n = 0
    for j in range(HR):
        for i in range(HC):
            n += 1
            cx = x0 + i * dx + (dx / 2 if j % 2 else 0) + dx / 2
            cy = y0 + j * 1.5 * r
            gx = min(len(grid[0]) - 1, i * len(grid[0]) // HC)
            gy = min(len(grid) - 1, j * len(grid) // HR)
            fam = grid[gy][gx][0]["fam"]
            d.polygon(hexpts(cx, cy, r - 2), fill=K.G.FAM_COLORS[fam], outline=(60, 50, 40), width=2)
            elt = []
            if any(abs(caps[k][0] - gx) <= 1 and abs(caps[k][1] - gy) <= 1 for k in range(len(caps))):
                ico_chateau(d, cx, cy - 14)
                elt.append("château")
            if (gx, gy) in peages or (gx + 1, gy) in peages:
                ico_peage(d, cx + 14, cy - 10)
                elt.append("péage")
            if fam == "DN":
                ico_crane(d, cx, cy + 16)
                elt.append("donjon")
            w = d.textbbox((0, 0), str(n), font=F(15, True))[2]
            d.text((cx - w / 2, cy + r - 26), str(n), font=F(15, True), fill=(30, 30, 30))
            index.append((n, K.G.TERRAINS.get(fam, fam), elt))
    p.y = y0 + HR * 1.5 * r + 50
    return p, index

def page_index(index):
    p = Page()
    p.titre("Index des hex du duché")
    dist = Counter(b for _, b, _ in index)
    p.txt("Répartition : " + ", ".join("%s %s" % (c, b) for b, c in dist.most_common()), 16)
    p.st("Hex notables")
    for n, b, e in [(n, b, e) for n, b, e in index if e]:
        p.txt("Hex %d — %s : %s" % (n, b, ", ".join(e)), 16)
    p.txt("Les autres hex suivent la table de rencontres de leur biome.", 15)
    return p

def page_royaume(grid, pol, monde, etats, bords, ans):
    p = Page()
    p.titre("Royaume — état politique (an %d)" % ans)
    cell = 56
    img = D.frame(monde, K.G.rendu_schema(grid, cell=cell), K.MARGE_SCHEMA, cell, ans, [], etats)
    K.overlay_politique(img, grid, pol, bords, [], cell, K.MARGE_SCHEMA)
    p.imgc(img)
    p.txt("Pointillés = frontières ; blasons = capitales ; poteaux = péages "
          "(noir = détruit, rouge = fermé, blanc = franc) ; "
          "brun = route, tirets = piste (rouge = dangereux).", 15)
    return p

def page_continent(fiches, seed):
    p = Page()
    p.titre("Continent d'Aeloria")
    d = p.d
    rng = random.Random(seed + 11)
    HC, HR, r = 7, 5, 86
    dx = math.sqrt(3) * r
    x0 = (W - HC * dx) / 2
    y0 = p.y + 30
    biomes = ["PL", "FO", "MO", "DE", "TU", "MA", "JU"]
    for j in range(HR):
        for i in range(HC):
            cx = x0 + i * dx + (dx / 2 if j % 2 else 0)
            cy = y0 + j * 1.5 * r
            b = "EA" if (i in (0, HC - 1) and rng.random() < 0.5) else rng.choice(biomes)
            d.polygon(hexpts(cx, cy, r - 3), fill=K.G.FAM_COLORS[b], outline=(60, 50, 40), width=2)
    for i, f in enumerate(fiches[:6]):
        H.dessine_ecu(d, x0 + (i % 3 + 0.7) * dx * 2, y0 + (i // 3 + 0.6) * 1.5 * r, 90,
                      f["rgb"], f["charge"], f["teinte"])
    for i in range(4):
        ico_ancre(d, x0 - 40, y0 + i * 140)
    p.y = y0 + HR * 1.5 * r + 40
    p.txt("Échelle : 1 hex = 100 km. Zoom : continent → royaume → duché → tactique → Intérieur.", 16)
    return p

def page_tables(tables_reg, fam_sit):
    pages = []
    p = Page()
    p.titre("Tables de rencontres dynamiques")
    for fam, tab in tables_reg.items():
        sits = fam_sit.get(fam, set())
        if not p.libre(300):
            pages.append(p)
            p = Page()
            p.titre("Tables de rencontres (suite)")
        p.st(K.G.TERRAINS.get(fam, fam) +
             ("  [" + ", ".join(R.SIT_TXT[s] for s in sits) + "]" if sits else ""))
        for lo, hi, n, dd, tu in tab:
            p.txt("%s  %s%s%s" % (lo if lo == hi else "%d–%d" % (lo, hi), n,
                                  (" — " + dd) if dd else "",
                                  ("  [" + ", ".join(tu) + "]") if tu else ""), 15)
    pages.append(p)
    return pages

def page_armorial(fiches):
    p = Page()
    p.titre("Armorial & devises")
    # CORRECTIF : générer les devises si absentes
    rng = random.Random(42)
    for f in fiches:
        if "devise" not in f:
            f["devise"] = C.devise(f, rng)
    for f in fiches:
        if not p.libre(150):
            break
        H.dessine_ecu(p.d, M + 70, p.y + 55, 95, f["rgb"], f["charge"], f["teinte"])
        # CORRECTIF v1.2 : CrimsonText pour les noms de royaumes
        p.d.text((M + 150, p.y + 10), "%s %s" % (f["titre"], f["nom"]),
                 font=F_titre(24, bold=True), fill=(50, 30, 10))
        p.d.text((M + 150, p.y + 45), f["blason"], font=F(17), fill=(70, 50, 25))
        p.d.text((M + 150, p.y + 72), "« %s » — cap. %s" % (f["devise"], f["capitale"]),
                 font=F(17), fill=(70, 50, 25))
        p.y += 130
    return p

def page_chronique(ev):
    pages = []
    p = Page()
    p.titre("Chronique politique")
    for an, txt, typ, k, xy in ev:
        if not p.libre(60):
            pages.append(p)
            p = Page()
            p.titre("Chronique (suite)")
        p.txt("An %d — %s" % (an, txt), 15)
    pages.append(p)
    return pages

def page_voyage(monde, P, tables_reg, chemin, journal, fiches):
    p = Page()
    p.titre("Voyage type & usage en session")
    p.st("Exemple : %s → %s" % (fiches[0]["capitale"], fiches[-1]["capitale"]))
    for j, x, y, tid, n, dd, sits in journal:
        p.txt("Jour %d (%d,%d) [%s] : %s%s" % (j, x, y, tid, n,
              (" (" + ", ".join(R.SIT_TXT[s] for s in sits) + ")") if sits else ""), 15)
    p.st("En session")
    for b in ["1 hex de duché = 1–2 h : table du biome, +poids si situation active.",
              "Péage actif : taxe ou scène ; franc : marché ; fermé : contrebande ou détour.",
              "Route coupée : suivre la déviation tracée sur la carte du royaume.",
              "Guerre : les hex de frontière tirent sur la table « guerre ».",
              "Hex → tuiles tactiques (P01–P14) ; donjon/bâtiment → Intérieur (P22)."]:
        p.txt("• " + b, 16)
    return p

# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------
if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=None)
    ap.add_argument("--ans", type=int, default=8)
    ap.add_argument("--w", type=int, default=11)
    ap.add_argument("--h", type=int, default=8)
    ap.add_argument("--royaumes", type=int, default=4)
    ap.add_argument("--out", default="atlas.pdf")
    ap.add_argument("--pages-dir", default=None)
    a = ap.parse_args()
    seed = a.seed if a.seed is not None else random.randrange(10 ** 6)
    grid, pol, monde, etats, fiches, ev = R.pipeline(seed, a.w, a.h, a.royaumes, a.ans)
    P = R.precompute(monde, etats)
    tables_reg, fam_sit = R.tables_regionales_dyn(grid, P)
    rng = random.Random(seed + 5)
    chemin, journal = R.voyage(monde, P, tables_reg, pol["caps"][0], pol["caps"][-1], rng)
    pages = [page_couverture(seed, fiches), page_charte()]
    pd, index = page_duche(grid, pol, monde)
    pages += [pd, page_index(index)]
    bords, _ = K.bords_politique(grid, pol)
    pages.append(page_royaume(grid, pol, monde, etats, bords, a.ans))
    pages.append(page_continent(fiches, seed))
    pages += page_tables(tables_reg, fam_sit)
    pages.append(page_armorial(fiches))
    pages += page_chronique(ev)
    pages.append(page_voyage(monde, P, tables_reg, chemin, journal, fiches))
    for i, p in enumerate(pages):
        center(p.d, Hh - 70, "Atlas d'Aeloria — seed %d — p. %d/%d" % (seed, i + 1, len(pages)),
               F(14), (90, 70, 40))
    if a.pages_dir:
        os.makedirs(a.pages_dir, exist_ok=True)
        for i, p in enumerate(pages):
            p.img.save(os.path.join(a.pages_dir, "page%02d.png" % (i + 1)))
    pages[0].img.save(a.out, save_all=True, append_images=[p.img for p in pages[1:]], resolution=150)
    print("atlas=%s (%d pages, seed %d)" % (a.out, len(pages), seed))
