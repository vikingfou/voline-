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


class TesterChandeliersMaison(unittest.TestCase):
    """Les creations de VOLINE : le score de retournement, son
    oscillateur (les croisements comme un stochastique) et l'IVOL."""

    def test_un_marteau_apres_une_baisse_vaut_plus_un(self):
        marteau = {"ouverture": 100.8, "haut": 101.0, "bas": 95.0,
                   "fermeture": 101.4}
        self.assertEqual(indicateurs.score_chandelier(marteau, -0.05), 1.0)

    def test_le_meme_marteau_apres_une_hausse_est_un_pendu(self):
        marteau = {"ouverture": 100.8, "haut": 101.0, "bas": 95.0,
                   "fermeture": 101.4}
        self.assertEqual(indicateurs.score_chandelier(marteau, 0.05), -1.0)

    def test_un_meme_corpus_neutralise_sans_tendance(self):
        # pas de contexte (marche plat) : la forme ne dit rien
        marteau = {"ouverture": 100.8, "haut": 101.0, "bas": 95.0,
                   "fermeture": 101.4}
        self.assertEqual(indicateurs.score_chandelier(marteau, 0.0), 0.0)

    def test_un_doji_rest_neutre(self):
        doji = {"ouverture": 100.0, "haut": 100.4, "bas": 99.6,
                "fermeture": 100.0}
        self.assertEqual(indicateurs.score_chandelier(doji, -0.05), 0.0)

    def test_etoile_filante_apres_une_hausse_auce_signal_de_sortie(self):
        # corps de 0,4 : au-dessus du seuil doji (5 % de l'amplitude 6,2),
        # sinon la bougie serait declaree indecise avant d'etre lue
        etoile = {"ouverture": 100.0, "haut": 106.0, "bas": 99.8,
                  "fermeture": 100.4}
        self.assertEqual(indicateurs.score_chandelier(etoile, 0.05), -1.0)

    def test_l_oscillateur_est_aligne_et_borne(self):
        bougies = []
        prix = 100.0
        for i in range(40):
            ouverture = prix
            prix = prix + (-3.0 if i % 2 else 0.3)
            bougies.append({"ouverture": ouverture, "haut": max(ouverture,
                            prix) + 0.5, "bas": min(ouverture, prix) - 3.5,
                            "fermeture": prix})
        valeurs = indicateurs.oscillateur_chandeliers(bougies, 5, 2)
        self.assertEqual(len(valeurs["k"]), len(bougies))
        self.assertEqual(len(valeurs["d"]), len(bougies))
        for valeur in valeurs["k"] + valeurs["d"]:
            if valeur is not None:
                self.assertGreaterEqual(valeur, -100.0)
                self.assertLessEqual(valeur, 100.0)
        # les premiers indices n'ont pas assez d'historique : None
        self.assertIsNone(valeurs["k"][3])

    def test_l_oscillateur_monte_quand_les_marteaux_arrivent(self):
        bougies = [{"ouverture": 100.0, "haut": 100.5, "bas": 99.5,
                    "fermeture": 100.0} for _ in range(10)]
        valeurs = indicateurs.oscillateur_chandeliers(bougies, 5, 2)
        avant = valeurs["k"][-1]
        # une chute franche, puis quatre marteaux poses pres du sol :
        # leur fermeture reste plus bas que celle d'il y a 5 bougies,
        # sinon le contexte passerait en hausse et chaque marteau
        # deviendrait un pendu (score -1)
        bougies.append({"ouverture": 95.0, "haut": 95.6, "bas": 89.0,
                        "fermeture": 95.4})
        bougies.extend([{"ouverture": 95.8, "haut": 96.4, "bas": 90.0,
                         "fermeture": 96.2} for _ in range(4)])
        apres = indicateurs.oscillateur_chandeliers(bougies, 5, 2)["k"][-1]
        self.assertGreater(apres, avant)

    def test_l_ivol_reste_entre_0_et_100(self):
        import random
        random.seed(3)
        bougies = []
        prix = 100.0
        for i in range(60):
            ouverture = prix
            prix = max(1.0, prix + random.uniform(-2, 2))
            bougies.append({"ouverture": ouverture, "haut": max(ouverture,
                            prix) + 0.5, "bas": min(ouverture, prix) - 0.5,
                            "fermeture": prix})
        valeur = indicateurs.ivol(bougies)
        self.assertIsNotNone(valeur)
        self.assertGreaterEqual(valeur, 0.0)
        self.assertLessEqual(valeur, 100.0)

    def test_l_ivol_est_bas_en_forte_baisse_et_haut_en_forte_hausse(self):
        baisse = [{"ouverture": 120.0 - i * 1.0, "haut": 121.0 - i * 1.0,
                   "bas": 118.0 - i * 1.0, "fermeture": 119.0 - i * 1.0}
                  for i in range(40)]
        hausse = [{"ouverture": 80.0 + i * 1.0, "haut": 81.0 + i * 1.0,
                   "bas": 79.0 + i * 1.0, "fermeture": 80.5 + i * 1.0}
                  for i in range(40)]
        self.assertLess(indicateurs.ivol(baisse), 30.0)
        self.assertGreater(indicateurs.ivol(hausse), 70.0)

    def test_la_serie_ivol_coindice_avec_le_calcul_ponctuel(self):
        import random
        random.seed(4)
        bougies = []
        prix = 100.0
        for i in range(50):
            ouverture = prix
            prix = max(1.0, prix + random.uniform(-1.5, 1.5))
            bougies.append({"ouverture": ouverture, "haut": max(ouverture,
                            prix) + 0.4, "bas": min(ouverture, prix) - 0.4,
                            "fermeture": prix})
        serie = indicateurs.serie_ivol(bougies)
        self.assertEqual(len(serie), len(bougies))
        self.assertIsNone(serie[10])   # pas assez d'historique pour la MACD
        self.assertAlmostEqual(serie[-1], indicateurs.ivol(bougies),
                               places=6)

    def test_les_calques_incluent_les_indicateurs_maison(self):
        import random
        random.seed(5)
        bougies = []
        prix = 100.0
        for i in range(60):
            ouverture = prix
            prix = max(1.0, prix + random.uniform(-1, 1))
            bougies.append({"ouverture": ouverture, "haut": max(ouverture,
                            prix) + 0.5, "bas": min(ouverture, prix) - 0.5,
                            "fermeture": prix, "volume": 1000})
        calques = indicateurs.calques(bougies, {
            "ivol": {"actif": True}, "reversal": {"actif": True}})
        self.assertIn("ivol", calques["panneaux"])
        self.assertIn("reversal", calques["panneaux"])
        # eteints : absents
        calques = indicateurs.calques(bougies, {
            "ivol": {"actif": False}, "reversal": {"actif": False}})
        self.assertNotIn("ivol", calques["panneaux"])
        self.assertNotIn("reversal", calques["panneaux"])


