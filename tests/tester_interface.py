"""Tests de l'interface graphique : textes affichés et, si un écran
est disponible, construction réelle de la fenêtre."""

import os
import tempfile
import unittest

from voline.interface import texte


class TesterTextesInterface(unittest.TestCase):
    def setUp(self):
        self._dossier = tempfile.TemporaryDirectory()
        self.ajouter = self._dossier.name
        self.fermer = self._dossier.cleanup

    def tearDown(self):
        self.fermer()

    def creer_connaissances(self):
        from voline.connaissances.base import BaseConnaissances
        chemin = os.path.join(self.ajouter, "connaissances.sqlite")
        return BaseConnaissances(chemin)

    def tester_connaissances_vides(self):
        self.assertEqual(texte.connaissances_texte(self.creer_connaissances()),
                         "VOLINE ne connaît encore aucune définition.")

    def tester_connaissances_avec_etats(self):
        base = self.creer_connaissances()
        base.definir("bourse", "marché", etat="fiable", origine="utilisateur")
        base.definir("rsi", "indicateur", etat="a_verifier", origine="ia")
        rendu = texte.connaissances_texte(base)
        self.assertIn("bourse = marché  [FIABLE]", rendu)
        self.assertIn("rsi = indicateur  [à vérifier]", rendu)

    def tester_profil_vide(self):
        self.assertEqual(texte.profil_texte({}),
                         "VOLINE ne sait encore rien de toi.")

    def tester_profil_rempli(self):
        rendu = texte.profil_texte({"prenom": "Kevin"})
        self.assertIn("prenom : Kevin", rendu)

    def tester_aide_mentionne_les_commandes(self):
        rendu = texte.aide_texte()
        for mot in ("/connaissances", "/profil", "/effacer", "/quit",
                    "cherche"):
            self.assertIn(mot, rendu)


def affichage_disponible() -> bool:
    """Vrai si on peut vraiment ouvrir une fenêtre tkinter ici."""
    try:
        import tkinter
        racine = tkinter.Tk()
        racine.destroy()
        return True
    except Exception:
        return False


@unittest.skipUnless(affichage_disponible(),
                     "aucun affichage graphique disponible ici")
class TesterFenetreReelle(unittest.TestCase):
    """Ne tourne que sur un PC avec écran (chez toi, pas dans le cloud)."""

    def tester_fenetre_se_construit_et_affiche(self):
        from voline.discussion import Discussion
        from voline.interface.fenetre import FenetreVoline
        with tempfile.TemporaryDirectory() as dossier:
            discussion = Discussion(
                dossier_bases=os.path.join(dossier, "bases"),
                dossier_donnees=os.path.join(dossier, "data"),
                fonction_recherche=lambda mot: None)
            fenetre = FenetreVoline(discussion)
            fenetre.afficher("Test de message.", "voline")
            contenu = fenetre.messages.get("1.0", "end")
            self.assertIn("VOLINE : ", contenu)
            self.assertIn("Test de message.", contenu)
            fenetre.quitter()


if __name__ == "__main__":
    unittest.main()
