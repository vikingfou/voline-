"""Tests du one-clic trading de vif : les boutons Achat / Vente qui
envoient un ordre REEL quand LUI-MEME clique. Tout se passe en
memoire : aucune vraie connexion, aucun vrai ordre. La regle gravee :
c'est la main de vif, jamais celle de VOLINE (rien ne peut appeler ce
module tout seul)."""

import io
import json
import os
import sys
import unittest
import urllib.error
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from voline.bourse import ordres

K = {"api_key": "cle-reel-ecriture", "user_key": "cle-personnelle-reel"}

REPONSE_ORDRE = """{"orderId": "1234567", "orderStatus": "Open",
"instrumentId": 28, "isBuy": true, "amount": 50.0}"""


def _reponse_fausse(texte):
    class Reponse:
        def __enter__(self):
            return io.BytesIO(texte)

        def __exit__(self, *args):
            return False
    return Reponse()


class TesterEnvoiOrdre(unittest.TestCase):
    def test_un_achat_part_en_post_sur_le_reel(self):
        capture = {}

        def fausse_urlopen(demande, timeout=20):
            capture["url"] = demande.full_url
            capture["methode"] = demande.get_method()
            capture["corps"] = json.loads(demande.data.decode("utf-8"))
            capture["entetes"] = dict(demande.header_items())
            return _reponse_fausse(REPONSE_ORDRE.encode("utf-8"))

        with mock.patch.object(ordres.urllib.request, "urlopen",
                               fausse_urlopen):
            reponse = ordres.ouvrir_ordre(K, 28, 50.0, achat=True)
        # Le REEL : l'adresse d'execution SANS /demo/
        self.assertIn("/api/v2/trading/execution/orders", capture["url"])
        self.assertNotIn("/demo/", capture["url"])
        self.assertEqual(capture["methode"], "POST")
        corps = capture["corps"]
        self.assertEqual(corps["action"], "open")
        self.assertEqual(corps["transaction"], "buy")
        self.assertEqual(corps["instrumentId"], 28)
        self.assertEqual(corps["orderType"], "mkt")
        self.assertEqual(corps["amount"], 50.0)
        self.assertEqual(corps["leverage"], 1)
        entetes = {nom.lower(): valeur
                   for nom, valeur in capture["entetes"].items()}
        self.assertIn("x-api-key", entetes)
        self.assertIn("x-user-key", entetes)
        self.assertEqual(reponse["orderId"], "1234567")

    def test_le_levier_choisi_part_dans_le_corps_avec_son_stop(self):
        capture = {}

        def fausse_urlopen(demande, timeout=20):
            capture["corps"] = json.loads(demande.data.decode("utf-8"))
            return _reponse_fausse(REPONSE_ORDRE.encode("utf-8"))

        with mock.patch.object(ordres.urllib.request, "urlopen",
                               fausse_urlopen):
            ordres.ouvrir_ordre(K, 28, 50.0, achat=True, levier=20,
                                prix=25000.0)
        self.assertEqual(capture["corps"]["leverage"], 20)
        # eToro refuse tout levier > 1 sans StopLossRate (erreur 400
        # mot pour mot) : le stop de securite part AVEC l'ordre.
        self.assertEqual(capture["corps"]["stopLossRate"], 20000.0)

    def test_levier_sans_prix_est_refuse_avant_denvoyer(self):
        with mock.patch.object(ordres, "_envoyer") as envoyer:
            with self.assertRaises(ValueError):
                ordres.ouvrir_ordre(K, 28, 50.0, levier=20)
        envoyer.assert_not_called()

    def test_une_vente_emporte_son_stop_au_dessus(self):
        capture = {}

        def fausse_urlopen(demande, timeout=20):
            capture["corps"] = json.loads(demande.data.decode("utf-8"))
            return _reponse_fausse(REPONSE_ORDRE.encode("utf-8"))

        with mock.patch.object(ordres.urllib.request, "urlopen",
                               fausse_urlopen):
            ordres.ouvrir_ordre(K, 28, 50.0, achat=False, prix=25000.0)
        self.assertEqual(capture["corps"]["stopLossRate"], 30000.0)

    def test_prix_stop_auto_dans_le_bon_sens(self):
        self.assertEqual(ordres.prix_stop_auto(25000.0, True), 20000.0)
        self.assertEqual(ordres.prix_stop_auto(25000.0, False), 30000.0)

    def test_par_defaut_pas_de_levier(self):
        capture = {}

        def fausse_urlopen(demande, timeout=20):
            capture["corps"] = json.loads(demande.data.decode("utf-8"))
            return _reponse_fausse(REPONSE_ORDRE.encode("utf-8"))

        with mock.patch.object(ordres.urllib.request, "urlopen",
                               fausse_urlopen):
            ordres.ouvrir_ordre(K, 28, 50.0)
        self.assertEqual(capture["corps"]["leverage"], 1)

    def test_levier_inconnu_refuse_avant_denvoyer(self):
        with mock.patch.object(ordres, "_envoyer") as envoyer:
            with self.assertRaises(ValueError):
                ordres.ouvrir_ordre(K, 28, 50.0, levier=7)
        envoyer.assert_not_called()

    def test_une_vente_dit_sell(self):
        capture = {}

        def fausse_urlopen(demande, timeout=20):
            capture["corps"] = json.loads(demande.data.decode("utf-8"))
            return _reponse_fausse(REPONSE_ORDRE.encode("utf-8"))

        with mock.patch.object(ordres.urllib.request, "urlopen",
                               fausse_urlopen):
            ordres.ouvrir_ordre(K, 28, 50.0, achat=False, prix=25000.0)
        self.assertEqual(capture["corps"]["transaction"], "sell")

    def test_le_montant_du_clavier_est_accepte(self):
        with mock.patch.object(ordres, "_envoyer",
                               return_value=REPONSE_ORDRE) as envoyer:
            ordres.ouvrir_ordre(K, 28, "50,5", achat=True)
        self.assertEqual(envoyer.call_args[0][2]["amount"], 50.5)


