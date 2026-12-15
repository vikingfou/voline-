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
    ecole = Scolarite(discussion,
                      dossier_donnees=os.path.join(dossier, "data"),
                      fonction_maitresse=fonction_maitresse)
    ecole.pause = 0.0  # pas d'attente dans les tests
    return ecole


def afficher_qui_arrete_apres(nombre_mots):
    """Fonction afficher qui simule Ctrl+C apres N mots recites."""
    compteur = {"voline": 0}

    def afficher(texte):
        if texte.startswith("VOLINE :"):
            compteur["voline"] += 1
            if compteur["voline"] >= nombre_mots:
                raise KeyboardInterrupt
    return afficher


class TesterEcole(unittest.TestCase):
    def setUp(self):
        self._dossier = tempfile.TemporaryDirectory()
        self.dossier = self._dossier.name

    def tearDown(self):
        self._dossier.cleanup()

    def tester_lecon_enregistre_fiable_origine_ecole(self):
        ecole = creer_scolarite(self.dossier)
        bulletin = ecole.faire_lecon("francais", afficher=lambda t: None)
        self.assertIsNotNone(bulletin)
        for mot, definition in LECONS["francais"][0]["mots"]:
            entree = ecole.discussion.connaissances.definition_de(mot)
            self.assertEqual(entree["definition"], definition)
            self.assertEqual(entree["etat"], "fiable")
            self.assertEqual(entree["origine"], "ecole")

    def tester_ctrl_c_interrompt_la_lecon(self):
        """Ctrl+C apres le 1er mot : le mot est GARDI, on reprendra au 2e."""
        ecole = creer_scolarite(self.dossier)
        bulletin = ecole.faire_lecon(
            "francais", afficher=afficher_qui_arrete_apres(1))
        self.assertTrue(ecole.stop_demande)
        self.assertEqual(ecole.numero_prochaine_lecon("francais"), 0)
        self.assertEqual(ecole.mot_de_depart("francais"), 1)
        self.assertIn("Mots appris : 1", bulletin)
        entree = ecole.discussion.connaissances.definition_de("fiable")
        self.assertEqual(entree["etat"], "fiable")

    def tester_progression_sauvegardee(self):
        ecole = creer_scolarite(self.dossier)
        ecole.faire_lecon("francais", afficher=lambda t: None)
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
        ecole.faire_lecon("francais", afficher=sorties.append)
        self.assertTrue(any("Formulation live." in s for s in sorties))


