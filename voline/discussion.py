"""L'orchestrateur : les moteurs de VOLINE qui se parlent entre eux.

C'est ici que tout se rejoint : la compréhension analyse, la mémoire
se souvient, l'apprentissage enregistre, la recherche découvre, et la
génération répond. Chaque moteur reste simple et remplaçable.

Un cerveau GGUF (voline.moteur.MoteurGGUF) peut être branché via le
paramètre « cerveau » : il prend alors en charge la conversation
naturelle, pendant que l'école, les connaissances et la mémoire
restent gérées par les moteurs faits main.
"""

import os
import sys

from voline.apprentissage.integrateur import Integrateur
from voline.bourse import carnet as carnet_bourse
from voline.comprehension import intentions
from voline.connaissances.base import BaseConnaissances
from voline.conversation.banque import BanqueDiscussions
from voline.generation import enchainement, hasard, liaisons, phraseur
from voline.linguistique.analyse import normaliser, retirer_accents
from voline.linguistique.lexique import Lexique
from voline.linguistique.vocabulaire import Vocabulaire
from voline.memoire.conversation import MemoireConversation
from voline.recherche import ia as recherche_ia


class Discussion:
    def __init__(self, dossier_bases: str = "bases",
                 dossier_donnees: str = "data",
                 fonction_recherche=None,
                 mode_recherche: str = "internet",
                 cerveau=None):
        os.makedirs(dossier_bases, exist_ok=True)
        os.makedirs(dossier_donnees, exist_ok=True)
        self.dossier_bases = dossier_bases
        self.dossier_donnees = dossier_donnees
        self.vocabulaire = Vocabulaire(os.path.join(dossier_bases, "vocabulaire.sqlite"))
        self.connaissances = BaseConnaissances(os.path.join(dossier_bases, "connaissances.sqlite"))
        self.memoire = MemoireConversation(os.path.join(dossier_donnees, "conversation.json"))
        self.apprentissage = Integrateur(self.connaissances, self.vocabulaire)
        # Le carnet de bourse de vif (bases/carnet_bourse.json) : ses
        # regles, ses setups, ses trades. Glisse au cerveau a chaque
        # question pour qu'il se souvienne de la facon de trader de vif.
        self.carnet = carnet_bourse.CarnetBourse(
            os.path.join(dossier_bases, "carnet_bourse.json"))
        # Le grand dictionnaire (data/lexique.sqlite), s'il est présent.
        self.lexique = Lexique(os.path.join(dossier_donnees, "lexique.sqlite"))
        # La banque de discussions (data/conversations.sqlite) : des
        # millions de vraies répliques humaines, si elle est construite.
        self.banque = BanqueDiscussions(
            os.path.join(dossier_donnees, "conversations.sqlite"))
        if fonction_recherche is not None:
            self.fonction_recherche = fonction_recherche
            self.mode_recherche = mode_recherche
        else:
            self.fonction_recherche, self.mode_recherche = (
                recherche_ia.creer_chaine_par_defaut())
        self.mot_en_attente = ""
        # Le cerveau GGUF, s'il est branché (None = sans LLM).
        self.cerveau = cerveau
        # Les intentions qui, avec un cerveau, partent directement en
        # conversation naturelle (le reste reste géré fait main).
        self.intentions_cerveau = {
            "salutation", "etat", "etat_utilisateur", "identite",
            "merci", "inconnu"}
        # Le dernier mot connu qu'elle a expliqué, pour éviter de
        # répéter la même tournure si on redemande tout de suite (étape 4).
        self.dernier_mot_connu = None
        # La vue du marche en direct : une fonction (posee par Stella)
        # qui decrit ce que montre le graphique en ce moment. Glissee
        # au cerveau a chaque question, avec le carnet de vif.
        self.vue_marche = None
        # La main des indicateurs : une fonction (posee par Stella)
        # qui regle un indicateur du graphique a partir d'une phrase
        # (« mets le rsi a 21 ») et rend une confirmation, ou None.
        # vif et VOLINE l'utilisent toutes les deux.
        self.action_indicateurs = None
        # La main du portefeuille : une fonction (posee par Stella)
        # qui execute un ordre de trade papier a partir d'une phrase
        # (« achete 200 euros », « ferme ta position ») et rend une
        # confirmation, ou None. vif et VOLINE l'utilisent toutes
        # les deux — c'est SON argent a elle, jamais du reel.
        self.action_portefeuille = None
        # La main des protections : une fonction (posee par Stella)
        # qui regle le Stop Loss / Take Profit d'une position du
        # compte DEMO eToro de vif (« mets le stop a 27500 ») et rend
        # une confirmation, ou None. DEMO uniquement, jamais le reel.
        self.action_protections = None

    # ---- cerveau GGUF -------------------------------------------------------

    @staticmethod
    def _racourcir_historique(echanges: list, taille: int = 240) -> list:
        """Les anciens echanges partis au cerveau, racourcis. Deux
        raisons : un petit GGUF imite le style de ce qu'il lit (des
        pavés dans l'historique = des pavés en reponse), et l'historique
        bouffe son contexte. Fonction pure."""
        raccourci = []
        for echange in echanges:
            copie = dict(echange)
            contenu = copie.get("contenu", copie.get("texte", ""))
            if len(contenu) > taille:
                contenu = contenu[:taille].rstrip() + "..."
                copie["contenu"] = contenu
            raccourci.append(copie)
        return raccourci

    def _demander_cerveau(self, texte: str) -> str:
        """Pose la question au cerveau GGUF, avec les derniers échanges
        en mémoire pour qu'il suive la conversation."""
        historique = self.memoire.derniers(8)
        # Le dernier élément est la phrase qu'on vient de poser :
        # on la retire pour ne pas la donner deux fois.
        if historique and historique[-1].get("contenu", "").strip() == texte.strip():
            historique = historique[:-1]
        historique = self._racourcir_historique(historique)
        contexte = self.carnet.en_resume()
        # La vue du marche part DANS le message de la question, pas
        # dans le gros bloc systeme : un petit cerveau GGUF lit bien
        # le dernier message, et souvent oubli le systeme.
        texte_envoye = texte
        vue = self._lire_vue_marche()
        if vue:
            texte_envoye = (
                "[Le marche en direct que Stella te lit :]\n"
                f"{vue}\n\n"
                "[Vif ne voit pas ce bloc : lui, il voit juste sa question.]\n"
                f"Question de vif : {texte}")
        # Un petit cerveau GGUF oublie le gros bloc systeme : on lui
        # rapelle l'essentiel dans CHAQUE message, vue ou pas vue. Les
        # trois faits vitaux : qui il est, ce qu'il possede, comment
        # il parle.
        texte_envoye += (
            "\n[Rappel : tu es Voline, c'est vif qui te parle a TOI. "
            "Tu as deja TON portefeuille virtuel : 1 000 euros en "
            "papier, a toi de le gerer. Reponds en UNE phrase, deux "
            "au maximum, jamais de pave, pas de titres, pas de "
            "listes, pas de gras.]")
        try:
            reponse = self.cerveau.generer(texte_envoye,
                                           historique=historique,
                                           contexte=contexte)
        except Exception as erreur:
            # On explique pourquoi le cerveau se tait au lieu de
            # laisser le repli fait main passer pour un choix.
            print(f"[Cerveau muet] {erreur}", file=sys.stderr)
            reponse = ""
        reponse = reponse or self._repondre_inconnu(
            {"type": "inconnu", "phrase": texte})
        # Si VOLINE a elle-meme annonce un reglage d'indicateur dans
        # sa reponse, la main l'execute pour de vrai et le dit.
        confirmation = self._executer_action_indicateurs(reponse)
        if confirmation:
            reponse = f"{reponse}\n({confirmation})"
        # Pareil pour un ordre de trade papier annonce dans sa reponse.
        confirmation = self._executer_action_portefeuille(reponse)
        if confirmation:
            reponse = f"{reponse}\n({confirmation})"
        return reponse

    def _executer_action_indicateurs(self, texte: str):
        """Passe la phrase a la main des indicateurs de Stella. Jamais
        fatale : si la main dort ou bute, la conversation continue."""
        if self.action_indicateurs is None:
            return None
        try:
            return self.action_indicateurs(texte)
        except Exception as erreur:
            print(f"[Reglage d'indicateur rate] {erreur}", file=sys.stderr)
            return None

    def _executer_action_portefeuille(self, texte: str):
        """Passe la phrase a la main du portefeuille (trades papier).
        Jamais fatale, jamais du reel : si la main dort, on parle."""
        if self.action_portefeuille is None:
            return None
        try:
            return self.action_portefeuille(texte)
        except Exception as erreur:
            print(f"[Trade papier rate] {erreur}", file=sys.stderr)
            return None

    def _executer_action_protections(self, texte: str):
        """Passe la phrase a la main des protections (SL/TP du compte
        DEMO eToro). Ici on ne se tait PAS : si la main bute (cles
        sans permission, eToro down...), on le DIT a vif — un echec
        silencieux passerait pour de l'indifference."""
        if self.action_protections is None:
            return None
        try:
            return self.action_protections(texte)
        except Exception as erreur:
            print(f"[Reglage de protection rate] {erreur}", file=sys.stderr)
            return ("Je n'ai pas reussi a toucher a ton compte DEMO "
                    f"eToro : {erreur}")

    def consulter_gestion(self, briefing: str) -> str:
        """Le moment de gestion : a intervalles reguliers, Stella lit
        a VOLINE l'etat du marche (tous les indicateurs) et son argent,
        et c'est ELLE qui decide — on ne lui donne pas de regles, elle
        les cherche (decide par vif). Rend sa phrase, vide si le
        cerveau dort. Ne passe JAMAIS dans la memoire de la
        conversation : c'est son bureau, pas un echange avec vif."""
        if self.cerveau is None or not briefing:
            return ""
        message = (
            "[Moment de gestion de TON portefeuille a toi]\n"
            f"{briefing}\n"
            "[Decide toute seule a partir de ces chiffres, comme une "
            "gerante qui apprend. Reponds en UNE phrase : pour investir, "
            "dis exactement « j'achete X euros » (choisis X toi-meme, "
            "moins de la moitie de ta fortune) ; pour sortir, dis "
            "exactement « je ferme ma position » ; sinon, dis « j'attends » "
            "et explique pourquoi en une phrase. Pas de titres, pas de "
            "listes, pas de gras.]")
        try:
            return (self.cerveau.generer(message, historique=[], contexte="")
                    or "").strip()
        except Exception as erreur:
            print(f"[Gestion muette] {erreur}", file=sys.stderr)
            return ""

    def _lire_vue_marche(self) -> str:
        """Ce que Stella voit en ce moment (dernier prix, tendance...).
        Jamais une erreur de la vue ne doit tuer la conversation."""
        if self.vue_marche is None:
            return ""
        try:
            return self.vue_marche() or ""
        except Exception as erreur:
            print(f"[Vue du marche muette] {erreur}", file=sys.stderr)
            return ""

    # ---- boucle principale --------------------------------------------------

    def traiter(self, texte: str) -> str:
        texte = texte.strip()
        if not texte:
            return "Je t'écoute."

        analyse = intentions.intention(texte)
        self.memoire.ajouter("utilisateur", texte)

        # Les reglages d'indicateurs d'abord : la main les execute
        # tout de suite, sans passer par le cerveau (tourner un bouton
        # est un travail de main, pas de cerveau).
        confirmation = self._executer_action_indicateurs(texte)
        if confirmation:
            self.memoire.ajouter("voline", confirmation)
            return confirmation
        # Un ordre de trade papier (« achete 200 euros ») : travail de
        # main aussi, le cerveau n'a rien a inventer la-dessus.
        confirmation = self._executer_action_portefeuille(texte)
        if confirmation:
            self.memoire.ajouter("voline", confirmation)
            return confirmation
        # Une protection a regler sur le compte DEMO eToro (« mets le
        # stop a 27500 ») : travail de main encore — mais DEMO
        # uniquement, jamais le compte reel de vif.
        confirmation = self._executer_action_protections(texte)
        if confirmation:
            self.memoire.ajouter("voline", confirmation)
            return confirmation

        # Avec un cerveau GGUF branché, la conversation naturelle lui
        # appartient : l'école, l'apprentissage et la recherche restent
        # gérés par les moteurs faits main.
        if (self.cerveau is not None
                and analyse["type"] in self.intentions_cerveau):
            reponse = self._demander_cerveau(texte)
        else:
            reponses = {
                "vide": "Je t'écoute.",
                # « dis moi », « j'ai une question » : vif prépare sa
                # phrase, pas la peine de réveiller le cerveau.
                "annonce": "Vas-y, je t'écoute 😊",
                "salutation": self._repondre_salutation,
                "etat": self._repondre_etat,
                "etat_utilisateur": self._repondre_etat_utilisateur,
                "identite": lambda a: phraseur.reponse_identite(),
                "prenom": self._repondre_prenom,
                "question_definition": self._repondre_question,
                "affirmation": self._repondre_affirmation,
                "validation": self._repondre_validation,
                "contradiction": self._repondre_contradiction,
                "recherche": self._repondre_recherche,
                "merci": self._repondre_merci,
                "inconnu": self._repondre_inconnu,
            }
            reponse = reponses.get(analyse["type"],
                                   self._repondre_inconnu)(analyse)

        self.memoire.ajouter("voline", reponse)
        return reponse

    # ---- par intention ------------------------------------------------------

    def _repondre_salutation(self, analyse) -> str:
        return phraseur.reponse_salutation(self.memoire.profil("prenom"))

    def _repondre_etat(self, analyse) -> str:
        return phraseur.reponse_etat(self.memoire.profil("prenom"))

    def _repondre_etat_utilisateur(self, analyse) -> str:
        """L'utilisateur a donné de ses nouvelles : Voline réagit à
        LUI (et ne parle pas d'elle comme si c'était lui qui demandait)."""
        prenom = self.memoire.profil("prenom")
        if analyse.get("signe") == "mal":
            return phraseur.reponse_inquietude(prenom)
        return phraseur.reponse_etat_utilisateur(prenom)

    def _repondre_prenom(self, analyse) -> str:
        prenom = analyse["valeur"].split()[0].capitalize()
        self.memoire.retenir("prenom", prenom)
        return phraseur.reponse_prenom(prenom)

    def _repondre_question(self, analyse) -> str:
        sujet = analyse["sujet"].lower()
        if not sujet:
            return "Tu veux savoir quoi, exactement ? Donne-moi un mot."
        self.mot_en_attente = sujet
        connue = self._definition_connaissance(sujet)
        if connue:
            infos = self.vocabulaire.infos(sujet) or {}
            mots_def = connue["definition"].split()
            premier = mots_def[0].lower().strip(",.") if mots_def else ""
            infos_premier = self.vocabulaire.infos(premier) or {}
            genre_premier = (infos_premier.get("genre", "")
                             if infos_premier.get("categorie") == "nom" else "")
            genre = infos.get("genre", "inconnu")
            categorie = infos.get("categorie", "nom")
            deja_dite = (self.dernier_mot_connu
                         == (sujet, connue["definition"]))
            self.dernier_mot_connu = (sujet, connue["definition"])
            if deja_dite:
                # Étape 4 : pas deux fois la même tournure de suite.
                return phraseur.reponse_deja_vu(
                    sujet, connue["definition"], genre=genre)
            # Étapes 2 + 5 : une connaissance liée ? On enchaîne.
            lie = liaisons.trouver_lie(sujet, connue["definition"],
                                       self.connaissances)
            if lie:
                sens = hasard.choisir(
                    ("ajout", "ajout", "consequence", "opposition"))
                lie_complet = (lie["mot"], lie["definition"],
                               lie["etat"], sens)
                return enchainement.construire(
                    sujet, connue["definition"], connue["etat"],
                    genre=genre, categorie=categorie,
                    genre_premier_mot=genre_premier, lie=lie_complet)
            return phraseur.reponse_definition(
                sujet, connue["definition"], connue["etat"],
                genre=genre, categorie=categorie,
                genre_premier_mot=genre_premier)
        return self._chercher_dans_lexique(sujet)

    def _chercher_dans_lexique(self, sujet: str) -> str:
        """Dernier recours avant « je ne connais pas » : le grand
        dictionnaire, puis le cerveau GGUF. Ce qui est lu s'enregistre
        comme à vérifier."""
        entree = self.lexique.definition_de(sujet)
        if not entree:
            # Le cerveau GGUF, s'il est branché : il répond, et Voline
            # retient sa réponse comme une connaissance « à vérifier ».
            if self.cerveau is not None:
                reponse = self._demander_cerveau(f"C'est quoi, {sujet} ?")
                if reponse:
                    self.apprentissage.apprendre_definition(
                        sujet, reponse, origine="cerveau")
                    self.mot_en_attente = sujet
                    return (f"Voilà ce que je peux te dire sur "
                            f"« {sujet} » : {reponse}\n"
                            "Je l'enregistre comme « à vérifier » : "
                            "on validera ensemble si tu veux.")
            return phraseur.reponse_inconnue(sujet)
        self.apprentissage.apprendre_definition(
            sujet, entree["definition"], origine="wiktionnaire")
        self.mot_en_attente = sujet
        categorie = f" ({entree['categorie']})" if entree["categorie"] else ""
        return (f"J'ai cherché dans mon grand dictionnaire : « {sujet} »"
                f"{categorie}, c'est {entree['definition']}. "
                "Je l'enregistre comme « à vérifier » : on validera "
                "ensemble si tu veux.")

    def _definition_connaissance(self, mot: str):
        """Retrouve une connaissance même écrite sans accents
        (« felin » retrouve « félin »)."""
        connue = self.connaissances.definition_de(mot)
        if connue:
            return connue
        cible = retirer_accents(mot)
        for entree in self.connaissances.tout():
            if retirer_accents(entree["mot"]) == cible:
                return entree
        return None

    def _repondre_affirmation(self, analyse) -> str:
        sujet = analyse["sujet"].lower()
        definition = analyse["definition"]
        self.apprentissage.apprendre_definition(sujet, definition)
        self.mot_en_attente = sujet
        return phraseur.reponse_apprentissage(sujet, definition)

    def _repondre_validation(self, analyse) -> str:
        if self.mot_en_attente and self.apprentissage.valider(self.mot_en_attente):
            mot = self.mot_en_attente
            self.mot_en_attente = ""
            return phraseur.reponse_validation(mot)
        return ("Valider quoi, exactement ? Apprends-moi d'abord quelque "
                "chose (« X est ... »), puis dis-moi « c'est vrai ».")

    def _repondre_contradiction(self, analyse) -> str:
        if self.mot_en_attente and self.apprentissage.contredire(self.mot_en_attente):
            mot = self.mot_en_attente
            self.mot_en_attente = ""
            return phraseur.reponse_contradiction(mot)
        return ("Contredire quoi ? Dis-moi quel mot est faux en me "
                "réapprenant la bonne version (« X est ... »).")

    def _repondre_recherche(self, analyse) -> str:
        sujet = analyse["sujet"]
        if not sujet:
            return "Chercher quoi, exactement ?"
        self.mot_en_attente = sujet.lower()
        # Le grand dictionnaire local d'abord : pas besoin d'Internet
        # pour un simple mot.
        entree = self.lexique.definition_de(sujet)
        if entree:
            self.apprentissage.apprendre_definition(
                sujet, entree["definition"], origine="wiktionnaire")
            return (f"J'avais ça dans mon grand dictionnaire : « {sujet} », "
                    f"c'est {entree['definition']}. Enregistré comme "
                    "« à vérifier ».")
        resume = self.fonction_recherche(sujet)
        if resume:
            self.apprentissage.apprendre_definition(
                sujet, resume, origine=self.mode_recherche)
            source = "une IA" if self.mode_recherche == "ia" else "Internet"
            return phraseur.reponse_recherche_trouvee(sujet, resume,
                                                      source=source)
        return phraseur.reponse_recherche_echouee(sujet)

    def _repondre_merci(self, analyse) -> str:
        return phraseur.reponse_merci(self.memoire.profil("prenom"))

    def _repondre_inconnu(self, analyse) -> str:
        phrase = analyse.get("phrase", "")
        # La banque de discussions d'abord : une vraie réplique humaine
        # vaut mieux qu'un « je ne comprends pas ».
        reponse_banque = self.banque.reponse_a(phrase)
        if reponse_banque:
            return reponse_banque
        mots = [m.strip("'") for m in phrase.split()]
        inconnus = [m for m in mots if m and not self.vocabulaire.connaitre(m)]
        if inconnus:
            mot_cible = max(inconnus, key=len)
            self.mot_en_attente = mot_cible
            # Le grand dictionnaire d'abord : pas besoin de faire
            # répéter l'utilisateur pour un mot qu'elle peut lire
            # elle-même.
            if self.lexique.definition_de(mot_cible):
                return (f"Tu parles de « {mot_cible} » ? "
                        + self._chercher_dans_lexique(mot_cible))
            return (f"Hm, je ne suis pas sûre de comprendre. Tu parles de "
                    f"« {mot_cible} » ? Tu peux me l'expliquer : "
                    f"« {mot_cible} est ... »")
        # Phrase comprise mot à mot mais sens inconnu : Voline ne
        # reste jamais muette, elle réagit avec ce qu'elle sait.
        mot_connu = self._mot_connu_dans(mots)
        if mot_connu:
            connue = self._definition_connaissance(mot_connu)
            if connue:
                return phraseur.reponse_reaction_mot(
                    mot_connu, connue["definition"])
        if self.dernier_mot_connu:
            return phraseur.reponse_rappel_sujet(self.dernier_mot_connu[0])
        return phraseur.reponse_reaction_generale()

    def _mot_connu_dans(self, mots) -> str:
        """Le mot de la phrase dont elle connaît la définition."""
        candidats = [m for m in mots
                     if len(m) >= 4 and self._definition_connaissance(m)]
        return max(candidats, key=len) if candidats else ""
