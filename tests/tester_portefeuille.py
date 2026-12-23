"""Tests du portefeuille virtuel de VOLINE : son argent de papier.
Tout est hors ligne, sans fenetre ni connexion."""

import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from voline.bourse import portefeuille
from voline.bourse.portefeuille import Portefeuille


class TesterPortefeuille(unittest.TestCase):
    def setUp(self):
        self.dossier = tempfile.TemporaryDirectory()
        self.addCleanup(self.dossier.cleanup)
        self.chemin = os.path.join(self.dossier.name, "portefeuille.json")

    def nouveau(self) -> Portefeuille:
        return Portefeuille(self.chemin)

    def test_elle_demarre_avec_mille_euros(self):
        p = self.nouveau()
        self.assertEqual(p.capital, 1000.0)
        self.assertEqual(p.positions, [])
        self.assertEqual(p.historique, [])

    def test_elle_ouvre_une_position(self):
        p = self.nouveau()
        confirmation, raison = p.ouvrir("NSDQ100", 200.0, 100.0, "h1")
        self.assertIsNone(raison)
        self.assertIn("J'ai investi", confirmation)
        self.assertEqual(len(p.positions), 1)
        self.assertAlmostEqual(p.capital, 800.0)
        # les frais sont pris dans le montant investi
        position = p.positions[0]
        self.assertAlmostEqual(position["quantite"],
                               200.0 * (1 - portefeuille.FRAIS) / 100.0)
        self.assertAlmostEqual(p.valeur_totale(100.0), 1000.0 - 200.0
                               + position["quantite"] * 100.0 + 0.0,
                               places=6)

    def test_le_plafond_de_la_moitie_de_sa_fortune(self):
        p = self.nouveau()
        p.ouvrir("NSDQ100", 800.0, 100.0)     # accepted mais plafonne
        self.assertAlmostEqual(p.positions[0]["montant"], 500.0)
        self.assertAlmostEqual(p.capital, 500.0)

    def test_pas_de_cash_pas_de_position(self):
        p = self.nouveau()
        p.capital = 5.0
        confirmation, raison = p.ouvrir("NSDQ100", 200.0, 100.0)
        self.assertIsNone(confirmation)
        self.assertTrue(raison)

    def test_elle_ferme_en_profit(self):
        p = self.nouveau()
        p.ouvrir("NSDQ100", 200.0, 100.0)
        confirmation, profit = p.fermer(0, 110.0, "h2")
        self.assertIn("gagne", confirmation)
        self.assertGreater(profit, 15.0)   # 10 % de 200, moins les frais
        self.assertEqual(p.positions, [])
        self.assertEqual(len(p.historique), 1)
        # son cash est revenu, avec le profit dedans
        self.assertGreater(p.capital, 1000.0)

    def test_elle_ferme_en_perte(self):
        p = self.nouveau()
        p.ouvrir("NSDQ100", 200.0, 100.0)
        confirmation, profit = p.fermer(0, 90.0)
        self.assertIn("perds", confirmation)
        self.assertLess(profit, 0.0)
        self.assertLess(p.capital, 1000.0)

    def test_fermer_tout_sort_de_toutes_les_positions(self):
        p = self.nouveau()
        p.ouvrir("NSDQ100", 100.0, 100.0)
        p.ouvrir("NSDQ100", 100.0, 100.0)
        confirmation, _ = p.fermer_tout(105.0)
        self.assertIsNotNone(confirmation)
        self.assertEqual(p.positions, [])
        self.assertEqual(len(p.historique), 2)

    def test_son_argent_survit_a_la_fermeture_de_la_fenetre(self):
        p = self.nouveau()
        p.ouvrir("NSDQ100", 200.0, 100.0, "h1")
        p2 = self.nouveau()   # recharge depuis le meme fichier
        self.assertEqual(len(p2.positions), 1)
        self.assertAlmostEqual(p2.capital, 800.0)

    def test_un_fichier_abime_ne_plante_pas(self):
        with open(self.chemin, "w") as fichier:
            fichier.write("{pas du json")
        p = self.nouveau()
        self.assertEqual(p.capital, 1000.0)

    def test_son_resume_pour_le_cerveau(self):
        p = self.nouveau()
        p.ouvrir("NSDQ100", 200.0, 100.0)
        texte = p.en_resume(110.0)
        self.assertIn("Ton portefeuille a toi", texte)
        self.assertIn("NSDQ100", texte)
        self.assertIn("+10,0", texte)   # la position gagne
        # sans position, elle le dit (portefeuille neuf, autre fichier)
        p2 = Portefeuille(os.path.join(self.dossier.name, "autre.json"))
        self.assertIn("aucune position", p2.en_resume())


