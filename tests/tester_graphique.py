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

    def test_calcul_pas(self):
        self.assertEqual(graphique.calcul_pas(100, 4), 25.0)
        self.assertEqual(graphique.calcul_pas(100, 0), 0.0)


class TesterFenetreVisible(unittest.TestCase):
    def test_la_fenetre_par_defaut_montre_tout(self):
        self.assertEqual(graphique.fenetre_visible(200, 200, None),
                         (0, 200))

    def test_la_fenetre_glissee_lit_les_bonnes_bougies(self):
        self.assertEqual(graphique.fenetre_visible(200, 50, 100),
                         (50, 100))

    def test_impossible_de_sortir_de_l_historique(self):
        # trop loin a droite : on colle a la fin
        self.assertEqual(graphique.fenetre_visible(200, 50, 999),
                         (150, 200))
        # trop loin a gauche : la fenetre reste PLEINE (jamais vide)
        self.assertEqual(graphique.fenetre_visible(200, 50, 0), (0, 50))

    def test_fenetre_plus_grande_que_l_historique(self):
        self.assertEqual(graphique.fenetre_visible(200, 500, 10),
                         (0, 200))

    def test_historique_vide(self):
        self.assertEqual(graphique.fenetre_visible(0, 50, None), (0, 0))


class TesterZoom(unittest.TestCase):
    def test_molette_haut_zoom_avant(self):
        self.assertEqual(graphique.zoomer(200, 1, 200), int(200 / 1.15))

    def test_molette_bas_zoom_arriere(self):
        self.assertEqual(graphique.zoomer(100, -1, 200),
                         int(100 * 1.15) + 1)

    def test_on_ne_descend_jamais_sous_le_minimum(self):
        self.assertEqual(graphique.zoomer(15, 1, 200), 15)

    def test_on_ne_depasse_jamais_l_historique(self):
        self.assertEqual(graphique.zoomer(200, -1, 200), 200)


class TesterPan(unittest.TestCase):
    def test_glisser_a_droite_va_vers_le_passe(self):
        # 100 pixels a 5 pixels par bougie = 20 bougies de recul
        self.assertEqual(graphique.deplacer_fin(200, 50, 5.0, 100, 200),
                         180)

    def test_glisser_a_gauche_rattrape_le_present(self):
        self.assertEqual(graphique.deplacer_fin(100, 50, 5.0, -1000, 200),
                         200)

    def test_glisser_trop_loin_est_ramene_dans_les_bornes(self):
        # vers le passe : la fenetre reste pleine, posee au debut
        self.assertEqual(graphique.deplacer_fin(200, 50, 5.0, 10000, 200),
                         50)

    def test_fin_none_veut_dire_derniere_bougie(self):
        self.assertEqual(graphique.deplacer_fin(None, 50, 5.0, 100, 200),
                         180)


class TesterPanneaux(unittest.TestCase):
    def test_sans_sous_panneau_le_prix_prend_tout(self):
        principale, panneaux = graphique.calcul_panneaux(400, ())
        self.assertEqual(principale, (12, 372))
        self.assertEqual(panneaux, {})

    def test_les_panneaux_s_empilent_sous_le_prix(self):
        principale, panneaux = graphique.calcul_panneaux(
            400, ("rsi", "macd", "stochastique"))
        hauts = [panneaux[nom][0]
                 for nom in ("rsi", "macd", "stochastique")]
        self.assertEqual(hauts, sorted(hauts))   # empiles du haut au bas
        self.assertEqual(panneaux["rsi"][1], panneaux["macd"][0])
        self.assertLessEqual(principale[1], hauts[0])  # le prix reste au-dessus

    def test_chaque_panneau_garde_une_hauteur_lisible(self):
        _, panneaux = graphique.calcul_panneaux(
            400, ("rsi", "macd", "stochastique", "volume"))
        for nom, (debut, fin) in panneaux.items():
            self.assertGreaterEqual(fin - debut,
                                    graphique.HAUTEUR_PANNEAU_MIN,
                                    nom)

    def test_bornes_serie_ignore_les_trous(self):
        self.assertEqual(graphique.bornes_serie(
            [[None, 1.0, 3.0], [2.0, None, None]]), (1.0, 3.0))
        self.assertEqual(graphique.bornes_serie([[], []]), (0.0, 1.0))


if __name__ == "__main__":
    unittest.main()
