"""Moteur de connaissances de VOLINE : ce qu'elle sait, d'où elle le sait.

Chaque connaissance possède un niveau de confiance :
  - « entendu »    : l'utilisateur l'a dit, non confirmé ;
  - « a_verifier » : trouvée sur Internet, à confronter à la discussion ;
  - « fiable »     : confirmée explicitement ou de source sûre.

Et une origine : qui lui a transmis l'information. VOLINE ne prend
jamais une phrase entendue pour une vérité absolue.
"""

import os
import sqlite3

ETAT_ENTENDU = "entendu"
ETAT_A_VERIFIER = "a_verifier"
ETAT_FIABLE = "fiable"


class BaseConnaissances:
    def __init__(self, chemin: str):
        self.chemin = chemin
        os.makedirs(os.path.dirname(chemin) or ".", exist_ok=True)
        # check_same_thread=False : le tchat de Stella tourne dans un
        # fil a part, la base doit etre utilisable depuis les deux fils
        # (une seule question a la fois, donc pas de collision).
        self.connexion = sqlite3.connect(chemin, check_same_thread=False)
        self.connexion.row_factory = sqlite3.Row
        self.connexion.execute(
            """CREATE TABLE IF NOT EXISTS definitions (
                   mot TEXT PRIMARY KEY,
                   definition TEXT NOT NULL,
                   etat TEXT NOT NULL,
                   origine TEXT NOT NULL
               )""")
        self.connexion.execute(
            """CREATE TABLE IF NOT EXISTS faits (
                   id INTEGER PRIMARY KEY AUTOINCREMENT,
                   sujet TEXT NOT NULL,
                   information TEXT NOT NULL,
                   etat TEXT NOT NULL,
                   origine TEXT NOT NULL
               )""")
        self.connexion.commit()

    # ---- définitions --------------------------------------------------------

    def definir(self, mot: str, definition: str,
                etat: str = ETAT_ENTENDU, origine: str = "utilisateur"):
        self.connexion.execute(
            """INSERT INTO definitions (mot, definition, etat, origine)
               VALUES (?, ?, ?, ?)
               ON CONFLICT(mot) DO UPDATE SET
                   definition = excluded.definition,
                   etat = excluded.etat,
                   origine = excluded.origine""",
            (mot.lower(), definition, etat, origine))
        self.connexion.commit()

    def definition_de(self, mot: str):
        curseur = self.connexion.execute(
            "SELECT * FROM definitions WHERE mot = ?", (mot.lower(),))
        ligne = curseur.fetchone()
        return dict(ligne) if ligne else None

    def valider(self, mot: str) -> bool:
        curseur = self.connexion.execute(
            "UPDATE definitions SET etat = ? WHERE mot = ?",
            (ETAT_FIABLE, mot.lower()))
        self.connexion.commit()
        return curseur.rowcount > 0

    def contredire(self, mot: str) -> bool:
        curseur = self.connexion.execute(
            "DELETE FROM definitions WHERE mot = ?", (mot.lower(),))
        self.connexion.commit()
        return curseur.rowcount > 0

    # ---- faits libres -------------------------------------------------------

    def retenir_fait(self, sujet: str, information: str,
                     etat: str = ETAT_ENTENDU, origine: str = "utilisateur"):
        self.connexion.execute(
            "INSERT INTO faits (sujet, information, etat, origine) VALUES (?, ?, ?, ?)",
            (sujet.lower(), information, etat, origine))
        self.connexion.commit()

    def faits_sur(self, sujet: str) -> list:
        curseur = self.connexion.execute(
            "SELECT * FROM faits WHERE sujet = ? ORDER BY id", (sujet.lower(),))
        return [dict(l) for l in curseur.fetchall()]

    # ---- ensemble -----------------------------------------------------------

    def tout(self) -> list:
        curseur = self.connexion.execute(
            "SELECT * FROM definitions ORDER BY mot")
        return [dict(l) for l in curseur.fetchall()]

    def stats(self) -> dict:
        curseur = self.connexion.execute(
            "SELECT etat, COUNT(*) AS n FROM definitions GROUP BY etat")
        compte = {ligne["etat"]: ligne["n"] for ligne in curseur}
        compte["total"] = sum(compte.values())
        return compte

    def fermer(self):
        self.connexion.close()
