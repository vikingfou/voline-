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

    def test_une_vente_dit_sellshort(self):
        # Erreur 400 d'eToro mot pour mot : « Sell and buyToCover
        # transactions are not supported » a l'ouverture, la vente
        # a decouvert se dit « sellShort ».
        capture = {}

        def fausse_urlopen(demande, timeout=20):
            capture["corps"] = json.loads(demande.data.decode("utf-8"))
            return _reponse_fausse(REPONSE_ORDRE.encode("utf-8"))

        with mock.patch.object(ordres.urllib.request, "urlopen",
                               fausse_urlopen):
            ordres.ouvrir_ordre(K, 28, 50.0, achat=False, prix=25000.0)
        self.assertEqual(capture["corps"]["transaction"], "sellShort")

    def test_achat_simple_x1_sans_protection_part_nu(self):
        # Ni levier ni vente ni stop demande : aucun StopLossRate ne
        # part (vif garde la main sur ses protections).
        capture = {}

        def fausse_urlopen(demande, timeout=20):
            capture["corps"] = json.loads(demande.data.decode("utf-8"))
            return _reponse_fausse(REPONSE_ORDRE.encode("utf-8"))

        with mock.patch.object(ordres.urllib.request, "urlopen",
                               fausse_urlopen):
            ordres.ouvrir_ordre(K, 28, 1000.0, achat=True, prix=25000.0)
        self.assertNotIn("stopLossRate", capture["corps"])
        self.assertNotIn("takeProfitRate", capture["corps"])

    def test_protections_en_prix_tape_par_vif_sur_un_achat(self):
        # Les pourcentages n'ont pas passe chez eToro : vif tape le
        # PRIX exact du stop et de l'objectif, envoye tel quel.
        capture = {}

        def fausse_urlopen(demande, timeout=20):
            capture["corps"] = json.loads(demande.data.decode("utf-8"))
            return _reponse_fausse(REPONSE_ORDRE.encode("utf-8"))

        with mock.patch.object(ordres.urllib.request, "urlopen",
                               fausse_urlopen):
            ordres.ouvrir_ordre(K, 28, 50.0, achat=True, prix=25000.0,
                                stop=23750.0, objectif=25500.0)
        self.assertEqual(capture["corps"]["stopLossRate"], 23750.0)
        self.assertEqual(capture["corps"]["takeProfitRate"], 25500.0)

    def test_protections_en_prix_sur_une_vente(self):
        # En vente a decouvert, les prix se retournent : le stop monte
        # (26250), l'objectif descend (24500) — envoyes tels quels.
        capture = {}

        def fausse_urlopen(demande, timeout=20):
            capture["corps"] = json.loads(demande.data.decode("utf-8"))
            return _reponse_fausse(REPONSE_ORDRE.encode("utf-8"))

        with mock.patch.object(ordres.urllib.request, "urlopen",
                               fausse_urlopen):
            ordres.ouvrir_ordre(K, 28, 50.0, achat=False, prix=25000.0,
                                stop=26250.0, objectif=24500.0)
        self.assertEqual(capture["corps"]["stopLossRate"], 26250.0)
        self.assertEqual(capture["corps"]["takeProfitRate"], 24500.0)

    def test_stop_du_mauvais_cote_refuse_avant_denvoyer(self):
        # Un stop au-dessus du cours sur un achat ne protege rien :
        # on le refuse chez nous, avec le prix dit en francais.
        with mock.patch.object(ordres, "_envoyer") as envoyer:
            with self.assertRaises(ValueError) as contexte:
                ordres.ouvrir_ordre(K, 28, 50.0, achat=True, prix=25000.0,
                                    stop=26000.0)
            self.assertIn("au-dessus", str(contexte.exception))
            self.assertIn("25 000,00", str(contexte.exception))
        envoyer.assert_not_called()

    def test_objectif_du_mauvais_cote_refuse_avant_denvoyer(self):
        with mock.patch.object(ordres, "_envoyer") as envoyer:
            with self.assertRaises(ValueError) as contexte:
                ordres.ouvrir_ordre(K, 28, 50.0, achat=False, prix=25000.0,
                                    objectif=26000.0)
            self.assertIn("au-dessous", str(contexte.exception))
        envoyer.assert_not_called()

    def test_stop_negatif_refuse(self):
        with mock.patch.object(ordres, "_envoyer") as envoyer:
            with self.assertRaises(ValueError):
                ordres.ouvrir_ordre(K, 28, 50.0, achat=True, prix=25000.0,
                                    stop=-5.0)
        envoyer.assert_not_called()

    def test_stop_tape_sans_prix_part_tel_quel(self):
        # Pas de graphique ouvert : pas de verif de cote possible, mais
        # le prix tape par vif part quand meme (eToro validera).
        capture = {}

        def fausse_urlopen(demande, timeout=20):
            capture["corps"] = json.loads(demande.data.decode("utf-8"))
            return _reponse_fausse(REPONSE_ORDRE.encode("utf-8"))

        with mock.patch.object(ordres.urllib.request, "urlopen",
                               fausse_urlopen):
            ordres.ouvrir_ordre(K, 28, 50.0, achat=True, stop=23750.0)
        self.assertEqual(capture["corps"]["stopLossRate"], 23750.0)

    def test_le_montant_du_clavier_est_accepte(self):
        with mock.patch.object(ordres, "_envoyer",
                               return_value=REPONSE_ORDRE) as envoyer:
            ordres.ouvrir_ordre(K, 28, "50,5", achat=True)
        self.assertEqual(envoyer.call_args[0][2]["amount"], 50.5)


