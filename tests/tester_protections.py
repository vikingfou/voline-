"""Tests des gardes-fous eToro : comprendre les phrases, lire les
positions DEMO, envoyer un reglement de Stop Loss / Take Profit.
Tout se passe en memoire : aucune vraie connexion, et JAMAIS le
compte reel (le module ne connait que /demo/)."""

import io
import json
import os
import sys
import unittest
import urllib.error
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from voline.bourse import protections

K = {"api_key": "cle-publique", "user_key": "cle-personnelle"}

PORTEFEUILLE_DEMO = """{"clientPortfolio": {"positions": [
  {"positionID": 2150896073, "instrumentID": 2002, "isBuy": true,
   "openRate": 20250.5, "amount": 100, "initialAmountInDollars": 100,
   "stopLossRate": 20000.0, "takeProfitRate": 0,
   "isNoStopLoss": false, "isNoTakeProfit": true,
   "isTslEnabled": false, "openDateTime": "2026-12-22T14:00:00Z"},
  {"positionID": 2150899999, "instrumentID": 1001, "isBuy": false,
   "openRate": 255.4, "amount": 50, "initialAmountInDollars": 50,
   "stopLossRate": 0.0001, "takeProfitRate": 270.0,
   "isNoStopLoss": false, "isNoTakeProfit": false,
   "isTslEnabled": true, "openDateTime": "2026-12-22T16:30:00Z"}
], "credit": 280.35}}"""

REPATCH_202 = """{"operationId": "a1b2c3d4-e5f6-7890-abcd-ef1234567890",
 "positionId": 2150896073,
 "referenceId": "3fa85f64-5717-4562-b3fc-2c963f66afa6"}"""


class TesterOreille(unittest.TestCase):
    def test_mets_le_stop_a(self):
        ordre = protections.traduire_ordre_protection(
            "mets le stop a 27500")
        self.assertEqual(ordre["cible"], "stop")
        self.assertEqual(ordre["stop"]["valeur"], 27500.0)
        self.assertFalse(ordre["stop"]["pourcent"])
        self.assertIsNone(ordre["profit"])
        self.assertFalse(ordre["suiveur"])
        self.assertFalse(ordre["supprimer"])

    def test_take_profit_et_objectif(self):
        for phrase in ("take profit a 29000", "mets le tp a 29000",
                       "objectif a 29000"):
            ordre = protections.traduire_ordre_protection(phrase)
            self.assertEqual(ordre["cible"], "profit", phrase)
            self.assertEqual(ordre["profit"]["valeur"], 29000.0)

    def test_les_deux_protections_ensemble(self):
        ordre = protections.traduire_ordre_protection(
            "mets le stop a 27000 et le take profit a 29000")
        self.assertEqual(ordre["cible"], "les deux")
        self.assertEqual(ordre["stop"]["valeur"], 27000.0)
        self.assertEqual(ordre["profit"]["valeur"], 29000.0)

    def test_chaque_protection_a_sa_propre_valeur(self):
        # la phrase de vif : pourcentages ET valeurs differentes
        ordre = protections.traduire_ordre_protection(
            "modifie mon stop loss a 10% et mon take profit a 2%")
        self.assertEqual(ordre["cible"], "les deux")
        self.assertEqual(ordre["stop"]["valeur"], 10.0)
        self.assertTrue(ordre["stop"]["pourcent"])
        self.assertEqual(ordre["profit"]["valeur"], 2.0)
        self.assertTrue(ordre["profit"]["pourcent"])

    def test_stop_suiveur(self):
        ordre = protections.traduire_ordre_protection(
            "mets un stop suiveur a 27000")
        self.assertTrue(ordre["suiveur"])
        self.assertEqual(ordre["stop"]["valeur"], 27000.0)

    def test_retirer_une_protection(self):
        ordre = protections.traduire_ordre_protection("retire le stop")
        self.assertTrue(ordre["supprimer"])
        self.assertIsNone(ordre["stop"]["valeur"])
        self.assertEqual(ordre["cible"], "stop")

    def test_les_decimales_francaises(self):
        ordre = protections.traduire_ordre_protection(
            "mets le stop a 27 783,5")
        self.assertEqual(ordre["stop"]["valeur"], 27783.5)

    def test_les_phrases_qui_ne_sont_pas_des_protections(self):
        for phrase in ("", "salut vif", "mets le rsi a 21",
                       "achete 200 euros", "ferme ta position"):
            self.assertIsNone(
                protections.traduire_ordre_protection(phrase), phrase)


