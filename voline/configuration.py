"""Configuration de VOLINE : lecture de config.json + valeurs par défaut.

Tout ce que VOLINE a besoin de savoir tourne autour de la racine du
projet (le dossier qui contient main.py), pour que rien ne casse selon
l'endroit d'où on lance les commandes.
"""

import json
import os

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

DEFAUTS = {
    "modele": "data/modeles/voline.gguf",
    "depot_huggingface": "Qwen/Qwen2.5-3B-Instruct-GGUF",
    "fichier_huggingface": "qwen2.5-3b-instruct-q4_k_m.gguf",
    "contexte": 4096,
    "temperature": 0.8,
    "top_p": 0.95,
    "max_reponse": 512,
    "nb_echanges_memoire": 8,
    "threads": 0,
    "bavardage": False,
    "gpu_couches": -1,
}


class ErreurConfiguration(Exception):
    pass


def charger_config() -> dict:
    """Lit config.json et complète avec les valeurs par défaut."""
    config = dict(DEFAUTS)
    chemin = os.path.join(RACINE, "config.json")
    if os.path.exists(chemin):
        try:
            with open(chemin, encoding="utf-8") as fichier:
                lu = json.load(fichier)
        except (json.JSONDecodeError, OSError) as erreur:
            raise ErreurConfiguration(
                f"config.json illisible : {erreur}") from erreur
        if not isinstance(lu, dict):
            raise ErreurConfiguration(
                "config.json doit contenir un objet JSON (clés/valeurs).")
        config.update(lu)
    return config


def resoudre_chemin(chemin: str) -> str:
    """Chemin absolu si donné absolu, sinon relatif à la racine du projet."""
    if os.path.isabs(chemin):
        return chemin
    return os.path.join(RACINE, chemin)
