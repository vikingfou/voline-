"""Tests des étapes 2 à 5 du moteur de génération : les mots de
liaison, les accords, les pronoms et les enchaînements."""

import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from voline.connaissances.base import BaseConnaissances
from voline.generation import enchainement, hasard, liaisons, phraseur
from voline.linguistique import grammaire


def creer_base(chemin):
    base = BaseConnaissances(chemin)
    base.definir("chat", "félin domestique", etat="fiable")
    base.definir("félin", "animal qui chasse", etat="fiable")
    base.definir("farine", "poudre à gâteau", etat="fiable")
    return base


class TesterAccords(unittest.TestCase):
    """Étape 3 : les accords automatiques de la grammaire."""

    def test_adjectif_regulier(self):
        self.assertEqual(
            grammaire.accorder_adjectif("noir", "m", "s"), "noir")
        self.assertEqual(
            grammaire.accorder_adjectif("noir", "f", "s"), "noire")
        self.assertEqual(
            grammaire.accorder_adjectif("noir", "m", "p"), "noirs")
        self.assertEqual(
            grammaire.accorder_adjectif("noir", "f", "p"), "noires")

    def test_adjectif_deja_feminin(self):
        self.assertEqual(
            grammaire.accorder_adjectif("rapide", "f", "s"), "rapide")
        self.assertEqual(
            grammaire.accorder_adjectif("rapide", "f", "p"), "rapides")

    def test_adjectif_pluriel_en_s(self):
        self.assertEqual(
            grammaire.accorder_adjectif("gris", "m", "p"), "gris")

    def test_adjectifs_exceptions(self):
        self.assertEqual(
            grammaire.accorder_adjectif("beau", "f", "s"), "belle")
        self.assertEqual(
            grammaire.accorder_adjectif("nouveau", "f", "s"), "nouvelle")
        self.assertEqual(
            grammaire.accorder_adjectif("blanc", "f", "s"), "blanche")
        self.assertEqual(
            grammaire.accorder_adjectif("gros", "f", "p"), "grosses")
        self.assertEqual(
            grammaire.accorder_adjectif("favori", "f", "s"), "favorite")

    def test_pronoms_sujet(self):
        self.assertEqual(grammaire.pronom_sujet("m", "s"), "il")
        self.assertEqual(grammaire.pronom_sujet("f", "s"), "elle")
        self.assertEqual(grammaire.pronom_sujet("inconnu", "s"), "ça")
        self.assertEqual(grammaire.pronom_sujet("m", "p"), "ils")
        self.assertEqual(grammaire.pronom_sujet("f", "p"), "elles")


class TesterLiaisons(unittest.TestCase):
    """Étape 2 : relier deux connaissances avec donc, d'ailleurs..."""

    def setUp(self):
        self.dossier = tempfile.mkdtemp()
        self.base = creer_base(
            os.path.join(self.dossier, "connaissances.sqlite"))
        hasard.fixer(1)

    def tearDown(self):
        hasard.fixer()

    def test_lier_reunit_les_deux_phrases(self):
        for graine in range(40):
            hasard.fixer(graine)
            lien = liaisons.lier(
                "Un chat, c'est un félin domestique.",
                "Un félin, c'est un animal qui chasse.", "ajout")
            self.assertIn("félin domestique", lien)
            self.assertIn("animal qui chasse", lien)
            self.assertTrue(lien.endswith("."))

    def test_lier_tous_les_sens_utilisent_un_connecteur(self):
        for sens in ("ajout", "consequence", "opposition"):
            for graine in range(20):
                hasard.fixer(graine)
                lien = liaisons.lier(
                    "Un chat, c'est un félin.", "Un félin miaule.", sens)
                self.assertTrue(any(
                    c in lien.lower() for c in
                    ("d'ailleurs", "et ", "au fait", "donc", "alors",
                     "du coup", "mais", "pourtant", "par contre")),
                    f"Pas de connecteur ({sens}) : {lien}")

    def test_mots_importants_ignorer_les_petits_mots(self):
        importants = liaisons.mots_importants(
            "un félin domestique, qui chasse la souris")
        self.assertIn("félin", importants)
        self.assertIn("domestique", importants)
        self.assertNotIn("un", importants)
        self.assertNotIn("qui", importants)

    def test_trouver_lie_par_le_mot_lui_meme(self):
        lie = liaisons.trouver_lie("chat", "félin domestique", self.base)
        self.assertIsNotNone(lie)
        self.assertEqual(lie["mot"], "félin")
        self.assertEqual(lie["definition"], "animal qui chasse")

    def test_trouver_lie_par_un_mot_partage(self):
        self.base.definir("lion", "félin sauvage d'Afrique", etat="fiable")
        lie = liaisons.trouver_lie("chat", "félin domestique", self.base)
        self.assertIn(lie["mot"], ("félin", "lion"))

    def test_aucun_lie_si_connaissance_isolee(self):
        self.assertIsNone(
            liaisons.trouver_lie("farine", "poudre à gâteau", self.base))
        self.assertIsNone(
            liaisons.trouver_lie("chat", "félin domestique",
                                 BaseConnaissances(os.path.join(
                                     self.dossier, "vide.sqlite"))))


