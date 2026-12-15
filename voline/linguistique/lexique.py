"""Le grand lexique : des centaines de milliers de mots et définitions.

Contrairement au stock (les mots de base écrits à la main dans
stock.py) et aux connaissances (ce que Voline apprend au fil des
conversations et de l'école), le lexique est un dictionnaire complet
construit à partir du Wiktionnaire français. Il sert de bibliothèque :

  - quand Voline ne connaît pas un mot, elle va le lire ici ;
  - ce qu'elle y trouve est enregistré dans ses connaissances comme
    « à vérifier », origine « wiktionnaire » (un dictionnaire, ça se
    vérifie comme toute source d'Internet) ;
  - le fichier (data/lexique.sqlite) est optionnel : sans lui, Voline
    vit exactement comme avant.

La base est ouverte en lecture seule, seulement quand on en a besoin :
aucun ralentissement au démarrage, même avec des millions de mots.
"""

import os
import sqlite3

CHEMIN_PAR_DEFAUT = os.path.join("data", "lexique.sqlite")


class Lexique:
    def __init__(self, chemin: str = CHEMIN_PAR_DEFAUT):
        self.chemin = chemin
        self._connexion = None

    def disponible(self) -> bool:
        """Vrai si le fichier du lexique existe (ouverture paresseuse)."""
        if self._connexion is not None:
            return True
        return os.path.exists(self.chemin)

    def _ouvrir(self):
        if self._connexion is None:
            if not os.path.exists(self.chemin):
                return None
            uri = "file:" + os.path.abspath(self.chemin).replace("\\", "/") \
                + "?mode=ro"
            self._connexion = sqlite3.connect(uri, uri=True)
        return self._connexion

    def definition_de(self, mot: str):
        """Cherche un mot dans le dictionnaire. Renvoie un dict
        {definition, categorie} ou None."""
        connexion = self._ouvrir()
        if connexion is None:
            return None
        mot = (mot or "").strip().lower()
        if not mot:
            return None
        curseur = connexion.execute(
            """SELECT categorie, definition FROM lexique
               WHERE mot_min = ?
               ORDER BY CASE categorie
                   WHEN 'nom' THEN 0 WHEN 'verbe' THEN 1
                   WHEN 'adjectif' THEN 2 ELSE 3 END, definition
               LIMIT 1""",
            (mot,))
        ligne = curseur.fetchone()
        if not ligne:
            return None
        return {"categorie": ligne[0] or "", "definition": ligne[1] or ""}

    def nombre_mots(self) -> int:
        connexion = self._ouvrir()
        if connexion is None:
            return 0
        return connexion.execute("SELECT COUNT(*) FROM lexique").fetchone()[0]

    def fermer(self):
        if self._connexion is not None:
            self._connexion.close()
            self._connexion = None
