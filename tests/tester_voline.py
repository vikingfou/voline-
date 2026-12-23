"""Les tests du fichier d'indicateurs perso de vif (voline.py) : les
exemples doivent rester sains, puisqu'il s'en servira de modeles."""

import unittest

from voline.bourse import voline


def bougies_ventes(prix):
    """Des bougies minimales dont les fermetures suivent `prix`."""
    return [{"fermeture": p, "ouverture": p, "plus_haut": p,
             "plus_bas": p, "volume": 0} for p in prix]


class TesterImpulsion(unittest.TestCase):
    def test_la_poussee_se_mesure_en_pourcent(self):
        # de 100 a 110 sur 5 bougies -> +10 %
        bougies = bougies_ventes([100, 100, 100, 100, 100, 110])
        serie = voline.impulsion(bougies, periode=5)
        self.assertEqual(serie[:5], [None] * 5)   # pas assez d'histoire
        self.assertAlmostEqual(serie[5], 10.0)

    def test_la_longueur_collle_aux_bougies(self):
        bougies = bougies_ventes([1, 2, 3])
        self.assertEqual(len(voline.impulsion(bougies)), 3)

    def test_une_bougie_bizarre_vaut_trou_pas_plantage(self):
        bougies = bougies_ventes([100, 100, 100, 100, 100, 110])
        bougies[0]["fermeture"] = None   # le point de reference manque
        serie = voline.impulsion(bougies, periode=5)
        self.assertIsNone(serie[5])   # trou -> None, jamais une erreur


class TesterCroisement(unittest.TestCase):
    def test_le_passage_au_dessus_est_un_signal_achat(self):
        # la courbe plonge puis remonte : la rapide croise la lente
        prix = [100] * 20 + list(range(100, 60, -1)) + \
            list(range(61, 100))
        serie = voline.croisement(bougies_ventes(prix), courte=3, longue=10)
        self.assertIn(1, serie)   # un signal achat a un moment

    def test_au_debut_pas_encore_de_signal(self):
        serie = voline.croisement(bougies_ventes([100] * 5), 3, 10)
        self.assertTrue(all(v is None for v in serie))


class TesterForce(unittest.TestCase):
    def test_tout_en_hausse_fait_100(self):
        prix = [100, 110, 120, 130, 140, 150]
        serie = voline.force(bougies_ventes(prix), periode=5)
        self.assertAlmostEqual(serie[5], 100.0)

    def test_equilibre_reste_a_50(self):
        serie = voline.force(bougies_ventes([100] * 6), periode=5)
        self.assertAlmostEqual(serie[5], 50.0)

    def test_sous_30_les_baisses_dominent(self):
        prix = [150, 140, 130, 120, 110, 100]
        serie = voline.force(bougies_ventes(prix), periode=5)
        self.assertLess(serie[5], 30.0)


if __name__ == "__main__":
    unittest.main()
