"""Tests du moteur de recherche par IA (Gemini), tout en simulant le réseau."""

import json
import os
import tempfile
import unittest
from unittest.mock import patch

from voline import api_ia
from voline.recherche import ia


class ReponseFausse:
    """Simule la réponse HTTP renvoyée par l'API Gemini."""

    def __init__(self, donnees: dict):
        self._donnees = donnees

    def read(self) -> bytes:
        return json.dumps(self._donnees).encode("utf-8")

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False


def reponse_gemini(texte: str) -> ReponseFausse:
    return ReponseFausse({
        "candidates": [{"content": {"parts": [{"text": texte}]}}]
    })


class TesterLireCle(unittest.TestCase):
    def tester_cle_absente_renvoie_vide(self):
        with tempfile.TemporaryDirectory() as dossier:
            chemin = os.path.join(dossier, "inexistant.txt")
            self.assertEqual(ia.lire_cle(chemin), "")

    def tester_cle_presente_renvoie_cle(self):
        with tempfile.TemporaryDirectory() as dossier:
            chemin = os.path.join(dossier, "cle_api.txt")
            with open(chemin, "w", encoding="utf-8") as fichier:
                fichier.write("  CLE-TEST-123 \n")
            self.assertEqual(ia.lire_cle(chemin), "CLE-TEST-123")


class TesterInterrogerIa(unittest.TestCase):
    def tester_sans_cle_aucun_appel(self):
        with patch.object(ia.urllib.request, "urlopen") as faux:
            self.assertIsNone(ia.interroger_ia("chat", cle=""))
            faux.assert_not_called()

    def tester_reponse_ia_extraite(self):
        with patch.object(ia.urllib.request, "urlopen",
                          return_value=reponse_gemini("  Un félin domestique. ")):
            resultat = ia.interroger_ia("chat", cle="CLE")
        self.assertEqual(resultat, "Un félin domestique.")

    def tester_echec_reseau_renvoie_none(self):
        with patch.object(ia.urllib.request, "urlopen",
                          side_effect=OSError("pas de reseau")):
            self.assertIsNone(ia.interroger_ia("chat", cle="CLE"))

    def tester_reponse_inattendue_renvoie_none(self):
        with patch.object(ia.urllib.request, "urlopen",
                          return_value=ReponseFausse({"candidates": []})):
            self.assertIsNone(ia.interroger_ia("chat", cle="CLE"))


class TesterChaineRecherche(unittest.TestCase):
    def tester_ia_echoue_secours_prend_le_relais(self):
        with patch.object(ia, "interroger_ia", return_value=None):
            fonction = ia.creer_fonction_recherche("CLE", secours=lambda m: "WIKI")
            self.assertEqual(fonction("chat"), "WIKI")

    def tester_ia_reponse_gagne(self):
        with patch.object(ia, "interroger_ia", return_value="Un félin."):
            fonction = ia.creer_fonction_recherche("CLE", secours=lambda m: "WIKI")
            self.assertEqual(fonction("chat"), "Un félin.")

    def tester_chaine_par_defaut_wikipedia_sans_cle(self):
        # aucun api.json, aucune cle_api.txt : Wikipédia seule
        with patch.object(ia, "lire_cle", return_value=""), \
                patch.object(api_ia, "lire_config", return_value=None):
            fonction, mode = ia.creer_chaine_par_defaut()
        self.assertEqual(mode, "wikipedia")
        self.assertIs(fonction, ia.internet.chercher)

    def tester_chaine_par_defaut_ia_avec_cle(self):
        with patch.object(ia, "lire_cle", return_value="CLE"), \
                patch.object(api_ia, "lire_config", return_value=None):
            fonction, mode = ia.creer_chaine_par_defaut()
        self.assertEqual(mode, "ia")
        self.assertIsNot(fonction, ia.internet.chercher)


class TesterDiscussionAvecIa(unittest.TestCase):
    def tester_discussion_utilise_mode_ia(self):
        from voline.discussion import Discussion
        with tempfile.TemporaryDirectory() as dossier:
            with patch.object(ia, "lire_cle", return_value="CLE"), \
                    patch.object(ia, "interroger_ia",
                                 return_value="Un grand félin doré."):
                discussion = Discussion(
                    dossier_bases=os.path.join(dossier, "bases"),
                    dossier_donnees=os.path.join(dossier, "data"))
                self.assertEqual(discussion.mode_recherche, "ia")
                reponse = discussion.traiter("cherche lion")
            self.assertIn("une IA", reponse)
            entree = discussion.connaissances.definition_de("lion")
            self.assertEqual(entree["etat"], "a_verifier")
            self.assertEqual(entree["origine"], "ia")


if __name__ == "__main__":
    unittest.main()
