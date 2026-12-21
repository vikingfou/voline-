"""Tests du robinet eToro : les pieces pures, sans connexion."""

import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from voline.bourse import etoro

CONFIG_AVEC_CLES = {"etoro_api_key": "cle-publique",
                    "etoro_user_key": "cle-personnelle"}

RECHERCHE = """{"items": [
  {"instrumentId": 2002, "internalSymbolFull": "nsdq100",
   "symbolFull": "NSDQ100"},
  {"instrumentId": 1001, "internalSymbolFull": "AAPL"}
]}"""

CHANDELIERS = """{"interval": "FifteenMinutes", "candles": [{
  "instrumentId": 2002,
  "candles": [
    {"instrumentID": 2002, "fromDate": "2026-03-05T10:34:00Z",
     "open": 1.70227, "high": 1.70277, "low": 1.70221,
     "close": 1.70253, "volume": 0},
    {"instrumentID": 2002, "fromDate": "2026-03-05T10:35:00Z",
     "open": 1.70252, "high": 1.70276, "low": 1.70244,
     "close": 1.70276, "volume": 0}
  ],
  "rangeOpen": 1.70227, "rangeClose": 1.70276
}]}"""


class TesterEtoro(unittest.TestCase):
    def test_pas_configure_sans_cles(self):
        self.assertFalse(etoro.est_configure({}))
        self.assertFalse(etoro.est_configure({"etoro_api_key": "x"}))
        self.assertTrue(etoro.est_configure(CONFIG_AVEC_CLES))

    def test_les_intervalles_couvrant_les_huit_timeframes(self):
        for nom in ("1m", "5m", "10m", "15m", "1h", "4h", "1J", "1S"):
            self.assertIn(nom, etoro.INTERVALES)
        self.assertEqual(etoro.INTERVALES["1m"], "OneMinute")
        self.assertEqual(etoro.INTERVALES["5m"], "FiveMinutes")
        self.assertEqual(etoro.INTERVALES["10m"], "TenMinutes")
        self.assertEqual(etoro.INTERVALES["4h"], "FourHours")
        self.assertEqual(etoro.INTERVALES["1J"], "OneDay")
        self.assertEqual(etoro.INTERVALES["1S"], "OneWeek")

    def test_trouver_l_identifiant_dans_la_recherche(self):
        self.assertEqual(
            etoro._identifiant_dans(RECHERCHE, "NSDQ100"), 2002)
        self.assertEqual(etoro._identifiant_dans(RECHERCHE, "nsdq100"),
                         2002)
        self.assertIsNone(etoro._identifiant_dans(RECHERCHE, "ZZZZ"))
        self.assertIsNone(etoro._identifiant_dans("pas du json", "AAPL"))

    def test_les_bougies_sont_lues(self):
        bougies = etoro.lire_bougies(CHANDELIERS)
        self.assertEqual(len(bougies), 2)
        self.assertAlmostEqual(bougies[0]["ouverture"], 1.70227)
        self.assertAlmostEqual(bougies[0]["haut"], 1.70277)
        self.assertAlmostEqual(bougies[0]["bas"], 1.70221)
        self.assertAlmostEqual(bougies[0]["fermeture"], 1.70253)
        self.assertIn("heure", bougies[0])

    def test_le_volume_est_garde_quand_etoro_le_donne(self):
        texte = CHANDELIERS.replace('"volume": 0}', '"volume": 12345}')
        bougies = etoro.lire_bougies(texte)
        self.assertAlmostEqual(bougies[0]["volume"], 12345.0)

    def test_volume_absent_vaut_zero_sans_planter(self):
        texte = CHANDELIERS.replace(', "volume": 0}', '}')
        bougies = etoro.lire_bougies(texte)
        self.assertAlmostEqual(bougies[0]["volume"], 0.0)

    def test_reponse_vide_rend_liste_vide(self):
        self.assertEqual(etoro.lire_bougies("{}"), [])
        self.assertEqual(etoro.lire_bougies('{"candles": []}'), [])

    def test_on_demande_assez_de_bougies_pour_naviguer(self):
        """500 bougies chargees : vif peut faire defiler l'historique
        au glisser sans devoir dezoomer d'abord (limite eToro : 1000)."""
        self.assertEqual(etoro.NB_BOUGIES, 500)
        self.assertEqual(etoro.lire_bougies("pas du json"), [])

    def test_sans_cles_le_robinet_explique(self):
        with self.assertRaises(RuntimeError) as attrape:
            etoro.telecharger_chandeliers("NSDQ100", "15m", {})
        self.assertIn("config.json", str(attrape.exception))


if __name__ == "__main__":
    unittest.main()
