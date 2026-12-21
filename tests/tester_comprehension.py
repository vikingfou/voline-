"""Tests du moteur de compréhension (intentions)."""

import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from voline.comprehension.intentions import intention
from voline.linguistique.analyse import retirer_accents


class TesterSansAccents(unittest.TestCase):
    def test_retire_les_accents(self):
        self.assertEqual(retirer_accents("félin"), "felin")
        self.assertEqual(retirer_accents("à côté"), "a cote")
        self.assertEqual(retirer_accents("ça va"), "ca va")
        self.assertEqual(retirer_accents(""), "")


class TestIntentions(unittest.TestCase):
    def test_salutations(self):
        self.assertEqual(intention("Salut !")["type"], "salutation")
        self.assertEqual(intention("bonjour")["type"], "salutation")
        self.assertEqual(intention("hey")["type"], "salutation")

    def test_annonces_de_question_sans_contenu(self):
        # « dis moi j'ai une question » (cas reel de vif, avec la
        # faute de frappe) annonce une question : on ecoute, c'est tout.
        for phrase in ("j'ai une question", "j ai une question",
                       "dit moi j'ai une question", "dis moi",
                       "dis-moi", "ecoute moi", "écoute",
                       "je te pose une question", "attends",
                       "salut dis moi"):
            self.assertEqual(intention(phrase)["type"], "annonce",
                             msg=phrase)

    def test_une_annonce_avec_sujet_n_est_pas_une_annonce(self):
        # La il y a du contenu : la phrase suit son chemin normal.
        self.assertNotEqual(intention("j'ai une question sur le RSI")["type"],
                            "annonce")
        self.assertNotEqual(intention("dis moi combien fait 2 plus 2")["type"],
                            "annonce")

    def test_etat(self):
        self.assertEqual(intention("comment ça va ?")["type"], "etat")
        self.assertEqual(intention("ça va ?")["type"], "etat")

    def test_etat_sans_accents_ni_orthographe(self):
        self.assertEqual(intention("ca va")["type"], "etat")
        self.assertEqual(intention("sa va")["type"], "etat")
        self.assertEqual(intention("comment ca va")["type"], "etat")

    def test_etat_utilisateur_parle_de_lui(self):
        for phrase in ("ca va de mon coter", "ça va de mon côté",
                       "moi ca va", "ca va et toi", "je vais bien",
                       "tout va bien"):
            self.assertEqual(intention(phrase)["type"], "etat_utilisateur",
                             phrase)

    def test_etat_utilisateur_bien_ou_mal(self):
        self.assertEqual(
            intention("ca va de mon coter")["signe"], "bien")
        self.assertEqual(
            intention("je vais pas mal")["signe"], "bien")
        self.assertEqual(
            intention("ca va pas de mon cote")["signe"], "mal")
        self.assertEqual(
            intention("je vais mal")["signe"], "mal")

    def test_etat_restre_aux_questions_sur_elle(self):
        # sans indice « moi / mon côté », c'est elle qu'on interroge
        self.assertEqual(intention("ca va")["type"], "etat")
        self.assertEqual(intention("comment ca va")["type"], "etat")

    def test_prenom(self):
        resultat = intention("je m'appelle Antonin")
        self.assertEqual(resultat["type"], "prenom")
        self.assertEqual(resultat["valeur"], "antonin")

    def test_question_definition(self):
        resultat = intention("c'est quoi un chat ?")
        self.assertEqual(resultat["type"], "question_definition")
        self.assertEqual(resultat["sujet"], "chat")

        resultat = intention("qu'est-ce que la bourse ?")
        self.assertEqual(resultat["type"], "question_definition")
        self.assertEqual(resultat["sujet"], "bourse")

        resultat = intention("que signifie volatilité ?")
        self.assertEqual(resultat["type"], "question_definition")
        self.assertEqual(resultat["sujet"], "volatilité")

    def test_affirmation_apprentissage(self):
        resultat = intention("le chat est un animal")
        self.assertEqual(resultat["type"], "affirmation")
        self.assertEqual(resultat["sujet"], "chat")
        self.assertEqual(resultat["definition"], "animal")

        resultat = intention("la bourse est un marché")
        self.assertEqual(resultat["type"], "affirmation")
        self.assertEqual(resultat["sujet"], "bourse")
        self.assertEqual(resultat["definition"], "marché")

    def test_les_paves_ne_sont_pas_des_lecons(self):
        """Une longue réflexion contenant "est" ou "c'est" doit partir
        au cerveau (inconnu), pas finir dans le carnet d'apprentissage.
        Cas réels rencontrés avec des interlocuteurs extérieurs."""
        pave = ("Mais voici une idée que je voudrais explorer avec toi : "
                "si ton créateur te connectait à plusieurs systèmes "
                "indépendants, considérerais-tu cet ensemble comme une "
                "seule intelligence ou comme plusieurs intelligences "
                "collaborant entre elles ?")
        self.assertEqual(intention(pave)["type"], "inconnu")

        message = ("Bien vu pour le flou — je crois que je cherche des "
                   "portes. Une réponse ça ferme le sujet, mais ton "
                   "jardin, c'est rare, ça. Si demain vif te donnait le "
                   "pouvoir de garder une seule chose de chaque journée, "
                   "qu'est-ce que tu garderais ?")
        self.assertEqual(intention(message)["type"], "inconnu")

        # Une vraie question qui contient "est" n'est pas une leçon
        self.assertEqual(intention("tu penses que c'est vrai ?")["type"],
                         "inconnu")

    def test_les_questions_deguisees_ne_sont_pas_des_lecons(self):
        """« le prix là, c'est combien » ressemble à « X c'est Y » :
        c'est pourtant une question (cas réel de vif dans Stella, elle
        avait voulu l'« enregistrer »)."""
        self.assertEqual(intention("le prix là, c'est combien")["type"],
                         "inconnu")
        self.assertEqual(intention("le nasdaq c'est quel niveau")["type"],
                         "inconnu")
        self.assertEqual(
            intention("ton graphique c'est comment en ce moment")["type"],
            "inconnu")
        # une vraie leçon sans mot interrogatif reste une leçon
        self.assertEqual(intention("le nasdaq est un indice")["type"],
                         "affirmation")

    def test_validation_et_contradiction(self):
        self.assertEqual(intention("c'est vrai")["type"], "validation")
        self.assertEqual(intention("exact")["type"], "validation")
        self.assertEqual(intention("c'est faux")["type"], "contradiction")

    def test_recherche(self):
        resultat = intention("cherche guillemets")
        self.assertEqual(resultat["type"], "recherche")
        self.assertEqual(resultat["sujet"], "guillemets")

    def test_merci(self):
        self.assertEqual(intention("merci beaucoup")["type"], "merci")

    def test_inconnu(self):
        self.assertEqual(intention("je mange une pomme verte")["type"], "inconnu")

    def test_vide(self):
        self.assertEqual(intention("   ")["type"], "vide")


if __name__ == "__main__":
    unittest.main()
