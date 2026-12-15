"""Moteur de recherche : consulter Internet pour découvrir.

VOLINE utilise l'API de Wikipédia francophone pour trouver une
définition qu'elle ne connaît pas. Ce qu'elle trouve est enregistré
avec l'état « a_verifier » : Internet est une source, pas une vérité.

Trois essais dans l'ordre :
1. le résumé de la page portant exactement ce nom ;
2. la recherche Wikipédia (gère les accents et trouve le meilleur
   article quand le mot est ambigu) puis le résumé de l'article trouvé ;
3. en dernier recours, une page d'homonymie dont l'introduction donne
   quand même une explication valable.
"""

import json
import re
import urllib.parse
import urllib.request

URL_RESUME = "https://fr.wikipedia.org/api/rest_v1/page/summary/{titre}"
URL_RECHERCHE = ("https://fr.wikipedia.org/w/api.php"
                 "?action=query&list=search&format=json&srlimit=1&srsearch={mot}")

EN_TETES = {"User-Agent": "Voline/1.0 (projet local)"}
LIMITE_LONGUEUR = 350


def chercher(mot: str, timeout: int = 8):
    """Renvoie un court résumé sur « mot », ou None si rien trouvé.

    La partie réseau est isolée pour pouvoir être simulée dans les tests.
    """
    mot_propre = mot.strip()
    if not mot_propre:
        return None

    resume = resume_de(mot_propre, timeout)
    if resume:
        return resume

    titre = meilleur_titre(mot_propre, timeout)
    if titre:
        resume = resume_de(titre, timeout)
        if resume:
            return resume
        # L'article trouvé existe mais n'est pas un article simple :
        # son introduction peut quand même expliquer (page d'homonymie).
        explication = premiere_explication(titre, timeout)
        if explication:
            return explication

    # Dernier recours : la page portant exactement le mot demandé.
    return premiere_explication(mot_propre, timeout)


def resume_de(titre: str, timeout: int = 8):
    """Résumé d'un vrai article. None si absent, vide ou page d'homonymie."""
    donnees = requete_json(URL_RESUME.format(titre=urllib.parse.quote(titre)),
                           timeout)
    if not donnees or donnees.get("type") != "standard":
        return None
    return premieres_phrases(donnees.get("extract", "").strip(), 2) or None


def meilleur_titre(mot: str, timeout: int = 8):
    """Titre du meilleur article Wikipédia pour ce mot, ou None."""
    donnees = requete_json(URL_RECHERCHE.format(mot=urllib.parse.quote(mot)),
                           timeout)
    if not donnees:
        return None
    try:
        return donnees["query"]["search"][0]["title"]
    except (KeyError, IndexError, TypeError):
        return None


def premiere_explication(mot: str, timeout: int = 8):
    """Introduction d'une page d'homonymie, si elle explique vraiment le mot."""
    donnees = requete_json(URL_RESUME.format(titre=urllib.parse.quote(mot)),
                           timeout)
    if not donnees or donnees.get("type") != "disambiguation":
        return None
    extrait = " ".join(donnees.get("extract", "").split())
    # Une intro utile parle du mot lui-même, pas juste une liste de liens.
    if not extrait or mot.lower() not in extrait.lower():
        return None
    extrait = premieres_phrases(extrait, 3)
    if len(extrait) > LIMITE_LONGUEUR:
        # On garde la ou les phrases completes qui tiennent dans la limite.
        couper = extrait[:LIMITE_LONGUEUR]
        fin = max(couper.rfind(". "), couper.rfind(", "))
        extrait = couper[:fin].strip() if fin > 40 else couper.strip()
    return extrait or None


def requete_json(url: str, timeout: int):
    """Télécharge une URL et décode son JSON. None au moindre problème."""
    try:
        requete = urllib.request.Request(url, headers=EN_TETES)
        with urllib.request.urlopen(requete, timeout=timeout) as reponse:
            return json.loads(reponse.read().decode("utf-8"))
    except Exception:
        return None


def premieres_phrases(texte: str, nombre: int) -> str:
    phrases = re.split(r"(?<=[.!?])\s+", texte.strip())
    return " ".join(phrases[:nombre]).strip()
