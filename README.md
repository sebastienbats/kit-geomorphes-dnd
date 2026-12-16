# 🗺️ Kit Géomorphes D&D — Générateur de mondes vivants + Atelier Web

Kit complet, reproductible par *seed*, de **tuiles géomorphes** et de **génération procédurale** pour
Donjons & Dragons : cartes tactiques, hexmaps, politique, chronique dynamique, rencontres jouables,
batailles, plans d'intérieurs, quêtes situées, atlas PDF, exports VTT — **plus une interface web
complète (FastAPI + React)** pour exploiter toutes ces fonctionnalités depuis le navigateur.

> **11 modules Python · 1 API FastAPI · 1 SPA React/TS · 22 planches · 5 échelles imbriquées · 7 formats d'export**
> (PNG, Markdown, GIF, PDF, JSON Foundry, JSON Roll20, Module Foundry .zip)

---

## 📁 Structure du projet

```
kit-geomorphes-dnd/
├── README.md                      # ce fichier
├── requirements.txt               # Pillow>=9.0 (kit CLI)
│
├── generateur_geomorphes.py       # CŒUR : catalogue ~90 tuiles, codes H/B/G/D, matrice de raccord,
│                                  #   rotations, backtracking+MRV, rendus schéma/images, PNG+MD, chartes
├── kit_extensions.py              # rencontres par région (liées aux IDs), politique automatique
│                                  #   (royaumes Dijkstra, frontières, péages, blasons), export VTT JSON
├── heraldique.py                  # noms & blasons (règle des teintes, blasons héraldiques FR), devises,
│                                  #   feuille d'armorial, injection dans kit_extensions
├── chronique.py                   # événements politiques (guerres/alliances/pactes/embargos) dérivés
│                                  #   des frontières & péages ; symboles carte (épées, anneaux, zigzag)
├── dynamique.py                   # MODE DYNAMIQUE : réseau routier A*, péages détruits/fermés/francs,
│                                  #   routes déviées, nouvelles routes ; PNG/an + GIF + MD
├── rencontres_dyn.py              # tables d20 modifiées par la dynamique, tables locales par péage,
│                                  #   API voyage case par case, exports MD + rolltables Foundry
├── atlas_pdf.py                   # LIVRET PDF « prêt à jouer » (Pillow multi-pages, ~11 pages)
├── batailles_2.py                 # P20 poursuite navale & météo + P21 bataille urbaine (patch du kit)
├── interieur.py                   # ÉCHELLE « INTÉRIEUR » v3.0 : plan plongé strict, 30 tuiles, 26 objets,
│                                  #   22 profils d'architectures, audit d'exhaustivité (--audit)
├── quetes.py                      # quêtes branchées sur la chronique & les péages (10 types, scènes P01–P22)
├── foundry_native.py              # export MODULE Foundry VTT v10–v12 (module.json/.js, data.json, assets)
│
├── server/                        # ── BACKEND WEB (Option A) ──
│   ├── requirements.txt           # fastapi, uvicorn, pillow
│   ├── service.py                 # couche service : build/load mondes, jobs threadés, artefacts disque,
│   │                              #   atlas PDF, zip Foundry, intérieurs à la demande, bibliothèque SQLite
│   └── app.py                     # API FastAPI : mondes, jobs, carte/frames, intérieurs, tables locales,
│                                  #   voyage, bataille, exports, héraldique, audit, catalogue
│
├── web/                           # ── FRONTEND WEB (Option A) ──
│   ├── package.json               # React 18, Vite 5, TypeScript
│   ├── vite.config.ts             # proxy /api → http://localhost:8000
│   ├── tsconfig.json
│   ├── index.html                 # Tailwind CDN + mount #root
│   └── src/
│       ├── main.tsx               # bootstrap React
│       ├── index.css              # scrollbars, ranges
│       ├── api.ts                 # helpers fetch + rotEdges (miroir JS des rotations)
│       └── App.tsx                # SPA : bibliothèque, jobs, carte pan/zoom + calques SVG, inspecteur,
│                                  #   timeline dynamique, rencontres+voyage, quêtes, intérieurs, exports,
│                                  #   héraldique, audit
│
├── planches/                      # (optionnel) planche_P01.png … planche_P14.png pour --mode images
└── data/                          # (créé à l'exécution) worlds/<id>/, kit.db, cache
```

