"""Moteur de compréhension : identifier ce que l'utilisateur veut.

Chaque intention reçoit les informations nécessaires pour agir :
question de définition (avec son sujet), affirmation à apprendre,
validation, salutation, etc. Ce que VOLINE ne comprend pas est
explicitement signalé, pour qu'elle puisse demander des précisions.
"""

import re

from voline.linguistique.analyse import (normaliser, retirer_accents,
                                         retirer_determinants)

DETERMINEURS = {
    "le", "la", "les", "l", "un", "une", "des", "du", "de",
    "mon", "ma", "mes", "ton", "ta", "tes", "son", "sa", "ses",
    "ce", "cet", "cette", "ces", "au", "aux",
}

# Une annonce de question, SANS contenu derriere (« dis moi »,
# « j'ai une question », « écoute ») : vif prepare sa phrase, inutile
# d'aller chercher le cerveau, on repond simplement « je t'ecoute ».
# Des qu'il y a un sujet derriere (« j'ai une question sur le RSI »),
# ce n'est PAS une annonce : la phrase suit son chemin normal.
_MORCEAUX_ANNONCE = (r"(?:dis[ -]?moi|dit[ -]?moi|[eé]coute(?: moi)?|"
                     r"j'? ?ai une (?:question|demande)|"
                     r"(?:une|ma|petite) question|je te pose une question|"
                     r"attends|t'?es la|tu es la|allo)")
MOTIFS_ANNONCE = re.compile(
    # une salutation peut trainer devant (« salut dis moi ») : elle ne
    # compte pas, la phrase reste une annonce vide.
    rf"^(?:(?:salut|bonjour|bonsoir|hey|coucou|hello|yo)\s+)?"
    rf"{_MORCEAUX_ANNONCE}(?:\s+{_MORCEAUX_ANNONCE})*$")

MOTIFS_SALUTATION = re.compile(
    r"^(salut|bonjour|bonsoir|hey|coucou|hello|yo)\b")
MOTIFS_ETAT = re.compile(
    r"comment (ça|ca|sa|ca va|tu vas|vas-tu|tu te sens)"
    r"|^(ça|ca|sa) va\b")

# L'utilisateur parle de LUI-MÊME (« ça va de mon côté », « je vais
# bien ») : motifs comparés sans accents, pour les phrases écrites à
# la va-vite. Les accents français sont absents de ces motifs.
MOTIFS_ETAT_UTILISATEUR = re.compile(
    r"^moi (ca|sa) va"
    r"|^(ca|sa) va (de )?moi"
    r"|de mon cote"
    r"|^(ca|sa) va et toi"
    r"|^je vais ?$"
    r"|^je vais (bien|tres bien|pas mal|mal|pas bien|mieux|super)"
    r"|^tout va bien( de mon cote)?$")

MOTIFS_ETAT_MAUVAIS = re.compile(r"\b(pas|mal|bof|fatigue|nul)\b")
MOTIFS_IDENTITE = re.compile(
    r"^(comment tu t'?appelles|tu t'?appelles comment|qui es-tu|tu es qui|tu t'?appelles)\b")
MOTIFS_MERCI = re.compile(r"^(merci|merci beaucoup|nickel|super)\b")
MOTIFS_PRENOM = re.compile(r"^je m'?appelle (\S.*)$")
MOTIFS_RECHERCHE = re.compile(r"^(cherche|recherche|trouve) (.+)$")
MOTIFS_QUESTION = re.compile(
    r"^c'?est quoi (.+)"
    r"|^qu'?est-?ce que (.+)"
    r"|^que signifie (.+)"
    r"|^que veut dire (.+)"
    r"|^qui est (.+)"
    r"|^qu'?est-?ce qu'?une (.+)"
    r"|^qu'?est-?ce qu'?un (.+)")
MOTIFS_VALIDATION = re.compile(
    r"^(c'?est vrai|c'?est exact|c'?est correct|c'?est bon|oui|exact|d'accord|d'acc|valide)\b")
MOTIFS_CONTRADICTION = re.compile(
    r"^(c'?est faux|c'?est pas vrai|c'?est incorrect|c'?est n'importe quoi|non c'?est faux|faux)\b")
MOTIFS_AFFIRMATION = re.compile(
    r"^(.+?)\s+(?:est|c'est|sont)\s+(.+)$")

