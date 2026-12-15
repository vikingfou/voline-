"""L'orchestrateur : les moteurs de VOLINE qui se parlent entre eux.

C'est ici que tout se rejoint : la compréhension analyse, la mémoire
se souvient, l'apprentissage enregistre, la recherche découvre, et la
génération répond. Chaque moteur reste simple et remplaçable.
"""

import os

from voline.apprentissage.integrateur import Integrateur
from voline.comprehension import intentions
from voline.connaissances.base import BaseConnaissances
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
                 mode_recherche: str = "internet"):
        os.makedirs(dossier_bases, exist_ok=True)
        os.makedirs(dossier_donnees, exist_ok=True)
        self.vocabulaire = Vocabulaire(os.path.join(dossier_bases, "vocabulaire.sqlite"))
        self.connaissances = BaseConnaissances(os.path.join(dossier_bases, "connaissances.sqlite"))
        self.memoire = MemoireConversation(os.path.join(dossier_donnees, "conversation.json"))
        self.apprentissage = Integrateur(self.connaissances, self.vocabulaire)
        # Le grand dictionnaire (data/lexique.sqlite), s'il est présent.
        self.lexique = Lexique(os.path.join(dossier_donnees, "lexique.sqlite"))
        if fonction_recherche is not None:
            self.fonction_recherche = fonction_recherche
            self.mode_recherche = mode_recherche
        else:
            self.fonction_recherche, self.mode_recherche = (
                recherche_ia.creer_chaine_par_defaut())
        self.mot_en_attente = ""
        # Le dernier mot connu qu'elle a expliqué, pour éviter de
        # répéter la même tournure si on redemande tout de suite (étape 4).
        self.dernier_mot_connu = None

    # ---- boucle principale --------------------------------------------------

    def traiter(self, texte: str) -> str:
        texte = texte.strip()
        if not texte:
            return "Je t'écoute."

        analyse = intentions.intention(texte)
        self.memoire.ajouter("utilisateur", texte)

        reponses = {
            "vide": "Je t'écoute.",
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
        reponse = reponses.get(analyse["type"], self._repondre_inconnu)(analyse)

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
        dictionnaire. Ce qui y est lu s'enregistre comme à vérifier."""
        entree = self.lexique.definition_de(sujet)
        if not entree:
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
