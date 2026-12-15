# VOLINE

VOLINE est une intelligence artificielle francophone construite **de zéro**, sans modèle de langage préentraîné (pas de Qwen, Mistral, Llama, ni GGUF).

Son cerveau est un **moteur linguistique** : un vocabulaire français, des règles de grammaire et de conjugaison, un moteur de compréhension, une mémoire, une base de connaissances et un générateur de phrases. Tout est écrit en Python, tout tourne en local.

## Philosophie

- **Aucun LLM préentraîné.** Voline comprend le français grâce à des règles et des bases de données que nous construisons nous-mêmes, brique par brique.
- **Elle apprend de toi.** Tu lui enseignes des mots, des définitions, des faits. Elle les retient, les réutilise et les corrige quand l'information évolue.
- **Elle sait ne pas savoir.** Quand elle ne connaît pas un mot, elle te le dit et te demande de lui expliquer — ou elle cherche sur Internet si tu lui demandes.
- **Elle ne croit pas tout sur parole.** Chaque connaissance a une origine et un niveau de confiance.

## Installation

Aucune dépendance. Il faut juste **Python 3** (testé avec Python 3.12+).

```bash
python main.py      # en console
python fenetre.py   # ou en fenêtre graphique
```

Les bases de données SQLite (vocabulaire, connaissances) sont créées automatiquement au premier lancement dans `bases/`.

## Exemple de conversation

```
Toi   : salut
VOLINE : Salut ! Moi c'est Voline. Et toi, comment tu t'appelles ?

Toi   : je m'appelle Kevin
VOLINE : Enchanté Kevin ! Ravi de faire ta connaissance.

Toi   : la bourse est un marché où on échange des actions
VOLINE : J'ai retenu : « bourse », c'est « marché où on échange des actions ».
         C'est ce que tu m'as appris : dis-moi « c'est vrai » pour confirmer.

Toi   : c'est vrai
VOLINE : Parfait, je considère maintenant cette information comme fiable.

Toi   : c'est quoi la bourse ?
VOLINE : Une bourse, c'est un marché où on échange des actions. (FIABLE)

Toi   : cherche volatilité
VOLINE : Voici ce que j'ai trouvé auprès d'une IA à propos de « volatilité » :
         ...
         Je l'enregistre comme « à vérifier » : on validera ensemble.
```

## Commandes

| Commande | Effet |
|---|---|
| `/aide` | Affiche l'aide |
| `/connaissances` | Liste tout ce que Voline sait, avec l'état de chaque connaissance |
| `/profil` | Affiche ce qu'elle retient de toi (prénom, etc.) |
| `/effacer` | Efface la mémoire de conversation |
| `/quit` | Quitte |

## Recherche : une IA pour expliquer les mots

Quand tu tapes « cherche mot », Voline demande à **Gemini** (Google) de lui
expliquer le mot en français. Sans clé, elle utilise Wikipédia.

Pour activer Gemini (gratuit) :

1. Crée une clé sur https://aistudio.google.com/app/apikey (compte Google)
2. À la racine du projet, crée un fichier `cle_api.txt` contenant juste la clé
3. Relance `python main.py` — le démarrage affiche « Recherche : Gemini »

Le fichier `cle_api.txt` reste sur ton PC, il n'est jamais envoyé sur GitHub.
Ce que Voline apprend d'une IA reste marqué « à vérifier » : une IA est une
source, pas une vérité.

## Niveaux de confiance

Chaque connaissance porte son origine et son état :

| État | Signification |
|---|---|
| `entendu` | Voline l'a appris de toi, mais tu ne l'as pas confirmé |
| `à vérifier` | Venu d'Internet, à valider ensemble |
| `FIABLE` | Confirmé explicitement (« c'est vrai ») |

« c'est faux » supprime une connaissance fausse. Voline ne présente jamais une information « entendue » comme une vérité.

## Deux façons de lui parler

| | Console (`main.py`) | Fenêtre (`fenetre.py`) |
|---|---|---|
| Style | invite de commande | messagerie, thème sombre |
| Cerveau | le même | le même |
| Mémoires et bases | partagées | partagées |

Ce qu'elle apprend dans l'un, elle le retrouve dans l'autre : même cerveau, même mémoire.

## Architecture

```
voline/
├── linguistique/     # vocabulaire, grammaire, analyse de texte
├── comprehension/    # détection des intentions (question, affirmation...)
├── connaissances/    # base de définitions et de faits (SQLite)
├── memoire/          # mémoire conversationnelle et profil (JSON)
├── apprentissage/    # intégration des nouvelles connaissances
├── recherche/        # consultation d'Internet (Wikipédia FR)
├── generation/       # formulation des réponses
└── discussion.py     # le chef d'orchestre qui relie tout
```

Chaque moteur est indépendant et remplaçable : on pourra les améliorer sans jamais reconstruire l'ensemble.

## Stockage

- `bases/` : les bases SQLite (vocabulaire, connaissances) — créées sur ton PC, non versionnées.
- `data/` : la mémoire de conversation — sur ton PC, non versionnée.

Ce que Voline apprend reste chez toi.

## Règles du projet

- Construction **progressive** : on comprend chaque brique avant de passer à la suivante.
- Voline **avoue ne pas savoir** plutôt que d'inventer.
- La plateforme bourse (Stella, cTrader) viendra **ensuite**, quand Voline saura communiquer correctement. Le projet de bot de trading est en pause, pas abandonné — et Voline n'ouvrira jamais de trade elle-même.

## Tests

```bash
python -m unittest discover -s tests
```
