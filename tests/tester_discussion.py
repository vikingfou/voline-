"""Tests de bout en bout : la discussion complète de VOLINE."""

import os
import sys
import tempfile
import threading
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from voline.connaissances.base import ETAT_A_VERIFIER, ETAT_ENTENDU, ETAT_FIABLE
from voline.discussion import Discussion


def fausse_recherche(mot):
    return {"chat": "Le chat est un mammifère carnivore de la famille des félins.",
            "vide": ""}.get(mot.lower(), "")


class TestDiscussion(unittest.TestCase):
    def setUp(self):
        self.dossier = tempfile.mkdtemp()
        self.discussion = Discussion(
            dossier_bases=os.path.join(self.dossier, "bases"),
            dossier_donnees=os.path.join(self.dossier, "data"),
            fonction_recherche=fausse_recherche)

    def test_salutation_demande_le_prenom(self):
        reponse = self.discussion.traiter("bonjour")
        self.assertIn("Voline", reponse)
        self.assertIn("t'appelles", reponse)

    def test_elle_rememorise_le_prenom(self):
        self.discussion.traiter("je m'appelle Antonin")
        reponse = self.discussion.traiter("bonjour")
        self.assertIn("Antonin", reponse)

    def test_elle_repond_a_son_nom(self):
        reponse = self.discussion.traiter("comment tu t'appelles ?")
        self.assertIn("Voline", reponse)

    def test_apprentissage_definition(self):
        reponse = self.discussion.traiter("le chat est un félin domestique")
        self.assertIn("noté", reponse.lower())
        connue = self.discussion.connaissances.definition_de("chat")
        self.assertEqual(connue["definition"], "félin domestique")
        self.assertEqual(connue["etat"], ETAT_ENTENDU)

    def test_definition_connue_annonce_son_etat(self):
        self.discussion.traiter("le chat est un félin domestique")
        reponse = self.discussion.traiter("c'est quoi un chat ?")
        self.assertIn("félin domestique", reponse)
        self.assertIn("tu m'as appris", reponse)

    def test_definition_inconnue_propose_apprendre_ou_chercher(self):
        reponse = self.discussion.traiter("c'est quoi un guillemet ?")
        self.assertIn("guillemet", reponse)
        self.assertIn("cherche", reponse)

    def test_validation_rend_fiable(self):
        self.discussion.traiter("le chat est un félin domestique")
        reponse = self.discussion.traiter("c'est vrai")
        self.assertIn("fiable", reponse)
        self.assertEqual(
            self.discussion.connaissances.definition_de("chat")["etat"],
            ETAT_FIABLE)

    def test_contradiction_oublie(self):
        self.discussion.traiter("le chat est un chien")
        reponse = self.discussion.traiter("c'est faux")
        self.assertIn("oublie", reponse.lower())
        self.assertIsNone(self.discussion.connaissances.definition_de("chat"))

    def test_recherche_internet_enregistre_a_verifier(self):
        reponse = self.discussion.traiter("cherche chat")
        self.assertIn("Internet", reponse)
        connue = self.discussion.connaissances.definition_de("chat")
        self.assertEqual(connue["etat"], ETAT_A_VERIFIER)
        self.assertEqual(connue["origine"], "internet")

    def test_recherche_sans_reseau(self):
        self.discussion.fonction_recherche = lambda mot: ""
        reponse = self.discussion.traiter("cherche zygomatique")
        self.assertIn("pas réussi", reponse)

    def test_mots_inconnus_provoquent_une_question(self):
        reponse = self.discussion.traiter("j'ai vu un xylophone bizarre")
        self.assertIn("xylophone", reponse)
        self.assertIn("expliquer", reponse)

    def test_merci(self):
        self.discussion.traiter("je m'appelle Antonin")
        reponse = self.discussion.traiter("merci")
        self.assertIn("Antonin", reponse)

    def test_memoire_conversation_persiste(self):
        self.discussion.traiter("bonjour")
        autres = self.discussion.memoire.derniers(2)
        self.assertEqual(autres[0]["role"], "utilisateur")
        self.assertEqual(autres[-1]["role"], "voline")

    def test_definition_genre_connu_utilise_le_bon_article(self):
        reponse = self.discussion.traiter("c'est quoi une table ?")
        # inconnue : elle propose d'apprendre
        self.assertIn("table", reponse)
        self.discussion.traiter("la table est un meuble avec des pieds")
        reponse = self.discussion.traiter("c'est quoi une table ?")
        self.assertTrue(reponse.startswith("Une table"))