class TesterVolinePerso(unittest.TestCase):
    """L'indicateur PERSO de vif, pris dans SON fichier
    voline/bourse/voline.py et branche sur le graphique."""

    BOUGIES = bougies_de_fermetures(MONTANTE)

    def test_le_calque_impulsion_coincide_avec_le_fichier_de_vif(self):
        from voline.bourse import voline as perso
        calque = indicateurs.calque_voline(self.BOUGIES,
                                           {"type": "impulsion",
                                            "periode": 5})
        self.assertEqual(calque, perso.impulsion(self.BOUGIES, periode=5))

    def test_le_calque_croisement_passe_courte_et_longue(self):
        from voline.bourse import voline as perso
        calque = indicateurs.calque_voline(
            self.BOUGIES, {"type": "croisement", "periode": 5,
                           "longue": 10})
        self.assertEqual(calque,
                         perso.croisement(self.BOUGIES, courte=5, longue=10))

    def test_un_type_inconnu_retombe_sur_l_impulsion(self):
        calque = indicateurs.calque_voline(self.BOUGIES,
                                           {"type": "nimporte",
                                            "periode": 5})
        self.assertEqual(
            calque, indicateurs.calque_voline(
                self.BOUGIES, {"type": "impulsion", "periode": 5}))

    def test_rien_ne_plante_jamais_meme_sur_des_bougies_etranges(self):
        self.assertEqual(indicateurs.calque_voline([], {"actif": True}), [])
        # des bougies sans fermeture : aucune exception, la force ne
        # voit aucun mouvement -> equilibre parfait (50), comme un
        # marche fige
        bizarres = [{"ouverture": 1, "haut": 2, "bas": 0.5}, None] * 10
        resultat = indicateurs.calque_voline(bizarres, {"type": "force",
                                                        "periode": 3})
        self.assertEqual(len(resultat), 20)
        self.assertTrue(all(v in (None, 50.0) for v in resultat))

    def test_le_calque_voline_arrive_au_graphique_quand_actif(self):
        calques = indicateurs.calques(
            self.BOUGIES, {"voline": {"actif": True,
                                      "type": "impulsion",
                                      "periode": 5}})
        self.assertIn("voline", calques["panneaux"])
        self.assertEqual(len(calques["panneaux"]["voline"]),
                         len(self.BOUGIES))
        calques = indicateurs.calques(
            self.BOUGIES, {"voline": {"actif": False}})
        self.assertNotIn("voline", calques["panneaux"])

    def test_le_reglage_voline_vit_avec_les_autres(self):
        reglages = indicateurs.completer_reglages(
            {"voline": {"actif": True, "type": "force", "periode": 9}})
        self.assertEqual(reglages["voline"],
                         {"actif": True, "type": "force",
                          "periode": 9, "longue": 20})

    def test_met_l_impulsion_a_10_branche_le_type_et_la_periode(self):
        ordre = indicateurs.traduire_ordre_indicateur(
            "met l'impulsion a 10")
        self.assertEqual(ordre["nom"], "voline")
        self.assertEqual(ordre["parametre"], "periode")
        self.assertEqual(ordre["valeur"], 10.0)
        self.assertEqual(ordre["type"], "impulsion")

    def test_active_la_force_branche_le_type_force(self):
        ordre = indicateurs.traduire_ordre_indicateur("active la force")
        self.assertEqual(ordre["nom"], "voline")
        self.assertEqual(ordre["valeur"], True)
        self.assertEqual(ordre["type"], "force")

    def test_met_le_voline_a_12_ne_change_pas_le_type(self):
        ordre = indicateurs.traduire_ordre_indicateur("met le voline a 12")
        self.assertEqual(ordre["nom"], "voline")
        self.assertEqual(ordre["parametre"], "periode")
        self.assertEqual(ordre["valeur"], 12.0)
        self.assertNotIn("type", ordre)

    def test_met_le_voline_longue_a_50(self):
        ordre = indicateurs.traduire_ordre_indicateur(
            "met le voline longue a 50")
        self.assertEqual(ordre["nom"], "voline")
        self.assertEqual(ordre["parametre"], "longue")
        self.assertEqual(ordre["valeur"], 50.0)


if __name__ == "__main__":
    unittest.main()
