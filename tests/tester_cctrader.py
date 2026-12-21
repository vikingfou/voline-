"""Tests du robinet cTrader : les pieces pures, sans connexion."""

import os
import sys
import unittest
from types import SimpleNamespace

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from voline.bourse import cctrader

CONFIG_AVEC_CLES = {"ctrader_client_id": "id123",
                    "ctrader_client_secret": "secret456"}


class TesterCctrader(unittest.TestCase):
    def test_pas_configure_sans_cles(self):
        self.assertFalse(cctrader.est_configure({}))
        self.assertFalse(cctrader.est_configure({"ctrader_client_id": "x"}))
        self.assertTrue(cctrader.est_configure(CONFIG_AVEC_CLES))

    def test_les_cles_prennent_des_defauts(self):
        k = cctrader.cles({})
        self.assertEqual(k["redirect_uri"], "http://localhost:8899")
        self.assertEqual(k["compte"], "demo")

    def test_l_url_d_autorisation_contient_les_cles(self):
        url = cctrader.url_autorisation(CONFIG_AVEC_CLES)
        self.assertIn("client_id=id123", url)
        self.assertIn("redirect_uri=http%3A%2F%2Flocalhost%3A8899", url)
        self.assertIn("scope=trading", url)

    def test_les_periodes_couvrant_les_quatre_timeframes(self):
        for nom in ("15m", "1h", "4h", "1J"):
            self.assertIn(nom, cctrader.PERIODES)
        # bonus cTrader : le 4h est natif
        self.assertEqual(cctrader.PERIODES["4h"][0], "H4")

    def test_trouver_le_symbole_exact(self):
        symbols = [SimpleNamespace(symbolId=7, symbolName="NAS100"),
                   SimpleNamespace(symbolId=9, symbolName="US500")]
        self.assertEqual(cctrader.trouver_symbole(symbols, "NAS100"), 7)
        self.assertEqual(cctrader.trouver_symbole(symbols, "nas100"), 7)

    def test_trouver_le_symbole_par_alias_yahoo(self):
        symbols = [SimpleNamespace(symbolId=7, symbolName="NAS100")]
        self.assertEqual(cctrader.trouver_symbole(symbols, "^NDX"), 7)

    def test_symbole_inconnu_rend_none(self):
        symbols = [SimpleNamespace(symbolId=7, symbolName="NAS100")]
        self.assertIsNone(cctrader.trouver_symbole(symbols, "ZZZZZ"))
        self.assertIsNone(cctrader.trouver_symbole(symbols, ""))

    def test_une_trendbar_devient_une_bougie(self):
        bar = SimpleNamespace(low=12345678, deltaOpen=150,
                              deltaClose=300, deltaHigh=500,
                              utcTimestampInMinutes=1700000000 // 60)
        bougie = cctrader.depuis_trendbar(bar)
        self.assertAlmostEqual(bougie["bas"], 123.45678)
        self.assertAlmostEqual(bougie["ouverture"], 123.45678 + 0.0015)
        self.assertAlmostEqual(bougie["haut"], 123.45678 + 0.005)
        self.assertAlmostEqual(bougie["fermeture"], 123.45678 + 0.003)
        self.assertIn("heure", bougie)

    def test_sans_cles_le_robinet_explique(self):
        with self.assertRaises(RuntimeError) as attrape:
            cctrader.telecharger_chandeliers("NAS100", "1h", {})
        self.assertIn("config.json", str(attrape.exception))


if __name__ == "__main__":
    unittest.main()