class TesterLeconsParApi(unittest.TestCase):
    """Quand une API est configuree, c'est l'IA qui cree les lecons."""

    def setUp(self):
        self._dossier = tempfile.TemporaryDirectory()
        self.dossier = self._dossier.name

    def tearDown(self):
        self._dossier.cleanup()

    def creer_ecole_api(self, reponse_api):
        from voline.discussion import Discussion
        discussion = Discussion(
            dossier_bases=os.path.join(self.dossier, "bases"),
            dossier_donnees=os.path.join(self.dossier, "data"),
            fonction_recherche=lambda mot: None)
        ecole = Scolarite(discussion,
                          dossier_donnees=os.path.join(self.dossier, "data"))
        ecole.pause = 0.0
        patchs = [
            patch.object(api_ia, "config_active",
                         return_value={"type": "gemini", "cle": "X"}),
            patch.object(api_ia, "demander", return_value=reponse_api),
        ]
        for p in patchs:
            p.start()
            self.addCleanup(p.stop)
        return ecole

    def tester_fiche_json_valide(self):
        fiche = Scolarite._lire_fiche_json(
            'Voici : [{"mot": "tige", "definition": "un jeune plant"}]'
            " Merci !")
        self.assertEqual(fiche["mots"], [("tige", "un jeune plant")])

    def tester_fiche_json_invalide_renvoie_none(self):
        self.assertIsNone(Scolarite._lire_fiche_json("pas de json ici"))
        self.assertIsNone(Scolarite._lire_fiche_json('[{"mot": ""}]'))

    def tester_lecon_creee_par_api_enregistree_fiable(self):
        reponse = ('[{"mot": "tige", "definition": "un jeune plant"}, '
                   '{"mot": "greffe", "definition": "un bout de plant '
                   'fixe sur un autre"}]')
        ecole = self.creer_ecole_api(reponse)
        bulletin = ecole.faire_lecon("francais", afficher=lambda t: None)
        self.assertIsNotNone(bulletin)
        entree = ecole.discussion.connaissances.definition_de("tige")
        self.assertEqual(entree["definition"], "un jeune plant")
        self.assertEqual(entree["etat"], "fiable")
        self.assertEqual(entree["origine"], "ecole")
        self.assertEqual(ecole.numero_prochaine_lecon("francais"), 1)

    def tester_api_en_panec_fiche_ecrite_de_secours(self):
        ecole = self.creer_ecole_api("Je ne comprends pas la question")
        ecole.faire_lecon("francais", afficher=lambda t: None)
        entree = ecole.discussion.connaissances.definition_de("fiable")
        self.assertEqual(entree["etat"], "fiable")

    def tester_reprise_exacte_dune_fiche_api(self):
        reponse = ('[{"mot": "a", "definition": "lettre 1"}, '
                   '{"mot": "b", "definition": "lettre 2"}, '
                   '{"mot": "c", "definition": "lettre 3"}]')
        ecole = self.creer_ecole_api(reponse)
        # Ctrl+C apres le 2e mot d'une lecon creee par l'IA
        ecole.faire_lecon("francais",
                          afficher=afficher_qui_arrete_apres(2))
        self.assertEqual(ecole.mot_de_depart("francais"), 2)
        # reprise : les mots viennent de la fiche sauvegardee,
        # pas d'un nouvel appel API (la reponse n'en donnerait
        # pas les memes)
        bulletin = ecole.faire_lecon("francais", afficher=lambda t: None)
        self.assertEqual(ecole.numero_prochaine_lecon("francais"), 1)
        entree = ecole.discussion.connaissances.definition_de("c")
        self.assertEqual(entree["definition"], "lettre 3")
        self.assertIn("Mots appris : 1 (c)", bulletin)

    def tester_ecole_sans_fin_avec_api(self):
        """Programme ecrit fini + API disponible = l'ecole continue."""
        ecole = self.creer_ecole_api(
            '[{"mot": "theta", "definition": "perte de '
            'valeur avec le temps"}]')
        ecole.progres["bourse"] = {"lecon": 99, "mot": 0}
        ecole._ecrire_progres()
        self.assertFalse(ecole.programme_termine("bourse"))
        bulletin = ecole.faire_lecon("bourse", afficher=lambda t: None)
        self.assertIsNotNone(bulletin)
        entree = ecole.discussion.connaissances.definition_de("theta")
        self.assertEqual(entree["etat"], "fiable")
        self.assertEqual(ecole.numero_prochaine_lecon("bourse"), 100)

    def tester_chaine_s_arrete_si_api_en_panne_fin_de_programme(self):
        """Programme fini + API qui repond n'importe quoi = la chaine
        s'arrete proprement au lieu de tourner en boucle."""
        ecole = self.creer_ecole_api("reponse sans aucun json")
        ecole.progres["bourse"] = {"lecon": 99, "mot": 0}
        ecole._ecrire_progres()
        sorties = []
        fini = ecole.faire_toutes_les_lecons("bourse",
                                             afficher=sorties.append)
        self.assertFalse(fini)
        self.assertTrue(any("Programme termin" in s for s in sorties))

    def tester_fiche_json_avec_titre_et_guillemets_markdown(self):
        fiche = Scolarite._lire_fiche_json(
            "```json\n{\"titre\": \"La politesse\", \"mots\": "
            '[{"mot": "bonjour", "definition": "salutation polie."}]}'
            "\n```")
        self.assertEqual(fiche["titre"], "La politesse")
        self.assertEqual(fiche["mots"],
                         [("bonjour", "salutation polie")])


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
            "francais", afficher=lambda t: None)
        self.assertTrue(fini)
        self.assertEqual(ecole.numero_prochaine_lecon("francais"),
                         len(LECONS["francais"]))
        self.assertTrue(ecole.programme_termine("francais"))

    def tester_ctrl_c_casse_la_chaine(self):
        ecole = creer_scolarite(self.dossier)
        fini = ecole.faire_toutes_les_lecons(
            "francais", afficher=afficher_qui_arrete_apres(1))
        self.assertFalse(fini)
        self.assertEqual(ecole.numero_prochaine_lecon("francais"), 0)
        self.assertEqual(ecole.mot_de_depart("francais"), 1)


class TesterRepriseAuMotPres(unittest.TestCase):
    def setUp(self):
        self._dossier = tempfile.TemporaryDirectory()
        self.dossier = self._dossier.name

    def tearDown(self):
        self._dossier.cleanup()

    def tester_ctrl_c_milieu_de_lecon_reprend_au_bon_mot(self):
        ecole = creer_scolarite(self.dossier)
        # Ctrl+C apres le 3e mot recite : les 3 mots sont gardes
        ecole.faire_lecon("francais", afficher=afficher_qui_arrete_apres(3))
        self.assertEqual(ecole.numero_prochaine_lecon("francais"), 0)
        self.assertEqual(ecole.mot_de_depart("francais"), 3)

        # relance : la même leçon reprend au 4e mot et la termine
        bulletin = ecole.faire_lecon("francais", afficher=lambda t: None)
        self.assertEqual(ecole.numero_prochaine_lecon("francais"), 1)
        self.assertIn("Mots appris : 3", bulletin)
        mots_renseignés = [mot for mot, _ in LECONS["francais"][0]["mots"]]
        # les 6 mots sont bien tous connus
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
        ecole.faire_lecon("francais", afficher=lambda t: None)
        for question, mot in [("c'est quoi fiable ?", "fiable"),
                              ("que signifie forte ?", "forte"),
                              ("c'est quoi rapide ?", "rapide")]:
            reponse = ecole.discussion.traiter(question)
            self.assertIn(mot, reponse.lower(), question)
            self.assertNotIn("ne connais pas", reponse.lower(),
                             f"{question} doit recevoir une vraie réponse")
