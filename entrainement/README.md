# Le corpus d'entraînement de VOLINE

C'est ici qu'on prépare le cerveau à elle : les échanges qui
apprendront à VOLINE à parler comme elle doit parler.

## Comment ça marche

1. Les échanges vivent dans des fichiers `.txt` simples, au format :

```
=== utilisateur
la question
=== voline
la réponse de VOLINE
```

2. `echanges_base.txt` contient le corpus de départ (écrit par le projet).
   Tu peux créer tes propres fichiers, par exemple `echanges_antonin.txt`,
   avec le même format. Mets-y surtout : des questions que TU poses,
   des réponses exactement comme tu voudrais qu'elle réponde.

3. Tu assembles le corpus :

```
python construire_corpus.py
```

   Il produit `entrainement/corpus.jsonl`, prêt pour Unsloth, avec la
   personnalité de VOLINE (son prompt système) déjà intégrée.

## Les règles d'or du corpus

- La qualité avant la quantité : une réponse bancale dans le corpus
  enseigne à VOLINE à être bancale.
- Chaque réponse doit être exactement celle que tu voudrais lire.
- On écrit comme on parle : tutoiement, phrases naturelles, pas de style
  administratif.
- En finance : jamais de certitude, toujours des niveaux, des scénarios
  et des hypothèses.
- Elle ne dit jamais qu'elle va ouvrir un trade : elle conseille,
  l'utilisateur exécute.

## L'entraînement avec Unsloth (quand le corpus sera prêt)

1. Environnement séparé recommandé (pour ne pas toucher à VOLINE) :
   ```
   python -m venv entrainement-env
   entrainement-env\Scripts\activate
   pip install unsloth
   ```
2. Charger Qwen2.5-3B-Instruct, entraîner avec `entrainement/corpus.jsonl`
   (quelques époques suffisent), puis exporter le GGUF fusionné.
3. Placer le GGUF obtenu dans `data/modeles/` (par exemple
   `voline-finetune.gguf`) et pointer la clé `modele` de `config.json`
   vers lui. L'ancien cerveau reste intact : tu peux toujours revenir.
