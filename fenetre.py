"""Lance VOLINE en fenêtre graphique.

    python fenetre.py

La console reste disponible : python main.py
"""

import sys

from voline.configuration import charger_config
from voline.discussion import Discussion
from voline.interface.fenetre import FenetreVoline
from voline.moteur import ErreurMoteur, creer_moteur
from voline.personnalite import PROMPT_SYSTEME


def creer_cerveau():
    """Charge le cerveau (serveur llama.cpp ou GGUF local), sinon None."""
    try:
        return creer_moteur(charger_config(), PROMPT_SYSTEME)
    except ErreurMoteur as erreur:
        print(f"[Cerveau absent] {erreur}")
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
