"""Tests de la vue du marche : le texte que VOLINE lit, purement
hors ligne (des bougies en entree, une description en sortie)."""

import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from voline.bourse import vue

BOUGIES_HAUSSE = [
    {"heure": "05/03 10:00", "ouverture": 100.0, "haut": 101.0,
     "bas": 99.0, "fermeture": 100.5},
    {"heure": "05/03 10:15", "ouverture": 100.5, "haut": 103.0,
     "bas": 100.2, "fermeture": 102.0},
    {"heure": "05/03 10:30", "ouverture": 102.0, "haut": 104.0,
     "bas": 101.5, "fermeture": 103.5},
]

BOUGIES_BAISSE = [
    {"heure": "05/03 10:00", "ouverture": 104.0, "haut": 104.5,
     "bas": 102.0, "fermeture": 103.0},
    {"heure": "05/03 10:15", "ouverture": 103.0, "haut": 103.2,
     "bas": 101.0, "fermeture": 101.5},
    {"heure": "05/03 10:30", "ouverture": 101.5, "haut": 101.6,
     "bas": 99.0, "fermeture": 100.0},
]


class TesterVue(unittest.TestCase):
    def test_la_vue_decrit_la_hausse(self):
        texte = vue.decrire("NSDQ100", "15m", BOUGIES_HAUSSE)
        self.assertIn("NSDQ100", texte)
        self.assertIn("15m", texte)
        self.assertIn("103,50", texte)        # dernier prix
        self.assertIn("en hausse", texte)
        self.assertIn("104,00", texte)        # plus haut
        self.assertIn("99,00", texte)         # plus bas

    def test_la_vue_decrit_la_baisse(self):
        texte = vue.decrire("^NDX", "1h", BOUGIES_BAISSE)
        self.assertIn("en baisse", texte)
        self.assertIn("rouge", texte)         # la bougie en cours

    def test_le_prix_vivant_gagne_sur_la_fermeture(self):
        texte = vue.decrire("NSDQ100", "15m", BOUGIES_HAUSSE,
                            dernier_prix=105.25)
        self.assertIn("105,25", texte)

    def test_sans_bougies_la_vue_est_vide(self):
        self.assertEqual(vue.decrire("NSDQ100", "15m", []), "")
        self.assertEqual(vue.decrire("NSDQ100", "15m", [], None), "")

    def test_une_seule_bougie_ne_plante_pas(self):
        texte = vue.decrire("BTC", "1m",
                            [{"heure": "05/03 10:30", "ouverture": 84000.0,
                              "haut": 84100.0, "bas": 83900.0,
                              "fermeture": 84050.0}])
        self.assertIn("BTC", texte)
        self.assertIn("84 050,00", texte)
        # pas assez d'historique : pas de RSI ni de MM, mais pas de
        # plantage non plus
        self.assertNotIn("RSI", texte)
        self.assertNotIn("MM20", texte)

    def test_la_vue_montre_les_indicateurs_avec_assez_d_historique(self):
        fermetures = [100.0 + i * 0.5 for i in range(25)]   # 25 bougies
        bougies = [{"heure": f"{i:02d}", "ouverture": f, "haut": f + 1,
                    "bas": f - 1, "fermeture": f}
                   for i, f in enumerate(fermetures)]
        texte = vue.decrire("NSDQ100", "15m", bougies)
        self.assertIn("RSI(14)", texte)
        self.assertIn("surachat", texte)      # que des hausses -> 100
        self.assertIn("MM20", texte)
        mm_attendue = sum(fermetures[-20:]) / 20
        self.assertIn(f"{mm_attendue:,.2f}".replace(",", " ")
                      .replace(".", ","), texte)