---

## 🏗️ Architecture

### Graphe de dépendances (kit Python)

```
                        generateur_geomorphes (G)            ← socle : codes, matrice, chartes, rendu
                        │
        ┌───────────────┼─────────────────────────────┐
        ▼               ▼                             ▼
  interieur (I)    kit_extensions (K)           (exports MD/PNG)
  plan plongé      │   │   │
  v3.0             │   │   └─► heraldique (H) ── noms, blasons, devises (injecte K.ROYAUMES/_ecu)
                   │   └─► chronique (C) ────── événements ← frontières & péages
                   │         └─► dynamique (D) ─ carte vivante (A*, destructions, déviations)
                   │               └─► rencontres_dyn (R) ─ tables jouables + voyage
                   │                     ├─► atlas_pdf ──── livret PDF compilé
                   │                     ├─► quetes (Q) ─── quêtes situées
                   │                     │     └─► foundry_native ─ module Foundry v10–v12
                   │                     └─► server/service ─ API web (jobs, artefacts)
                   └─► batailles_2 ────── P20/P21 + météo (patch G.HISTORIQUE & K.GEN à l'import)
```

### Pipeline de données & boucle de rétroaction

```
SEED ─► tuiles carrées (backtracking MRV)
     ─► politique (capitales → royaumes par Dijkstra ; frontières ; péages sur routes frontalières)
     ─► relations (commerce = péages partagés ; friction = frontière − 2×péages ; score)
     ─► chronique annuelle (guerre / hostile / froide / cordiale / alliée)
     ─► DYNAMIQUE : les événements MODIFIENT la carte (péage détruit → route déviée par A* autour
        des cellules bloquées ; embargo → piste de contrebande ; pacte → nouvelle route ; réparation)
     ─► rencontres recalculées sur le réseau réel (axes dangereux, zones de guerre, péages…)
     ─► quêtes situées branchées sur l'état réel (lieux, années, profils Intérieur)
     ─► exports : PNG · MD · GIF · PDF · JSON VTT · Module Foundry · UI web
```

### Standard de connexion (inchangé sur toutes les échelles)

- Chaque **arête** porte un code `(TERRAIN, TRAVERSÉE)` — ex. `PL:r` (plaine+route), `DN:k` (donjon+couloir).
- **Compatibilité** : traversées identiques **ET** paire de terrains autorisée par la **matrice de raccord**
  (12 terrains : PL, FO, DE, MO, MA, EA, TU, JU, UD, DN, VI, CD).
- **Rotations** 90° horaires : `(H,D,B,G) → (G,H,D,B)` ; objets Intérieur pivotés via `rot_uv`.
- **Génération** : backtracking + heuristique MRV (WFC allégé), réessais seedés, impasse explicite.

### Échelles imbriquées

| Échelle | 1 case | Support | Contenu type | Ouverture |
|---|---|---|---|---|
| Continent | 100 km | hex | biomes, royaumes, archipels, voies maritimes | → royaume |
| Royaume | 25 km | hex | cités, oasis, cols, caravanes, frontières | → duché |
| Duché | 5 km | hex numérotés | château, villages, donjon local | → tactique |
| Tactique | 25 m | tuiles carrées | terrains, routes, rivières, bâtiments (P01–P14) | → Intérieur |
| **Intérieur** | 2 m | tuiles carrées, plan plongé | pièces, mobilier, escaliers (P22) | — (zoom final) |

`interieur.ouvrir_interieur(tuile)` / `lier_interieurs(grille)` : toute tuile tactique `DN/VI/CD`
(donjon, maison, kasbah…) s'ouvre sur son plan intérieur via un **profil** dédié (22 profils).

### Architecture web (Option A)

- **Backend FastAPI** : wrapper *service* des modules du kit ; jobs CPU en `ThreadPoolExecutor` avec
  progression ; artefacts par monde dans `data/worlds/<id>/` ; bibliothèque en **SQLite** (`kit.db`).
- **Frontend React/Vite/TS + Tailwind** : SPA sans build lourd côté kit ; proxy Vite `/api → :8000`.
- **Rendu carte** : `<img>` + **overlay SVG** cliquable (tuiles, frontières, péages, pins de quêtes) +
  pan/zoom maison ; intérieurs et frames chargés à la demande.

