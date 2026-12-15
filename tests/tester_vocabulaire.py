"""Tests du vocabulaire et de la grammaire de VOLINE."""

import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from voline.linguistique.grammaire import (
    article_defini, article_indefini, conjuguer_present, pluriel)
from voline.linguistique.vocabulaire import Vocabulaire


class TestGrammaire(unittest.TestCase):
    def test_articles_definis(self):
        self.assertEqual(article_defini("chat", "m", "s"), "le")
        self.assertEqual(article_defini("table", "f", "s"), "la")
        self.assertEqual(article_defini("idée", "f", "s"), "l'")
        self.assertEqual(article_defini("animaux", "m", "p"), "les")

    def test_articles_indefinis(self):
        self.assertEqual(article_indefini("m", "s"), "un")
        self.assertEqual(article_indefini("f", "s"), "une")
        self.assertEqual(article_indefini("", "p"), "des")

    def test_pluriel_regulier_et_exceptions(self):
        self.assertEqual(pluriel("chat"), "chats")
        self.assertEqual(pluriel("animal"), "animaux")
        self.assertEqual(pluriel("oiseau"), "oiseaux")
        self.assertEqual(pluriel("prix"), "prix")

    def test_conjugaison_etre_et_avoir(self):
        self.assertEqual(conjuguer_present("être", "je"), "suis")
        self.assertEqual(conjuguer_present("être", "tu"), "es")
        self.assertEqual(conjuguer_present("être", "vous"), "êtes")
        self.assertEqual(conjuguer_present("avoir", "nous"), "avons")

    def test_conjugaison_verbe_regulier(self):
        self.assertEqual(conjuguer_present("parler", "je"), "parle")
        self.assertEqual(conjuguer_present("parler", "tu"), "parles")
        self.assertEqual(conjuguer_present("parler", "ils"), "parlent")


class TestVocabulaire(unittest.TestCase):
    def setUp(self):
        self.dossier = tempfile.mkdtemp()
        self.vocabulaire = Vocabulaire(os.path.join(self.dossier, "v.sqlite"))

    def test_stock_initial_charge(self):
        self.assertGreaterEqual(self.vocabulaire.nombre_mots(), 500)
        self.assertTrue(self.vocabulaire.connaitre("chat"))
        self.assertFalse(self.vocabulaire.connaitre("xylophone"))

    def test_infos_completes(self):
        infos = self.vocabulaire.infos("chat")
        self.assertEqual(infos["categorie"], "nom")
        self.assertEqual(infos["genre"], "m")
        self.assertEqual(infos["lemme"], "chat")

    def test_apprendre_nouveau_nom(self):
        self.vocabulaire.apprendre_nom("xylophone")
        self.assertTrue(self.vocabulaire.connaitre("xylophone"))
        self.assertEqual(self.vocabulaire.infos("xylophone")["genre"], "inconnu")

    def test_persiste_apres_reouverture(self):
        self.vocabulaire.apprendre_nom("xylophone")
        self.vocabulaire.fermer()
        autre = Vocabulaire(os.path.join(self.dossier, "v.sqlite"))
        self.assertTrue(autre.connaitre("xylophone"))

    def test_prepositions(self):
        self.assertTrue(self.vocabulaire.est_preposition("avec"))
        self.assertFalse(self.vocabulaire.est_preposition("chat"))


if __name__ == "__main__":
    unittest.main()