class TesterBranchementVue(unittest.TestCase):
    """La vue doit arriver jusqu'au cerveau, melangee au carnet."""

    def test_la_vue_marche_part_au_cerveau_dans_la_question(self):
        import tempfile
        from voline.discussion import Discussion

        class FauxCerveau:
            def __init__(self):
                self.question_recue = None
                self.contexte_recu = None

            def generer(self, texte, historique=None, contexte=""):
                self.question_recue = texte
                self.contexte_recu = contexte
                return "D'accord."

        with tempfile.TemporaryDirectory() as dossier:
            discussion = Discussion(
                dossier_bases=os.path.join(dossier, "bases"),
                dossier_donnees=os.path.join(dossier, "data"),
                cerveau=FauxCerveau())
            discussion.vue_marche = lambda: "VUE TEST : prix 123,45"
            discussion.traiter("tu as acces au graphique ?")
            # La vue est dans le message (lisible par un petit cerveau)...
            self.assertIn("VUE TEST", discussion.cerveau.question_recue)
            # ...et la question de vif reste visible a la fin.
            self.assertIn("tu as acces au graphique ?",
                          discussion.cerveau.question_recue)
            # La memoire, elle, retient la question d'origine, sans la vue
            # (les derniers echanges sont [question vif, reponse voline]).
            derniers = discussion.memoire.derniers(2)
            self.assertEqual(derniers[0]["contenu"],
                             "tu as acces au graphique ?")
            self.assertEqual(derniers[0]["role"], "utilisateur")

    def test_une_vue_en_panne_ne_tue_pas_la_conversation(self):
        import tempfile
        from voline.discussion import Discussion

        class FauxCerveau:
            def generer(self, texte, historique=None, contexte=""):
                return "Je suis la."

        def vue_cassée():
            raise RuntimeError("boom")

        with tempfile.TemporaryDirectory() as dossier:
            discussion = Discussion(
                dossier_bases=os.path.join(dossier, "bases"),
                dossier_donnees=os.path.join(dossier, "data"),
                cerveau=FauxCerveau())
            discussion.vue_marche = vue_cassée
            reponse = discussion.traiter("salut")
            self.assertEqual(reponse, "Je suis la.")



class TesterVariationTexte(unittest.TestCase):
    """Le pourcentage qui s'affiche a cote du symbole dans la barre
    d'etat (calcul sur TOUTES les bougies chargees, comme eToro)."""

    def test_la_variation_hausse_avec_virgule_et_signe(self):
        bougies = [dict(BOUGIES_HAUSSE[0], fermeture=100.0),
                   dict(BOUGIES_HAUSSE[0], fermeture=100.45)]
        self.assertEqual(vue.variation_texte(bougies), "+0,45 %")

    def test_la_variation_baisse_garde_son_moins(self):
        bougies = [dict(BOUGIES_BAISSE[0], fermeture=100.0),
                   dict(BOUGIES_BAISSE[0], fermeture=98.8)]
        self.assertEqual(vue.variation_texte(bougies), "-1,20 %")

    def test_pas_assez_de_bougies_pas_de_pourcentage(self):
        self.assertEqual(vue.variation_texte([]), "")
        self.assertEqual(vue.variation_texte(BOUGIES_HAUSSE[:1]), "")

    def test_fermetures_manquantes_pas_de_pourcentage(self):
        bougies = [{"fermeture": None}, {"fermeture": 100.0}]
        self.assertEqual(vue.variation_texte(bougies), "")


