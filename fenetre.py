"""Lance VOLINE en fenêtre graphique.

    python fenetre.py

La console reste disponible : python main.py
"""

import sys

from voline.discussion import Discussion
from voline.interface.fenetre import FenetreVoline


def principal() -> int:
    try:
        discussion = Discussion()
    except Exception as erreur:
        print(f"[ERREUR] VOLINE n'a pas pu ouvrir ses bases : {erreur}")
        return 1

    fenetre = FenetreVoline(discussion)
    mode = ("Gemini (clé cle_api.txt)" if discussion.mode_recherche == "ia"
            else "Wikipédia — crée cle_api.txt pour activer Gemini")
    fenetre.afficher_information(f"Moteur de recherche : {mode}")
    fenetre.afficher_information("Tape /aide pour les commandes.")
    fenetre.ouvrir()
    return 0


if __name__ == "__main__":
    sys.exit(principal())
