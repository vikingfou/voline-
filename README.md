# VOLINE

IA locale en français, avec son propre cerveau GGUF, sa mémoire persistante
et sa personnalité. Tout tourne sur ton PC, hors ligne, sans API en ligne.

## Ce que VOLINE est

- **Son propre cerveau** : un modèle GGUF préentraîné (Qwen2.5-3B-Instruct,
  ~2 Go), stocké dans `data/modeles/voline.gguf`. Remplaçable à tout moment
  (par exemple par un GGUF spécialisé finance) via `config.json`.
- **Une personnalité** : féminine, affirmée, drôle, directe, libre de ton.
  Voir `voline/personnalite.py` — c'est son caractère, modifiable.
- **Des connaissances financières** : marchés, forex, indices, matières
  premières, crypto, analyse technique et fondamentale, tous les indicateurs
  courants (RSI, MACD, Bollinger, Ichimoku, VWAP, Fibonacci...). Elle peut
  te dire « ouvre un trade ici », mais **elle n'ouvre jamais de trade
  elle-même** : tu restes le seul maître des positions.
- **Une mémoire** : ce qu'elle sait de toi (`profil.json`), tes corrections
  (`corrections.json`) et les derniers échanges (`historique.json`) vivent
  dans `data/memoire/`, sur ton PC.

## Installation (Windows, une seule fois)

1. Installe Python depuis https://www.python.org/downloads/
   (coche « Add Python to PATH » pendant l'installation).
2. Ouvre l'invite de commandes dans le dossier de VOLINE, puis :
   ```
   pip install llama-cpp-python huggingface_hub
   ```
   Remarque honnête : si `llama-cpp-python` échoue à s'installer sur
   Windows, il faut soit des Build Tools (C++), soit récupérer un fichier
   `.whl` précompilé correspondant à ta version de Python sur
   https://github.com/abetlen/llama-cpp-python/releases et faire
   `pip install nom_du_fichier.whl`.
3. Télécharge le cerveau de VOLINE (~2 Go, une seule fois) :
   ```
   python telecharger_modele.py
   ```

## Discussion

```
python main.py
```

Pendant la conversation :

| Commande | Effet |
|---|---|
| `/aide` | liste des commandes |
| `/profil` | ce que VOLINE sait de toi |
| `/retiens prenom Antonin` | lui faire retenir un fait |
| `/correction texte` | lui faire retenir une correction |
| `/oublier prenom` | effacer un fait |
| `/memoire effacer` | effacer toute la mémoire |
| `/quit` | partir |

## Configuration (`config.json`)

| Clé | Défaut | Rôle |
|---|---|---|
| `modele` | `data/modeles/voline.gguf` | chemin du cerveau GGUF |
| `depot_huggingface` | `Qwen/Qwen2.5-3B-Instruct-GGUF` | dépôt du modèle |
| `fichier_huggingface` | `qwen2.5-3b-instruct-q4_k_m.gguf` | fichier du dépôt (joker `*` accepté) |
| `contexte` | 4096 | taille de mémoire de conversation du modèle |
| `temperature` | 0.8 | créativité (0 = figé, 1+ = spontané) |
| `top_p` | 0.95 | diversité des mots choisis |
| `max_reponse` | 512 | longueur maximale d'une réponse |
| `nb_echanges_memoire` | 8 | échanges récents dont VOLINE se souvient |
| `threads` | 0 | 0 = laisser Python choisir |
| `gpu_couches` | -1 | -1 = tout envoyer sur le GPU (carte NVIDIA avec version CUDA de llama-cpp-python) ; 0 = processeur uniquement |

## Carte graphique NVIDIA (fortement recommandé)

Avec une carte NVIDIA, installe la version CUDA de llama-cpp-python :
VOLINE tourne alors sur le GPU, 10 à 20 fois plus vite.

1. Vérifie ton pilote : `nvidia-smi` (le numéro « CUDA Version » en
   haut à droite indique ce que ton pilote accepte)
2. Installe la version adaptée :
   - CUDA Version ≥ 12.4 → wheel de la release `v0.3.37-cu124`
   - CUDA Version ≥ 11.8 → wheel de la release `v0.3.37-cu118`
   Par exemple :
   ```
   pip install https://github.com/abetlen/llama-cpp-python/releases/download/v0.3.37-cu124/llama_cpp_python-0.3.37-py3-none-win_amd64.whl
   ```
3. Laisse `"gpu_couches": -1` dans config.json (défaut).
   Sur une machine sans GPU, cette valeur est ignorée : VOLINE
   repasse automatiquement sur le processeur.

Un 3B Q4_K_M tient entièrement dans la mémoire vidéo d'une RTX 3060 (12 Go).

## Changer de cerveau

Mets un autre fichier GGUF dans `data/modeles/` et pointe la clé `modele`
de `config.json` vers lui. Pour en télécharger un autre depuis Hugging Face,
change `depot_huggingface` et `fichier_huggingface` puis relance
`python telecharger_modele.py`. Un GGUF spécialisé finance remplacera le
modèle généraliste quand un modèle de qualité sera identifié.

## Structure du projet

```
main.py                    la conversation
telecharger_modele.py      télécharge le cerveau GGUF
construire_corpus.py       assemble le corpus d'entraînement
entrainement/              les échanges qui apprendront à VOLINE à parler
voline/configuration.py    lecture de config.json
voline/personnalite.py     le caractère de VOLINE
voline/moteur.py           chargement du GGUF et génération
voline/memoire.py          mémoire persistante (JSON)
tests/                     tests automatisés
```

`data/` (cerveau + mémoire) n'est pas versionné : tout ce que VOLINE
apprend reste sur ton PC.

## Les règles du projet

- VOLINE conseille, propose, a des avis tranchés — mais n'exécute jamais
  de trade.
- Elle ne présente jamais une hypothèse comme une certitude : les marchés
  restent imprévisibles.
- La plateforme de bourse (graphiques, cTrader) viendra plus tard :
  d'abord on rend VOLINE prête.
