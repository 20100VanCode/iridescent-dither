# iridescent-dither
Video filter dithering + gradients

<img width="487" height="645" alt="Iridescent Dither Screenshot" src="https://github.com/user-attachments/assets/dbd6ae01-3489-4abf-8aca-6f88821dd5b4" />


# iridescent-dither

Un filtre vidéo en ligne de commande qui applique un rendu **dithering + gradient de couleur iridescent/pétrole** à n'importe quelle vidéo — de façon identique et reproductible sur tous vos exports.

Pensé pour créer une identité visuelle de chaîne cohérente, sans avoir à régler un filtre à l'œil dans un logiciel de montage à chaque nouvelle vidéo.

![style](https://img.shields.io/badge/style-dithering%20%2B%20gradient%20map-6a3f8f)
![python](https://img.shields.io/badge/python-3.8%2B-blue)
![ffmpeg](https://img.shields.io/badge/requires-ffmpeg-black)

---

## Aperçu du principe

Le rendu repose sur deux techniques combinées :

1. **Gradient map** — la luminance de chaque pixel (ses niveaux de gris) est remappée vers une couleur d'un dégradé personnalisé, plutôt que de rester en noir et blanc. C'est ce qui donne la teinte "pétrole" : bleu profond → teal → violet → magenta → or.
2. **Dithering ordonné (matrice de Bayer)** — au lieu d'un dégradé lisse (qui produirait des bandes de couleur nettes), la transition entre paliers de gris est "cassée" par un motif de trame, ce qui crée la texture granuleuse caractéristique — un peu comme les jeux d'aventure en pixel art ou les vieux écrans à palette limitée.

Le résultat ressemble à une nappe d'huile qui capte la lumière : jamais un aplat uniforme, toujours un léger grain qui bouge.

---

## Installation

### Prérequis

- **Python 3.8+**
- **ffmpeg** (avec `ffprobe`, installé automatiquement avec ffmpeg)
- **numpy**

### macOS

```bash
# ffmpeg via Homebrew (si pas déjà installé)
brew install ffmpeg

# numpy
pip3 install numpy
# si erreur "externally-managed-environment" :
pip3 install numpy --break-system-packages
```

### Linux (Debian/Ubuntu)

```bash
sudo apt install ffmpeg
pip3 install numpy
```

### Windows

```bash
# via winget
winget install ffmpeg
pip install numpy
```

### Vérifier l'installation

```bash
ffmpeg -version
python3 -c "import numpy; print(numpy.__version__)"
```

---

## Utilisation

### En ligne de commande

```bash
python3 iridescent_dither.py entree.mp4 sortie.mp4
```

C'est tout — les réglages par défaut appliquent déjà le look complet.

### Avec une interface web (local, sans terminal)

Pour une utilisation sans ligne de commande — glisser-déposer une vidéo, ajuster les paramètres avec des sliders, comparer avant/après :

```bash
cd webapp
pip3 install -r requirements.txt
python3 app.py
```

Le navigateur s'ouvre automatiquement sur `http://127.0.0.1:5050`. Tout le traitement reste local — voir [`webapp/README.md`](webapp/README.md) pour le détail.

### Options disponibles

| Option | Défaut | Effet |
|---|---|---|
| `--levels N` | `8` | Nombre de paliers de gris avant dithering. Plus bas = contraste plus dur et posterisé, plus haut = transitions plus douces. |
| `--bayer N` | `4` | Taille de la matrice de dithering (`2`, `4`, `8` ou `16`). Plus petit = grain plus gros et visible ; plus grand = grain plus fin et régulier. |
| `--scale F` | `1.0` | Facteur de résolution de traitement. `0.5` traite la vidéo à moitié résolution puis la ré-agrandit sans lissage — le grain devient deux fois plus gros, effet "chunky" façon PS1. |
| `--crf N` | `18` | Qualité d'encodage x264 (plus bas = meilleure qualité / fichier plus lourd). |

### Exemples

```bash
# Rendu par défaut
python3 iridescent_dither.py clip.mp4 clip_out.mp4

# Grain plus fin et régulier, contraste plus doux
python3 iridescent_dither.py clip.mp4 clip_fin.mp4 --bayer 8 --levels 10

# Grain gros et posterisé, façon vieille console
python3 iridescent_dither.py clip.mp4 clip_retro.mp4 --bayer 2 --levels 5 --scale 0.5

# Encodage haute qualité pour montage final
python3 iridescent_dither.py clip.mp4 clip_final.mp4 --crf 15
```

### Tester plusieurs réglages rapidement

Sur macOS/Linux, un petit script shell permet de comparer plusieurs variantes d'un coup sur un même extrait :

```bash
#!/bin/bash
for bayer in 2 4 8; do
  for levels in 5 8 12; do
    python3 iridescent_dither.py extrait.mp4 "test_b${bayer}_l${levels}.mp4" --bayer $bayer --levels $levels
  done
done
```

---

## Personnaliser la palette de couleurs

Le dégradé est défini en haut du fichier `iridescent_dither.py`, dans `GRADIENT_STOPS` :

```python
GRADIENT_STOPS = [
    (0.00, (6, 8, 18)),        # noir bleuté profond
    (0.18, (8, 38, 58)),       # bleu pétrole
    (0.38, (18, 90, 108)),     # teal
    (0.55, (70, 58, 140)),     # violet
    (0.72, (185, 58, 150)),    # magenta
    (0.88, (232, 128, 88)),    # or rosé
    (1.00, (255, 226, 182)),   # blanc chaud
]
```

Chaque ligne est `(position sur le dégradé de 0 à 1, couleur RGB de 0 à 255)`. Les positions doivent rester croissantes ; le nombre de points est libre. Quelques palettes de départ pour s'amuser :

```python
# Cyberpunk froid
GRADIENT_STOPS = [
    (0.00, (5, 5, 15)),
    (0.35, (20, 30, 90)),
    (0.65, (30, 180, 200)),
    (1.00, (240, 240, 255)),
]

# Corail / coucher de soleil tropical
GRADIENT_STOPS = [
    (0.00, (20, 10, 30)),
    (0.30, (120, 30, 80)),
    (0.60, (230, 90, 60)),
    (1.00, (255, 220, 160)),
]
```

---

## Comment ça marche en interne

Toute la logique de traitement vit dans **`dither_core.py`**, à la racine du repo — c'est la source de vérité unique, importée à la fois par le script CLI (`iridescent_dither.py`) et par l'interface web (`webapp/app.py`), pour éviter toute divergence entre les deux.

1. **Décodage** — `ffmpeg` est lancé en sous-processus pour décoder la vidéo d'entrée en flux brut (`rawvideo`, `rgb24`), frame par frame, via un pipe.
2. **Traitement par frame** (`numpy`, vectorisé — pas de boucle pixel par pixel) :
   - conversion en luminance (formule standard `0.299R + 0.587G + 0.114B`)
   - quantification sur `N` paliers avec seuillage par matrice de Bayer normalisée et carrelée sur toute l'image
   - lookup dans une LUT 256 entrées interpolée depuis `GRADIENT_STOPS`
3. **Encodage** — les frames traitées sont ré-envoyées à un second processus `ffmpeg` qui les encode en H.264, en réattachant la piste audio originale de la vidéo source.

Aucune dépendance à OpenCV ni MoviePy — uniquement `ffmpeg` (déjà quasi-universellement installé chez les créateurs vidéo) et `numpy`. L'interface web ajoute `flask` comme unique dépendance supplémentaire.

### Arborescence du repo

```
.
├── dither_core.py         # logique de traitement — source de vérité unique
├── iridescent_dither.py   # interface en ligne de commande
├── README.md
└── webapp/                # interface web locale (optionnelle)
    ├── app.py
    ├── requirements.txt
    ├── templates/index.html
    └── static/{style.css, app.js}
```

---

## Limites connues

- Le traitement se fait entièrement en RAM frame par frame ; sur des vidéos 4K très longues, ça peut être lent (le goulot d'étranglement est l'aller-retour Python ↔ ffmpeg, pas le calcul numpy lui-même).
- Le dithering est recalculé indépendamment sur chaque frame : sur des plans très statiques, ça peut créer un léger scintillement du grain d'une frame à l'autre plutôt qu'un dithering "figé". C'est un choix esthétique assumé (ça renforce le côté organique), mais si vous préférez un grain fixe, il faudrait fixer la seed du pattern de Bayer par rapport à l'image plutôt qu'au temps — actuellement le motif est déjà spatialement fixe (pas de bruit aléatoire), donc ce scintillement vient uniquement du mouvement de l'image sous-jacente, pas du filtre lui-même.
- Pas de gestion de l'espace colorimétrique HDR — pensé pour du SDR standard.

---

## Roadmap / idées de contribution

- [ ] Option Floyd-Steinberg (diffusion d'erreur) en alternative au Bayer, pour un grain plus organique
- [ ] Prévisualisation temps réel sur une frame avant de lancer tout l'export
- [ ] Support de presets de palette nommés (`--palette cyberpunk`, `--palette corail`...)
- [ ] Traitement multi-thread / batch sur un dossier entier
- [ ] Export d'une LUT `.cube` compatible DaVinci Resolve / Premiere pour ceux qui préfèrent l'appliquer dans leur logiciel de montage

Les PR sont bienvenues.

## Licence

MIT — libre d'utilisation, modification et redistribution, y compris commercialement. Voir `LICENSE`.
