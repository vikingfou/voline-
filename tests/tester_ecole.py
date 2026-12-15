"""Tests de l'API universelle et de l'école de VOLINE."""

import os
import tempfile
import unittest
from unittest.mock import patch

from voline import api_ia
from voline.ecole.lecons import LECONS
from voline.ecole.scolarite import Scolarite


class TesterApiUniverselle(unittest.TestCase):
    def tester_sans_config_renvoie_none(self):
        with tempfile.TemporaryDirectory() as dossier:
            chemin = os.path.join(dossier, "api.json")
            self.assertIsNone(api_ia.lire_config(chemin))

    def tester_config_gemini_valide(self):
        with tempfile.TemporaryDirectory() as dossier:
            chemin = os.path.join(dossier, "api.json")
            with open(chemin, "w", encoding="utf-8") as fichier:
                fichier.write('{"type": "gemini", "cle": "CLE-123"}')
            config = api_ia.lire_config(chemin)
        self.assertEqual(config["type"], "gemini")
        self.assertEqual(config["cle"], "CLE-123")
        self.assertEqual(config["modele"], "")

    def tester_type_inconnu_refuse(self):
        with tempfile.TemporaryDirectory() as dossier:
            chemin = os.path.join(dossier, "api.json")
            with open(chemin, "w", encoding="utf-8") as fichier:
                fichier.write('{"type": "magie", "cle": "X"}')
            self.assertIsNone(api_ia.lire_config(chemin))

    def tester_sans_cle_refuse(self):
        with tempfile.TemporaryDirectory() as dossier:
            chemin = os.path.join(dossier, "api.json")
            with open(chemin, "w", encoding="utf-8") as fichier:
                fichier.write('{"type": "openai", "cle": "  "}')
            self.assertIsNone(api_ia.lire_config(chemin))

    def tester_demander_openai_reponse_extraite(self):
        config = {"type": "openai", "cle": "CLE", "modele": "m", "url": ""}
        with patch.object(api_ia.urllib.request, "urlopen") as faux:
            faux.return_value.__enter__.return_value.read.return_value = (
                b'{"choices": [{"message": {"content": "  Voila.  "}}]}')
            resultat = api_ia.demander("bonjour", systeme="Tu aides Voline.",
                                   config=config)
        self.assertEqual(resultat, "Voila.")
        import json
        requete = faux.call_args.args[0]          # l'objet Request
        corps = json.loads(requete.data.decode("utf-8"))
        self.assertEqual(corps["model"], "m")
        self.assertEqual(corps["messages"][0]["role"], "system")
        self.assertIn("Bearer CLE", requete.headers["Authorization"])

    def tester_demander_sans_config_renvoie_none(self):
        with patch.object(api_ia, "config_active", return_value=None):
            self.assertIsNone(api_ia.demander("bonjour"))

    def tester_echec_reseau_renvoie_none(self):
        config = {"type": "openai", "cle": "CLE", "modele": "m", "url": ""}
        with patch.object(api_ia.urllib.request, "urlopen",
                          side_effect=OSError("pas de reseau")):
            self.assertIsNone(api_ia.demander("bonjour", config=config))



class TesterLecons(unittest.TestCase):
    def tester_structure_complete(self):
        for matiere, lecons in LECONS.items():
            self.assertTrue(lecons, f"{matiere} doit avoir des lecons")
            for lecon in lecons:
                self.assertTrue(lecon["titre"])
                self.assertTrue(lecon["regle"])
                self.assertTrue(lecon["question"])
                for mot, definition in lecon["mots"]:
                    self.assertTrue(mot and definition)


def creer_scolarite(dossier, fonction_maitresse=lambda c: ""):
    from voline.discussion import Discussion
    discussion = Discussion(
        dossier_bases=os.path.join(dossier, "bases"),
        dossier_donnees=os.path.join(dossier, "data"),
        fonction_recherche=lambda mot: None)
    return Scolarite(discussion,
                     dossier_donnees=os.path.join(dossier, "data"),
                     fonction_maitresse=fonction_maitresse)


