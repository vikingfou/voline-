"""Tests du compte REEL de vif dans Stella : lire son solde et ses
positions en lecture seule, traduire les identifiants en jolis noms.
Tout se passe en memoire : aucune vraie connexion, et le module ne
sait STRICTEMENT rien faire d'autre que regarder (jamais d'ordre,
jamais de modification, jamais un centime qui bouge)."""

import json
import os
import sys
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from voline.bourse import compte

K = {"api_key": "cle-reel-lecture", "user_key": "cle-personnelle-reel"}

PORTEFEUILLE_REEL = """{"clientPortfolio": {"positions": [
  {"positionID": 987654321, "instrumentID": 28, "isBuy": true,
   "openRate": 25850.3, "amount": 200, "initialAmountInDollars": 200,
   "currentRate": 25900.1, "netProfit": 12.4,
   "stopLossRate": 24000.0, "takeProfitRate": 0,
   "isNoStopLoss": false, "isNoTakeProfit": true,
   "isTslEnabled": false, "openDateTime": "2026-12-22T21:30:00Z"},
  {"positionID": 987654322, "instrumentID": 1001, "isBuy": false,
   "openRate": 255.4, "amount": 120, "initialAmountInDollars": 120,
   "currentRate": 254.9, "netProfit": -3.1,
   "stopLossRate": 0.0001, "takeProfitRate": 240.0,
   "isNoStopLoss": false, "isNoTakeProfit": false,
   "isTslEnabled": true, "openDateTime": "2026-12-22T22:10:00Z"}
], "credit": 734.55}, "mirrors": [{"mirrorID": 777}]}"""

NOMS_REEL = """{"instrumentDisplayDatas": [
  {"instrumentID": 28, "instrumentDisplayName": "NASDAQ 100",
   "symbolFull": "NSDQ100"},
  {"instrumentID": 1001, "instrumentDisplayName": "Apple",
   "symbolFull": "AAPL"}
]}"""


def _reponse(texte):
    return mock.patch.object(compte.etoro, "_demander", return_value=texte)


class TesterCles(unittest.TestCase):
    def test_cles_reel_separees_de_la_demo(self):
        config = {"etoro_api_key": "demo", "etoro_user_key": "demo",
                  "etoro_api_key_reel": "reel",
                  "etoro_user_key_reel": "reel-user"}
        k = compte.cles_reel(config)
        self.assertEqual(k, {"api_key": "reel", "user_key": "reel-user"})

    def test_cles_absentes_sans_plantoir(self):
        k = compte.cles_reel({})
        self.assertEqual(k, {"api_key": "", "user_key": ""})
        self.assertFalse(compte.est_configure({}))

    def test_est_configure(self):
        self.assertTrue(compte.est_configure(
            {"etoro_api_key_reel": "a", "etoro_user_key_reel": "b"}))
        self.assertFalse(compte.est_configure(
            {"etoro_api_key_reel": "a"}))   # une cle toute seule ne suffit pas