class TesterEnchainements(unittest.TestCase):
    """Étapes 2, 4 et 5 en vrai : liaisons, anti-répétition et
    réponses en plusieurs phrases."""

    def setUp(self):
        self.dossier = tempfile.mkdtemp()
        self.discussion = Discussion(
            dossier_bases=os.path.join(self.dossier, "bases"),
            dossier_donnees=os.path.join(self.dossier, "data"),
            fonction_recherche=fausse_recherche)

    def test_deux_connaissances_liees_font_une_seule_reponse(self):
        self.discussion.traiter("le chat est un félin domestique")
        self.discussion.traiter("le félin est un animal qui chasse")
        reponse = self.discussion.traiter("c'est quoi un chat ?")
        self.assertIn("félin domestique", reponse)
        self.assertIn("animal qui chasse", reponse)

    def test_redemander_le_meme_mot_change_la_tournure(self):
        self.discussion.traiter("le chat est un félin domestique")
        self.discussion.traiter("c'est quoi un chat ?")
        seconde = self.discussion.traiter("c'est quoi un chat ?")
        self.assertIn("félin domestique", seconde)
        self.assertTrue(
            ("d'en parler" in seconde or "reparler" in seconde
             or "toujours" in seconde),
            f"Tournure répétée à l'identique : {seconde}")

    def test_pas_de_liaison_si_connaissances_isolees(self):
        self.discussion.traiter("le chat est un félin domestique")
        self.discussion.traiter("la farine est une poudre à gâteau")
        reponse = self.discussion.traiter("c'est quoi la farine ?")
        self.assertIn("poudre", reponse)
        self.assertNotIn("félin", reponse)

    def test_la_liaison_respecte_le_niveau_de_confiance(self):
        # "félin" vient d'être entendu : Voline l'annonce comme tel.
        self.discussion.traiter("le chat est un félin domestique")
        self.discussion.traiter("le félin est un animal qui chasse")
        reponse = self.discussion.traiter("c'est quoi un chat ?")
        self.assertIn("tu m'as appris", reponse)
    def test_mot_inconnu_trouve_dans_le_grand_dictionnaire(self):
        # Un mot d'électricien dans une phrase normale : Voline le lit
        # elle-même dans son grand dictionnaire au lieu de demander.
        import sqlite3
        chemin = os.path.join(self.dossier, "data", "lexique.sqlite")
        base = sqlite3.connect(chemin)
        base.execute("""CREATE TABLE lexique (
                            mot TEXT, mot_min TEXT NOT NULL,
                            categorie TEXT, definition TEXT)""")
        base.execute("INSERT INTO lexique VALUES (?, ?, ?, ?)",
                     ("fusible", "fusible", "nom",
                      "élément qui protège un circuit"))
        base.commit()
        base.close()
        reponse = self.discussion.traiter("j'ai changé le fusible du salon")
        self.assertIn("fusible", reponse)
        self.assertIn("circuit", reponse)
        # et elle l'a enregistré comme à vérifier
        connue = self.discussion.connaissances.definition_de("fusible")
        self.assertEqual(connue["etat"], ETAT_A_VERIFIER)
        self.assertEqual(connue["origine"], "wiktionnaire")

    def test_phrase_sans_mystere_reagit_avec_sa_connaissance(self):
        # tous les mots sont connus (grâce au stock + apprentissage) :
        # elle rebondit avec ce qu'elle sait au lieu de dire "j'ai pas
        # compris".
        self.discussion.traiter("le chat est un félin domestique")
        self.discussion.vocabulaire.ajouter("dort", "dormir", "verbe")
        self.discussion.vocabulaire.ajouter("et", "et", "conjonction")
        self.discussion.vocabulaire.ajouter("le", "le", "determinant")
        reponse = self.discussion.traiter("le chat dort et le chat dort")
        self.assertIn("chat", reponse)
        self.assertIn("félin domestique", reponse)

    def test_connaissance_retrouvee_sans_accents(self):
        self.discussion.traiter("le félin est un animal qui chasse")
        # écrit sans accents : elle retrouve quand même la connaissance
        reponse = self.discussion.traiter("c'est quoi un felin ?")
        self.assertIn("animal qui chasse", reponse)


