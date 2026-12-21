"""Configuration de VOLINE : un simple fichier config.json a la racine.

Toutes les cles sont optionnelles : ce qui manque prend la valeur par
defaut. Les chemins relatifs sont resolus depuis la racine du projet.
"""

import json
import os

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

DEFAUTS = {
    # Le cerveau GGUF (remplacable par n'importe quel GGUF llama.cpp).
    "modele": "data/modeles/voline.gguf",
    # Serveur llama.cpp ou Ollama (cerveau sur la carte graphique).
    # Vide = on utilise le fichier GGUF directement. Exemples :
    # "http://127.0.0.1:8080" (llama-server)
    # "http://127.0.0.1:11434" (Ollama)
    "serveur": "",
    # Le nom du modele a demander au serveur. Vide = le premier
    # modele installe est utilise automatiquement.
    "serveur_modele": "",
    # Fenetre de contexte du modele (memoire de conversation).
    "contexte": 4096,
    # Creativite : 0.7-0.9 = vivant, > 1.0 = delire.
    "temperature": 0.8,
    "top_p": 0.95,
    # Longueur maximale d'une reponse (en jetons).
    "max_reponse": 512,
    # Combien d'echanges precedents Voline relit avant de repondre.
    "nb_echanges_memoire": 8,
    # -1 = tout le cerveau sur la carte graphique (lecteur CUDA requis),
    # 0 = processeur seulement. Ignore sans carte graphique.
    "gpu": -1,
    # 0 = laisse llama.cpp choisir (autant de fils que de coeurs).
    "threads": 0,
    # ---- eToro (prix en direct pour le graphique) ----------------------
    # Les deux cles a generer sur www.etoro.com, dans
    # Settings > Trading > API Key Management (Read suffit pour le
    # graphique). Laisse vides pour passer a cTrader puis Yahoo.
    "etoro_api_key": "",
    "etoro_user_key": "",
    # ---- cTrader (prix du broker en direct pour le graphique) ----------
    # Les cles de ton application https://openapi.ctrader.com/apps.
    # Laisse vides pour rester sur Yahoo Finance (sans cle, sans compte).
    "ctrader_client_id": "",
    "ctrader_client_secret": "",
    # L'URL de redirection DECLAREE dans ton application cTrader
    # (sans slash final, ex : http://localhost:8899).
    "ctrader_redirect_uri": "http://localhost:8899",
    # "demo" ou "reel" : le type de compte utilise pour lire les prix.
    "ctrader_compte": "demo",
}


def resoudre_chemin(chemin: str) -> str:
    """Renvoie le chemin absolu : tel quel s'il est absolu, sinon
    relatif a la racine du projet."""
    if os.path.isabs(chemin):
        return chemin
    return os.path.join(RACINE, chemin)


def charger_config() -> dict:
    """Lit config.json s'il existe, et complete avec les defauts."""
    config = dict(DEFAUTS)
    chemin = resoudre_chemin("config.json")
    if os.path.isfile(chemin):
        try:
            with open(chemin, "r", encoding="utf-8") as fichier:
                lu = json.load(fichier)
            if isinstance(lu, dict):
                for cle, valeur in lu.items():
                    config[cle] = valeur
        except (OSError, ValueError):
            pass  # config.json illisible : on garde les defauts
    return config
