"""Tests du corpus d'entraînement de VOLINE."""

import json
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from construire_corpus import apparier, construire

RACINE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CORPUS = os.path.join(RACINE, "entrainement", "corpus.jsonl")


class TestCorpus(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        code = construire()
        assert code == 0, "construire_corpus a échoué"

    def test_le_corpus_existe_et_est_valide(self):
        self.assertTrue(os.path.exists(CORPUS))
        with open(CORPUS, encoding="utf-8") as fichier:
            exemples = [json.loads(l) for l in fichier if l.strip()]
        self.assertGreaterEqual(len(exemples), 50)

    def test_format_unsloth(self):
        with open(CORPUS, encoding="utf-8") as fichier:
            premier = json.loads(fichier.readline())
        roles = [m["role"] for m in premier["messages"]]
        self.assertEqual(roles, ["system", "user", "assistant"])
        self.assertIn("Voline", premier["messages"][0]["content"])
        self.assertTrue(premier["messages"][1]["content"])
        self.assertTrue(premier["messages"][2]["content"])

    def test_pas_de_doublon(self):
        with open(CORPUS, encoding="utf-8") as fichier:
            exemples = [json.loads(l) for l in fichier if l.strip()]
        questions = [e["messages"][1]["content"].lower() for e in exemples]
        self.assertEqual(len(questions), len(set(questions)))

    def test_lecteur_refuse_une_reponse_sans_question(self):
        with self.assertRaises(ValueError):
            apparier([("assistant", "orphan")])


if __name__ == "__main__":
    unittest.main()
