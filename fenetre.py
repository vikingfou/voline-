"""Lance VOLINE en fenêtre graphique.

    python fenetre.py

La console reste disponible : python main.py
"""

import sys

from voline.configuration import charger_config, resoudre_chemin
from voline.discussion import Discussion
from voline.interface.fenetre import FenetreVoline
from voline.moteur import ErreurMoteur, MoteurGGUF, cerveau_disponible
from voline.personnalite import PROMPT_SYSTEME


def creer_cerveau():
    """Charge le cerveau GGUF s'il est présent, sinon renvoie None."""
    config = charger_config()
    chemin = resoudre_chemin(config["modele"])
    if not cerveau_disponible(chemin):
        return None
    try:
        return MoteurGGUF(
            chemin, PROMPT_SYSTEME,
            contexte=config["contexte"],
            threads=config["threads"],
            temperature=config["temperature"],
            top_p=config["top_p"],
            max_reponse=config["max_reponse"],
            nb_echanges=config["nb_echanges_memoire"],
            n_gpu_layers=config.get("gpu", -1))
    except ErreurMoteur as erreur:
        print(f"[Cerveau ignoré] {erreur}")
        return None


def principal() -> int:
    try:
        discussion = Discussion(cerveau=creer_cerveau())
    except Exception as erreur:
        print(f"[ERREUR] VOLINE n'a pas pu ouvrir ses bases : {erreur}")
        return 1

    fenetre = FenetreVoline(discussion)
    if discussion.cerveau is not None:
        fenetre.afficher_information("Cerveau GGUF chargé : Voline parle avec son cerveau complet.")
    else:
        fenetre.afficher_information("Cerveau GGUF absent : Voline parle avec ses moteurs faits main.")
    mode = ("Gemini (clé cle_api.txt)" if discussion.mode_recherche == "ia"
            else "Wikipédia — crée cle_api.txt pour activer Gemini")
    fenetre.afficher_information(f"Moteur de recherche : {mode}")
    fenetre.afficher_information("Tape /aide pour les commandes.")
    fenetre.ouvrir()
    return 0


if __name__ == "__main__":
    sys.exit(principal())