class TesterLectureCompte(unittest.TestCase):
    def test_le_compte_est_lu_au_propre(self):
        with _reponse(PORTEFEUILLE_REEL):
            compte_lu = compte.lire_compte(K)
        self.assertEqual(compte_lu["cash"], 734.55)
        self.assertEqual(compte_lu["miroirs"], 1)
        self.assertEqual(len(compte_lu["positions"]), 2)
        premiere, deuxieme = compte_lu["positions"]
        self.assertEqual(premiere["instrument"], 28)
        self.assertEqual(premiere["sens"], "achat")
        self.assertEqual(premiere["entree"], 25850.3)
        self.assertEqual(premiere["montant"], 200.0)
        self.assertEqual(premiere["stop"], 24000.0)
        self.assertIsNone(premiere["profit"])   # isNoTakeProfit
        self.assertEqual(deuxieme["sens"], "vente")
        self.assertIsNone(deuxieme["stop"])     # sentinelle 0.0001
        self.assertEqual(deuxieme["profit"], 240.0)
        self.assertTrue(deuxieme["suiveur"])

    def test_le_gain_flottant_est_garde(self):
        # eToro raconte lui-meme le P/L (currentRate + netProfit) : on
        # le garde tel quel, sans jamais inventer un chiffre.
        with _reponse(PORTEFEUILLE_REEL):
            compte_lu = compte.lire_compte(K)
        premiere, deuxieme = compte_lu["positions"]
        self.assertEqual(premiere["cours"], 25900.1)
        self.assertEqual(premiere["gagne"], 12.4)
        self.assertEqual(deuxieme["gagne"], -3.1)

    def test_lorthographe_camelcase_est_lue_aussi(self):
        # La doc Builders note positionId / investedAmount : les deux
        # orthographes se lisent, aucune position ne se perd.
        cru = PORTEFEUILLE_REEL.replace(
            '"positionID": 987654321', '"positionId": 987654321').replace(
            '"initialAmountInDollars": 200', '"investedAmount": 200')
        with _reponse(cru):
            compte_lu = compte.lire_compte(K)
        self.assertEqual(compte_lu["positions"][0]["id"], 987654321)
        self.assertEqual(compte_lu["positions"][0]["montant"], 200.0)

    def test_la_bonne_adresse_est_demandee(self):
        with mock.patch.object(compte.etoro, "_demander",
                               return_value=PORTEFEUILLE_REEL) as demande:
            compte.lire_compte(K)
        chemin = demande.call_args[0][0]
        self.assertIn("/api/v1/trading/info/portfolio", chemin)
        self.assertNotIn("demo", chemin)   # le REEL, pas la copie

    def test_reponse_illisible(self):
        with _reponse("pas du json"):
            with self.assertRaises(RuntimeError):
                compte.lire_compte(K)

    def test_une_position_etrange_ne_bloque_pas_les_autres(self):
        # un champ devenu fou (eToro renvoie parfois des betises) :
        # cette position saute, l'autre reste lisible
        cru = PORTEFEUILLE_REEL.replace(
            '"openRate": 25850.3', '"openRate": {"fou": true}')
        with _reponse(cru):
            compte_lu = compte.lire_compte(K)
        self.assertEqual(len(compte_lu["positions"]), 1)

    def test_compte_vide(self):
        with _reponse('{"clientPortfolio": {"positions": []}, "credit": 1000}'):
            compte_lu = compte.lire_compte(K)
        self.assertEqual(compte_lu, {"cash": 1000.0, "positions": [],
                                     "miroirs": 0})


class TesterNomsInstruments(unittest.TestCase):
    def test_les_identifiants_deviennent_des_noms(self):
        with _reponse(NOMS_REEL):
            noms = compte.noms_instruments([28, 1001, 28], K)
        self.assertEqual(noms, {28: "NASDAQ 100", 1001: "Apple"})

    def test_une_seule_demande_pour_tous(self):
        with mock.patch.object(compte.etoro, "_demander",
                               return_value=NOMS_REEL) as demande:
            compte.noms_instruments([28, 1001], K)
        params = demande.call_args[0][2]
        self.assertEqual(params["instrumentIds"], "28,1001")

    def test_rien_a_demander_rien_dit(self):
        with _reponse(NOMS_REEL) as demande:
            self.assertEqual(compte.noms_instruments([], K), {})
        demande.assert_not_called()

    def test_reponse_sans_noms(self):
        with _reponse("{}"):
            self.assertEqual(compte.noms_instruments([28], K), {})