---

## ⚙️ Installation

### Kit CLI (Python ≥ 3.8)

```bash
git clone https://github.com/sebastienbats/kit-geomorphes-dnd && cd kit-geomorphes-dnd/
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt          # Pillow>=9.0
```

### Atelier web

```bash
pip install -r server/requirements.txt   # fastapi, uvicorn[standard], pillow
cd web && npm install                    # React/Vite/TS
```

### Script de non-régression validate.sh
À pоser à lа rасіne pour rејоuеr tοutе lа chаînе еn unе сοmmande (CI оu avant сοmmіt)

```bash
chmod +x validate.sh && ./validate.sh
```

### Installation Foundry

```bash
cp -r foundry_geomorphes/ <votre-install>/Data/modules/geomorphes-kit/
# Foundry → Configuration → Gérer les modules → activer « Kit Géomorphes D&D »
# puis bouton 🗺️ des contrôles de scène ou macro « Import Kit Géomorphes »
```

### Docker (optionnel)

```dockerfile
FROM python:3.12-slim
RUN apt-get update && apt-get install -y fonts-dejavu && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY requirements.txt server/requirements.txt ./
RUN pip install -r requirements.txt
COPY . .
EXPOSE 8000
CMD ["uvicorn","server.app:app","--host","0.0.0.0","--port","8000"]
```

> `fonts-dejavu` est indispensable au rendu de l'atlas PDF.

---

## 🚀 Démarrage rapide

### CLI (chaque module est autonome et seedé)

```bash
# 1 · Carte tactique + exports PNG/MD
python3 generateur_geomorphes.py --w 10 --h 8 --seed 42 --out carte.png
python3 generateur_geomorphes.py --mode images --sheets-dir planches --export-tiles   # découpe par ID

# 2 · Politique + rencontres + export VTT
python3 kit_extensions.py --w 10 --h 8 --seed 7 --politique --rencontres --vtt --out carte.png

# 3 · Héraldique
python3 heraldique.py --sheet 12 --seed 3 --out blasons.png
python3 heraldique.py --carte --seed 7 --royaumes 6 --out carte_nommee.png

# 4 · Chronique (devises + événements)
python3 chronique.py --seed 7 --royaumes 5 --ans 20 --out monde.png

# 5 · Mode dynamique (GIF année par année)
python3 dynamique.py --seed 7 --royaumes 4 --ans 12 --out monde_dyn

# 6 · Rencontres jouables + voyage + rolltables
python3 rencontres_dyn.py --seed 7 --ans 8 --export-tables --vtt --out dyn_jeu
python3 rencontres_dyn.py --seed 7 --ans 8 --voyage "1,1>9,5"

# 7 · Atlas PDF prêt à jouer
python3 atlas_pdf.py --seed 7 --ans 8 --royaumes 4 --out atlas.pdf --pages-dir pages/

# 8 · Météo, poursuites navales, batailles urbaines
python3 batailles_2.py --seed 7 --demo && python batailles_2.py --md dyn_jeu.md

# 9 · Échelle Intérieur (plan plongé v3.0) + audit
python3 interieur.py --seed 3 --out donjon.png --md
python3 interieur.py --batiment VI --sat 0.4 --out maison.png
python3 interieur.py --profil caravanserai --out caravanserai.png
python3 interieur.py --audit

# 10 · Quêtes branchées sur chronique & péages
python3 quetes.py --seed 7 --ans 8 --n 6 --out quetes.md

# 11 · Module Foundry natif
python3 foundry_native.py --seed 7 --ans 8 --out foundry_geomorphes
```

### Atelier web

```bash
uvicorn server.app:app --reload --port 8000   # backend
cd web && npm run dev                          # frontend → http://localhost:5173
```

---

## 📖 Fonctionnalités détaillées (kit)

### `generateur_geomorphes.py` — le cœur
Catalogue ~90 tuiles (ID, famille, codes H/B/G/D, source planche·ligne·colonne) ; matrice de raccord
12 terrains ; traversées `r,c,v,p,u,k` ; backtracking+MRV ; rotations ; filtre `--familles` ;
rendus schématique/images ; exports PNG/MD (grille ID·rotation, catalogue, matrice, chartes) ;
`--export-tiles` (PNG nommés par ID).

