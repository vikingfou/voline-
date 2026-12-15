"""Étape 2 : les mots de liaison.

Voline ne se contente plus de phrases isolées : quand deux de ses
connaissances se touchent, elle les relie dans un même souffle avec un
connecteur (donc, d'ailleurs, mais...). Tout est assemblé à partir de
règles, donc traçable et modifiable.
"""

from voline.generation import hasard
from voline.generation.phraseur import majuscule

# Connecteurs qui peuvent ouvrir une seconde proposition complète.
CONNECTEURS = {
    "ajout": ("d'ailleurs", "et", "au fait"),
    "consequence": ("donc", "alors", "du coup"),
    "opposition": ("mais", "pourtant", "par contre"),
}

# Petits mots sans valeur de liaison, ignorés quand on cherche un lien.
MOTS_VIDES = {
    "c'est", "cest", "une", "un", "des", "le", "la", "les", "du", "de",
    "dans", "avec", "pour", "qui", "que", "quoi", "est", "sont", "etre",
    "plus", "tres", "aussi", "comme", "leur", "dont", "cette", "ce",
    "cet", "son", "sa", "ses", "sur", "par", "tout", "toute", "tous",
    "autre", "avant", "apres", "sans", "sous", "chez", "elle", "ils",
    "elles", "nous", "vous", "mais", "donc", "alors", "cela", "fait",
}


def lier(phrase1: str, phrase2: str, sens: str = "ajout") -> str:
    """Colle deux phrases complètes avec un mot de liaison.

    Deux styles : « Un chat, c'est un félin, d'ailleurs ... » ou
    « Un chat, c'est un félin. D'ailleurs ... ».
    """
    connecteur = hasard.choisir(CONNECTEURS.get(sens, CONNECTEURS["ajout"]))
    suite = phrase2[0].lower() + phrase2[1:] if phrase2 else phrase2
    if hasard.choisir((True, False)):
        return f"{phrase1.rstrip('. ')}, {connecteur} {suite}"
    return f"{phrase1} {majuscule(connecteur)} {suite}"


def mots_importants(texte: str) -> set:
    """Les mots qui portent du sens dans un texte (les petits mots
    grammaticaux sont écartés, et on ne garde que 4 lettres ou plus)."""
    importants = set()
    for brut in texte.lower().split():
        mot = brut.strip(",.;:!?«»'’()\"-")
        if len(mot) >= 4 and mot not in MOTS_VIDES:
            importants.add(mot)
    return importants


def trouver_lie(sujet: str, definition: str, connaissances) -> dict:
    """Cherche dans la base une autre connaissance liée à celle-ci.

    Deux connaissances sont liées quand leurs définitions partagent un
    mot important, ou quand le mot lui-même apparaît dans la définition
    (chat -> félin domestique, et félin est connue : lien trouvé).
    Renvoie None si rien ne se rapporte.
    """
    cles = mots_importants(definition)
    sujet = sujet.lower()
    meilleure, meilleur_score = None, 0
    for entree in connaissances.tout():
        mot2 = entree["mot"]
        if mot2 == sujet:
            continue
        communs = cles & mots_importants(entree["definition"])
        score = len(communs) + (1 if mot2 in cles else 0)
        if score > meilleur_score:
            meilleure = {"mot": mot2, "definition": entree["definition"],
                         "etat": entree["etat"]}
            meilleur_score = score
    return meilleure