class TesterVueAvecReglages(unittest.TestCase):
    REGLAGES = {
        "mm": {"actif": True, "periode": 50},
        "bollinger": {"actif": False, "periode": 20, "ecarts": 2},
        "volume": {"actif": False},
        "rsi": {"actif": True, "periode": 21},
        "macd": {"actif": False, "rapide": 12, "lente": 26, "signal": 9},
        "stochastique": {"actif": False, "periode": 14, "lissage": 3},
    }

    def test_les_indicateurs_actifs_annoncent_leurs_parametres(self):
        texte = vue.decrire("NSDQ100", "15m", BOUGIES_LONGUES,
                            reglages=self.REGLAGES)
        self.assertIn("RSI(21) :", texte)     # pas RSI(14) : le parametre
        self.assertIn("MM(50) :", texte)      # est celui de vif
        self.assertNotIn("RSI(14)", texte)

    def test_les_indicateurs_eteints_ne_parlent_pas(self):
        texte = vue.decrire("NSDQ100", "15m", BOUGIES_LONGUES,
                            reglages=self.REGLAGES)
        self.assertNotIn("MACD", texte)
        self.assertNotIn("Bollinger", texte)
        self.assertNotIn("Stochastique", texte)

    def test_elle_sait_qu_elle_peut_regler(self):
        texte = vue.decrire("NSDQ100", "15m", BOUGIES_LONGUES,
                            reglages=self.REGLAGES)
        self.assertIn("mets le rsi a 21", texte)

    def test_sans_reglages_la_vue_reste_comme_avant(self):
        texte = vue.decrire("NSDQ100", "15m", BOUGIES_LONGUES)
        self.assertIn("RSI(14)", texte)
        self.assertIn("MM20", texte)

    def test_tous_les_indicateurs_actifs_en_meme_temps(self):
        import copy
        reglages = copy.deepcopy(self.REGLAGES)
        for nom in reglages:
            reglages[nom]["actif"] = True
        texte = vue.decrire("NSDQ100", "15m", BOUGIES_LONGUES,
                            reglages=reglages)
        for morceau in ("RSI(21)", "MM(50)", "MACD(12,26,9)",
                        "Bollinger(20, 2)", "Stochastique(14,3,3)"):
            self.assertIn(morceau, texte)

    def test_l_indicateur_perso_de_vif_se_raconte_aussi(self):
        texte = vue.decrire("NSDQ100", "15m", BOUGIES_LONGUES,
                            reglages={"voline": {"actif": True,
                                                 "type": "impulsion",
                                                 "periode": 5}})
        self.assertIn("Voline impulsion(5) :", texte)
        # le croisement parle en signaux, pas en chiffres
        texte = vue.decrire("NSDQ100", "15m", BOUGIES_LONGUES,
                            reglages={"voline": {"actif": True,
                                                 "type": "croisement",
                                                 "periode": 5}})
        self.assertIn("Voline croisement :", texte)


# 60 bougies : assez pour que tous les indicateurs aient leur
# historique (le signal du MACD est le plus gourmand).
BOUGIES_LONGUES = [
    {"heure": f"05/03 {10 + i // 4:02d}:{(i % 4) * 15:02d}",
     "ouverture": 100.0 + i, "haut": 100.5 + i, "bas": 99.5 + i,
     "fermeture": 100.2 + i, "volume": float(1000 + i)}
    for i in range(60)
]


class TesterLecturesIndicateurs(unittest.TestCase):
    """Les yeux de VOLINE pour gerer toute seule : les lectures brutes
    des indicateurs principaux, actifs ou pas sur le graphique."""

    def test_elle_lit_les_indicateurs_principaux(self):
        from voline.bourse import vue as module_vue
        import math
        bougies = []
        prix = 100.0
        for i in range(60):
            ouverture = prix
            prix = prix + (1.5 if i % 3 else -1.0)
            bougies.append({"ouverture": ouverture, "haut": prix + 0.5,
                            "bas": ouverture - 0.5, "fermeture": prix})
        lignes = module_vue.lectures_indicateurs(bougies)
        texte = "\n".join(lignes)
        self.assertIn("RSI(14)", texte)
        self.assertIn("MM(20)", texte)
        self.assertIn("MACD(12,26,9)", texte)
        self.assertIn("Stochastique(14,3,3)", texte)
        self.assertIn("Bollinger(20,2)", texte)

    def test_pas_assez_d_historique_pas_de_lectures(self):
        from voline.bourse import vue as module_vue
        self.assertEqual(module_vue.lectures_indicateurs([]), [])
        bougie = {"ouverture": 1.0, "haut": 1.0, "bas": 1.0,
                  "fermeture": 1.0}
        self.assertEqual(module_vue.lectures_indicateurs([bougie] * 5), [])


if __name__ == "__main__":
    unittest.main()
