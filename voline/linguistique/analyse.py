"""Analyse linguistique : découper et préparer une phrase française.

La tokenisation respecte les apostrophes (« c'est » reste un bloc) et
la normalisation met en minuscules sans toucher aux accents.
"""

import re
import unicodedata

MOT_FRANCAIS = re.compile(r"[a-zàâäéèêëîïôöùûüçñ]+(?:['’][a-zàâäéèêëîïôöùûüçñ]+)?")


def retirer_accents(texte: str) -> str:
    """Enlève les accents : « félin » et « felin » deviennent pareils.

    Ça sert à reconnaître les phrases écrites sans accents, très
    courant en clavardage (« ca va », « c est quoi un felin »)."""
    decomp = unicodedata.normalize("NFD", texte or "")
    return "".join(c for c in decomp if not unicodedata.combining(c))


def normaliser(phrase: str) -> str:
    """Minuscules, apostrophe droite, espaces simples, sans ponctuation."""
    phrase = phrase.lower().strip()
    phrase = phrase.replace("’", "'")
    phrase = phrase.replace(".", " ").replace(",", " ").replace("?", " ")
    phrase = phrase.replace("!", " ").replace(";", " ").replace(":", " ")
    phrase = phrase.replace("«", " ").replace("»", " ")
    return " ".join(phrase.split())


def tokeniser(phrase: str) -> list:
    return MOT_FRANCAIS.findall(normaliser(phrase))


def retirer_determinants(suite: str, determineurs: set) -> str:
    """Enlève les déterminants et mots vides en début de groupe nominal.

    « la bourse » devient « bourse », « un grand animal » devient
    « grand animal » (on ne garde que ce qui porte du sens).
    """
    mots = suite.split()
    while mots and mots[0].lower().strip("'") in determineurs:
        mots.pop(0)
    return " ".join(mots).strip()