class TesterOrdresTrade(unittest.TestCase):
    def test_achete_avec_montant(self):
        ordre = portefeuille.traduire_ordre_trade("achete 200 euros")
        self.assertEqual(ordre, {"action": "ouvrir", "montant": 200.0})

    def test_achete_avec_virgule_et_euro(self):
        ordre = portefeuille.traduire_ordre_trade("Achète 250,50 €")
        self.assertEqual(ordre, {"action": "ouvrir", "montant": 250.5})

    def test_fermer_sans_montant_est_clair(self):
        for phrase in ("ferme ta position", "vends tout", "sors de la"):
            ordre = portefeuille.traduire_ordre_trade(phrase)
            self.assertEqual(ordre["action"], "fermer", msg=phrase)

    def test_ouvrir_sans_montant_n_est_pas_un_ordre(self):
        # « j'aimerais acheter une maison » doit rester de la conversation
        self.assertIsNone(portefeuille.traduire_ordre_trade(
            "j'aimerais acheter une maison"))
        self.assertIsNone(portefeuille.traduire_ordre_trade(
            "tu peux ouvrir un compte ?"))

    def test_les_phrases_normales_ne_tradent_pas(self):
        for phrase in ("bonjour", "comment ca va", "c'est quoi le RSI",
                       "qu'elle heure il est", ""):
            self.assertIsNone(portefeuille.traduire_ordre_trade(phrase),
                              msg=phrase)


class TesterRecapitalisation(unittest.TestCase):
    """Le coup de pouce de vif : elle repart avec ses 1 000 euros."""

    def setUp(self):
        self.dossier = tempfile.TemporaryDirectory()
        self.addCleanup(self.dossier.cleanup)
        self.chemin = os.path.join(self.dossier.name, "pf.json")

    def test_apres_une_grosse_perte_on_peut_la_recharger(self):
        p = Portefeuille(self.chemin)
        p.ouvrir("NSDQ100", 500.0, 100.0)
        p.fermer(0, 20.0)          # une perte monumentale
        self.assertLess(p.valeur_totale(), 1000.0)
        montant, message = p.recapitaliser()
        self.assertGreater(montant, 0.0)
        self.assertAlmostEqual(p.valeur_totale(), 1000.0, places=2)
        self.assertIn("redonne", message)
        # elle se souvient du coup de pouce
        p2 = Portefeuille(self.chemin)
        self.assertEqual(len(p2.recharges), 1)
        self.assertIn("redonne", p2.en_resume())

    def test_pas_besoin_de_recharger_si_elle_gagne(self):
        p = Portefeuille(self.chemin)
        p.ouvrir("NSDQ100", 500.0, 100.0)
        p.fermer(0, 200.0)         # un beau profit
        montant, message = p.recapitaliser()
        self.assertEqual(montant, 0.0)
        self.assertIn("pas besoin", message)
        self.assertEqual(p.recharges, [])


