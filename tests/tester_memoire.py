"""Tests de la mémoire persistante de VOLINE."""

import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from voline.memoire import Memoire


class TestMemoire(unittest.TestCase):
    def setUp(self):
        self.dossier = tempfile.mkdtemp()
        self.memoire = Memoire(dossier=self.dossier)

    def test_retenir_et_relire(self):
        self.memoire.retenir("prenom", "Antonin")
        autre = Memoire(dossier=self.dossier)
        self.assertEqual(autre.profil["prenom"], "Antonin")

    def test_oublier(self):
        self.memoire.retenir("prenom", "Antonin")
        self.assertTrue(self.memoire.oublier("prenom"))
        self.assertFalse(self.memoire.oublier("prenom"))
        self.assertNotIn("prenom", self.memoire.profil)

    def test_corriger_sans_doublon(self):
        self.memoire.corriger("ne me tutoie pas")
        self.memoire.corriger("ne me tutoie pas")
        self.assertEqual(self.memoire.corrections.count("ne me tutoie pas"), 1)

    def test_historique_cap(self):
        for i in range(10):
            self.memoire.ajouter_echange("user", f"message {i}", maximum=4)
        self.assertEqual(len(self.memoire.historique), 4)
        self.assertEqual(self.memoire.historique[-1]["contenu"], "message 9")

    def test_derniers_echanges(self):
        for i in range(5):
            self.memoire.ajouter_echange("user", f"m{i}")
        derniers = self.memoire.derniers_echanges(2)
        self.assertEqual([e["contenu"] for e in derniers], ["m3", "m4"])
        self.assertEqual(derniers[0]["role"], "user")

    def test_souvenir_texte(self):
        self.assertEqual(self.memoire.souvenir_texte(), "")
        self.memoire.retenir("prenom", "Antonin")
        self.memoire.corriger("tutoiement ok")
        texte = self.memoire.souvenir_texte()
        self.assertIn("prenom : Antonin", texte)
        self.assertIn("tutoiement ok", texte)

    def test_effacer_tout(self):
        self.memoire.retenir("prenom", "Antonin")
        self.memoire.ajouter_echange("user", "salut")
        self.memoire.effacer_tout()
        self.assertEqual(self.memoire.profil, {})
        self.assertEqual(self.memoire.historique, [])
        autre = Memoire(dossier=self.dossier)
        self.assertEqual(autre.profil, {})
        self.assertEqual(autre.historique, [])


if __name__ == "__main__":
    unittest.main()