### `kit_extensions.py`
Tables d20 par biome liées aux **IDs déclencheurs** (poids ×2) ; politique automatique (capitales,
royaumes Dijkstra pondéré, frontières pointillées, péages, blasons) ; export VTT Foundry/Roll20.

### `heraldique.py`
6 blasons canoniques P17 + 20 charges ; **règle des teintes** avec correction ; blasons en français
héraldique ; noms style atlas ; capitales/titres ; devises par charge ; feuille d'armorial.

### `chronique.py`
Relations par paire (commerce/friction/score) ; simulation annuelle (guerres, batailles, trêves,
embargos, révoltes, pactes, mariages) ; événements citant des **lieux réels** ; symboles carte.

### `dynamique.py`
Réseau routier A* entre capitales ; péages = passages de frontière ; effets carte (destruction,
déviation A*, fermeture, franchissage, réparation, nouvelle route) ; rétroaction sur les scores ;
PNG/an + **GIF** + MD (état final du réseau).

### `rencontres_dyn.py`
Tables régionales **enrichies par la dynamique** (axe dangereux, zone de guerre, péage détruit/fermé/franc) ;
tables locales par péage ; API voyage (prob. 0,30 → 0,60 si situation) ; exports MD + rolltables Foundry.

### `atlas_pdf.py`
Livret paginé : couverture armoriée · charte & légende · duché hex numérotés + index · royaume (an final) ·
continent · tables dynamiques · armorial+devises · chronique · voyage type & usage en session.

### `batailles_2.py`
Météo 7 états (mouvement maritime) ; poursuite navale → panneaux P20-A/B/C, P16-A ; bataille urbaine par
IDs (pont/place/remparts) avec modifs tactiques ; `surveillance()` greffe combats sur la chronique.

### `interieur.py` — échelle « Intérieur » v3.0
Charte stricte : plan plongé (isométrie/3/4/élévation interdits), murs parallèles double trait + hachures
externes, connexions centrées 1/5, objets verticaux à plat, accents désaturables `--sat` ; codes inchangés
(`DN`/`DN:k`) ; 30 tuiles, 26 objets, 22 profils ; imbrication `ouvrir_interieur`/`lier_interieurs` ;
**audit** `--audit` (couverture des 23 architectures du projet).

### `quetes.py`
Quêtes dérivées d'états réels : péage détruit (reprise/enquête), fermé (contrebande/diplomatie),
franc (ordre), axe dangereux (escorte), guerre (sauvetage/message/recon), donjon (exploration),
échos de chronique ; scènes chaînées (voyage → bataille P15/P21/P20 → Intérieur P22) ; complications ;
récompenses ; exports MD + pages de journal Foundry.

### `foundry_native.py`
Module Foundry v10–v12 complet : `module.json` + `module.js` (bouton contrôles de scène + macro,
import 1 clic) + `data.json` (scènes grid+flags, rolltables, journaux Charte/Chronique/Armorial/Quêtes)
+ `assets/carte.png`.

---

## 🖥️ Atelier web (Option A) — couverture fonctionnelle

| Onglet / écran | Fonctionnalités | Modules exploités |
|---|---|---|
| **Bibliothèque** (sidebar) | mondes sauvegardés (thumbs, seed, params), création avec job progressif, SQLite | service, G, K, H, C, D |
| **Carte** | pan/zoom, calques SVG (frontières, péages colorés par état, pins quêtes), inspecteur de tuile (codes H/B/G/D, table locale d20, panneau P21, ouverture Intérieur P22 + slider `--sat`) | G, K, R, B2, I |
| **Dynamique** | slider d'années (frames), événements de l'année, GIF complet | D, C |
| **Rencontres** | tables régionales dépliables (avec situations), simulateur de voyage A→B (journal jour/jour) | R |
| **Quêtes** | cartes de quêtes complètes (accroche, commanditaire, lieu, scènes, complications) | Q |
| **Intérieur** | ouverture d'un plan P22 par coordonnées, réglage saturation | I |
| **Atlas & Exports** | atlas.pdf, foundry.zip, md.zip, vtt foundry/roll20.json, dyn.gif (jobs + liens) | A, FN, R |
| **Héraldique** | feuille d'armorial paramétrable (n, seed) | H |
| **Audit** | rapport d'exhaustivité P22 | I |