class TesterConversionPourcent(unittest.TestCase):
    """Un pourcentage se convertit depuis le prix d'entree, dans le
    bon sens selon le sens de la position."""

    def test_stop_de_10_pourcent_sur_un_achat(self):
        info = {"valeur": 10.0, "pourcent": True}
        self.assertAlmostEqual(protections.convertir_protection(
            info, "achat", 100.0, True), 90.0)

    def test_stop_de_10_pourcent_sur_une_vente(self):
        info = {"valeur": 10.0, "pourcent": True}
        self.assertAlmostEqual(protections.convertir_protection(
            info, "vente", 100.0, True), 110.0)

    def test_objectif_de_2_pourcent_sur_une_vente(self):
        info = {"valeur": 2.0, "pourcent": True}
        self.assertAlmostEqual(protections.convertir_protection(
            info, "vente", 27744.9, False), 27744.9 * 0.98)

    def test_objectif_de_2_pourcent_sur_un_achat(self):
        info = {"valeur": 2.0, "pourcent": True}
        self.assertAlmostEqual(protections.convertir_protection(
            info, "achat", 100.0, False), 102.0)

    def test_un_prix_brut_passe_tel_que(self):
        info = {"valeur": 28600.0, "pourcent": False}
        self.assertEqual(protections.convertir_protection(
            info, "vente", 27744.9, True), 28600.0)

    def test_rien_a_convertir(self):
        self.assertIsNone(protections.convertir_protection(
            None, "achat", 100.0, True))
        self.assertIsNone(protections.convertir_protection(
            {"valeur": None, "pourcent": False}, "achat", 100.0, True))


class TesterLecturePositions(unittest.TestCase):
    def test_les_positions_sont_lues_et_nettoyees(self):
        with mock.patch.object(protections.etoro, "_demander",
                               return_value=PORTEFEUILLE_DEMO):
            positions = protections.positions_ouvertes(K)
        self.assertEqual(len(positions), 2)
        premiere = positions[0]
        self.assertEqual(premiere["id"], 2150896073)
        self.assertEqual(premiere["instrument"], 2002)
        self.assertEqual(premiere["sens"], "achat")
        self.assertEqual(premiere["entree"], 20250.5)
        self.assertEqual(premiere["stop"], 20000.0)
        self.assertIsNone(premiere["profit"])   # isNoTakeProfit
        self.assertFalse(premiere["suiveur"])
        seconde = positions[1]
        self.assertEqual(seconde["sens"], "vente")
        self.assertIsNone(seconde["stop"])      # 0.0001 = pas de stop
        self.assertEqual(seconde["profit"], 270.0)
        self.assertTrue(seconde["suiveur"])

    def test_une_reponse_illisible_est_un_message_francais(self):
        with mock.patch.object(protections.etoro, "_demander",
                               return_value="pas du json"):
            with self.assertRaises(RuntimeError) as contexte:
                protections.positions_ouvertes(K)
        self.assertIn("illisible", str(contexte.exception))


