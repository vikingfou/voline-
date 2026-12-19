"""Tests du carnet de bourse : les regles de vif, retenues pour de vrai."""

import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from voline.bourse.carnet import CarnetBourse


class TesterCarnet(unittest.TestCase):
    def setUp(self):
        self.dossier = tempfile.mkdtemp()
        self.chemin = os.path.join(self.dossier, "carnet_bourse.json")

    def test_le_carnet_se_cree_vide(self):
        carnet = CarnetBourse(self.chemin)
        self.assertTrue(os.path.exists(self.chemin))
        self.assertEqual(carnet.donnees["regles"], [])
        self.assertEqual(carnet.donnees["setups"], [])
        self.assertEqual(carnet.donnees["historique"], [])

    def test_les_regles_sont_sauvegardees(self):
        CarnetBourse(self.chemin).ajouter_regle(
            "risque maximum 1000 euros")
        relire = CarnetBourse(self.chemin)
        self.assertEqual(relire.donnees["regles"],
                         ["risque maximum 1000 euros"])

    def test_resume_vide_si_carnet_vide(self):
        self.assertEqual(CarnetBourse(self.chemin).en_resume(), "")

    def test_resume_contient_les_regles(self):
        carnet = CarnetBourse(self.chemin)
        carnet.ajouter_regle("commence a 15h30, ouverture du marche US")
        carnet.ajouter_regle("pas de stop fixe, adaptation selon annonces")
        carnet.ajouter_regle("le nasdaq pardonne jamais")
        resume = carnet.en_resume()
        self.assertIn("15h30", resume)
        self.assertIn("nasdaq", resume)
        self.assertIn("regles", resume.lower())

    def test_les_voies_ne_rajoutent_pas_de_ligne_vide(self):
        carnet = CarnetBourse(self.chemin)
        carnet.ajouter_regle("   ")
        self.assertEqual(carnet.donnees["regles"], [])


if __name__ == "__main__":
    unittest.main()
