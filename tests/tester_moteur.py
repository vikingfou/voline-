"""Tests du moteur de VOLINE, sans vrai GGUF (llama_cpp simulé)."""

import os
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from voline.moteur import Moteur, creer_moteur, ErreurMoteur, MESSAGE_MODELE_MANQUANT


class FauxLLM:
    def __init__(self, reponse="ok"):
        self.reponse = reponse
        self.messages_recus = {}
        self.kwargs_recus = {}

    def create_chat_completion(self, messages=None, **kwargs):
        self.messages_recus = list(messages)
        self.kwargs_recus = kwargs
        return {"choices": [{"message": {"content": self.reponse}}]}


class TestMoteur(unittest.TestCase):
    def test_erreur_si_modele_absent(self):
        with self.assertRaises(ErreurMoteur) as contexte:
            Moteur({"modele": "nulle-part/cerveau.gguf"}, "prompt")
        self.assertIn("python telecharger_modele.py", str(contexte.exception))

    def test_message_modele_manquant_mentionne_les_deux_etapes(self):
        self.assertIn("telecharger_modele.py", MESSAGE_MODELE_MANQUANT)
        self.assertIn("llama-cpp-python", MESSAGE_MODELE_MANQUANT)

    def test_generer_avec_llama_simule(self):
        faux = FauxLLM("  Salut toi !  ")
        with tempfile.NamedTemporaryFile(suffix=".gguf", delete=False) as fichier:
            chemin = fichier.name
        try:
            with mock.patch("llama_cpp.Llama") as classe_llm:
                classe_llm.return_value = faux
                moteur = Moteur(
                    {"modele": chemin, "contexte": 512, "temperature": 0.5,
                     "top_p": 0.9, "max_reponse": 64, "threads": 2},
                    "PROMPT")
            classe_llm.assert_called_once()
            kwargs = classe_llm.call_args.kwargs
            self.assertEqual(kwargs["model_path"], chemin)
            self.assertEqual(kwargs["n_ctx"], 512)
            self.assertEqual(kwargs["n_gpu_layers"], -1)
            self.assertEqual(kwargs["n_threads"], 2)

            reponse = moteur.generer(
                [{"role": "user", "contenu": "coucou"},
                 {"role": "assistant", "contenu": "hey"}],
                "Ce que tu sais de ton interlocuteur : prenom : Antonin.")
            self.assertEqual(reponse, "Salut toi !")

            envoyes = faux.messages_recus
            self.assertEqual(envoyes[0]["role"], "system")
            self.assertIn("PROMPT", envoyes[0]["content"])
            self.assertIn("prenom : Antonin", envoyes[0]["content"])
            self.assertEqual(envoyes[1], {"role": "user", "content": "coucou"})
            self.assertEqual(envoyes[2], {"role": "assistant", "content": "hey"})
            self.assertEqual(faux.kwargs_recus["temperature"], 0.5)
            self.assertEqual(faux.kwargs_recus["max_tokens"], 64)
        finally:
            os.unlink(chemin)

    def test_historique_role_inconnu_devient_user(self):
        faux = FauxLLM()
        with tempfile.NamedTemporaryFile(suffix=".gguf", delete=False) as fichier:
            chemin = fichier.name
        try:
            with mock.patch("llama_cpp.Llama") as classe_llm:
                classe_llm.return_value = faux
                moteur = Moteur({"modele": chemin}, "P")
            moteur.generer([{"role": "chose", "contenu": "bizarre"}])
            self.assertEqual(
                faux.messages_recus[1],
                {"role": "user", "content": "bizarre"})
        finally:
            os.unlink(chemin)

    def test_creer_moteur_est_une_factory(self):
        with self.assertRaises(ErreurMoteur):
            creer_moteur({"modele": "absent.gguf"}, "P")


if __name__ == "__main__":
    unittest.main()
