#!/usr/bin/env bash
set -euo pipefail
mkdir -p out
echo "== 1 · Générateur ==";      python3 generateur_geomorphes.py --w 10 --h 8 --seed 42 --out out/carte.png
echo "== 2 · Extensions ==";     python3 kit_extensions.py --w 10 --h 8 --seed 7 --politique --rencontres --vtt --out out/carte_pol.png
echo "== 3 · Héraldique ==";     python3 heraldique.py --sheet 6 --seed 3 --out out/blasons.png
echo "== 4 · Chronique ==";      python3 chronique.py --seed 7 --royaumes 5 --ans 10 --out out/monde.png
echo "== 5 · Dynamique ==";      python3 dynamique.py --seed 7 --royaumes 4 --ans 6 --out out/dyn
echo "== 6 · Rencontres ==";     python3 rencontres_dyn.py --seed 7 --ans 6 --export-tables --out out/dyn_jeu
echo "== 7 · Atlas ==";          python3 atlas_pdf.py --seed 7 --ans 6 --royaumes 4 --out out/atlas.pdf
echo "== 8 · Batailles ==";      python3 batailles_2.py --seed 7 --demo >/dev/null && python3 batailles_2.py --md out/dyn_jeu.md
echo "== 9 · Intérieurs ==";     python3 interieur.py --audit && python3 interieur.py --seed 3 --out out/donjon.png
echo "== 10 · Quêtes ==";        python3 quetes.py --seed 7 --ans 6 --n 4 --out out/quetes.md
echo "== 11 · Foundry ==";       python3 foundry_native.py --seed 7 --ans 6 --out out/foundry_geomorphes
echo "✔ Chaîne complète validée — artefacts dans out/"
