"""Moteur de recherche par IA : demander à Gemini d'expliquer.

Quand VOLINE ne connaît pas un mot, elle peut interroger une IA externe
(Gemini, clé gratuite) qui lui explique en français. Ce qu'elle apprend
ainsi reste une source comme les autres : état « a_verifier », origine
« ia ». Sans clé, ou en cas d'échec, elle retombe sur Wikipédia.

La clé se place dans un fichier « cle_api.txt » à la racine du projet
(une seule ligne : la clé). Ce fichier n'est jamais versionné.
"""

import json
import os
import urllib.request

from voline.recherche import internet

# Fichier de clé, à la racine du projet (dossier parent de voline/).
CHEMIN_CLE = os.path.join(
    os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))),
    "cle_api.txt")

MODELE_PAR_DEFAUT = "gemini-flash-lite-latest"
MODELES_SECOURS = ("gemini-flash-lite-latest", "gemini-3.1-flash-lite",
                   "gemini-2.5-flash")
URL = ("https://generativelanguage.googleapis.com/v1beta/models/"
       "{modele}:generateContent")

CONSIGNE = (
    "Tu aides Voline, une IA francophone qui apprend. Explique en français, "
    "en deux phrases maximum, le mot ou l'expression suivante : « {mot} ». "
    "Réponds uniquement par l'explication, sans introduction, sans guillemets, "
    "sans répéter le mot."
)


def lire_cle(chemin: str = None) -> str:
    """Lit la clé API dans cle_api.txt. Renvoie "" si absent ou vide."""
    chemin = chemin or CHEMIN_CLE
    try:
        with open(chemin, encoding="utf-8") as fichier:
            cle = fichier.read().strip()
    except OSError:
        return ""
    return cle if cle else ""


def envoyer(texte: str, cle: str, modele: str = MODELE_PAR_DEFAUT,
            timeout: int = 15, max_tokens: int = 150):
    """Envoie un texte brut à Gemini (bas niveau, sans gabarit) et
    renvoie sa réponse, ou None si échec. max_tokens permet de demander
    des réponses plus longues (fiches de leçons...)."""
    texte = (texte or "").strip()
    if not texte or not cle:
        return None
    corps = {
        "contents": [{"parts": [{"text": texte}]}],
        "generationConfig": {"temperature": 0.3,
                             "maxOutputTokens": max_tokens},
    }
    requete = urllib.request.Request(
        URL.format(modele=modele),
        data=json.dumps(corps).encode("utf-8"),
        headers={"Content-Type": "application/json",
                 "x-goog-api-key": cle},
        method="POST")
    try:
        with urllib.request.urlopen(requete, timeout=timeout) as reponse:
            donnees = json.loads(reponse.read().decode("utf-8"))
    except Exception:
        return None
    try:
        candidat = donnees["candidates"][0]
        parties = candidat["content"]["parts"]
        texte = " ".join(part.get("text", "") for part in parties
                         if isinstance(part, dict))
    except (KeyError, IndexError, TypeError):
        return None
    texte = texte.strip()
    return texte or None


def interroger_ia(mot: str, cle: str, modele: str = MODELE_PAR_DEFAUT,
                  timeout: int = 15):
    """Demande une explication à Gemini. Renvoie le texte, ou None si échec.

    La partie réseau est isolée ici pour pouvoir être simulée dans les tests.
    Le mot est inséré SANS .format() : il peut contenir des accolades.
    """
    mot = (mot or "").strip()
    if not mot or not cle:
        return None
    return envoyer(CONSIGNE.replace("{mot}", mot), cle, modele, timeout)


def creer_fonction_recherche(cle: str, modele: str = MODELE_PAR_DEFAUT,
                             secours=internet.chercher):
    """Construit une fonction chercher(mot) : Gemini d'abord, Wikipédia ensuite."""
    def chercher(mot: str):
        texte = interroger_ia(mot, cle, modele)
        if texte:
            return texte
        return secours(mot) if secours else None
    return chercher


def creer_chaine_par_defaut():
    """Chaîne de recherche utilisée au démarrage réel.

    Ordre : toute API universelle configurée (api.json : Gemini, OpenAI,
    Mistral, Ollama local...), puis cle_api.txt (Gemini), puis Wikipédia.
    Renvoie (fonction, mode) où mode vaut « ia » ou « wikipedia ».
    """
    from voline import api_ia
    config = api_ia.config_active()
    if config:
        def chercher_avec_ia(mot: str):
            reponse = api_ia.demander(
                CONSIGNE.format(mot=mot), config=config)
            if reponse:
                return reponse
            return internet.chercher(mot)
        return chercher_avec_ia, "ia"
    cle = lire_cle()
    if cle:
        return creer_fonction_recherche(cle), "ia"
    return internet.chercher, "wikipedia"