class TesterFilsMultiples(unittest.TestCase):
    """Stella fait parler VOLINE depuis un fil a part (pour ne pas
    geler la fenetre). Les bases SQLite, elles, sont creees dans le
    fil principal : elles doivent accepter les deux fils."""

    def setUp(self):
        self.dossier = tempfile.TemporaryDirectory()
        self.addCleanup(self.dossier.cleanup)
        # Creee dans LE FIL PRINCIPAL, comme dans stella.py.
        self.discussion = Discussion(
            dossier_bases=os.path.join(self.dossier.name, "bases"),
            dossier_donnees=os.path.join(self.dossier.name, "data"))

    def test_parler_depuis_un_autre_fil(self):
        erreurs = []
        reponses = []

        def travail():
            try:
                reponses.append(self.discussion.traiter("salut"))
                # question qui passe par vocabulaire et connaissances
                reponses.append(self.discussion.traiter("le chat dort"))
            except Exception as erreur:  # le bugSQLite de Stella
                erreurs.append(erreur)

        fil = threading.Thread(target=travail)
        fil.start()
        fil.join(30)
        self.assertEqual(erreurs, [])
        self.assertEqual(len(reponses), 2)
        self.assertTrue(reponses[0])




class TesterActionIndicateurs(unittest.TestCase):
    """La main des indicateurs : Stella la pose, vif OU VOLINE la
    fait travailler, et le cerveau n'y coupe pas."""

    def setUp(self):
        self.dossier = tempfile.TemporaryDirectory()
        self.addCleanup(self.dossier.cleanup)
        self.discussion = Discussion(
            dossier_bases=os.path.join(self.dossier.name, "bases"),
            dossier_donnees=os.path.join(self.dossier.name, "data"))
        self.recu = []
        self.reponse_main = "C'est fait : RSI(21) est sur le graphique."

        def fausse_main(texte):
            # Comme la vraie main de Stella : elle repond seulement
            # quand la phrase est un vrai ordre de reglage.
            self.recu.append(texte)
            from voline.bourse import indicateurs
            if indicateurs.traduire_ordre_indicateur(texte) is None:
                return None
            return self.reponse_main

        self.discussion.action_indicateurs = fausse_main

    def test_l_ordre_de_vif_va_a_la_main_sans_passer_par_le_cerveau(self):
        reponse = self.discussion.traiter("met le rsi a 21")
        self.assertEqual(self.recu, ["met le rsi a 21"])
        self.assertEqual(reponse, self.reponse_main)
        # l'echange est quand meme retenu dans la memoire
        derniers = self.discussion.memoire.derniers(2)
        self.assertEqual(derniers[0]["contenu"], "met le rsi a 21")
        self.assertEqual(derniers[1]["contenu"], self.reponse_main)

    def test_la_main_rend_none_la_conversation_continue_normalement(self):
        self.reponse_main = None
        reponse = self.discussion.traiter("bonjour")
        self.assertTrue(reponse)          # une vraie reponse de salutation
        self.assertEqual(self.recu, ["bonjour"])

    def test_sans_main_posee_rien_ne_plante(self):
        self.discussion.action_indicateurs = None
        self.assertTrue(self.discussion.traiter("bonjour"))

    def test_une_main_en_panne_ne_tue_pas_la_conversation(self):
        def main_cassee(texte):
            raise RuntimeError("boom")
        self.discussion.action_indicateurs = main_cassee
        self.assertTrue(self.discussion.traiter("bonjour"))

    def test_le_reglage_annonce_par_le_cerveau_est_execute(self):
        class FauxCerveau:
            def generer(self, texte, historique=None, contexte=""):
                return "Je mets le RSI a 21 pour toi."
        self.discussion.cerveau = FauxCerveau()
        reponse = self.discussion.traiter("j aimerais regler le graphique")
        self.assertIn("Je mets le RSI a 21 pour toi.", reponse)
        self.assertIn("C'est fait", reponse)   # la main a bien suivi


