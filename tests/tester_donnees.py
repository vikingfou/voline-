"""Tests du robinet de donnees : lire la reponse de Yahoo hors ligne."""

import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from voline.bourse import donnees

ECHANTILLON_YAHOO = """{
  "chart": {
    "result": [{
      "meta": {"symbol": "^NDX"},
      "timestamp": [1700000000, 1700000300, 1700000600,
                    1700000900, 1700001200],
      "indicators": {"quote": [{
        "open":  [100.0, null, 102.0, 103.0, 104.0],
        "high":  [101.0, 102.5, 103.0, 104.0, 105.0],
        "low":   [99.0, 100.5, 101.0, 102.0, 103.0],
        "close": [100.5, 101.5, 102.5, 103.5, 104.5]
      }]}
    }],
    "error": null
  }
}"""


class TesterDonnees(unittest.TestCase):
    def test_les_bougies_sont_lues(self):
        bougies = donnees.lire_chandeliers(ECHANTILLON_YAHOO)
        self.assertEqual(len(bougies), 4)  # la bougie nulle est ignoree
        self.assertEqual(bougies[0]["ouverture"], 100.0)
        self.assertEqual(bougies[0]["haut"], 101.0)
        self.assertEqual(bougies[0]["bas"], 99.0)
        self.assertEqual(bougies[0]["fermeture"], 100.5)
        self.assertIn("heure", bougies[0])

    def test_reponse_vide_rend_liste_vide(self):
        self.assertEqual(donnees.lire_chandeliers('{"chart": {}}'), [])
        self.assertEqual(donnees.lire_chandeliers('{"chart": {"result": []}}'),
                         [])

    def test_agreger_fabrique_des_bougies_de_4h(self):
        horaire = [
            {"heure": f"{i}h", "ouverture": float(i),
             "haut": float(i) + 2, "bas": float(i) - 2,
             "fermeture": float(i) + 1}
            for i in range(8)
        ]
        bougies_4h = donnees.agreger(horaire, 4)
        self.assertEqual(len(bougies_4h), 2)
        self.assertEqual(bougies_4h[0]["ouverture"], 0.0)
        self.assertEqual(bougies_4h[0]["haut"], 5.0)     # max des hauts
        self.assertEqual(bougies_4h[0]["bas"], -2.0)     # min des bas
        self.assertEqual(bougies_4h[0]["fermeture"], 4.0)  # cloture du paquet

    def test_agreger_ne_change_rien_pour_une_taille_de_1(self):
        horaire = [{"heure": "1h", "ouverture": 1.0, "haut": 2.0,
                    "bas": 0.5, "fermeture": 1.5}]
        self.assertEqual(donnees.agreger(horaire, 1), horaire)

    def test_les_choix_d_intervalles_sont_coherents(self):
        # Yahoo n'a pas de 4h : le choix "4h" assemble bien 4 bougies d'1h.
        self.assertEqual(donnees.CHOIX_INTERVALE["15m"], ("15m", "5d", 1))
        self.assertEqual(donnees.CHOIX_INTERVALE["1h"], ("1h", "1mo", 1))
        self.assertEqual(donnees.CHOIX_INTERVALE["4h"][2], 4)
        self.assertEqual(donnees.CHOIX_INTERVALE["1J"], ("1d", "2y", 1))


if __name__ == "__main__":
    unittest.main()