class TesterRepartition503020(unittest.TestCase):
    """La regle de vif : a chaque gain ferme, 50 % restent dans la
    caisse de trading, 30 % vont dans la poche ETF, 20 % dans la
    poche carte. Les pertes ne touchent jamais les poches."""

    def setUp(self):
        self.dossier = tempfile.TemporaryDirectory()
        self.addCleanup(self.dossier.cleanup)
        self.chemin = os.path.join(self.dossier.name, "pf.json")

    def test_un_gain_se_decoupe_en_trois_poches(self):
        parts = portefeuille.repartir_gain(100.0)
        self.assertAlmostEqual(parts["trading"], 50.0)
        self.assertAlmostEqual(parts["etf"], 30.0)
        self.assertAlmostEqual(parts["carte"], 20.0)

    def test_une_perte_ou_un_gain_nul_ne_se_decoupe_pas(self):
        for gain in (0.0, -40.0, None):
            parts = portefeuille.repartir_gain(gain)
            self.assertEqual(parts, {"trading": 0.0, "etf": 0.0,
                                     "carte": 0.0})

    def test_fermer_un_gain_alimente_les_poches_et_garde_le_reste(self):
        p = Portefeuille(self.chemin)
        p.ouvrir("NSDQ100", 500.0, 100.0)
        message, profit = p.fermer(0, 120.0)
        self.assertGreater(profit, 0.0)
        # 30 % du profit en poche ETF, 20 % en poche carte
        self.assertAlmostEqual(p.poches["etf"], round(profit * 0.3, 2),
                               places=1)
        self.assertAlmostEqual(p.poches["carte"], round(profit * 0.2, 2),
                               places=1)
        # la fortune n'a pas bouge : les poches viennent du cash
        self.assertAlmostEqual(p.valeur_totale(), 1000.0 + profit, places=1)
        self.assertIn("poche", message)
        # le cash disponible pour trader a perdu la part des poches
        # (le cash rendu = mise + profit, moins les poches servies)
        self.assertAlmostEqual(p.capital, 1000.0 + profit
                               - p.poches["etf"] - p.poches["carte"],
                               places=1)

    def test_une_perte_ne_pioche_pas_dans_les_poches(self):
        p = Portefeuille(self.chemin)
        p.poches = {"etf": 30.0, "carte": 20.0}
        p.ouvrir("NSDQ100", 500.0, 100.0)
        p.fermer(0, 80.0)          # une vraie perte
        self.assertAlmostEqual(p.poches["etf"], 30.0)
        self.assertAlmostEqual(p.poches["carte"], 20.0)

    def test_les_poches_survivent_a_une_reouverture(self):
        p = Portefeuille(self.chemin)
        p.poches = {"etf": 33.0, "carte": 11.0}
        p._sauver()
        p2 = Portefeuille(self.chemin)
        self.assertAlmostEqual(p2.poches["etf"], 33.0)
        self.assertAlmostEqual(p2.poches["carte"], 11.0)

    def test_investir_sa_poche_etf(self):
        p = Portefeuille(self.chemin)
        refus, raison = p.investir_etf("SPY", 500.0)
        self.assertIsNone(refus)       # poche vide : refuse
        self.assertIn("vide", raison)
        p.poches = {"etf": 60.0, "carte": 0.0}
        message, erreur = p.investir_etf("SPY", 500.0)
        self.assertIsNotNone(message)
        self.assertIn("epargne longue", message)
        self.assertAlmostEqual(p.poches["etf"], 0.0)
        self.assertEqual(len(p.positions), 1)
        self.assertTrue(p.positions[0].get("etf"))

    def test_le_vends_tout_epargne_son_etf(self):
        p = Portefeuille(self.chemin)
        p.ouvrir("NSDQ100", 100.0, 100.0)
        p.positions.append({"symbole": "SPY", "montant": 50.0,
                            "prix_entree": 500.0, "quantite": 0.1,
                            "etf": True})
        message, _ = p.fermer_tout(100.0)
        self.assertEqual(len(p.positions), 1)   # l'ETF reste
        self.assertIn("epargne", message)
        # mais une fermeture explicite peut y toucher
        confirmation, _ = p.fermer(0, 500.0)
        self.assertIsNotNone(confirmation)
        self.assertEqual(p.positions, [])

    def test_depenser_sa_poche_carte(self):
        p = Portefeuille(self.chemin)
        p.ouvrir("NSDQ100", 500.0, 100.0)
        _, profit = p.fermer(0, 120.0)   # sa poche carte se remplit
        avant = p.valeur_totale()
        refus, raison = p.depenser_carte(profit)   # trop gros : refuse
        self.assertIsNone(refus)
        self.assertIn("ne contient que", raison)
        message, reste = p.depenser_carte(7.5, "une pizza")
        attendu = f"{reste:,.2f}".replace(",", " ").replace(".", ",")
        self.assertIn(attendu, message)
        # l'argent depense a vraiment quitte la fortune
        self.assertAlmostEqual(p.valeur_totale(), avant - 7.5, places=1)

    def test_le_resume_parle_de_la_regle(self):
        p = Portefeuille(self.chemin)
        self.assertNotIn("50/30/20", p.en_resume())
        p.poches = {"etf": 30.0, "carte": 20.0}
        resume = p.en_resume()
        self.assertIn("50/30/20", resume)
        self.assertIn("poche ETF", resume)
        self.assertIn("poche carte", resume)


if __name__ == "__main__":
    unittest.main()