class TesterDiagnosticConfig(unittest.TestCase):
    """Quand la cle Reel ne se fait pas voir, le message du panneau
    dit CE QUE le programme a vraiment lu — plus jamais le flou."""

    SUITE = "Rafra\u00eechir"

    def test_config_introuvable_dit_le_chemin(self):
        texte = compte.diagnostic_config("C:\\voline\\config.json",
                                         contenu=None)
        self.assertIn("Je ne trouve pas config.json", texte)
        self.assertIn("C:\\voline\\config.json", texte)
        self.assertIn(self.SUITE, texte)

    def test_json_casse_est_dit_clairement(self):
        texte = compte.diagnostic_config("config.json",
                                         erreur="JSON casse (ligne 3)")
        self.assertIn("n'arrive pas a lire", texte)
        self.assertIn("JSON casse", texte)
        self.assertIn("derniere modification", texte)

    def test_seulement_les_cles_demo_sont_vues(self):
        texte = compte.diagnostic_config("C:\\voline\\config.json", contenu={
            "etoro_api_key": "demo", "etoro_user_key": "demo",
            "temperature": 0.8})
        self.assertIn("etoro_api_key, etoro_user_key", texte)
        self.assertIn("cles DEMO", texte)
        self.assertIn("etoro_api_key_reel", texte)
        # LE chemin du fichier lu est toujours dit : c'est comme ca qu'on
        # demasque la vieille extraction de ZIP modifiee par erreur.
        self.assertIn("C:\\voline\\config.json", texte)

    def test_noms_qui_ressemblent_sont_demasques(self):
        texte = compte.diagnostic_config("config.json", contenu={
            "etoro_api_key_real": "x", "etoro_user_key_real": "y"})
        self.assertIn("ressemblent", texte)
        self.assertIn("etoro_api_key_real", texte)
        self.assertIn("noms EXACTS", texte)

    def test_nom_sans_reel_pas_pris_pour_un_cousin(self):
        texte = compte.diagnostic_config("config.json", contenu={
            "etoro_api_key": "a", "etoro_user_key": "b"})
        self.assertNotIn("ressemblent", texte)
        self.assertIn("cles DEMO", texte)

    def test_aucune_cle_etoro_du_tout(self):
        texte = compte.diagnostic_config("config.json",
                                         contenu={"temperature": 0.8})
        self.assertIn("aucune cle eToro", texte)

    def test_cles_reel_videes_sont_signalees(self):
        texte = compte.diagnostic_config("config.json", contenu={
            "etoro_api_key_reel": "  ",
            "etoro_user_key_reel": "abc"})
        self.assertIn("VALEUR VIDE", texte)
        self.assertIn("etoro_api_key_reel", texte)

    def test_cles_reel_premises_rappellent_le_bouton(self):
        texte = compte.diagnostic_config("config.json", contenu={
            "etoro_api_key_reel": "a", "etoro_user_key_reel": "b"})
        self.assertIn("Rafra\u00eechir", texte)
        self.assertIn("relance Stella", texte)


class TesterProfitsFlottants(unittest.TestCase):
    """Combien il gagne ou perd, dit par eToro, affiche tel quel."""

    def setUp(self):
        with _reponse(PORTEFEUILLE_REEL):
            self.compte_lu = compte.lire_compte(K)
        self.premiere, self.deuxieme = self.compte_lu["positions"]

    def test_le_profit_se_raconte_avec_son_signe(self):
        self.assertEqual(compte.profit_texte(self.premiere), "+12,40 $")
        self.assertEqual(compte.profit_texte(self.deuxieme), "-3,10 $")

    def test_sans_valeur_on_ninvente_rien(self):
        self.assertIsNone(compte.profit_texte(
            {"gagne": None}))
        self.assertIsNone(compte.profit_texte({}))

    def test_le_profit_se_calcule_si_etoro_le_cache(self):
        # Le portefeuille REEL ne raconte pas toujours netProfit : on
        # le calcule depuis le cours (unites = montant x levier /
        # entree). Achat : entree 100, cours 110, 100 $ x1 -> +10,00 $.
        position = {"sens": "achat", "entree": 100.0, "cours": 110.0,
                    "montant": 100.0, "levier": 1}
        self.assertEqual(compte.profit_texte(position), "+10,00 $")

    def test_le_profit_calcule_se_retourne_en_vente(self):
        # Vente a decouvert : on gagne quand le cours DESCEND.
        position = {"sens": "vente", "entree": 100.0, "cours": 90.0,
                    "montant": 100.0, "levier": 1}
        self.assertEqual(compte.profit_texte(position), "+10,00 $")
        perdant = {"sens": "vente", "entree": 100.0, "cours": 110.0,
                   "montant": 100.0, "levier": 1}
        self.assertEqual(compte.profit_texte(perdant), "-10,00 $")

    def test_le_levier_amplifie_le_profit_calcule(self):
        # Le trade de vif : 50 $ x20 sur 25000, cours +100 ->
        # unites = 50*20/25000 = 0,04 -> 0,04 x 100 = +4,00 $.
        position = {"sens": "achat", "entree": 25000.0, "cours": 25100.0,
                    "montant": 50.0, "levier": 20}
        self.assertEqual(compte.profit_texte(position), "+4,00 $")

    def test_le_profit_d_etoro_gagne_toujours(self):
        # Si eToro donne netProfit, on l'affiche tel quel, on ne
        # recalcule pas par-dessus.
        position = {"sens": "achat", "entree": 100.0, "cours": 110.0,
                    "montant": 100.0, "levier": 1, "gagne": 7.77}
        self.assertEqual(compte.profit_texte(position), "+7,77 $")

    def test_total_avec_melange_lu_et_calcule(self):
        melange = {"positions": [
            {"gagne": 12.4},
            {"sens": "achat", "entree": 100.0, "cours": 110.0,
             "montant": 100.0, "levier": 1},
        ]}
        self.assertEqual(compte.profit_total_texte(melange), "+22,40 $")

    def test_calcul_impossible_ne_plante_pas(self):
        self.assertIsNone(compte.calcule_profit(
            {"sens": "achat", "entree": 0.0, "cours": 110.0,
             "montant": 100.0}))
        self.assertIsNone(compte.calcule_profit(
            {"sens": "achat", "entree": 100.0, "cours": None,
             "montant": 100.0}))

    def test_le_total_des_flottants(self):
        self.assertEqual(compte.profit_total_texte(self.compte_lu),
                         "+9,30 $")

    def test_total_vide_sans_valeur(self):
        self.assertIsNone(compte.profit_total_texte(
            {"cash": 100.0, "positions": [{"gagne": None}],
             "miroirs": 0}))

    def test_la_ligne_de_position_porte_son_gain(self):
        with _reponse(NOMS_REEL):
            noms = compte.noms_instruments([28, 1001], K)
        ligne = compte.ligne_position(self.premiere, noms)
        self.assertIn("+12,40 $", ligne)
        self.assertIn("NASDAQ 100", ligne)
        self.assertIn("entree 25 850,30", ligne)

    def test_la_description_dit_le_total(self):
        with _reponse(NOMS_REEL):
            noms = compte.noms_instruments([28, 1001], K)
        texte = compte.decrire_compte(self.compte_lu, noms)
        self.assertIn("En cours (non realise) : +9,30 $", texte)