# Une leçon a un sujet court ("le RSI", "la bourse"). Si le texte avant
# le verbe est un pavé, ce n'est pas une leçon : c'est une conversation.
MAX_MOTS_SUJET_AFFIRMATION = 6


def intention(phrase: str) -> dict:
    """Détermine l'intention d'une phrase et extrait ses informations.

    Renvoie un dict {"type": ..., ...} ; les sujets sont débarrassés
    de leurs déterminants pour ne garder que le sens.
    """
    p = normaliser(phrase)

    if not p:
        return {"type": "vide"}

    # « dis moi j'ai une question » : une annonce vide de contenu, on
    # repond qu'on ecoute (avant tout le reste, meme avant salutation,
    # car « salut dis moi » n'attend pas une reponse de politesse).
    if MOTIFS_ANNONCE.match(p):
        return {"type": "annonce"}

    if MOTIFS_SALUTATION.match(p):
        return {"type": "salutation"}

    # « ça va de mon coter » : l'utilisateur donne de SES nouvelles.
    pm = retirer_accents(p)
    if MOTIFS_ETAT_UTILISATEUR.search(pm):
        mauvais = ("pas mal" not in pm
                   and bool(MOTIFS_ETAT_MAUVAIS.search(pm)))
        return {"type": "etat_utilisateur",
                "signe": "mal" if mauvais else "bien"}

    if MOTIFS_ETAT.search(p):
        return {"type": "etat"}

    if MOTIFS_IDENTITE.match(p):
        return {"type": "identite"}

    if MOTIFS_PRENOM.match(p):
        return {"type": "prenom", "valeur": MOTIFS_PRENOM.match(p).group(1).strip()}

    if MOTIFS_VALIDATION.match(p):
        return {"type": "validation"}

    if MOTIFS_CONTRADICTION.match(p):
        return {"type": "contradiction"}

    if MOTIFS_RECHERCHE.match(p):
        sujet = MOTIFS_RECHERCHE.match(p).group(2).strip()
        return {"type": "recherche", "sujet": nettoyer_sujet(sujet)}

    m = MOTIFS_QUESTION.match(p)
    if m:
        sujet = prochain_groupe(m)
        return {"type": "question_definition", "sujet": nettoyer_sujet(sujet)}

    m = MOTIFS_AFFIRMATION.match(p)
    if m and not commence_par_interrogatif(m.group(1)):
        sujet = nettoyer_sujet(m.group(1))
        contenu = nettoyer_sujet(m.group(2))
        # Un pavé qui contient "est" n'est pas une leçon (une vraie
        # question ou une longue réflexion doit partir au cerveau).
        une_lecon = (sujet and contenu
                     and "?" not in phrase
                     and len(sujet.split()) <= MAX_MOTS_SUJET_AFFIRMATION
                     # « le prix, c'est combien » n'est pas une leçon :
                     # un mot interrogatif quelque part dans la phrase
                     # veut dire une question, pas un cours.
                     and not contient_interrogatif(phrase))
        if une_lecon:
            return {"type": "affirmation", "sujet": sujet, "definition": contenu}

    if MOTIFS_MERCI.match(p):
        return {"type": "merci"}

    return {"type": "inconnu", "phrase": p}


def prochain_groupe(m: re.Match) -> str:
    for groupe in m.groups():
        if groupe:
            return groupe.strip()
    return ""


def commence_par_interrogatif(sujet: str) -> bool:
    premiers = sujet.split()[:2] if sujet else []
    return any(mot in ("quoi", "que", "qui", "comment", "pourquoi",
                       "signifie", "dire") for mot in premiers)


MOTS_INTERROGATIFS = {"combien", "pourquoi", "comment", "quand",
                      "quel", "quelle", "quels", "quelles"}
# Pas de « qui » : dans « animal qui chasse » c'est un pronom relatif,
# pas une question (cas réel de vif : « le félin est un animal qui
# chasse » est une vraie leçon).


def contient_interrogatif(phrase: str) -> bool:
    """Vrai si un mot interrogatif traîne dans la phrase (comparé
    sans accents : « où » écrit « ou » reste ambigu et est ignoré)."""
    return any(mot in MOTS_INTERROGATIFS
               for mot in normaliser(phrase).split())


def nettoyer_sujet(sujet: str) -> str:
    mots = normaliser(sujet).split()
    while mots and mots[0].strip("'") in DETERMINEURS:
        mots.pop(0)
    return " ".join(mots).strip()