class TesterEnchainements(unittest.TestCase):
    """Étape 5 : des réponses en plusieurs phrases, assemblées."""

    def tearDown(self):
        hasard.fixer()

    def test_avec_liaison_contient_les_deux_connaissances(self):
        for graine in range(40):
            hasard.fixer(graine)
            reponse = enchainement.construire(
                "chat", "félin domestique", "fiable",
                lie=("félin", "animal qui chasse", "fiable", "ajout"))
            self.assertIn("félin domestique", reponse)
            self.assertIn("animal qui chasse", reponse)
            self.assertTrue(any(
                c in reponse for c in
                ("d'ailleurs", "et ", "au fait", "D'ailleurs", "Et ",
                 "Au fait")), reponse)

    def test_la_note_de_confiance_vient_a_la_fin(self):
        for graine in range(40):
            hasard.fixer(graine)
            reponse = enchainement.construire(
                "chat", "félin domestique", "entendu",
                lie=("félin", "animal qui chasse", "fiable", "ajout"),
                avec_question=False)
            self.assertTrue(reponse.endswith(")"), reponse)
            self.assertIn("tu m'as appris", reponse)

    def test_question_ajoutee_ou_pas_selon_le_hasard(self):
        vus_avec, vus_sans = 0, 0
        for graine in range(60):
            hasard.fixer(graine)
            reponse = enchainement.construire(
                "chat", "félin domestique", "fiable", avec_question=None)
            if reponse.endswith("?"):
                vus_avec += 1
            else:
                vus_sans += 1
        self.assertGreater(vus_avec, 0, "Jamais de question spontanée ?")
        self.assertGreater(vus_sans, 0, "Toujours une question ?")

    def test_question_forcee_se_termine_par_un_point_d_interrogation(self):
        for graine in range(20):
            hasard.fixer(graine)
            reponse = enchainement.construire(
                "chat", "félin domestique", "fiable", avec_question=True)
            self.assertTrue(reponse.endswith("?"), reponse)

    def test_question_pluriel_reserver_aux_noms(self):
        trouve = False
        for graine in range(60):
            hasard.fixer(graine)
            reponse = enchainement.construire(
                "chat", "félin domestique", "fiable",
                categorie="nom", avec_question=True)
            if "d'autres chats ?" in reponse:
                trouve = True
        self.assertTrue(trouve, "La question au pluriel n'est jamais passée")
        for graine in range(30):
            hasard.fixer(graine)
            reponse = enchainement.construire(
                "courir", "aller vite", "fiable",
                categorie="verbe", avec_question=True)
            self.assertNotIn("d'autres courirs", reponse)

    def test_sans_liaison_sans_question_c_est_la_definition(self):
        hasard.fixer(3)
        reponse = enchainement.construire(
            "chat", "félin domestique", "fiable", genre="m",
            categorie="nom", genre_premier_mot="m", avec_question=False)
        hasard.fixer(3)
        attendu = phraseur.reponse_definition(
            "chat", "félin domestique", "fiable", genre="m",
            categorie="nom", genre_premier_mot="m")
        self.assertEqual(reponse, attendu)


if __name__ == "__main__":
    unittest.main()
