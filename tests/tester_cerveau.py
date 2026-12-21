"""Tests du cerveau GGUF et de son branchement dans la discussion."""

import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from voline.configuration import DEFAUTS, charger_config, resoudre_chemin
from voline.discussion import Discussion
from voline.moteur import (ErreurMoteur, MoteurGGUF, cerveau_disponible)


class FauxCerveau:
    """Un cerveau qui repond toujours la meme chose (pour tester sans
    llama.cpp ni GGUF)."""

    def __init__(self, reponse="Réponse du cerveau."):
        self.reponse = reponse
        self.derniere_question = None
        self.dernier_historique = None
        self.dernier_contexte = None

    def generer(self, texte, historique=None, contexte=""):
        self.derniere_question = texte
        self.dernier_historique = list(historique or [])
        self.dernier_contexte = contexte
        return self.reponse


class TesterConfiguration(unittest.TestCase):
    def test_defauts_presents(self):
        config = charger_config()
        for cle in DEFAUTS:
            self.assertIn(cle, config)

    def test_resoudre_chemin_absolu_relatif(self):
        self.assertEqual(resoudre_chemin("data/x.gguf"),
                         os.path.join(resoudre_chemin("data"), "x.gguf"))
        self.assertEqual(resoudre_chemin("/tmp/x.gguf"), "/tmp/x.gguf")


class TesterMoteur(unittest.TestCase):
    def test_fichier_absent_renvoie_erreur(self):
        with self.assertRaises(ErreurMoteur):
            MoteurGGUF("nulle_part/voline.gguf", "systeme")

    def test_cerveau_disponible(self):
        self.assertFalse(cerveau_disponible("nulle_part/voline.gguf"))
        with tempfile.TemporaryDirectory() as dossier:
            chemin = os.path.join(dossier, "vide.gguf")
            open(chemin, "wb").close()  # fichier vide
            self.assertFalse(cerveau_disponible(chemin))
            with open(chemin, "wb") as fichier:
                fichier.write(b"x")
            self.assertTrue(cerveau_disponible(chemin))


class TesterDiscussionAvecCerveau(unittest.TestCase):
    def setUp(self):
        self._dossier = tempfile.TemporaryDirectory()
        self.cerveau = FauxCerveau("Je parle avec mon cerveau !")
        self.discussion = Discussion(
            dossier_bases=os.path.join(self._dossier.name, "bases"),
            dossier_donnees=self._dossier.name,
            fonction_recherche=lambda mot: None,
            cerveau=self.cerveau)

    def tearDown(self):
        self._dossier.cleanup()

    def test_la_conversation_passe_par_le_cerveau(self):
        reponse = self.discussion.traiter("raconte-moi ta journée")
        self.assertEqual(reponse, "Je parle avec mon cerveau !")
        # La question part au cerveau, suivie du petit rapel d'identite
        # (un petit GGUF oublie le bloc systeme).
        self.assertTrue(self.cerveau.derniere_question.startswith(
            "raconte-moi ta journée"))
        self.assertIn("tu es Voline", self.cerveau.derniere_question)

    def test_le_cerveau_recoit_l_historique(self):
        self.discussion.traiter("salut")
        self.discussion.traiter("et sinon ?")
        # Le premier echange doit avoir ete transmis comme contexte.
        contenu = [e.get("contenu") for e in self.cerveau.dernier_historique]
        self.assertIn("salut", contenu)

    def test_le_cerveau_recoit_le_carnet_de_bourse(self):
        self.discussion.carnet.ajouter_regle("risque maximum 1000 euros")
        self.discussion.traiter("salut")
        self.assertIsNotNone(self.cerveau.dernier_contexte)
        self.assertIn("1000 euros", self.cerveau.dernier_contexte)

    def test_carnet_vide_n_envoie_rien(self):
        self.discussion.traiter("salut")
        self.assertEqual(self.cerveau.dernier_contexte, "")

    def test_lecole_ne_passe_pas_par_le_cerveau(self):
        reponse = self.discussion.traiter("le chat est un félin domestique")
        self.assertIn("noté", reponse.lower())
        self.assertIsNone(self.cerveau.derniere_question)

    def test_question_inconnue_levee_par_le_cerveau(self):
        reponse = self.discussion.traiter("c'est quoi un warrant ?")
        self.assertIn("warrant", reponse)
        self.assertIn("warrant", self.cerveau.derniere_question.lower())
        # La reponse du cerveau s'enregistre comme « a verifier ».
        connue = self.discussion.connaissances.definition_de("warrant")
        self.assertEqual(connue["definition"], "Je parle avec mon cerveau !")
        self.assertEqual(connue["etat"], "a_verifier")

    def test_le_cerveau_muet_replie_par_le_fait_main(self):
        self.cerveau.reponse = ""
        reponse = self.discussion.traiter("xyzzy plouf")
        self.assertTrue(reponse)  # jamais vide


if __name__ == "__main__":
    unittest.main()
