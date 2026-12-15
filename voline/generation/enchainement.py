"""Étape 5 : les enchaînements.

Voline assemble elle-même des réponses en plusieurs phrases : sa
définition, puis une connaissance liée reliée par un mot de liaison,
puis parfois une question spontanée. Aucune phrase pré-écrite d'un
bout à l'autre : chaque morceau vient de ses moteurs.
"""

from voline.generation import hasard, liaisons
from voline.generation.phraseur import reponse_definition, suffixe_confiance
from voline.linguistique import grammaire

QUESTIONS = (
    "Et toi, tu l'utilises souvent ?",
    "Ça te dit quelque chose ?",
    "Tu veux que je t'explique un autre mot ?",
)

# Question spéciale pour les noms : on met le mot au pluriel.
QUESTION_MOTS = "Au fait, tu connais d'autres {pluriel} ?"


def construire(mot: str, definition: str, etat: str,
               genre: str = "inconnu", categorie: str = "nom",
               genre_premier_mot: str = "", lie=None,
               avec_question=None) -> str:
    """Fabrique la réponse complète.

    - lie : tuple (mot, definition, etat, sens) d'une connaissance
      reliée, ou None ;
    - avec_question : True/False pour forcer, None pour laisser le
      hasard décider (une fois sur trois environ).
    """
    phrase1 = reponse_definition(mot, definition, etat, genre,
                                 categorie, genre_premier_mot,
                                 annoncer_etat=False)
    texte = phrase1
    if lie:
        mot_lie, definition_liee, etat_lie, sens = lie
        phrase2 = reponse_definition(mot_lie, definition_liee, etat_lie,
                                     annoncer_etat=False)
        texte = liaisons.lier(phrase1, phrase2, sens)
        # La note de confiance du mot demandé vient à la toute fin.
        texte = f"{texte}{suffixe_confiance(etat)}".strip()

    if avec_question is None:
        avec_question = hasard.choisir((True, False, False))
    if avec_question:
        banque = (QUESTIONS + (QUESTION_MOTS,)
                  if categorie == "nom" else QUESTIONS)
        question = hasard.choisir(banque)
        if "{pluriel}" in question:
            question = question.replace("{pluriel}",
                                        grammaire.pluriel(mot))
        texte = f"{texte} {question}"
    return texte