HISTORIQUE_REEL = """[
  {"positionID": 987600001, "instrumentID": 28, "isBuy": true,
   "openRate": 25850.3, "closeRate": 25900.1, "investedAmount": 200,
   "netProfit": 12.4, "closeDateTime": "2026-12-22T23:45:00Z"},
  {"positionID": 987600002, "instrumentID": 1001, "isBuy": false,
   "openRate": 255.4, "closeRate": 257.0, "investedAmount": 120,
   "netProfit": -3.1, "closeDateTime": "2026-12-22T22:50:00Z"}
]"""


PNL_REEL = """{"credits": 734.55, "positions": [
  {"positionID": 987654321, "instrumentID": 28,
   "unrealizedPnL": {"pnL": 12.4}},
  {"positionID": 987654322, "instrumentID": 1001,
   "unrealizedPnL": {"pnL": -3.1}}
], "mirrors": []}"""


class TesterPnlOfficiel(unittest.TestCase):
    """LE P/L tel que eToro le calcule : il vit dans /real/pnl, pas
    dans le portefeuille (c'est ce qui a laisse le panneau muet)."""

    def test_la_bonne_adresse_est_demandee(self):
        with mock.patch.object(compte.etoro, "_demander",
                               return_value=PNL_REEL) as demande:
            compte.lire_pnl(K)
        chemin = demande.call_args[0][0]
        self.assertIn("/api/v1/trading/info/real/pnl", chemin)
        self.assertNotIn("demo", chemin)

    def test_le_pnl_de_chaque_position_est_lu(self):
        with _reponse(PNL_REEL):
            pnl = compte.lire_pnl(K)
        self.assertEqual(pnl["par_position"][987654321], 12.4)
        self.assertEqual(pnl["par_position"][987654322], -3.1)

    def test_un_bloc_illisible_ne_plante_pas(self):
        with _reponse("pas du json"):
            with self.assertRaises(RuntimeError):
                compte.lire_pnl(K)

    def test_reponse_etrange_dit_aucune_valeur(self):
        with _reponse('{"coup dur": true}'):
            pnl = compte.lire_pnl(K)
        self.assertEqual(pnl, {"total": None, "par_position": {}})