class TesterSuiviOrdre(unittest.TestCase):
    """Fini les ordres evanouis : on peut demander a eToro ce que
    devient un ordre, par son numero."""

    def test_la_bonne_adresse_est_interrogee(self):
        with mock.patch.object(ordres.etoro, "_demander",
                               return_value=REPONSE_ORDRE) as demande:
            etat = ordres.interroger_ordre(K, 1674641064)
        chemin = demande.call_args[0][0]
        self.assertIn("/api/v1/trading/info/real/orders/1674641064",
                      chemin)
        self.assertNotIn("demo", chemin)
        self.assertEqual(etat["orderId"], "1234567")

    def test_reponse_illisible_ne_plante_pas(self):
        with mock.patch.object(ordres.etoro, "_demander",
                               return_value="pas du json"):
            etat = ordres.interroger_ordre(K, 42)
        self.assertIn("brut", etat)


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


class TesterFermeture(unittest.TestCase):
    """La petite croix : fermer une position d'un clic, SA main
    (jamais appelee par le cerveau)."""

    def test_la_fermeture_part_sur_la_bonne_adresse(self):
        capture = {}

        def fausse_urlopen(demande, timeout=20):
            capture["url"] = demande.full_url
            capture["corps"] = demande.data.decode("utf-8")
            return _reponse_fausse(b"{}")

        with mock.patch.object(ordres.urllib.request, "urlopen",
                               fausse_urlopen):
            reponse = ordres.fermer_position(K, 1621284697, 28)
        # On ferme par IDENTIFIANT de position (doc officielle), sur
        # le REEL : jamais de /demo/ dans le chemin.
        self.assertIn("/api/v1/trading/execution/market-close-orders/"
                      "positions/1621284697", capture["url"])
        self.assertNotIn("demo", capture["url"])
        # eToro EXIGE l'InstrumentId dans le corps (erreur 400 mot pour
        # mot : "The instrument id does not exist" sans lui), et
        # UnitsToDeduct = null = toute la position.
        corps = json.loads(capture["corps"])
        self.assertEqual(corps["InstrumentId"], 28)
        self.assertIsNone(corps["UnitsToDeduct"])
        self.assertEqual(reponse, {})

    def test_fermeture_illisible_ne_plante_pas(self):
        def fausse_urlopen(demande, timeout=20):
            return _reponse_fausse(b"pas du json")

        with mock.patch.object(ordres.urllib.request, "urlopen",
                               fausse_urlopen):
            reponse = ordres.fermer_position(K, 42, 28)
        self.assertIn("brut", reponse)

    def test_fermeture_403_parle_de_la_permission_ecriture(self):
        def fausse_urlopen(demande, timeout=20):
            raise urllib.error.HTTPError(
                demande.full_url, 403, "Forbidden", {}, io.BytesIO(b"{}"))

        with mock.patch.object(ordres.urllib.request, "urlopen",
                               fausse_urlopen):
            with self.assertRaises(RuntimeError) as attrs:
                ordres.fermer_position(K, 42, 28)
        self.assertIn("Ecriture", str(attrs.exception))

    def test_fermeture_400_rapporte_la_raison(self):
        def fausse_urlopen(demande, timeout=20):
            raise urllib.error.HTTPError(
                demande.full_url, 400, "Bad Request", {},
                io.BytesIO(b'{"detail": "position already closed"}'))

        with mock.patch.object(ordres.urllib.request, "urlopen",
                               fausse_urlopen):
            with self.assertRaises(RuntimeError) as attrs:
                ordres.fermer_position(K, 42, 28)
        self.assertIn("position already closed", str(attrs.exception))


if __name__ == "__main__":
    unittest.main()
