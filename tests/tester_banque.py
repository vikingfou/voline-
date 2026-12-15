"""Tests de la banque de discussions (vraies répliques humaines)."""

import os
import sqlite3
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from voline.conversation.banque import BanqueDiscussions, cle_de
from voline.discussion import Discussion


def creer_banque(chemin, echanges):
    """Fabrique une petite banque de discussions pour les tests."""
    base = sqlite3.connect(chemin)
    base.execute("""CREATE TABLE conversations (
                        norme TEXT, prefixe TEXT, question TEXT,
                        reponse TEXT, f INTEGER)""")
    lignes = []
    for question, reponse, f in echanges:
        norme = cle_de(question)
        prefixe = " ".join(norme.split()[:2])
        lignes.append((norme, prefixe, question, reponse, f))
    base.executemany("INSERT INTO conversations VALUES (?,?,?,?,?)", lignes)
    base.execute("CREATE INDEX index_norme ON conversations (norme)")
    base.execute("CREATE INDEX index_prefixe ON conversations (prefixe)")
    base.commit()
    base.close()


class TesterBanque(unittest.TestCase):
    def setUp(self):
        self._dossier = tempfile.TemporaryDirectory()
        self.chemin = os.path.join(self._dossier.name, "conversations.sqlite")
        creer_banque(self.chemin, [
            ("Tu fais quoi ?", "Rien, et toi ?", 42),
            ("Ça va ?", "Ça va très bien merci", 17),
            ("Tu viens avec nous ?", "Bien sûr !", 3),
        ])
        self.banque = BanqueDiscussions(self.chemin)

    def tearDown(self):
        self._dossier.cleanup()

    def test_absente_renvoie_none(self):
        banque = BanqueDiscussions(
            os.path.join(self._dossier.name, "rien.sqlite"))
        self.assertFalse(banque.disponible())
        self.assertIsNone(banque.reponse_a("tu fais quoi"))
        self.assertEqual(banque.nombre_discussions(), 0)

    def test_correspondance_exacte(self):
        self.assertEqual(self.banque.reponse_a("tu fais quoi ?"),
                         "Rien, et toi ?")
        self.assertEqual(self.banque.nombre_discussions(), 3)

    def test_sans_accents_ni_majuscules(self):
        self.assertEqual(self.banque.reponse_a("ÇA VA ??"),
                         "Ça va très bien merci")
        self.assertEqual(self.banque.reponse_a("ca va"), "Ça va très bien merci")

    def test_replique_commence_pareil(self):
        self.assertEqual(self.banque.reponse_a("tu fais quoi de beau ce soir"),
                         "Rien, et toi ?")

    def test_inconnu_renvoie_none(self):
        self.assertIsNone(self.banque.reponse_a("quel temps fait-il demain"))


class TesterBanqueDansLaDiscussion(unittest.TestCase):
    def setUp(self):
        self._dossier = tempfile.TemporaryDirectory()
        self.dossier = self._dossier.name
        creer_banque(os.path.join(self.dossier, "conversations.sqlite"), [
            ("Tu fais quoi ?", "Rien, et toi ?", 42),
        ])
        self.discussion = Discussion(
            dossier_bases=os.path.join(self.dossier, "bases"),
            dossier_donnees=self.dossier,
            fonction_recherche=lambda mot: None)

    def tearDown(self):
        self._dossier.cleanup()

    def test_phrase_inclassable_obtient_une_vraie_replique(self):
        reponse = self.discussion.traiter("tu fais quoi de beau")
        self.assertEqual(reponse, "Rien, et toi ?")

    def test_l_apprentissage_passe_avant_la_banque(self):
        reponse = self.discussion.traiter("le chat est un félin domestique")
        self.assertIn("noté", reponse.lower())
        connue = self.discussion.connaissances.definition_de("chat")
        self.assertEqual(connue["definition"], "félin domestique")


if __name__ == "__main__":
    unittest.main()
