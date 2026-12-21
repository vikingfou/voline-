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


class TesterEma(unittest.TestCase):
    def test_le_depart_est_la_moyenne_simple(self):
        serie = indicateurs.serie_ema([1.0, 2.0, 3.0], 2)
        self.assertEqual(serie[0], None)
        self.assertAlmostEqual(serie[1], 1.5)   # moyenne de 1 et 2
        # puis le recent pese 2/3 : 1,5 + (3 - 1,5) * 2/3
        self.assertAlmostEqual(serie[2], 2.5)

    def test_prix_constants_ema_egale_le_prix(self):
        serie = indicateurs.serie_ema([100.0] * 30, 12)
        self.assertAlmostEqual(serie[-1], 100.0)

    def test_pas_assez_de_valeurs_tout_est_none(self):
        self.assertEqual(indicateurs.serie_ema([1.0, 2.0], 10),
                         [None, None])


class TesterMacd(unittest.TestCase):
    def test_prix_constants_macd_nul(self):
        bougies = bougies_de_fermetures([100.0] * 40)
        valeurs = indicateurs.macd(bougies)
        self.assertAlmostEqual(valeurs["ligne"][-1], 0.0)
        self.assertAlmostEqual(valeurs["signal"][-1], 0.0)
        self.assertAlmostEqual(valeurs["histogramme"][-1], 0.0)

    def test_les_series_sont_alignees_avec_des_trous(self):
        bougies = bougies_de_fermetures([100.0 + i for i in range(40)])
        valeurs = indicateurs.macd(bougies)
        for nom in ("ligne", "signal", "histogramme"):
            self.assertEqual(len(valeurs[nom]), 40)
        # la ligne n'existe qu'a partir de la 26e bougie (EMA lente)
        self.assertIsNone(valeurs["ligne"][24])
        self.assertIsNotNone(valeurs["ligne"][25])

    def test_marche_montant_macd_positif(self):
        bougies = bougies_de_fermetures(
            [100.0 + 2.0 * i for i in range(40)])
        valeurs = indicateurs.macd(bougies)
        self.assertGreater(valeurs["ligne"][-1], 0.0)


class TesterBollinger(unittest.TestCase):
    def test_prix_constants_bandes_collees(self):
        bougies = bougies_de_fermetures([100.0] * 25)
        bandes = indicateurs.bollinger(bougies)
        self.assertAlmostEqual(bandes["superieure"][-1], 100.0)
        self.assertAlmostEqual(bandes["moyenne"][-1], 100.0)
        self.assertAlmostEqual(bandes["inferieure"][-1], 100.0)

    def test_cas_simple_verifiable_a_la_main(self):
        # periode 3, fermetures 1, 2, 3 : moyenne 2, ecart-type
        # sqrt(((1-2)^2+(0)^2+(1)^2)/3) = sqrt(2/3), une bande a 1 ecart
        bougies = bougies_de_fermetures([1.0, 2.0, 3.0])
        bandes = indicateurs.bollinger(bougies, periode=3, nb_ecarts=1)
        self.assertAlmostEqual(bandes["moyenne"][-1], 2.0)
        attendu = (2.0 / 3.0) ** 0.5
        self.assertAlmostEqual(bandes["superieure"][-1], 2.0 + attendu)
        self.assertAlmostEqual(bandes["inferieure"][-1], 2.0 - attendu)

    def test_les_series_sont_alignees_avec_des_trous(self):
        bougies = bougies_de_fermetures([100.0 + i for i in range(30)])
        bandes = indicateurs.bollinger(bougies, periode=20)
        self.assertEqual(len(bandes["moyenne"]), 30)
        self.assertIsNone(bandes["moyenne"][18])
        self.assertIsNotNone(bandes["moyenne"][19])


