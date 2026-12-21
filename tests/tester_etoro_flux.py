"""Tests du flux temps reel d'eToro : les pieces pures, sans
connexion (les trames, la lecture des prix, la bougie vivante)."""

import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from voline.bourse import etoro_flux

# Un paquet tel qu'eToro le decrit dans sa documentation officielle.
PAQUET = """{"messages": [{
  "topic": "instrument:100000",
  "content": "{\\"Ask\\":\\"84917.73\\",\\"Bid\\":\\"83232.21\\",\\"LastExecution\\":\\"84072.94\\",\\"Date\\":\\"2025-04-01T08:36:02.8305456Z\\",\\"PriceRateID\\":\\"106439224591\\"}",
  "id": "f1992278-2c4a-4b8f-92d6-8b99f5e1cb00",
  "type": "Trading.Instrument.Rate"
}]}"""

BOUGIES = [
    {"heure": "05/03 10:30", "ouverture": 100.0, "haut": 101.0,
     "bas": 99.5, "fermeture": 100.5},
    {"heure": "05/03 10:45", "ouverture": 100.5, "haut": 102.0,
     "bas": 100.2, "fermeture": 101.5},
]


class TesterEtoroFlux(unittest.TestCase):
    def test_la_trame_d_authentification_porte_les_deux_cles(self):
        trame = etoro_flux.trame_authentification("cle-publique",
                                                  "cle-perso")
        self.assertEqual(trame["operation"], "Authenticate")
        self.assertEqual(trame["data"]["apiKey"], "cle-publique")
        self.assertEqual(trame["data"]["userKey"], "cle-perso")
        self.assertTrue(trame["id"])

    def test_la_trame_d_abonnement_vise_l_instrument(self):
        trame = etoro_flux.trame_abonnement(2002)
        self.assertEqual(trame["operation"], "Subscribe")
        self.assertEqual(trame["data"]["topics"], ["instrument:2002"])
        self.assertTrue(trame["data"]["snapshot"])

    def test_les_prix_sont_extraits_du_paquet_officiel(self):
        prix = etoro_flux.extraire_prix_du_paquet(PAQUET)
        self.assertEqual(len(prix), 1)
        self.assertEqual(prix[0]["dernier"], 84072.94)
        self.assertEqual(prix[0]["bid"], 83232.21)
        self.assertEqual(prix[0]["ask"], 84917.73)

    def test_les_paquets_etranges_ne_font_pas_tomber_le_flux(self):
        self.assertEqual(etoro_flux.extraire_prix_du_paquet(""), [])
        self.assertEqual(etoro_flux.extraire_prix_du_paquet("pas du json"), [])
        self.assertEqual(etoro_flux.extraire_prix_du_paquet('{"messages": []}'),
                         [])
        # un topic prive (transactions) n'est pas un prix
        prive = '{"messages": [{"topic": "private", "content": "{}"}]}'
        self.assertEqual(etoro_flux.extraire_prix_du_paquet(prive), [])

    def test_lire_prix_accepte_un_dict_ou_une_chaine(self):
        self.assertIsNone(etoro_flux.lire_prix("pas du json"))
        self.assertIsNone(etoro_flux.lire_prix('{"Bid": ""}'))
        lu = etoro_flux.lire_prix('{"Bid": "10.5"}')
        self.assertEqual(lu["dernier"], 10.5)
        self.assertIsNone(lu["ask"])

    def test_la_derniere_bougie_respire_avec_le_prix(self):
        vivantes = etoro_flux.faire_vivre(
            BOUGIES, {"dernier": 103.0, "bid": 102.9, "ask": 103.1})
        self.assertEqual(len(vivantes), 2)
        self.assertEqual(vivantes[-1]["fermeture"], 103.0)
        self.assertEqual(vivantes[-1]["haut"], 103.0)   # le haut s'etire
        self.assertEqual(vivantes[-1]["bas"], 100.2)    # le bas reste
        # la premiere bougie n'a pas bouge
        self.assertEqual(vivantes[0], BOUGIES[0])
        # l'originale n'est pas modifiee (fonction pure)
        self.assertEqual(BOUGIES[-1]["fermeture"], 101.5)

    def test_le_prix_sous_le_bas_etire_le_bas(self):
        vivantes = etoro_flux.faire_vivre(
            BOUGIES, {"dernier": 99.0, "bid": None, "ask": None})
        self.assertEqual(vivantes[-1]["bas"], 99.0)
        self.assertEqual(vivantes[-1]["haut"], 102.0)

    def test_faire_vivre_sans_bougies_ne_plante_pas(self):
        self.assertEqual(etoro_flux.faire_vivre([], {"dernier": 1.0}), [])
        self.assertEqual(etoro_flux.faire_vivre(BOUGIES, None), BOUGIES)

    def test_les_durees_couvrant_les_huit_timeframes(self):
        for nom, secondes in etoro_flux.DUREES_SECONDES.items():
            self.assertGreater(secondes, 0)
        self.assertEqual(len(etoro_flux.DUREES_SECONDES), 8)


if __name__ == "__main__":
    unittest.main()
