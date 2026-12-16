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
python ecole.py     # ou l'école : la maîtresse fait la classe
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

## L'école : la maîtresse fait la classe

```bash
python ecole.py
```

Tu choisis la matière (français, bourse), la maîtresse donne la leçon,
Voline enregistre (état **FIABLE**, origine « école » — c'est du cours).
La leçon est **totalement continue** : rien à presser, elle apprend mot
après mot sans s'arrêter. **Ctrl+C** clôt la séance : tout est déjà
enregistré, et la prochaine reprend **au mot exact** où elle s'était
arrêtée.

## Une API universelle pour toutes les IA

Pour donner une voix en direct à la maîtresse (et à la recherche), crée un
fichier `api.json` à la racine :

```json
{
  "type": "gemini",
  "cle": "TA_CLE",
  "modele": "gemini-2.0-flash"
}
```

Le champ `type` accepte **gemini**, **openai** (OpenAI, et tous les services
compatibles : Mistral, Groq, DeepSeek, Ollama et LM Studio **en local** —
ajoute alors "url") et **anthropic** (Claude). Sans api.json ni cle_api.txt,
tout marche quand même : Wikipédia et les leçons écrites prennent le relais.

La clé reste sur ton PC : `api.json` et `cle_api.txt` ne sont jamais
versionnés. Ce que Voline apprend d'une IA reste « à vérifier » ; ce qu'elle
apprend à l'école est FIABLE (c'est le programme du cours).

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

## Le grand lexique : des centaines de milliers de mots

Voline peut lire un dictionnaire complet construit à partir du
**Wiktionnaire** (les mots français avec leurs définitions). Il vit
dans `data/lexique.sqlite`, en local, sans Internet :

```bash
python construire_lexique.py
```

Une seule commande : elle télécharge la base du Wiktionnaire
(~900 Mo), fabrique `data/lexique.sqlite` avec plus de 2 millions de
mots, et c'est fini. Compte environ une heure, tu peux laisser tourner.

Quand le lexique est présent, « c'est quoi ... ? » fonctionne pour des
centaines de milliers de mots. Ce que Voline y lit est enregistré dans
ses connaissances comme « à vérifier », origine « wiktionnaire » — comme
pour toute source externe. Sans le fichier, Voline vit exactement
comme avant.

## La banque de discussions : de vraies répliques humaines

Pour discuter sans GGUF ni API, Voline puise dans une banque de
**vraies conversations françaises** (sous-titres de films et séries du
corpus OpenSubtitles). Ce n'est ni un modèle ni un service : juste un
fichier de texte, dans le même esprit que le lexique. Il vit dans
`data/conversations.sqlite` :

```bash
python construire_conversations.py
```

Une seule commande : elle télécharge le corpus (~300 Mo en flux, il
s'arrête tout seul), garde les paires question/réponse les plus
fréquentes et fabrique une banque d'environ 500 000 échanges réels.

Après, quand Voline ne reconnaît pas une phrase (« tu fais quoi de
beau ? », « ca va de mon coter »...), elle répond avec une vraie
réplique humaine au lieu de rester muette. Les règles d'intention, le
vocabulaire et l'école gardent toujours la priorité : la banque ne
sert que pour ce qu'elle ne sait pas classer.

Limite honnête : la réplique la plus proche n'est pas toujours
parfaite (les sous-titres sont parfois décalés) — c'est le prix du
100 % fait main. Une correspondance plus fine pourra venir plus tard.

## Le cerveau GGUF : la conversation niveau ChatGPT, en local

Pour des réponses vraiment élaborées, Voline peut brancher un **cerveau
GGUF** : un modèle de langage téléchargé une fois, qui tourne en local
(sans Internet, sans API), et que tu remplaces quand tu veux en
changeant un simple fichier.

Installation :

1. `pip install llama-cpp-python` (le lecteur de cerveau)
2. Télécharge un modèle `.gguf` ci-dessous et place-le dans
   `data/modeles/voline.gguf` (ou mets son chemin dans `config.json`,
   clé `modele`)
3. `python main.py` — la bannière affiche « Cerveau GGUF chargé »

Modèles recommandés (du plus léger au plus costaud) :

| Modèle | Taille | Points forts |
|---|---|---|
| [CroissantLLMChat](https://huggingface.co/croissantllm/CroissantLLMChat-v0.1-GGUF) (fichier `Q4_K_M`) | ~872 Mo | Conçu pour le français (bilingue FR/EN), très léger |
| [Qwen2.5-3B-Instruct-GGUF](https://huggingface.co/Qwen/Qwen2.5-3B-Instruct-GGUF) (`Q4_K_M`) | ~2 Go | Généraliste très bon en français, déjà testé sur ton PC |
| [Luciole-8B-Instruct](https://huggingface.co/collections/OpenLLM-France/luciole-llm) (GGUF) | ~5 Go | Spécialisé français (OpenLLM-France), le plus naturel |
| [Lucie-7B-Instruct](https://huggingface.co/OpenLLM-France) (GGUF) | ~5 Go | 100 % français, souveraineté numérique |

Sur ta config (RTX 3060 12 Go), les modèles jusqu'à 7-8B en Q4 tournent
très bien.

Vérité honnête : aucun modèle n'est 100 % français (tous ont appris un
peu d'anglais). Mais Voline a pour consigne de répondre **uniquement en
français** (voir `voline/personnalite.py`), et un modèle spécialisé
français comme CroissantLLM ou Luciole donnera un français plus
naturel.

Ce que le cerveau change : salutations, blagues, questions ouvertes,
opinions — la conversation naturelle passe par lui. L'école, les
definitions apprises (avec les niveaux de confiance), la recherche et
la banque de discussions restent gérés par les moteurs faits main. Si
Voline répond elle-même à une question de dictionnaire, sa réponse
s'enregistre comme « à vérifier » : tu la valides comme le reste.

### Le mode carte graphique (recommandé) : llama-server

Pour libérer la RAM et gagner en vitesse, le cerveau peut tourner sur
ta carte graphique grâce au programme officiel **llama.cpp** :

1. Va sur https://github.com/ggml-org/llama.cpp/releases et télécharge
   l'archive CUDA pour Windows : `llama-...-bin-win-cuda-12.4-x64.zip`
   (+ l'archive `cudart-...` si elle est proposée, pour les DLL NVIDIA)
2. Décompresse le contenu **dans le dossier VOLINE** (à côté de
   `main.py`) : tu dois y voir `llama-server.exe`
3. Dans `config.json`, renseigne la clé `"serveur":
   "http://127.0.0.1:8080"`
4. Double-clique sur `lancer_serveur.bat` — sa fenêtre doit rester
   ouverte (c'est le cerveau qui tourne)
5. Lance `python main.py` ou `python fenetre.py` : VOLINE détecte le
   serveur tout seul

Dans ce mode, `llama-cpp-python` n'est plus nécessaire du tout, et le
GGUF tient entièrement dans la mémoire de la carte graphique.
