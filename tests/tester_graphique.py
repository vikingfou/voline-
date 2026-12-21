"""Tests du peintre : les calculs purs du graphique, hors ecran."""

import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from voline.bourse import graphique


def bougie(ouverture, fermeture, haut=None, bas=None):
    return {"heure": "01/01 10:00", "ouverture": ouverture,
            "haut": haut if haut is not None else max(ouverture, fermeture),
            "bas": bas if bas is not None else min(ouverture, fermeture),
            "fermeture": fermeture}


class TesterGraphique(unittest.TestCase):
    def test_couleur_verte_quand_ca_monte(self):
        self.assertEqual(graphique.couleur_bougie(bougie(100, 105)), "vert")
        self.assertEqual(graphique.couleur_bougie(bougie(105, 100)), "rouge")
        self.assertEqual(graphique.couleur_bougie(bougie(100, 100)), "vert")

    def test_bornes_encadrent_les_bougies(self):
        bougies = [bougie(100, 110, haut=112, bas=98)]
        mini, maxi = graphique.bornes(bougies)
        self.assertLess(mini, 98)
        self.assertGreater(maxi, 112)

    def test_bornes_sur_liste_vide(self):
        self.assertEqual(graphique.bornes([]), (0.0, 1.0))

    def test_bornes_sur_marche_fige(self):
        bougies = [bougie(100, 100, haut=100, bas=100)]
        mini, maxi = graphique.bornes(bougies)
        self.assertLess(mini, maxi)  # pas de division par zero

    def test_position_y_inverse_l_axe(self):
        # le prix haut est peint en haut du canevas (y petit)
        y_haut = graphique.position_y(110, 90, 110, 400)
        y_bas = graphique.position_y(90, 90, 110, 400)
        self.assertLess(y_haut, y_bas)

    def test_positions_x_repart_les_bougies(self):
        centres = graphique.positions_x(10, 880)
        self.assertEqual(len(centres), 10)
        self.assertEqual(centres, sorted(centres))  # de gauche a droite

    def test_dernier_prix(self):
        self.assertEqual(graphique.dernier_prix(
            [bougie(100, 101), bougie(101, 103)]), 103.0)
        self.assertIsNone(graphique.dernier_prix([]))


if __name__ == "__main__":
    unittest.main()
