"""Tests du stratege de VOLINE : le filet de securite de son argent.

Elle decide toute seule avec son cerveau (on ne lui donne pas de
regles, decide par vif) — ce module ne teste que le filet d'urgence.
"""

import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from voline.bourse import stratege
from voline.bourse.portefeuille import Portefeuille


def bougies_de_closes(closes: list) -> list:
    """Des bougies simples a partir d'une suite de fermetures."""
    bougies = []
    ouverture = closes[0]
    for fermeture in closes:
        bougies.append({"ouverture": ouverture, "haut": max(ouverture,
                        fermeture), "bas": min(ouverture, fermeture),
                        "fermeture": fermeture})
        ouverture = fermeture
    return bougies


class TesterFiletSecurite(unittest.TestCase):
    def setUp(self):
        self.dossier = tempfile.TemporaryDirectory()
        self.addCleanup(self.dossier.cleanup)
        self.p = Portefeuille(os.path.join(self.dossier.name, "pf.json"))

    def test_le_stop_d_urgence_coupe_la_perte(self):
        self.p.ouvrir("NSDQ100", 200.0, 100.0)
        closes = [100.0] * 30 + [94.0]   # -6 % : sous le filet (-5 %)
        action = stratege.decider(bougies_de_closes(closes), self.p,
                                  94.0, "NSDQ100")
        self.assertIsNotNone(action)
        self.assertEqual(action["action"], "fermer")
        self.assertIn("urgence", action["raison"])

    def test_une_perte_normale_ne_bouge_pas(self):
        # -2 % : elle peut y croire, c'est elle qui decide
        self.p.ouvrir("NSDQ100", 200.0, 100.0)
        closes = [100.0] * 30 + [98.0]
        self.assertIsNone(stratege.decider(bougies_de_closes(closes),
                                           self.p, 98.0, "NSDQ100"))

    def test_un_profit_ne_bouge_pas_non_plus(self):
        # +3 % : c'est ELLE qui choisit de prendre son gain ou pas
        self.p.ouvrir("NSDQ100", 200.0, 100.0)
        closes = [100.0] * 30 + [103.0]
        self.assertIsNone(stratege.decider(bougies_de_closes(closes),
                                           self.p, 103.0, "NSDQ100"))

    def test_pas_de_filet_sur_un_autre_symbole(self):
        self.p.ouvrir("NSDQ100", 200.0, 100.0)
        closes = [100.0] * 30 + [94.0]
        self.assertIsNone(stratege.decider(bougies_de_closes(closes),
                                           self.p, 94.0, "SPX500"))

    def test_une_erreur_de_calcul_ne_la_fait_pas_trader(self):
        self.assertIsNone(stratege.decider([], self.p, 100.0, "NSDQ100"))
        self.assertIsNone(stratege.decider([{"fermeture": 0}],
                                           self.p, 0.0, "NSDQ100"))


if __name__ == "__main__":
    unittest.main()