class TesterRapelIdentite(unittest.TestCase):
    """Le petit rapel glisse dans CHAQUE message au cerveau : un
    petit GGUF oublie le bloc systeme, alors on lui redit qui il est."""

    def setUp(self):
        self.dossier = tempfile.TemporaryDirectory()
        self.addCleanup(self.dossier.cleanup)
        self.discussion = Discussion(
            dossier_bases=os.path.join(self.dossier.name, "bases"),
            dossier_donnees=os.path.join(self.dossier.name, "data"))
        self.textes_recus = []
        textes = self.textes_recus

        class FauxCerveau:
            def generer(self, texte, historique=None, contexte=""):
                textes.append(texte)
                return "ok"
        self.discussion.cerveau = FauxCerveau()
        # L'intention doit partir au cerveau (les salutations y vont).
        self.discussion.intentions_cerveau.add("salutation")

    def test_le_rapel_dit_qui_est_voline_meme_sans_vue(self):
        self.discussion.traiter("bonjour")
        texte = self.textes_recus[0]
        self.assertIn("tu es Voline", texte)
        self.assertIn("vif qui te parle a TOI", texte)
        self.assertIn("1 000 euros", texte)
        self.assertIn("jamais de pave", texte)

    def test_avec_vue_le_rapel_s_ajoute_a_la_question_de_vif(self):
        self.discussion.vue_marche = lambda: "NSDQ100 : 27 800"
        self.discussion.traiter("bonjour")
        texte = self.textes_recus[0]
        self.assertIn("Question de vif : bonjour", texte)
        self.assertIn("tu es Voline", texte)
        self.assertIn("NSDQ100", texte)


class TesterHistoriqueRaccourci(unittest.TestCase):
    """L'historique part au cerveau raccourci : un petit GGUF imite
    le style de ce qu'il lit, et les vieux pavés le poussent a bavard."""

    def test_les_anciens_paves_sont_coupe(self):
        echanges = [
            {"role": "voline", "contenu": "bla " * 200},
            {"role": "utilisateur", "contenu": "salut"},
        ]
        racourci = Discussion._racourcir_historique(echanges)
        self.assertTrue(racourci[0]["contenu"].endswith("..."))
        self.assertLessEqual(len(racourci[0]["contenu"]), 244)
        self.assertEqual(racourci[1]["contenu"], "salut")
        # la liste d'origine n'est pas modifiee
        self.assertGreater(len(echanges[0]["contenu"]), 244)


class TesterActionPortefeuille(unittest.TestCase):
    """La main d'argent : « achete 200 euros » venant de vif OU annonce
    par VOLINE dans sa reponse, c'est execute en papier, sans cerveau."""

    def setUp(self):
        self.dossier = tempfile.TemporaryDirectory()
        self.addCleanup(self.dossier.cleanup)
        self.discussion = Discussion(
            dossier_bases=os.path.join(self.dossier.name, "bases"),
            dossier_donnees=os.path.join(self.dossier.name, "data"))
        self.recus = []
        self.confirmation = "J'ai investi 200,00 euros sur NSDQ100."

        def fausse_main(texte):
            from voline.bourse import portefeuille
            self.recus.append(texte)
            if portefeuille.traduire_ordre_trade(texte) is None:
                return None
            return self.confirmation
        self.discussion.action_portefeuille = fausse_main

    def test_l_ordre_de_vif_est_execute_sans_cerveau(self):
        reponse = self.discussion.traiter("achete 200 euros de NSDQ100")
        self.assertEqual(reponse, self.confirmation)
        derniers = self.discussion.memoire.derniers(2)
        self.assertEqual(derniers[0]["contenu"],
                         "achete 200 euros de NSDQ100")
        self.assertEqual(derniers[1]["contenu"], self.confirmation)

    def test_une_phrase_normale_passe_au_cerveau(self):
        self.discussion.traiter("bonjour")
        self.assertEqual(self.recus, ["bonjour"])   # pas de trade

    def test_le_trade_annonce_par_le_cerveau_est_execute(self):
        class FauxCerveau:
            def generer(self, texte, historique=None, contexte=""):
                return "D'accord, j'achete 300 euros maintenant."
        self.discussion.cerveau = FauxCerveau()
        self.confirmation = "J'ai investi 300,00 euros sur NSDQ100."
        reponse = self.discussion.traiter("tu peux investir un peu ?")
        self.assertIn("j'achete 300 euros", reponse)
        self.assertIn("investi 300", reponse)   # la main a suivi


if __name__ == "__main__":
    unittest.main()
