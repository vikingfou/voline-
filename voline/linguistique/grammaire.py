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


# Pronoms qui remplacent un mot connu : « le chat » -> « il ».
PRONOMS_SUJET = {("m", "s"): "il", ("f", "s"): "elle",
                 ("m", "p"): "ils", ("f", "p"): "elles"}


def pronom_sujet(genre: str = "m", nombre: str = "s") -> str:
    """Le pronom qui remplace le mot : il, elle, ça, ils, elles."""
    if nombre == "p":
        return PRONOMS_SUJET.get(("f" if genre == "f" else "m", "p"), "ils")
    return PRONOMS_SUJET.get((genre, "s"), "ça")


# Adjectifs qui ne suivent pas la règle régulière :
# masculin singulier -> (féminin, pluriel masculin, pluriel féminin).
ACCORDS_ADJECTIFS = {
    "beau": ("belle", "beaux", "belles"),
    "nouveau": ("nouvelle", "nouveaux", "nouvelles"),
    "vieux": ("vieille", "vieux", "vieilles"),
    "fou": ("folle", "fous", "folles"),
    "mou": ("molle", "mous", "molles"),
    "blanc": ("blanche", "blancs", "blanches"),
    "bon": ("bonne", "bons", "bonnes"),
    "gentil": ("gentille", "gentils", "gentilles"),
    "favori": ("favorite", "favoris", "favorites"),
    "frais": ("fraîche", "frais", "fraîches"),
    "public": ("publique", "publics", "publiques"),
    "turc": ("turque", "turcs", "turques"),
    "gros": ("grosse", "gros", "grosses"),
}


def accorder_adjectif(adjectif: str, genre: str = "m",
                      nombre: str = "s") -> str:
    """Accorde un adjectif : noir -> noire / noirs / noires, avec les
    exceptions courantes (beau -> belle, blanc -> blanche...)."""
    if not adjectif:
        return adjectif
    base = adjectif.lower()
    if base in ACCORDS_ADJECTIFS:
        feminin, pluriel_m, pluriel_f = ACCORDS_ADJECTIFS[base]
        if nombre == "p":
            return pluriel_f if genre == "f" else pluriel_m
        return feminin if genre == "f" else base
    # Règles régulières : -e au féminin, -s au pluriel (-es au fém. pl.).
    feminin = base if base.endswith("e") else base + "e"
    if nombre == "p":
        if genre == "f":
            return feminin if feminin.endswith("s") else feminin + "s"
        return base if base.endswith(("s", "x", "z")) else base + "s"
    return feminin if genre == "f" else base