class TesterChoisir(unittest.TestCase):
    def setUp(self):
        with mock.patch.object(protections.etoro, "_demander",
                               return_value=PORTEFEUILLE_DEMO):
            self.positions = protections.positions_ouvertes(K)

    def test_on_cite_l_instrument(self):
        position = protections.choisir_position(self.positions, 1001)
        self.assertEqual(position["id"], 2150899999)

    def test_un_instrument_inconnu_ne_choisit_rien(self):
        self.assertIsNone(protections.choisir_position(self.positions, 42))

    def test_une_seule_position_se_choisit_toute_seule(self):
        position = protections.choisir_position(self.positions[:1])
        self.assertEqual(position["id"], 2150896073)

    def test_plusieurs_sans_precision_ne_choisissent_pas(self):
        self.assertIsNone(protections.choisir_position(self.positions))

    def test_rien_d_ouvert(self):
        self.assertIsNone(protections.choisir_position([]))


class _ReponseFausse(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False


class TesterEnvoi(unittest.TestCase):
    def test_le_reglement_part_en_patch_sur_demo(self):
        capture = {}

        def fausse_urlopen(demande, timeout=20):
            capture["url"] = demande.full_url
            capture["methode"] = demande.get_method()
            capture["corps"] = json.loads(demande.data.decode("utf-8"))
            capture["entetes"] = dict(demande.header_items())
            return _ReponseFausse(REPATCH_202.encode("utf-8"))

        with mock.patch.object(protections.urllib.request, "urlopen",
                               fausse_urlopen):
            reponse = protections.modifier_protections(
                K, 2150896073, stop=27000.0, suiveur=True)
        self.assertIn("/api/v2/trading/demo/positions/2150896073",
                      capture["url"])
        self.assertNotIn("/trading/positions/", capture["url"])
        self.assertEqual(capture["methode"], "PATCH")
        self.assertEqual(capture["corps"]["stopLossRate"], 27000.0)
        self.assertEqual(capture["corps"]["stopLossType"], "trailing")
        self.assertNotIn("takeProfitRate", capture["corps"])
        entetes = {nom.lower(): valeur
                   for nom, valeur in capture["entetes"].items()}
        self.assertIn("x-api-key", entetes)
        self.assertIn("x-user-key", entetes)
        self.assertEqual(reponse["positionId"], 2150896073)

    def test_l_objectif_part_dans_le_corps(self):
        capture = {}

        def fausse_urlopen(demande, timeout=20):
            capture["corps"] = json.loads(demande.data.decode("utf-8"))
            return _ReponseFausse(REPATCH_202.encode("utf-8"))

        with mock.patch.object(protections.urllib.request, "urlopen",
                               fausse_urlopen):
            protections.modifier_protections(K, 1, profit=29000.0)
        self.assertEqual(capture["corps"]["takeProfitRate"], 29000.0)
        self.assertNotIn("stopLossRate", capture["corps"])

    def test_retirer_une_protection_envoie_clear(self):
        capture = {}

        def fausse_urlopen(demande, timeout=20):
            capture["corps"] = json.loads(demande.data.decode("utf-8"))
            return _ReponseFausse(REPATCH_202.encode("utf-8"))

        with mock.patch.object(protections.urllib.request, "urlopen",
                               fausse_urlopen):
            protections.modifier_protections(K, 1, clear_stop=True)
        self.assertTrue(capture["corps"]["clearStopLoss"])

    def test_rien_a_regler_est_refuse(self):
        with self.assertRaises(ValueError):
            protections.modifier_protections(K, 1)

    def test_une_erreur_400_se_raconte_en_francais(self):
        def fausse_urlopen(demande, timeout=20):
            raise urllib.error.HTTPError(
                demande.full_url, 400, "Bad Request", {},
                io.BytesIO(b'{"detail": "stop loss above market"}'))

        with mock.patch.object(protections.urllib.request, "urlopen",
                               fausse_urlopen):
            with self.assertRaises(RuntimeError) as contexte:
                protections.modifier_protections(K, 1, stop=99999.0)
        self.assertIn("refuse", str(contexte.exception))
        self.assertIn("stop loss above market", str(contexte.exception))


if __name__ == "__main__":
    unittest.main()