class TesterHistorique(unittest.TestCase):
    """Les gains REALISES : les trades fermes, ce qui est veritablement
    rentre dans le compte (distingue du flottant)."""

    def test_la_bonne_adresse_est_demandee(self):
        with mock.patch.object(compte.etoro, "_demander",
                               return_value=HISTORIQUE_REEL) as demande:
            compte.lire_historique(K)
        chemin = demande.call_args[0][0]
        self.assertIn("/api/v1/trading/info/trade/history", chemin)
        self.assertNotIn("demo", chemin)
        self.assertEqual(demande.call_args[0][2]["limit"], 50)

    def test_le_total_du_jour_ne_compte_que_les_trades_du_jour(self):
        with _reponse(HISTORIQUE_REEL):
            historique = compte.lire_historique(K)
        # le premier trade est ferme le 2026-12-22, le second aussi
        self.assertEqual(compte.profit_du_jour(
            historique, aujourdhui="2026-12-22"), "+9,30 $")
        self.assertIsNone(compte.profit_du_jour(
            historique, aujourdhui="2026-12-23"))

    def test_les_trades_se_lisent_au_propre(self):
        with _reponse(HISTORIQUE_REEL):
            historique = compte.lire_historique(K)
        self.assertEqual(len(historique), 2)
        premier = historique[0]
        self.assertEqual(premier["instrument"], 28)
        self.assertEqual(premier["sens"], "achat")
        self.assertEqual(premier["sortie"], 25900.1)
        self.assertEqual(premier["gagne"], 12.4)
        self.assertEqual(historique[1]["gagne"], -3.1)

    def test_le_total_realise_se_somme(self):
        # profit_total_texte marche sur l'historique aussi : +12,40 et
        # -3,10 font +9,30 realise.
        with _reponse(HISTORIQUE_REEL):
            historique = compte.lire_historique(K)
        self.assertEqual(compte.profit_total_texte(
            {"positions": historique}), "+9,30 $")

    def test_la_ligne_dit_entree_et_sortie(self):
        with _reponse(HISTORIQUE_REEL):
            historique = compte.lire_historique(K)
        with _reponse(NOMS_REEL):
            noms = compte.noms_instruments([28, 1001], K)
        ligne = compte.ligne_historique(historique[0], noms)
        self.assertIn("NASDAQ 100", ligne)
        self.assertIn("+12,40 $", ligne)
        self.assertIn("entree 25 850,30 -> sortie 25 900,10", ligne)
        self.assertIn("2026-12-22 23:45", ligne)

    def test_historique_illisible_se_raconte(self):
        with _reponse("pas du json"):
            with self.assertRaises(RuntimeError):
                compte.lire_historique(K)


class TesterAffichage(unittest.TestCase):
    def setUp(self):
        with _reponse(PORTEFEUILLE_REEL):
            self.compte_lu = compte.lire_compte(K)
        with _reponse(NOMS_REEL):
            self.noms = compte.noms_instruments([28, 1001], K)

    def test_solde_en_francais(self):
        self.assertEqual(compte.solde_texte(self.compte_lu), "734,55 $")

    def test_les_noms_remplacent_les_numeros(self):
        lignes = compte.lignes_positions(self.compte_lu, self.noms)
        self.assertIn("NASDAQ 100", lignes[0])
        self.assertIn("Apple", lignes[1])
        self.assertNotIn("instrument 28", lignes[0])

    def test_sans_nom_on_affiche_le_numero(self):
        lignes = compte.lignes_positions(self.compte_lu, {})
        self.assertIn("instrument 28", lignes[0])

    def test_la_ligne_dit_tout(self):
        lignes = compte.lignes_positions(self.compte_lu, self.noms)
        self.assertIn("achat", lignes[0])
        self.assertIn("200,00 $ a l'entree", lignes[0])
        self.assertIn("entree 25 850,30", lignes[0])
        self.assertIn("stop 24 000,00", lignes[0])
        self.assertNotIn("objectif", lignes[0])   # pas de take profit
        self.assertIn("suiveur", lignes[1])       # stop suiveur signale
        self.assertIn("objectif 240,00", lignes[1])

    def test_description_complete(self):
        texte = compte.decrire_compte(self.compte_lu, self.noms)
        self.assertIn("Solde reel : 734,55 $", texte)
        self.assertIn("2 position(s)", texte)
        self.assertIn("1 copie(s) de trading", texte)

    def test_compte_vide_dit_rien_de_position(self):
        vide = {"cash": 1000.0, "positions": [], "miroirs": 0}
        texte = compte.decrire_compte(vide, {})
        self.assertIn("Aucune position ouverte", texte)


if __name__ == "__main__":
    unittest.main()
