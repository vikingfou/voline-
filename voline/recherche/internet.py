"""Moteur de recherche : consulter Internet pour découvrir.

VOLINE utilise l'API de Wikipédia francophone pour trouver une
définition qu'elle ne connaît pas. Ce qu'elle trouve est enregistré
avec l'état « a_verifier » : Internet est une source, pas une vérité.
"""

import json
import re
import urllib.parse
import urllib.request

URL_RESUME = "https://fr.wikipedia.org/api/rest_v1/page/summary/{mot}"


def chercher(mot: str, timeout: int = 8):
    """Renvoie un court résumé sur « mot », ou None si rien trouvé.

    La fonction réseau est isolée pour pouvoir être simulée dans les tests.
    """
    mot_propre = mot.strip()
    if not mot_propre:
        return None
    url = URL_RESUME.format(mot=urllib.parse.quote(mot_propre))
    try:
        requete = urllib.request.Request(
            url, headers={"User-Agent": "Voline/1.0 (projet local)"})
        with urllib.request.urlopen(requete, timeout=timeout) as reponse:
            donnees = json.loads(reponse.read().decode("utf-8"))
    except Exception:
        return None

    if donnees.get("type") != "standard":
        return None
    extrait = donnees.get("extract", "").strip()
    return premieres_phrases(extrait, 2) or None


def premieres_phrases(texte: str, nombre: int) -> str:
    phrases = re.split(r"(?<=[.!?])\s+", texte.strip())
    return " ".join(phrases[:nombre]).strip()
