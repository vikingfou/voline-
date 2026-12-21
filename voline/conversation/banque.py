"""La banque de discussions : des millions de vraies répliques.

Construite par construire_conversations.py à partir des sous-titres
français (corpus OpenSubtitles via OPUS — du texte, pas un modèle).
Quand Voline ne sait pas répondre avec ses règles, elle y cherche la
vraie réplique humaine qui correspond le mieux à ce qu'on lui a dit.

La recherche se fait en deux temps :
  1. correspondance exacte (sans accents ni ponctuation) ;
  2. à défaut, une réplique enregistrée dont la phrase commence
     exactement comme ce qu'on vient de dire.
Le fichier data/conversations.sqlite est optionnel : sans lui, la
banque est simplement muette.
"""

import os
import sqlite3

from voline.linguistique.analyse import normaliser, retirer_accents

CHEMIN_PAR_DEFAUT = os.path.join("data", "conversations.sqlite")


def cle_de(texte: str) -> str:
    """Minuscules, sans accents ni ponctuation : « Ça va ? » == « ca va »."""
    return retirer_accents(normaliser(texte))


class BanqueDiscussions:
    def __init__(self, chemin: str = CHEMIN_PAR_DEFAUT):
        self.chemin = chemin
        self._connexion = None

    def disponible(self) -> bool:
        if self._connexion is not None:
            return True
        return os.path.exists(self.chemin)

    def _ouvrir(self):
        if self._connexion is None:
            if not os.path.exists(self.chemin):
                return None
            uri = ("file:" + os.path.abspath(self.chemin).replace("\\", "/")
                   + "?mode=ro")
            # check_same_thread=False : la banque peut etre lue depuis
            # le fil du tchat de Stella (et pas seulement du fil
            # principal). Une seule question a la fois, donc pas de
            # collision d'ecriture.
            self._connexion = sqlite3.connect(uri, uri=True,
                                              check_same_thread=False)
        return self._connexion

    def nombre_discussions(self) -> int:
        connexion = self._ouvrir()
        if connexion is None:
            return 0
        return connexion.execute(
            "SELECT COUNT(*) FROM conversations").fetchone()[0]

    def reponse_a(self, texte: str):
        """La réplique humaine enregistrée pour ce qu'on vient de dire,
        ou None si rien ne correspond."""
        connexion = self._ouvrir()
        if connexion is None:
            return None
        entree = cle_de(texte)
        if not entree:
            return None
        # 1. correspondance exacte
        ligne = connexion.execute(
            """SELECT reponse FROM conversations
               WHERE norme = ? ORDER BY f DESC LIMIT 1""",
            (entree,)).fetchone()
        if ligne and ligne[0]:
            return ligne[0]
        # 2. une réplique dont la phrase commence pareil
        prefixe = " ".join(entree.split()[:2])
        ligne = connexion.execute(
            """SELECT reponse FROM conversations
               WHERE prefixe = ? AND instr(?, norme) = 1
                 AND substr(?, LENGTH(norme) + 1, 1) IN (' ', '')
               ORDER BY f DESC LIMIT 1""",
            (prefixe, entree, entree)).fetchone()
        if ligne and ligne[0]:
            return ligne[0]
        return None

    def fermer(self):
        if self._connexion is not None:
            self._connexion.close()
            self._connexion = None
