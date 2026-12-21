"""Vocabulaire français de VOLINE : sa base de mots, stockée en SQLite.

Chaque mot possède : son lemme (forme de référence), sa catégorie
grammaticale, son genre et son nombre. Cette base est la fondation de
tout le reste : compréhension, accords, génération.
"""

import os
import sqlite3

from voline.linguistique.stock import STOCK


class Vocabulaire:
    def __init__(self, chemin: str):
        self.chemin = chemin
        os.makedirs(os.path.dirname(chemin) or ".", exist_ok=True)
        # check_same_thread=False : le tchat de Stella tourne dans un
        # fil a part, la base doit etre utilisable depuis les deux fils
        # (une seule question a la fois, donc pas de collision).
        self.connexion = sqlite3.connect(chemin, check_same_thread=False)
        self.connexion.row_factory = sqlite3.Row
        self._preparer()

    def _preparer(self):
        self.connexion.execute(
            """CREATE TABLE IF NOT EXISTS mots (
                   mot TEXT PRIMARY KEY,
                   lemme TEXT NOT NULL,
                   categorie TEXT NOT NULL,
                   genre TEXT NOT NULL DEFAULT '',
                   nombre TEXT NOT NULL DEFAULT '',
                   feminin TEXT NOT NULL DEFAULT ''
               )""")
        self.connexion.execute(
            """CREATE TABLE IF NOT EXISTS prepositions (
                   mot TEXT PRIMARY KEY
               )""")
        self.connexion.commit()
        self._remplir_stock()

    def _remplir_stock(self):
        """Synchronise la base avec le stock initial.

        Utilisé à chaque ouverture : les mots nouveaux du stock sont
        ajoutés (jamais écrasés), ainsi VOLINE grandit sans perdre ce
        qu'elle a déjà appris par ailleurs.
        """
        self.connexion.executemany(
            "INSERT OR IGNORE INTO mots "
            "(mot, lemme, categorie, genre, nombre, feminin) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            [(mot, lemme, categorie, genre, nombre, feminin)
             for mot, lemme, categorie, genre, nombre, feminin in STOCK])
        self.connexion.commit()
        for prep in ("au", "aux", "à", "avec", "dans", "pour", "par",
                     "sur", "sous", "vers", "chez", "sans", "entre",
                     "comme", "que", "qui", "si"):
            self.ajouter_preposition(prep)

    # ---- consultation -------------------------------------------------------

    def connaitre(self, mot: str) -> bool:
        return self.infos(mot) is not None

    def infos(self, mot: str):
        curseur = self.connexion.execute(
            "SELECT * FROM mots WHERE mot = ?", (mot.lower(),))
        ligne = curseur.fetchone()
        return dict(ligne) if ligne else None

    def de_categorie(self, categorie: str) -> list:
        curseur = self.connexion.execute(
            "SELECT * FROM mots WHERE categorie = ? ORDER BY mot", (categorie,))
        return [dict(l) for l in curseur.fetchall()]

    def nombre_mots(self) -> int:
        return self.connexion.execute("SELECT COUNT(*) FROM mots").fetchone()[0]

    def est_preposition(self, mot: str) -> bool:
        curseur = self.connexion.execute(
            "SELECT 1 FROM prepositions WHERE mot = ?", (mot.lower(),))
        return curseur.fetchone() is not None

    # ---- enrichissement -----------------------------------------------------

    def ajouter(self, mot: str, lemme: str, categorie: str,
                genre: str = "", nombre: str = "", feminin: str = ""):
        self.connexion.execute(
            """INSERT OR IGNORE INTO mots
                   (mot, lemme, categorie, genre, nombre, feminin)
               VALUES (?, ?, ?, ?, ?, ?)""",
            (mot.lower(), lemme.lower(), categorie, genre, nombre, feminin))
        self.connexion.commit()

    def ajouter_preposition(self, mot: str):
        self.connexion.execute(
            "INSERT OR IGNORE INTO prepositions (mot) VALUES (?)", (mot.lower(),))
        self.connexion.commit()

    def apprendre_nom(self, mot: str):
        """Enregistre un nouveau mot comme nom de genre inconnu."""
        if not self.connaitre(mot):
            self.ajouter(mot, mot, "nom", "inconnu", "s")

    def fermer(self):
        self.connexion.close()
