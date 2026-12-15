"""Tests de la banque de formulations du phraseur.

Chaque type de réponse possède plusieurs formulations : on vérifie ici
que toutes gardent les informations importantes (le mot, l'instruction,
le niveau de confiance) et que Voline ne répète pas toujours pareil.
"""

import unittest

from voline.generation import phraseur

NOMBRES_TIRS = 60


class TesterBanqueDeFormulations(unittest.TestCase):
    def setUp(self):
        phraseur.fixer_aleatoire(42)

    def tearDown(self):
        # On rend le hasard à nouveau imprévisible pour les autres tests.
        phraseur.fixer_aleatoire()

    # ---- chaque formulation garde les informations utiles ----------------

    def test_salutation_se_presente_et_demande_le_prenom(self):
        for graine in range(NOMBRES_TIRS):
            phraseur.fixer_aleatoire(graine)
            reponse = phraseur.reponse_salutation()
            self.assertIn("Voline", reponse)
            self.assertIn("t'appelles", reponse)

    def test_salutation_avec_prenom_le_rend(self):
        for graine in range(NOMBRES_TIRS):
            phraseur.fixer_aleatoire(graine)
            reponse = phraseur.reponse_salutation("Antonin")
            self.assertIn("Antonin", reponse)

    def test_prenom_repare_le_prenom(self):
        for graine in range(NOMBRES_TIRS):
            phraseur.fixer_aleatoire(graine)
            self.assertIn("Antonin", phraseur.reponse_prenom("Antonin"))

    def test_etat_rend_le_prenom(self):
        for graine in range(NOMBRES_TIRS):
            phraseur.fixer_aleatoire(graine)
            reponse = phraseur.reponse_etat("Antonin")
            self.assertIn("Antonin", reponse)
            self.assertIn("toi", reponse.lower())

    def test_etat_utilisateur_reagit_a_lui(self):
        for graine in range(NOMBRES_TIRS):
            phraseur.fixer_aleatoire(graine)
            reponse = phraseur.reponse_etat_utilisateur("Antonin")
            self.assertIn("Antonin", reponse)
            self.assertIn("contente", reponse.lower())

    def test_inquietude_ecoute(self):
        for graine in range(NOMBRES_TIRS):
            phraseur.fixer_aleatoire(graine)
            reponse = phraseur.reponse_inquietude("Antonin")
            self.assertIn("Antonin", reponse)
            self.assertIn("t'écoute", reponse)

    def test_identite_dit_voline(self):
        for graine in range(NOMBRES_TIRS):
            phraseur.fixer_aleatoire(graine)
            self.assertIn("Voline", phraseur.reponse_identite())

    def test_inconnue_propose_toujours_d_apprendre_ou_chercher(self):
        for graine in range(NOMBRES_TIRS):
            phraseur.fixer_aleatoire(graine)
            reponse = phraseur.reponse_inconnue("guillemet")
            self.assertIn("guillemet", reponse)
            self.assertIn("guillemet est ...", reponse)
            self.assertIn("cherche guillemet", reponse)

    def test_apprentissage_confirme_le_mot_et_le_statut(self):
        for graine in range(NOMBRES_TIRS):
            phraseur.fixer_aleatoire(graine)
            reponse = phraseur.reponse_apprentissage("chat", "félin")
            self.assertIn("chat", reponse)
            self.assertIn("félin", reponse)
            self.assertIn("entendu", reponse)
            self.assertIn("c'est vrai", reponse)

    def test_validation_parle_de_fiable(self):
        for graine in range(NOMBRES_TIRS):
            phraseur.fixer_aleatoire(graine)
            reponse = phraseur.reponse_validation("chat")
            self.assertIn("chat", reponse)
            self.assertIn("fiable", reponse)

    def test_contradiction_dit_qu_elle_oublie(self):
        for graine in range(NOMBRES_TIRS):
            phraseur.fixer_aleatoire(graine)
            reponse = phraseur.reponse_contradiction("chat")
            self.assertIn("chat", reponse)
            self.assertIn("oublie", reponse.lower())

    def test_recherche_trouvee_cite_la_source_et_le_resume(self):
        for graine in range(NOMBRES_TIRS):
            phraseur.fixer_aleatoire(graine)
            reponse = phraseur.reponse_recherche_trouvee(
                "chat", "Le chat est un félin.")
            self.assertIn("Internet", reponse)
            self.assertIn("chat", reponse)
            self.assertIn("Le chat est un félin.", reponse)
            self.assertIn("à vérifier", reponse)

    def test_recherche_trouvee_avec_autre_source(self):
        for graine in range(NOMBRES_TIRS):
            phraseur.fixer_aleatoire(graine)
            reponse = phraseur.reponse_recherche_trouvee(
                "chat", "Un félin.", source="une IA")
            self.assertIn("une IA", reponse)
            self.assertIn("à vérifier", reponse)

    def test_recherche_echouee_le_dit_clairement(self):
        for graine in range(NOMBRES_TIRS):
            phraseur.fixer_aleatoire(graine)
            reponse = phraseur.reponse_recherche_echouee("chat")
            self.assertIn("pas réussi", reponse)
            self.assertIn("chat", reponse)

    def test_merci_rend_le_prenom(self):
        for graine in range(NOMBRES_TIRS):
            phraseur.fixer_aleatoire(graine)
            self.assertIn("Antonin", phraseur.reponse_merci("Antonin"))
            self.assertTrue(phraseur.reponse_merci())

    # ---- la phrase accordée reste au début de la définition --------------

    def test_definition_genree_commence_par_le_bon_article(self):
        for graine in range(NOMBRES_TIRS):
            phraseur.fixer_aleatoire(graine)
            reponse = phraseur.reponse_definition(
                "table", "meuble avec des pieds", "fiable",
                genre="f", categorie="nom", genre_premier_mot="m")
            self.assertTrue(reponse.startswith("Une table"))
            self.assertIn("un meuble avec des pieds", reponse)

    def test_definition_genree_masculine(self):
        for graine in range(NOMBRES_TIRS):
            phraseur.fixer_aleatoire(graine)
            reponse = phraseur.reponse_definition(
                "chat", "félin domestique", "fiable",
                genre="m", categorie="nom", genre_premier_mot="m")
            self.assertTrue(reponse.startswith("Un chat"))
            self.assertIn("un félin domestique", reponse)

    def test_definition_entendu_annonce_sa_source(self):
        for graine in range(NOMBRES_TIRS):
            phraseur.fixer_aleatoire(graine)
            reponse = phraseur.reponse_definition(
                "chat", "félin domestique", "entendu")
            self.assertIn("tu m'as appris", reponse)
            self.assertIn("félin domestique", reponse)

    def test_definition_a_verifier_annonce_internet(self):
        for graine in range(NOMBRES_TIRS):
            phraseur.fixer_aleatoire(graine)
            reponse = phraseur.reponse_definition(
                "rsi", "indicateur technique", "a_verifier")
            self.assertIn("Internet", reponse)
            self.assertIn("indicateur technique", reponse)

    def test_definition_sans_genre_reste_au_style_glossaire(self):
        for graine in range(NOMBRES_TIRS):
            phraseur.fixer_aleatoire(graine)
            reponse = phraseur.reponse_definition(
                "rsi", "indicateur technique", "fiable")
            self.assertIn("rsi", reponse.lower())
            self.assertIn("indicateur technique", reponse)

    # ---- le mot redemandé tout de suite : le pronom prend le relais ------

    def test_deja_vu_garde_le_mot_et_la_definition(self):
        for graine in range(NOMBRES_TIRS):
            phraseur.fixer_aleatoire(graine)
            reponse = phraseur.reponse_deja_vu(
                "table", "meuble avec des pieds", genre="f")
            self.assertIn("table", reponse.lower())
            self.assertIn("meuble avec des pieds", reponse)

    def test_deja_vu_utilise_le_pronom_du_bon_genre(self):
        vus = set()
        for graine in range(NOMBRES_TIRS):
            phraseur.fixer_aleatoire(graine)
            vus.add(phraseur.reponse_deja_vu(
                "table", "meuble", genre="f"))
        self.assertTrue(any("Elle" in v for v in vus),
                        "Le pronom féminin n'est jamais sorti")
        vus = set()
        for graine in range(NOMBRES_TIRS):
            phraseur.fixer_aleatoire(graine)
            vus.add(phraseur.reponse_deja_vu("chat", "félin", genre="m"))
        self.assertTrue(any("Il " in v for v in vus),
                        "Le pronom masculin n'est jamais sorti")
        vus = set()
        for graine in range(NOMBRES_TIRS):
            phraseur.fixer_aleatoire(graine)
            vus.add(phraseur.reponse_deja_vu("rsi", "un indicateur"))
        self.assertTrue(any("Ça " in v for v in vus),
                        "Le pronom neutre n'est jamais sorti")

    # ---- le moteur de réaction : elle ne reste jamais muette ------------

    def test_reaction_mot_rebondit_avec_sa_connaissance(self):
        for graine in range(NOMBRES_TIRS):
            phraseur.fixer_aleatoire(graine)
            reponse = phraseur.reponse_reaction_mot(
                "chat", "félin domestique")
            self.assertIn("chat", reponse.lower())
            self.assertIn("félin domestique", reponse)

    def test_rappel_sujet_cite_le_sujet(self):
        for graine in range(NOMBRES_TIRS):
            phraseur.fixer_aleatoire(graine)
            reponse = phraseur.reponse_rappel_sujet("bourse")
            self.assertIn("bourse", reponse)

    def test_reaction_generale_invite_a_continuer(self):
        vues = set()
        for graine in range(NOMBRES_TIRS):
            phraseur.fixer_aleatoire(graine)
            reponse = phraseur.reponse_reaction_generale()
            self.assertTrue(reponse)
            vues.add(reponse)
        self.assertGreaterEqual(len(vues), 2)

    # ---- Voline ne répète pas toujours la même phrase --------------------

    def test_les_formulations_changent_d_un_tir_a_l_autre(self):
        vues = set()
        for graine in range(NOMBRES_TIRS):
            phraseur.fixer_aleatoire(graine)
            vues.add(phraseur.reponse_salutation())
            vues.add(phraseur.reponse_identite())
            vues.add(phraseur.reponse_inconnue("chat"))
            vues.add(phraseur.reponse_validation("chat"))
        self.assertGreaterEqual(len(vues), 8,
                                "Voline répète toujours les mêmes phrases ?")

    def test_meme_graine_donne_meme_phrase(self):
        phraseur.fixer_aleatoire(7)
        premiere = phraseur.reponse_salutation("Antonin")
        phraseur.fixer_aleatoire(7)
        seconde = phraseur.reponse_salutation("Antonin")
        self.assertEqual(premiere, seconde)


if __name__ == "__main__":
    unittest.main()
