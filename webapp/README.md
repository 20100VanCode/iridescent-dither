# iridescent-dither — interface web locale

Interface web pour appliquer le filtre [iridescent-dither](../README.md) sans passer par le terminal. Tout tourne en local : le fichier vidéo ne quitte jamais ta machine.

![status](https://img.shields.io/badge/usage-local%20only-14606f)

## Installation

```bash
cd webapp
pip3 install -r requirements.txt
```

Il faut aussi `ffmpeg` installé et accessible dans le `PATH` (voir le README principal du projet pour l'installation par OS).

## Lancement

```bash
python3 app.py
```

Le navigateur s'ouvre automatiquement sur `http://127.0.0.1:5050`. Sinon, ouvre cette adresse manuellement.

Ctrl+C dans le terminal pour arrêter le serveur.

## Utilisation

1. Dépose une vidéo (ou clique pour en choisir une) — formats supportés : mp4, mov, m4v, avi, mkv, webm.
2. Ajuste les paramètres si besoin (paliers de gris, taille du grain, résolution de traitement, qualité d'export) — les valeurs par défaut donnent déjà un bon résultat.
3. Clique sur **Appliquer le filtre**. Une barre de progression suit le traitement image par image.
4. Une fois terminé, compare l'original et le résultat côte à côte, puis télécharge.

## Structure du projet

```
webapp/
├── app.py              # serveur Flask (routes, gestion des jobs en arrière-plan)
├── dither_core.py       # logique de traitement (partagée avec le script CLI)
├── requirements.txt
├── templates/
│   └── index.html
├── static/
│   ├── style.css
│   └── app.js
├── uploads/              # fichiers reçus, supprimés après traitement
└── outputs/               # vidéos traitées, servies à la demande
```

## Notes techniques

- Le traitement tourne dans un thread en arrière-plan par requête ; l'interface interroge `/api/status/<job_id>` toutes les 700ms pour la progression.
- Les fichiers uploadés sont supprimés automatiquement une fois le traitement terminé (ou en erreur).
- Taille max d'upload : 2 Go (ajustable via `MAX_CONTENT_LENGTH` dans `app.py`).
- Le serveur de développement Flask est utilisé tel quel : c'est volontaire, cet outil est prévu pour un usage local mono-utilisateur, pas pour être exposé sur un réseau public.

## Limitations à connaître

- Un seul traitement à la fois par job, mais plusieurs jobs peuvent tourner en parallèle si tu ouvres plusieurs onglets — sur une machine avec peu de cœurs CPU, ça ralentira chaque traitement plutôt que de planter.
- Pas d'authentification : n'expose pas ce serveur au-delà de `127.0.0.1` (ne le mets pas derrière `0.0.0.0` sans réfléchir à qui d'autre pourrait y accéder sur le réseau).
