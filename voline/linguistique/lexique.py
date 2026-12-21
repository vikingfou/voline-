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

from voline.linguistique.analyse import retirer_accents

CHEMIN_PAR_DEFAUT = os.path.join("data", "lexique.sqlite")

# Lettres qui peuvent porter un accent dans un mot stocké : quand on
# cherche sans accents, on les remplace par un joker SQL.
ACCENTUABLES = set("aeioucy")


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
            # check_same_thread=False : lisible depuis le fil du tchat
            # de Stella (lecture seule, aucun risque d'ecriture).
            self._connexion = sqlite3.connect(uri, uri=True,
                                              check_same_thread=False)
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
            ligne = self._chercher_sans_accents(connexion, mot)
        if not ligne:
            return None
        return {"categorie": ligne[0] or "", "definition": ligne[1] or ""}

    @staticmethod
    def _chercher_sans_accents(connexion, mot: str):
        """Second essai sans accents : « felin » doit trouver « félin ».

        On cherche avec des jokers SQL puis on garde la seule vraie
        correspondance (même mot une fois les accents retirés)."""
        sans = retirer_accents(mot)
        motif = "".join("_" if c in ACCENTUABLES else c for c in sans)
        curseur = connexion.execute(
            """SELECT categorie, definition, mot_min FROM lexique
               WHERE LENGTH(mot_min) = ? AND mot_min LIKE ?
               ORDER BY CASE categorie
                   WHEN 'nom' THEN 0 WHEN 'verbe' THEN 1
                   WHEN 'adjectif' THEN 2 ELSE 3 END, definition
               LIMIT 50""",
            (len(sans), motif))
        for ligne in curseur.fetchall():
            if retirer_accents(ligne[2]) == sans:
                return ligne[0], ligne[1]
        return None

    def nombre_mots(self) -> int:
        connexion = self._ouvrir()
        if connexion is None:
            return 0
        return connexion.execute("SELECT COUNT(*) FROM lexique").fetchone()[0]

    def fermer(self):
        if self._connexion is not None:
            self._connexion.close()
            self._connexion = None
