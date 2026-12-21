"""Lance STELLA, l'interface graphique complete de VOLINE.

    python stella.py

Le cerveau est le meme que la console (python main.py) et l'ancienne
fenetre (python fenetre.py) : c'est le meme esprit, un nouveau visage.
"""

import sys

from voline.configuration import charger_config
from voline.discussion import Discussion
from voline.interface.stella import Stella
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

    stella = Stella(discussion)
    if discussion.cerveau is not None:
        stella.afficher("Cerveau GGUF chargé : Voline est complète. 😊",
                        "systeme")
    else:
        stella.afficher("Cerveau absent : lance lancer_serveur.bat, "
                        "puis relance stella.py.", "systeme")
    stella.ouvrir()
    return 0


if __name__ == "__main__":
    sys.exit(principal())
