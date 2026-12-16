"""Tests du serveur llama.cpp comme cerveau (mode GPU recommande)."""

import io
import json
import os
import sys
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from voline.moteur import (ErreurMoteur, MoteurServeur, creer_moteur,
                           serveur_disponible)


class FausseReponse(io.BytesIO):
    """Un faux resultat HTTP qui contient une reponse OpenAI."""

    def __enter__(self):
        return self

    def __exit__(self, *args):
        self.close()


class TesterMoteurServeur(unittest.TestCase):
    def setUp(self):
        self.serveur = MoteurServeur("http://127.0.0.1:8080/",
                                     "Tu es Voline.")

    def test_reponse_lue_du_serveur(self):
        sortie = json.dumps({
            "choices": [{"message": {
                "role": "assistant",
                "content": "  Salut ! Moi c'est Voline. "}}]
        }).encode("utf-8")
        with mock.patch("voline.moteur.urllib.request.urlopen",
                        return_value=FausseReponse(sortie)):
            reponse = self.serveur.generer("salut")
        self.assertEqual(reponse, "Salut ! Moi c'est Voline.")

    def test_historique_transmis_avec_roles(self):
        sortie = json.dumps({
            "choices": [{"message": {"role": "assistant", "content": "ok"}}]
        }).encode("utf-8")
        capture = {}

        def faux_urlopen(requete, timeout=0):
            capture["corps"] = json.loads(requete.data.decode("utf-8"))
            return FausseReponse(sortie)

        with mock.patch("voline.moteur.urllib.request.urlopen",
                        side_effect=faux_urlopen):
            self.serveur.generer("et apres ?", historique=[
                {"role": "utilisateur", "contenu": "salut"},
                {"role": "voline", "contenu": "hello"},
                {"role": "utilisateur", "contenu": "et apres ?"},
            ])
        messages = capture["corps"]["messages"]
        self.assertEqual(messages[0]["role"], "system")
        self.assertEqual(messages[1]["role"], "user")
        self.assertEqual(messages[2]["role"], "assistant")
        self.assertEqual(messages[-1]["role"], "user")


class TesterFabriqueCerveau(unittest.TestCase):
    def test_serveur_injoignable_renvoie_erreur(self):
        config = {"serveur": "http://127.0.0.1:1"}
        with self.assertRaises(ErreurMoteur):
            creer_moteur(config, "systeme")

    def test_serveur_choisi_quand_disponible(self):
        config = {"serveur": "http://127.0.0.1:8080",
                  "temperature": 0.5}
        with mock.patch("voline.moteur.serveur_disponible",
                        return_value=True):
            moteur = creer_moteur(config, "systeme")
        self.assertIsInstance(moteur, MoteurServeur)
        self.assertEqual(moteur.url, "http://127.0.0.1:8080")

    def test_fichier_absent_renvoie_erreur(self):
        config = {"serveur": "", "modele": "nulle_part/voline.gguf"}
        with self.assertRaises(ErreurMoteur):
            creer_moteur(config, "systeme")

    def test_serveur_injoignable_verifie(self):
        self.assertFalse(serveur_disponible("http://127.0.0.1:1"))


if __name__ == "__main__":
    unittest.main()


class TesterAutoDetection(unittest.TestCase):
    def test_le_premier_modele_est_detecte_tout_seul(self):
        liste = json.dumps({
            "data": [{"id": "hf.co/OpenLLM-France/Luciole-8B-Instruct-1.1-GGUF:Q4_K_M"}]
        }).encode("utf-8")
        with mock.patch("voline.moteur.urllib.request.urlopen",
                        return_value=FausseReponse(liste)):
            moteur = MoteurServeur("http://127.0.0.1:11434", "systeme")
        self.assertEqual(moteur.modele,
                         "hf.co/OpenLLM-France/Luciole-8B-Instruct-1.1-GGUF:Q4_K_M")

    def test_erreur_http_explique_le_probleme(self):
        import urllib.error
        moteur = MoteurServeur("http://127.0.0.1:8080", "systeme",
                               modele="voline")
        erreur = urllib.error.HTTPError(
            "url", 404, "Not Found", {}, io.BytesIO(b"model not found"))
        with mock.patch("voline.moteur.urllib.request.urlopen",
                        side_effect=erreur):
            with self.assertRaises(ErreurMoteur) as attrape:
                moteur.generer("salut")
        self.assertIn("404", str(attrape.exception))