class TesterEcole(unittest.TestCase):
    def setUp(self):
        self._dossier = tempfile.TemporaryDirectory()
        self.dossier = self._dossier.name

    def tearDown(self):
        self._dossier.cleanup()

    def tester_lecon_enregistre_fiable_origine_ecole(self):
        ecole = creer_scolarite(self.dossier)
        entrez = lambda texte: ""  # avance sans jamais dire stop
        bulletin = ecole.faire_lecon("francais", afficher=lambda t: None,
                                     ecouter=entrez)
        self.assertIsNotNone(bulletin)
        for mot, definition in LECONS["francais"][0]["mots"]:
            entree = ecole.discussion.connaissances.definition_de(mot)
            self.assertEqual(entree["definition"], definition)
            self.assertEqual(entree["etat"], "fiable")
            self.assertEqual(entree["origine"], "ecole")

    def tester_stop_interrompt_la_lecon(self):
        ecole = creer_scolarite(self.dossier)
        reponses = iter(["stop"])
        bulletin = ecole.faire_lecon("francais", afficher=lambda t: None,
                                     ecouter=lambda t: next(reponses))
        # stop a la validation du premier mot : le mot n'est pas valide,
        # il sera re-presente ; meme lecon
        self.assertEqual(ecole.numero_prochaine_lecon("francais"), 0)
        self.assertEqual(ecole.mot_de_depart("francais"), 1)
        self.assertIn("Mots appris : 1", bulletin)

    def tester_progression_sauvegardee(self):
        ecole = creer_scolarite(self.dossier)
        ecole.faire_lecon("francais", afficher=lambda t: None,
                          ecouter=lambda t: "")
        nouveau = Scolarite(
            ecole.discussion,
            dossier_donnees=os.path.join(self.dossier, "data"),
            fonction_maitresse=lambda c: "")
        self.assertEqual(nouveau.numero_prochaine_lecon("francais"), 1)

    def tester_matiere_inconnue(self):
        ecole = creer_scolarite(self.dossier)
        sorties = []
        bulletin = ecole.faire_lecon("cuisine", afficher=sorties.append)
        self.assertIsNone(bulletin)
        self.assertTrue(any("cuisine" in s for s in sorties))

    def tester_maitresse_par_api_utilise_ses_mots(self):
        ecole = creer_scolarite(
            self.dossier, fonction_maitresse=lambda c: "Formulation live.")
        sorties = []
        ecole.faire_lecon("francais", afficher=sorties.append,
                          ecouter=lambda t: "stop")
        self.assertTrue(any("Formulation live." in s for s in sorties))


if __name__ == "__main__":
    unittest.main()


class TesterLeconsEnchainees(unittest.TestCase):
    def setUp(self):
        self._dossier = tempfile.TemporaryDirectory()
        self.dossier = self._dossier.name

    def tearDown(self):
        self._dossier.cleanup()

    def tester_toutes_les_lecons_s_enchainent(self):
        ecole = creer_scolarite(self.dossier)
        fini = ecole.faire_toutes_les_lecons(
            "francais", afficher=lambda t: None, ecouter=lambda t: "")
        self.assertTrue(fini)
        self.assertEqual(ecole.numero_prochaine_lecon("francais"),
                         len(LECONS["francais"]))
        self.assertTrue(ecole.programme_termine("francais"))

    def tester_stop_casse_la_chaine(self):
        ecole = creer_scolarite(self.dossier)
        fini = ecole.faire_toutes_les_lecons(
            "francais", afficher=lambda t: None,
            ecouter=lambda t: "stop")
        self.assertFalse(fini)
        self.assertEqual(ecole.numero_prochaine_lecon("francais"), 0)
        self.assertEqual(ecole.mot_de_depart("francais"), 1)


class TesterRepriseAuMotPres(unittest.TestCase):
    def setUp(self):
        self._dossier = tempfile.TemporaryDirectory()
        self.dossier = self._dossier.name

    def tearDown(self):
        self._dossier.cleanup()

    def tester_stop_milieu_de_lecon_reprend_au_bon_mot(self):
        ecole = creer_scolarite(self.dossier)
        # avance 3 mots puis stop : entre = 2 avances + 1 stop
        reponses = iter(["", "", "stop"])
        ecole.faire_lecon("francais", afficher=lambda t: None,
                          ecouter=lambda t: next(reponses))
        self.assertEqual(ecole.numero_prochaine_lecon("francais"), 0)
        # deux mots valides, le troisieme presente mais non valide :
        # il sera re-propose
        self.assertEqual(ecole.mot_de_depart("francais"), 3)
        # rien de plus a verifier ici : la suite est teste par la relance

        # relance : la même leçon reprend au 4e mot
        ecoutés = []
        bulletin = ecole.faire_lecon(
            "francais", afficher=lambda t: None,
            ecouter=lambda t: (ecoutés.append(t) or ""))
        self.assertEqual(ecole.numero_prochaine_lecon("francais"), 1)
        mots_renseignés = [mot for mot, _ in LECONS["francais"][0]["mots"]]
        # les 6 mots sont bien tous connus, dont les 3 derniers re-présentés
        for mot in mots_renseignés:
            entree = ecole.discussion.connaissances.definition_de(mot)
            self.assertTrue(entree["definition"], mot)




class TesterMotsEcoleDansLaConversation(unittest.TestCase):
    def setUp(self):
        self._dossier = tempfile.TemporaryDirectory()
        self.dossier = self._dossier.name

    def tearDown(self):
        self._dossier.cleanup()

    def tester_voline_repond_aux_mots_de_lecole(self):
        ecole = creer_scolarite(self.dossier)
        ecole.faire_lecon("francais", afficher=lambda t: None,
                          ecouter=lambda t: "")
        for question, mot in [("c'est quoi fiable ?", "fiable"),
                              ("que signifie forte ?", "forte"),
                              ("c'est quoi rapide ?", "rapide")]:
            reponse = ecole.discussion.traiter(question)
            self.assertIn(mot, reponse.lower(), question)
            self.assertNotIn("ne connais pas", reponse.lower(),
                             f"{question} doit recevoir une vraie réponse")