class TesterGardesFous(unittest.TestCase):
    def test_montant_trop_petit_est_refuse_avant_denvoyer(self):
        with mock.patch.object(ordres, "_envoyer") as envoyer:
            with self.assertRaises(ValueError):
                ordres.ouvrir_ordre(K, 28, 5.0)
        envoyer.assert_not_called()

    def test_instrument_inconnu_est_refuse_avant_denvoyer(self):
        with mock.patch.object(ordres, "_envoyer") as envoyer:
            with self.assertRaises(ValueError):
                ordres.ouvrir_ordre(K, 0, 50.0)
        envoyer.assert_not_called()

    def test_erreur_403_parle_de_la_permission_ecriture(self):
        def fausse_urlopen(demande, timeout=20):
            raise urllib.error.HTTPError(
                demande.full_url, 403, "Forbidden", {}, io.BytesIO(b"{}"))

        with mock.patch.object(ordres.urllib.request, "urlopen",
                               fausse_urlopen):
            with self.assertRaises(RuntimeError) as attrs:
                ordres.ouvrir_ordre(K, 28, 50.0)
        self.assertIn("Ecriture", str(attrs.exception))

    def test_erreur_400_rapporte_le_detail_etoro(self):
        def fausse_urlopen(demande, timeout=20):
            raise urllib.error.HTTPError(
                demande.full_url, 400, "Bad Request", {},
                io.BytesIO(b'{"detail": "insufficient funds"}'))

        with mock.patch.object(ordres.urllib.request, "urlopen",
                               fausse_urlopen):
            with self.assertRaises(RuntimeError) as attrs:
                ordres.ouvrir_ordre(K, 28, 50.0)
        self.assertIn("insufficient funds", str(attrs.exception))

    def test_erreur_400_sans_detail_montre_le_brut(self):
        # eToro ne suit pas toujours le format attendu : quand il
        # repond autre chose, le texte brut se voit (jamais de 400
        # muet, celui-la nous a deja cache une panne entiere).
        def fausse_urlopen(demande, timeout=20):
            raise urllib.error.HTTPError(
                demande.full_url, 400, "Bad Request", {},
                io.BytesIO(b'{"title": "leverage not allowed"}'))

        with mock.patch.object(ordres.urllib.request, "urlopen",
                               fausse_urlopen):
            with self.assertRaises(RuntimeError) as attrs:
                ordres.ouvrir_ordre(K, 28, 50.0)
        self.assertIn("leverage not allowed", str(attrs.exception))

    def test_reponse_illisible_ne_plante_pas(self):
        with mock.patch.object(ordres, "_envoyer",
                               return_value="pas du json"):
            reponse = ordres.ouvrir_ordre(K, 28, 50.0)
        self.assertIn("brut", reponse)


if __name__ == "__main__":
    unittest.main()