class TesterStochastique(unittest.TestCase):
    def test_marche_montant_au_plafond(self):
        # chaque fermeture egale le plus haut de sa fenetre -> %K = 100
        bougies = [{"heure": "x", "ouverture": float(i),
                    "haut": float(i), "bas": float(i) - 10.0,
                    "fermeture": float(i)} for i in range(20)]
        valeurs = indicateurs.stochastique(bougies)
        self.assertAlmostEqual(valeurs["k"][-1], 100.0)
        self.assertAlmostEqual(valeurs["d"][-1], 100.0)

    def test_marche_descendant_au_plancher(self):
        # chaque fermeture egale le plus bas de sa fenetre -> %K = 0
        bougies = [{"heure": "x", "ouverture": float(i),
                    "haut": float(i) + 10.0, "bas": float(i),
                    "fermeture": float(i)} for i in range(19, -1, -1)]
        valeurs = indicateurs.stochastique(bougies)
        self.assertAlmostEqual(valeurs["k"][-1], 0.0)

    def test_marche_fige_au_milieu(self):
        bougies = bougies_de_fermetures([50.0] * 20)
        valeurs = indicateurs.stochastique(bougies)
        self.assertAlmostEqual(valeurs["k"][-1], 50.0)

    def test_les_series_sont_alignees_avec_des_trous(self):
        bougies = [{"heure": "x", "ouverture": float(i),
                    "haut": float(i), "bas": float(i) - 10.0,
                    "fermeture": float(i)} for i in range(20)]
        valeurs = indicateurs.stochastique(bougies)
        self.assertEqual(len(valeurs["k"]), 20)
        self.assertIsNone(valeurs["k"][14])   # 14 de periode + lissage 3
        self.assertIsNotNone(valeurs["k"][15])
        self.assertIsNone(valeurs["d"][16])   # %D relisse 3 en plus
        self.assertIsNotNone(valeurs["d"][17])

    def test_le_style_14_3_3_se_reglage_point_par_point(self):
        bougies = [{"heure": "x", "ouverture": float(i),
                    "haut": float(i), "bas": float(i) - 10.0,
                    "fermeture": float(i)} for i in range(20)]
        brut = indicateurs.stochastique(bougies, lissage_k=1, lissage_d=1)
        lisse = indicateurs.stochastique(bougies, lissage_k=3, lissage_d=3)
        # sans lissage, %K sort des la 14e bougie ; lisse, il attend
        self.assertIsNotNone(brut["k"][13])
        self.assertIsNone(lisse["k"][13])
        # le %D suit toujours le %K, de trois cases derriere
        self.assertAlmostEqual(lisse["d"][-1], lisse["k"][-1])


class TesterVolumes(unittest.TestCase):
    def test_les_volumes_sortent_dans_l_ordre(self):
        bougies = bougies_de_fermetures([1.0, 2.0, 3.0])
        bougies[1]["volume"] = 500.0
        self.assertEqual(indicateurs.volumes(bougies),
                         [0.0, 500.0, 0.0])

    def test_actif_des_qu_un_volume_existe(self):
        bougies = bougies_de_fermetures([1.0, 2.0])
        self.assertFalse(indicateurs.volumes_actifs(bougies))
        bougies[0]["volume"] = 1.0
        self.assertTrue(indicateurs.volumes_actifs(bougies))


class TesterCalques(unittest.TestCase):
    def test_rien_d_actif_rend_des_dictionnaires_vides(self):
        bougies = bougies_de_fermetures([100.0 + i for i in range(40)])
        calques = indicateurs.calques(bougies,
                                      indicateurs.reglages_par_defaut())
        self.assertEqual(calques["superposes"], {})
        self.assertEqual(calques["panneaux"], {})

    def test_chaque_indicateur_actif_apparait_a_sa_place(self):
        bougies = bougies_de_fermetures([100.0 + i for i in range(40)])
        bougies[0]["volume"] = 10.0
        reglages = indicateurs.reglages_par_defaut()
        for nom in reglages:
            reglages[nom]["actif"] = True
        calques = indicateurs.calques(bougies, reglages)
        self.assertIn("mm", calques["superposes"])
        self.assertIn("bollinger_superieure", calques["superposes"])
        self.assertIn("bollinger_inferieure", calques["superposes"])
        for nom in ("rsi", "macd", "stochastique", "volume"):
            self.assertIn(nom, calques["panneaux"])
        # les series sont alignees sur les bougies
        self.assertEqual(len(calques["superposes"]["mm"]), 40)

    def test_le_pan_volume_ne_se_peint_pas_si_tout_est_zero(self):
        # les indices eToro renvoient 0 partout : pas de panneau vide
        bougies = bougies_de_fermetures([100.0 + i for i in range(40)])
        reglages = indicateurs.reglages_par_defaut()
        reglages["volume"]["actif"] = True
        calques = indicateurs.calques(bougies, reglages)
        self.assertNotIn("volume", calques["panneaux"])


