"""Adaptateur universel d'API d'IA : une porte, toutes les IA.

VOLINE peut demander de l'aide à une IA externe (pour chercher des
mots, jouer la maîtresse à l'école...). Plutôt que de coder chaque
fournisseur, ce module parle trois « langues » qui couvrent tout :

  - "gemini"    : l'API Gemini de Google (gratuite)
  - "openai"    : le format OpenAI — repris par Mistral, Groq, DeepSeek,
                  Together, Ollama et LM Studio (100 % local)...
  - "anthropic" : l'API Claude

La configuration se place dans un fichier api.json à la racine :

    {
      "type": "gemini",
      "cle": "TA_CLE",
      "modele": "gemini-2.0-flash",
      "url": ""          <- optionnel (utile pour les services
                             compatibles OpenAI autres qu'OpenAI)
    }

Sans api.json (ni cle_api.txt), VOLINE vit sans IA externe : tout
retombe sur Wikipédia et les leçons écrites. Ce fichier contenant la
clé, il n'est jamais versionné (voir .gitignore).
"""

import json
import os
import urllib.request

CHEMIN_CONFIG = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
    "api.json")

TYPES_CONNUS = ("gemini", "openai", "anthropic")

URL_PAR_DEFAUT = {
    "openai": "https://api.openai.com/v1",
    "anthropic": "https://api.anthropic.com/v1",
}


def lire_config(chemin: str = None):
    """Lit api.json. Renvoie un dict propre, ou None si absent/incorrect."""
    chemin = chemin or CHEMIN_CONFIG
    try:
        with open(chemin, encoding="utf-8") as fichier:
            config = json.load(fichier)
    except (OSError, ValueError):
        return None
    if not isinstance(config, dict):
        return None
    type_api = str(config.get("type", "")).strip().lower()
    if type_api not in TYPES_CONNUS:
        return None
    cle = str(config.get("cle", "")).strip()
    if not cle:
        return None
    return {
        "type": type_api,
        "cle": cle,
        "modele": str(config.get("modele", "")).strip(),
        "url": str(config.get("url", "")).strip(),
    }


def config_active():
    """Configuration utilisable au démarrage : api.json, ou cle_api.txt
    (qui vaut une config Gemini classique)."""
    config = lire_config()
    if config:
        return config
    from voline.recherche.ia import lire_cle
    cle = lire_cle()
    if cle:
        return {"type": "gemini", "cle": cle, "modele": "", "url": ""}
    return None


def demander(consigne: str, systeme: str = "", config: dict = None,
             timeout: int = 25):
    """Pose une question à l'IA configurée. Renvoie sa réponse, ou None
    au moindre problème (réseau, clé refusée, réponse vide)."""
    config = config or config_active()
    if not config or not consigne.strip():
        return None
    try:
        if config["type"] == "gemini":
            return _demander_gemini(consigne, systeme, config, timeout)
        if config["type"] == "openai":
            return _demander_openai(consigne, systeme, config, timeout)
        return _demander_anthropic(consigne, systeme, config, timeout)
    except Exception:
        return None


def _demander_gemini(consigne, systeme, config, timeout):
    from voline.recherche.ia import envoyer, MODELES_SECOURS
    texte = systeme + ("\n" if systeme else "") + consigne
    # modele demande d'abord, puis secours automatiques : les modeles
    # Gemini disparaissent ou surchargent, VOLINE doit continuer
    modeles = []
    if config["modele"]:
        modeles.append(config["modele"])
    modeles += [m for m in MODELES_SECOURS if m not in modeles]
    for modele in modeles:
        reponse = envoyer(texte, config["cle"], modele, timeout,
                          max_tokens=600)
        if reponse:
            return reponse
    return None


def _demander_openai(consigne, systeme, config, timeout):
    modele = config["modele"] or "gpt-4o-mini"
    url = (config["url"] or URL_PAR_DEFAUT["openai"]).rstrip("/")
    messages = ([{"role": "system", "content": systeme}] if systeme else [])
    messages.append({"role": "user", "content": consigne})
    corps = {"model": modele, "messages": messages,
             "temperature": 0.4, "max_tokens": 200}
    requete = urllib.request.Request(
        f"{url}/chat/completions",
        data=json.dumps(corps).encode("utf-8"),
        headers={"Content-Type": "application/json",
                 "Authorization": f"Bearer {config['cle']}"},
        method="POST")
    with urllib.request.urlopen(requete, timeout=timeout) as reponse:
        donnees = json.loads(reponse.read().decode("utf-8"))
    return donnees["choices"][0]["message"]["content"].strip() or None


def _demander_anthropic(consigne, systeme, config, timeout):
    modele = config["modele"] or "claude-3-5-haiku-latest"
    url = (config["url"] or URL_PAR_DEFAUT["anthropic"]).rstrip("/")
    corps = {"model": modele, "max_tokens": 200,
             "messages": [{"role": "user", "content": consigne}]}
    if systeme:
        corps["system"] = systeme
    requete = urllib.request.Request(
        f"{url}/messages",
        data=json.dumps(corps).encode("utf-8"),
        headers={"Content-Type": "application/json",
                 "x-api-key": config["cle"],
                 "anthropic-version": "2023-06-01"},
        method="POST")
    with urllib.request.urlopen(requete, timeout=timeout) as reponse:
        donnees = json.loads(reponse.read().decode("utf-8"))
    return donnees["content"][0]["text"].strip() or None
