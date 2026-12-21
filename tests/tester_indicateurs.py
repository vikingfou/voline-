"""Tests des indicateurs calcules maison : RSI et moyenne mobile,
purement hors ligne, sur des cas dont le resultat se verifie a la
main."""

import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from voline.bourse import indicateurs


def bougies_de_fermetures(fermetures: list) -> list:
    """Fabrique des bougies minimales a partir de fermetures."""
    return [{"heure": f"{i:02d}", "ouverture": f, "haut": f,
             "bas": f, "fermeture": f}
            for i, f in enumerate(fermetures)]


MONTANTE = [100.0 + i for i in range(20)]        # que des hausses
DESCENDANTE = [100.0 - i for i in range(20)]     # que des baisses
PLATE = [100.0] * 20                              # ne bouge pas


class TesterMoyenneMobile(unittest.TestCase):
    def test_la_moyenne_des_20_dernieres_fermetures(self):
        mm = indicateurs.moyenne_mobile(bougies_de_fermetures(MONTANTE))
        self.assertAlmostEqual(mm, sum(MONTANTE) / 20)

    def test_pas_assez_de_bougies_renvoie_none(self):
        self.assertIsNone(
            indicateurs.moyenne_mobile(bougies_de_fermetures([1.0, 2.0])))
        self.assertIsNone(indicateurs.moyenne_mobile([]))

    def test_une_periode_courte_marche_aussi(self):
        mm = indicateurs.moyenne_mobile(bougies_de_fermetures(MONTANTE),
                                        periode=5)
        self.assertAlmostEqual(mm, sum(MONTANTE[-5:]) / 5)


class TesterRsi(unittest.TestCase):
    def test_que_des_hausses_renvoie_100(self):
        self.assertEqual(indicateurs.rsi(bougies_de_fermetures(MONTANTE)),
                         100.0)

    def test_que_des_baisses_renvoie_0(self):
        self.assertEqual(indicateurs.rsi(bougies_de_fermetures(DESCENDANTE)),
                         0.0)

    def test_marche_fige_renvoie_50(self):
        self.assertEqual(indicateurs.rsi(bougies_de_fermetures(PLATE)), 50.0)

    def test_pas_assez_de_bougies_renvoie_none(self):
        self.assertIsNone(indicateurs.rsi(bougies_de_fermetures([1.0, 2.0])))
        # 14 fermetures ne suffisent pas : il faut periode + 1
        self.assertIsNone(
            indicateurs.rsi(bougies_de_fermetures([1.0] * 14)))

    def test_cas_simple_verifiable_a_la_main(self):
        # 15 fermetures : une seule variation, +1 (de 10 a 11) puis plat.
        # Gain moyen = 1/14, perte moyenne = 0 -> RSI = 100.
        fermetures = [10.0] * 14 + [11.0]
        self.assertEqual(indicateurs.rsi(bougies_de_fermetures(fermetures)),
                         100.0)
        # l'inverse : une seule perte -> RSI = 0
        fermetures = [11.0] * 14 + [10.0]
        self.assertEqual(indicateurs.rsi(bougies_de_fermetures(fermetures)),
                         0.0)

    def test_les_zones_parlent_francais(self):
        self.assertIn("surachat", indicateurs.zone_rsi(75.0))
        self.assertIn("survente", indicateurs.zone_rsi(25.0))
        self.assertIn("neutre", indicateurs.zone_rsi(52.0))


if __name__ == "__main__":
    unittest.main()
