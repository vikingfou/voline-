"""Tests du grand lexique (dictionnaire du Wiktionnaire)."""

import os
import sqlite3
import tempfile
import unittest

from voline.discussion import Discussion
from voline.linguistique.lexique import Lexique


def creer_lexique(chemin, mots):
    """Fabrique une petite base de lexique pour les tests."""
    base = sqlite3.connect(chemin)
    base.execute("""CREATE TABLE lexique (
                        mot TEXT, mot_min TEXT NOT NULL,
                        categorie TEXT, definition TEXT)""")
    base.executemany("INSERT INTO lexique VALUES (?, ?, ?, ?)", mots)
    base.execute("CREATE INDEX index_mot ON lexique (mot_min)")
    base.commit()
    base.close()


class TesterLexique(unittest.TestCase):
    def setUp(self):
        self._dossier = tempfile.TemporaryDirectory()
        self.dossier = self._dossier.name
        self.chemin = os.path.join(self.dossier, "lexique.sqlite")
        creer_lexique(self.chemin, [
            ("xylophone", "xylophone", "nom",
             "instrument de musique à lames de bois"),
            ("courir", "courir", "verbe", "se déplacer rapidement avec "
             "les jambes"),
            ("action", "action", "nom", "un titre qui représente une "
             "part d'une entreprise"),
            ("action", "action", "verbe", "agir"),
            ("ampère", "ampère", "nom", "unité d'intensité du "
             "courant électrique"),
        ])

    def tearDown(self):
        self._dossier.cleanup()

    def tester_absent_renvoie_none(self):
        lexique = Lexique(os.path.join(self.dossier, "inexistant.sqlite"))
        self.assertFalse(lexique.disponible())
        self.assertIsNone(lexique.definition_de("xylophone"))
        self.assertEqual(lexique.nombre_mots(), 0)

    def tester_definition_trouvee_sans_casse(self):
        lexique = Lexique(self.chemin)
        self.assertTrue(lexique.disponible())
        entree = lexique.definition_de("XYLOPHONE")
        self.assertEqual(entree["categorie"], "nom")
        self.assertIn("instrument de musique", entree["definition"])
        self.assertEqual(lexique.nombre_mots(), 5)

    def tester_les_defs_sont_presentes(self):
        lexique = Lexique(self.chemin)
        entree = lexique.definition_de("action")
        self.assertIn("titre", entree["definition"])

    def tester_recherche_sans_accents_trouve_le_mot_accentue(self):
        lexique = Lexique(self.chemin)
        # « amperes » sans accents doit trouver « ampère »
        entree = lexique.definition_de("ampere")
        self.assertIsNotNone(entree)
        self.assertIn("intensit", entree["definition"])
        # le pluriel inconnu reste inconnu : pas de faux positif
        self.assertIsNone(lexique.definition_de("amperes"))


class TesterLexiqueDansLaConversation(unittest.TestCase):
    def setUp(self):
        self._dossier = tempfile.TemporaryDirectory()
        self.dossier = self._dossier.name
        creer_lexique(os.path.join(self.dossier, "lexique.sqlite"), [
            ("xylophone", "xylophone", "nom",
             "instrument de musique à lames de bois"),
        ])
        self.discussion = Discussion(
            dossier_bases=os.path.join(self.dossier, "bases"),
            dossier_donnees=self.dossier,
            fonction_recherche=lambda mot: None)

    def tearDown(self):
        self._dossier.cleanup()

    def tester_question_repondue_par_le_lexique(self):
        reponse = self.discussion.traiter("c'est quoi xylophone ?")
        self.assertIn("xylophone", reponse.lower())
        self.assertNotIn("ne connais pas", reponse.lower())

    def tester_mot_enregistre_a_verifier_origine_wiktionnaire(self):
        self.discussion.traiter("c'est quoi xylophone ?")
        entree = self.discussion.connaissances.definition_de("xylophone")
        self.assertEqual(entree["definition"],
                         "instrument de musique à lames de bois")
        self.assertEqual(entree["etat"], "a_verifier")
        self.assertEqual(entree["origine"], "wiktionnaire")

    def tester_recherche_utilise_le_lexique_avant_internet(self):
        appels = []
        self.discussion.fonction_recherche = (
            lambda mot: appels.append(mot) or "page wikipedia")
        reponse = self.discussion.traiter("cherche xylophone")
        self.assertEqual(appels, [])  # internet n'a pas ete appele
        self.assertIn("dictionnaire", reponse.lower())


if __name__ == "__main__":
    unittest.main()


class TesterConstruireLexique(unittest.TestCase):
    """Le constructeur transforme le Wiktionnaire en lexique propre."""

    TEXTE_CHAT = """== {{langue|fr}} ==
=== {{S|nom|fr|num=1}} ===
{{fr-rég|ʃa}}
# [[Félin]] domestique, petit mammifère carnassier.
# Il a du [[chat]] : il a de la chance.

=== {{S|verbe|fr}} ===
# Guetter, [[surveiller]] comme un chat une souris.
"""

    def tester_extraction_des_categories_francaises(self):
        import construire_lexique as c
        resultats = dict(c.extraire_mots_francais("chat", self.TEXTE_CHAT))
        self.assertIn("Félin domestique", resultats["nom"])
        self.assertIn("Guetter", resultats["verbe"])

    def tester_les_pages_annexes_sont_refusees(self):
        import construire_lexique as c
        self.assertEqual(
            c.extraire_mots_francais("Annexe:Liste", self.TEXTE_CHAT), [])
        self.assertEqual(
            c.extraire_mots_francais("Wikisaurus:chat", self.TEXTE_CHAT), [])

    def tester_les_liens_deviennent_du_texte(self):
        import construire_lexique as c
        resultats = c.extraire_mots_francais("chat", self.TEXTE_CHAT)
        definitions = " ".join(d for _, d in resultats)
        self.assertNotIn("[[", definitions)
        self.assertNotIn("{{", definitions)
        self.assertIn("surveiller", definitions)


if __name__ == "__main__":
    unittest.main()