### API principale (`server/app.py`)

```
GET  /api/worlds                     bibliothèque
POST /api/worlds                     création (seed,w,h,royaumes,ans) → job
GET  /api/jobs/{jid}                 progression (status, stage, pct)
GET  /api/catalog                    codes d'arêtes par ID (inspecteur)
GET  /api/worlds/{wid}/meta | /data/{grid,monde,etats,fiches,ev,tables,quetes,bords}
GET  /api/worlds/{wid}/map.png?an=   carte finale ou frame d'année
GET  /api/worlds/{wid}/dyn.gif
GET  /api/worlds/{wid}/interieur/{x}/{y}?sat=
GET  /api/worlds/{wid}/tables/local?x=&y=
GET  /api/worlds/{wid}/bataille?tid=
POST /api/worlds/{wid}/voyage        {dep:[x,y], arr:[x,y]} → journal
POST /api/worlds/{wid}/atlas | /foundry      jobs d'export
GET  /api/worlds/{wid}/atlas.pdf | /foundry.zip | /md.zip | /vtt/{foundry,roll20}
GET  /api/heraldique/sheet?n=&seed=
GET  /api/audit
```

---

## 🎨 Charte graphique (v3.0)

- **Style** : encre + aquarelle, vue dessus/isométrique ; planches fond sombre à bord noir ; cartes parchemin ; légendes FR + rose des vents.
- **Voies** : route = double trait brun ; piste = tirets bruns (point rouge = dangereuse) ; voie maritime = tirets bleus entre ancres.
- **Politique** : frontières pointillées colorées ; blason à la capitale ; péage = poteau+drapeau (noir=détruit, rouge=fermé, blanc=franc).
- **Icônes** : village, ville fortifiée, château à bannière, donjon=crâne, ruines=colonnes, bataille=épées, port=ancre, cromlech, auberge, tour de guet, repaire de dragon.
- **Intérieurs (P22)** : plan plongé strict, double trait + hachures externes, connexions 1/5, objets à plat, accents désaturables.

**Planches** : P01 terrains · P02 connecteurs · P03 donjons · P04 structures · P05 côtes/mer · P06 toundra ·
P07 Underdark · P08 village · P09 ville · P10 jungle · P11 montagnes/cols · P12 marécages · P13 icônes ·
P14 ville désertique · P15 batailles terrestres · P16 batailles navales · P17 frontières/blasons ·
P18 Underdark hex · P19 tuiles hex · P20 poursuite/météo · P21 bataille urbaine · P22 intérieurs.
**Cartes** : M1–M8 (assemblages, hexmaps 5/25/100 km, atlas d'Aeloria).

---

## 🧪 Audit & reproductibilité

- `python3 interieur.py --audit` (ou onglet **Audit** web) : codes inchangés, couverture des 23 architectures,
  pools de profils, génération de test → `COUVERTURE OK ✔`.
- **Tout est seedé** : carte, politique, chronique, dynamique, rencontres, quêtes, atlas, blasons, intérieurs.
  Une même seed = un même monde de bout en bout ; l'UI permet de le rejouer à l'identique.

## 🎲 Intégration VTT

- **Foundry natif** : dossier module (CLI `foundry_native.py` ou bouton web) → `Data/modules/geomorphes-kit/`,
  activer, bouton 🗺️ ou macro « Import Kit Géomorphes » (scènes grid+flags, rolltables, journaux, quêtes).
- **JSON génériques** : `*.foundry.json` / `*.roll20.json` (scène, tables, handouts) via `kit_extensions` / `rencontres_dyn`.

## 📜 Licence

Projet fourni à des fins personnelles/associatives de jeu de rôle. Les visuels générés restent soumis aux
conditions de l'outil de génération utilisé. Aucune garantie ; utilisez à votre table.

## 🛣️ Roadmap

- Démo statique **Pyodide** (kit 100 % navigateur, GitHub Pages).
- Appli desktop **Tauri** + sidecar Python (offline MJ).
- Auth multi-MJ + partage d'URL seedée (`?seed=…&params=…`).
- Version hexagonale des planches carrées (hexmaps tactiques).
- Générateur de PNJ cohérents avec quêtes & chronique.
- Atlas PDF « campagne » multi-mondes (plusieurs seeds nommées).
