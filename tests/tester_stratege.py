"""Tests du stratege de VOLINE : comment elle decide toute seule."""

import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from voline.bourse import stratege
from voline.bourse.portefeuille import Portefeuille


def bougies_de_closes(closes: list) -> list:
    """Des bougies simples a partir d'une suite de fermetures (chaque
    bougie ouvre a la fermeture precedente : les variations sont
    claires pour le RSI)."""
    bougies = []
    ouverture = closes[0]
    for fermeture in closes:
        bougies.append({"ouverture": ouverture, "haut": max(ouverture,
                        fermeture), "bas": min(ouverture, fermeture),
                        "fermeture": fermeture})
        ouverture = fermeture
    return bougies


def bougies_survente_avec_rebond() -> list:
    """Une vraie survente qui rebondit : une chute franche, puis une
    derniere bougie qui remonte (la confirmation qu'elle attend)."""
    closes = [100.0] * 6
    for i in range(10):          # la chute : 100 -> 82
        closes.append(100.0 - 2.0 * (i + 1))
    closes.append(85.0)          # le rebond amorce
    return bougies_de_closes(closes)


class TesterStratege(unittest.TestCase):
    def setUp(self):
        self.dossier = tempfile.TemporaryDirectory()
        self.addCleanup(self.dossier.cleanup)
        self.p = Portefeuille(os.path.join(self.dossier.name, "pf.json"))

    def test_en_survente_avec_rebond_elle_ouvre(self):
        action = stratege.decider(bougies_survente_avec_rebond(), self.p,
                                  85.0, "NSDQ100")
        self.assertIsNotNone(action)
        self.assertEqual(action["action"], "ouvrir")
        # elle reste prudente : jamais plus de la moitie de sa fortune
        self.assertLessEqual(action["montant"], 500.0)
        self.assertIn("RSI", action["raison"])

    def test_un_couteau_qui_tombe_ne_l_attire_pas(self):
        # la meme chute, SANS la bougie de rebond
        closes = [100.0] * 6
        for i in range(10):
            closes.append(100.0 - 2.0 * (i + 1))
        action = stratege.decider(bougies_de_closes(closes), self.p,
                                  80.0, "NSDQ100")
        self.assertIsNone(action)

    def test_marche_neutre_elle_ne_fait_rien(self):
        closes = [100.0 + (0.1 if i % 2 else -0.1) for i in range(40)]
        self.assertIsNone(stratege.decider(bougies_de_closes(closes),
                                           self.p, 100.0, "NSDQ100"))

    def test_objectif_de_profit_ferme(self):
        self.p.ouvrir("NSDQ100", 200.0, 100.0)
        closes = [100.0] * 30 + [104.0]
        action = stratege.decider(bougies_de_closes(closes), self.p,
                                  104.0, "NSDQ100")
        self.assertEqual(action["action"], "fermer")
        self.assertIn("objectif", action["raison"])

    def test_stop_de_perte_ferme(self):
        self.p.ouvrir("NSDQ100", 200.0, 100.0)
        closes = [100.0] * 30 + [95.0]
        action = stratege.decider(bougies_de_closes(closes), self.p,
                                  95.0, "NSDQ100")
        self.assertEqual(action["action"], "fermer")
        self.assertIn("stop", action["raison"])

    def test_pas_de_position_sur_un_autre_symbole(self):
        # sa position est sur le NSDQ100, le graphique montre autre chose
        self.p.ouvrir("NSDQ100", 200.0, 100.0)
        closes = [100.0] * 30 + [104.0]
        action = stratege.decider(bougies_de_closes(closes), self.p,
                                  104.0, "SPX500")
        self.assertNotEqual(action and action.get("action"),
                            "fermer")

    def test_une_erreur_de_calcul_ne_la_fait_pas_trader(self):
        self.assertIsNone(stratege.decider([], self.p, 100.0, "NSDQ100"))
        self.assertIsNone(stratege.decider([{"fermeture": 0}],
                                           self.p, 0.0, "NSDQ100"))


if __name__ == "__main__":
    unittest.main()
