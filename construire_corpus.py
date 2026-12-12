"""Assemble le corpus d'entraînement de VOLINE pour Unsloth.

Lit tous les fichiers .txt du dossier entrainement/ (les échanges),
y ajoute le prompt système de VOLINE, et produit entrainement/corpus.jsonl
au format attendu par les outils de fine-tuning :

    {"messages": [
        {"role": "system", "content": "<personnalité de VOLINE>"},
        {"role": "user", "content": "..."},
        {"role": "assistant", "content": "..."}
    ]}

Lancement :
    python construire_corpus.py
"""

import json
import os
import sys

RACINE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, RACINE)

from voline.personnalite import PROMPT_SYSTEME

DOSSIER_ENTRAINEMENT = os.path.join(RACINE, "entrainement")
FICHIER_CORPUS = os.path.join(DOSSIER_ENTRAINEMENT, "corpus.jsonl")

MARQUE_UTILISATEUR = "=== utilisateur"
MARQUE_VOLINE = "=== voline"


def lire_echanges(chemin: str) -> list:
    """Lit un fichier d'échanges au format « === utilisateur / === voline »."""
    with open(chemin, encoding="utf-8") as fichier:
        lignes = fichier.read().splitlines()

    echanges = []
    section = None
    texte = []
    for ligne in lignes:
        bas = ligne.strip().lower()
        if bas == MARQUE_UTILISATEUR or bas == MARQUE_VOLINE:
            if section and texte:
                echanges.append((section, "\n".join(texte).strip()))
            section = "user" if bas == MARQUE_UTILISATEUR else "assistant"
            texte = []
        elif ligne.strip() or texte:
            texte.append(ligne)
    if section and texte:
        echanges.append((section, "\n".join(texte).strip()))
    return echanges


def apparier(echanges: list) -> list:
    """Regroupe les répliques en paires (utilisateur, voline)."""
    paires = []
    en_cours = {}
    for role, contenu in echanges:
        if role == "user":
            if en_cours:
                raise ValueError("deux messages utilisateur consécutifs")
            en_cours = {"user": contenu}
        else:
            if "user" not in en_cours:
                raise ValueError("message voline sans question avant")
            en_cours["assistant"] = contenu
            paires.append(en_cours)
            en_cours = {}
    if en_cours:
        raise ValueError("question sans réponse à la fin du fichier")
    return paires


def construire() -> int:
    if not os.path.isdir(DOSSIER_ENTRAINEMENT):
        print(f"Dossier introuvable : {DOSSIER_ENTRAINEMENT}")
        return 1

    fichiers = sorted(
        f for f in os.listdir(DOSSIER_ENTRAINEMENT) if f.endswith(".txt"))
    if not fichiers:
        print("Aucun fichier .txt d'échanges dans entrainement/")
        return 1

    paires = []
    vues = set()
    for nom in fichiers:
        chemin = os.path.join(DOSSIER_ENTRAINEMENT, nom)
        for paire in apparier(lire_echanges(chemin)):
            cle = paire["user"].lower()
            if cle in vues:
                continue
            vues.add(cle)
            paires.append(paire)

    with open(FICHIER_CORPUS, "w", encoding="utf-8") as sortie:
        for paire in paires:
            exemple = {
                "messages": [
                    {"role": "system", "content": PROMPT_SYSTEME},
                    {"role": "user", "content": paire["user"]},
                    {"role": "assistant", "content": paire["assistant"]},
                ]
            }
            sortie.write(json.dumps(exemple, ensure_ascii=False) + "\n")

    print(f"Corpus prêt : {FICHIER_CORPUS}")
    print(f"  {len(paires)} échanges à partir de {len(fichiers)} fichiers")
    return 0


if __name__ == "__main__":
    sys.exit(construire())
