"""Grammaire française de VOLINE : accords, conjugaison, pluriels.

Règles écrites à la main, transparentes et modifiables. C'est le cœur
de ce qui garantit un français correct dans ses phrases.
"""

ARTICLES_DEFINIS = {("m", "s"): "le", ("f", "s"): "la", ("", "p"): "les",
                    ("m", "p"): "les", ("f", "p"): "les", ("inconnu", "s"): "le"}
ARTICLES_INDEFINIS = {("m", "s"): "un", ("f", "s"): "une", ("", "p"): "des",
                      ("m", "p"): "des", ("f", "p"): "des", ("inconnu", "s"): "un"}

VOYELLES = "aàâeéèêëiîïoôuùûyh"

ETRE_PRESENT = {
    "je": "suis", "tu": "es", "il": "est", "elle": "est",
    "nous": "sommes", "vous": "êtes", "ils": "sont", "elles": "sont",
    "on": "est",
}

AVOIR_PRESENT = {
    "je": "ai", "tu": "as", "il": "a", "elle": "a",
    "nous": "avons", "vous": "avez", "ils": "ont", "elles": "ont",
    "on": "a",
}

TERMINAISONS_ER = {
    "je": "e", "tu": "es", "il": "e", "elle": "e", "on": "e",
    "nous": "ons", "vous": "ez", "ils": "ent", "elles": "ent",
}


def commence_par_voyelle(mot: str) -> bool:
    return bool(mot) and mot[0].lower() in VOYELLES


def article_defini(mot: str, genre: str = "m", nombre: str = "s") -> str:
    """le chat, la maison, l'idée (élision), les amis."""
    if nombre == "p":
        return "les"
    article = ARTICLES_DEFINIS.get((genre, "s"), "le")
    if article in ("le", "la") and commence_par_voyelle(mot):
        return "l'"
    return article


def article_indefini(genre: str = "m", nombre: str = "s") -> str:
    return ARTICLES_INDEFINIS.get((genre, nombre), "un")


def pluriel(mot: str, categorie: str = "nom") -> str:
    """Règles régulières du pluriel français, exceptions incluses."""
    if not mot:
        return mot
    if mot.endswith(("s", "x", "z")):
        return mot
    if mot.endswith("al"):
        return mot[:-2] + "aux"
    if mot.endswith(("eau", "eu")):
        return mot + "x"
    return mot + "s"


def conjuguer_present(lemme: str, pronom: str) -> str:
    """Conjugue au présent : verbes irréguliers connus + verbes en -er."""
    lemme = lemme.lower()
    pronom = pronom.lower()
    if lemme == "être":
        return ETRE_PRESENT.get(pronom, "est")
    if lemme == "avoir":
        return AVOIR_PRESENT.get(pronom, "a")
    if lemme.endswith("er"):
        return lemme[:-2] + TERMINAISONS_ER.get(pronom, "e")
    return lemme