class TesterReglages(unittest.TestCase):
    def test_les_reglages_par_defaut_sont_une_copie(self):
        reglages = indicateurs.reglages_par_defaut()
        reglages["rsi"]["actif"] = True
        self.assertFalse(
            indicateurs.reglages_par_defaut()["rsi"]["actif"])

    def test_les_reglages_lus_completent_les_defauts(self):
        reglages = indicateurs.completer_reglages(
            {"rsi": {"actif": True, "periode": 21},
             "inconnu": {"actif": True}})
        self.assertEqual(reglages["rsi"],
                         {"actif": True, "periode": 21})
        self.assertEqual(reglages["mm"]["periode"], 20)
        self.assertNotIn("inconnu", reglages)

    def test_rien_de_lu_rend_les_defauts(self):
        self.assertEqual(indicateurs.completer_reglages(None),
                         indicateurs.reglages_par_defaut())


class TesterOrdres(unittest.TestCase):
    def test_regler_une_periode(self):
        ordre = indicateurs.traduire_ordre_indicateur("met le rsi a 21")
        self.assertEqual(ordre["nom"], "rsi")
        self.assertEqual(ordre["parametre"], "periode")
        self.assertEqual(ordre["valeur"], 21.0)

    def test_la_mm_s_ecrit_de_plusieurs_facons(self):
        for phrase in ("passe la mm a 50", "met la moyenne mobile a 50"):
            ordre = indicateurs.traduire_ordre_indicateur(phrase)
            self.assertEqual(ordre["nom"], "mm")
            self.assertEqual(ordre["valeur"], 50.0)

    def test_regler_un_parametre_precis_du_macd(self):
        ordre = indicateurs.traduire_ordre_indicateur(
            "mets le macd lente a 30")
        self.assertEqual((ordre["nom"], ordre["parametre"],
                          ordre["valeur"]), ("macd", "lente", 30.0))

    def test_les_bandes_de_bollinger_parlent_d_ecarts(self):
        ordre = indicateurs.traduire_ordre_indicateur(
            "met les bandes de bollinger a 3")
        self.assertEqual((ordre["nom"], ordre["parametre"],
                          ordre["valeur"]), ("bollinger", "ecarts", 3.0))

    def test_activer_et_desactiver(self):
        ordre = indicateurs.traduire_ordre_indicateur("active le volume")
        self.assertEqual((ordre["nom"], ordre["parametre"],
                          ordre["valeur"]), ("volume", "actif", True))
        ordre = indicateurs.traduire_ordre_indicateur(
            "desactive les bandes de bollinger")
        self.assertEqual((ordre["nom"], ordre["parametre"],
                          ordre["valeur"]), ("bollinger", "actif", False))

    def test_activer_avec_une_valeur_fait_les_deux(self):
        ordre = indicateurs.traduire_ordre_indicateur("active la mm a 50")
        self.assertEqual(ordre["nom"], "mm")
        self.assertEqual(ordre["valeur"], 50.0)
        self.assertTrue(ordre["activer"])

    def test_ce_qui_n_est_pas_un_ordre_renvoie_none(self):
        self.assertIsNone(indicateurs.traduire_ordre_indicateur(
            "bonjour, comment vas-tu ?"))
        self.assertIsNone(indicateurs.traduire_ordre_indicateur(
            "le rsi est un indicateur"))
        self.assertIsNone(indicateurs.traduire_ordre_indicateur(
            "met le volume a 5"))   # le volume n'a rien a regler
        self.assertIsNone(indicateurs.traduire_ordre_indicateur(""))

    def test_le_stochastique_comprend_l_ancien_et_le_nouveau_nom(self):
        ordre = indicateurs.traduire_ordre_indicateur(
            "met le stochastique lissage a 5")
        self.assertEqual((ordre["nom"], ordre["parametre"], ordre["valeur"]),
                         ("stochastique", "lissage_k", 5.0))
        ordre = indicateurs.traduire_ordre_indicateur(
            "met le stoch lissage d a 4")
        self.assertEqual((ordre["nom"], ordre["parametre"], ordre["valeur"]),
                         ("stochastique", "lissage_d", 4.0))

    def test_les_decimales_francaises_sont_acceptees(self):
        ordre = indicateurs.traduire_ordre_indicateur("met le rsi a 21,5")
        self.assertEqual(ordre["valeur"], 21.5)


if __name__ == "__main__":
    unittest.main()
