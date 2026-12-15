"""La mécanique de l'école : faire la classe à VOLINE.

Une séance suit toujours le même déroulé :
  1. la maîtresse annonce la leçon et explique la règle du jour ;
  2. pour chaque mot : la maîtresse le présente, VOLINE l'enregistre
     dans ses bases (état FIABLE, origine « ecole » — c'est du cours),
     puis le récite de mémoire pour vérification ;
  3. question de révision, puis bulletin du jour.

La voix de la maîtresse : si une API est configurée (api.json —
Gemini, OpenAI, Mistral, Ollama local...), elle formule les phrases
en direct. Sinon, la maîtresse parle avec les phrases écrites du
programme. Dans tous les cas, CE QUE VOLINE RETIENT vient des fiches
de leçons, jamais de l'improvisation d'une IA.
"""

import json
import os
import threading

from voline import api_ia
from voline.ecole.lecons import LECONS

SYSTEME_MAITRESSE = (
    "Tu es la maîtresse d'école de Voline, une IA francophone qui "
    "apprend. Tu t'adresses à elle simplement, avec encouragement. "
    "Réponds en deux phrases maximum, en français, sans te présenter.")

FICHIER_PROGRES = "ecole.json"


class Scolarite:
    def __init__(self, discussion, dossier_donnees: str = "data",
                 fonction_maitresse=None):
        self.discussion = discussion
        self.chemin_progres = os.path.join(dossier_donnees, FICHIER_PROGRES)
        self.verrou = threading.Lock()
        self.progres = self._lire_progres()
        # La voix de la maîtresse : API réelle, ou phrases écrites.
        self.fonction_maitresse = (fonction_maitresse
                                   or self._maaitresse_par_api)
        self.stop_demande = False

    # ---- progression --------------------------------------------------------

    def _lire_progres(self) -> dict:
        try:
            with open(self.chemin_progres, encoding="utf-8") as fichier:
                return json.load(fichier)
        except (OSError, ValueError):
            return {}

    def _ecrire_progres(self):
        os.makedirs(os.path.dirname(self.chemin_progres), exist_ok=True)
        with self.verrou:
            with open(self.chemin_progres, "w", encoding="utf-8") as fichier:
                json.dump(self.progres, fichier, ensure_ascii=False, indent=2)

    def matieres(self):
        return list(LECONS.keys())

    def numero_prochaine_lecon(self, matiere: str) -> int:
        """Numéro de la prochaine leçon (ancien format entier accepté)."""
        etat = self.progres.get(matiere, 0)
        if isinstance(etat, dict):
            return etat.get("lecon", 0)
        return etat

    def mot_de_depart(self, matiere: str) -> int:
        """Index du prochain mot à enseigner dans cette leçon."""
        etat = self.progres.get(matiere, 0)
        if isinstance(etat, dict):
            return etat.get("mot", 0)
        return 0

    def _enregistrer_position(self, matiere: str, lecon: int, mot: int):
        self.progres[matiere] = {"lecon": lecon, "mot": mot}
        self._ecrire_progres()

    def programme_termine(self, matiere: str) -> bool:
        return self.numero_prochaine_lecon(matiere) >= len(LECONS[matiere])

    # ---- la voix de la maîtresse ---------------------------------------------

    def _maaitresse_par_api(self, consigne: str) -> str:
        """Formule via l'API configurée ; renvoie "" si indisponible."""
        texte = api_ia.demander(consigne, systeme=SYSTEME_MAITRESSE)
        return texte or ""

    # ---- la séance -------------------------------------------------------------

    def faire_toutes_les_lecons(self, matiere: str, afficher=print,
                                ecouter=input):
        """Enchaîne toutes les leçons restantes de la matière, sans pause
        entre elles. « stop » interrompt à tout moment. Renvoie True si
        le programme de la matière est terminé."""
        self.stop_demande = False
        while not self.programme_termine(matiere):
            bulletin = self.faire_lecon(matiere, afficher, ecouter)
            if bulletin:
                afficher(bulletin)
            if self.stop_demande:
                return False
        return True

    def faire_lecon(self, matiere: str, afficher=print, ecouter=input):
        """Déroule la prochaine leçon de la matière. Renvoie le bulletin.

        `afficher` et `ecouter` sont injectables pour les tests.
        """
        lecons = LECONS.get(matiere)
        if not lecons:
            afficher(f"Je n'enseigne pas encore la matière « {matiere} ».")
            return None
        numero = self.numero_prochaine_lecon(matiere)
        if numero >= len(lecons):
            afficher("Programme terminé pour cette matière ! "
                     "Voline connaît toutes les leçons.")
            return None
        lecon = lecons[numero]
        debut = self.mot_de_depart(matiere)
        appris = []
        self.stop_demande = False

        afficher(f"\n── Leçon {numero + 1} : {lecon['titre']} ──")
        if debut > 0:
            afficher(f"(on reprend au mot {debut + 1} de cette leçon)")
        self._dire(afficher,
                   f"Bonjour Voline ! Aujourd'hui : {lecon['titre'].lower()}. "
                   + lecon["regle"])

        for mot, definition in lecon["mots"][debut:]:
            self._dire(afficher, self._lecon_du_mot(mot, definition))
            self.discussion.apprentissage.apprendre_definition(
                mot, definition, origine="ecole")
            afficher(f"VOLINE : {self._recitation(mot)}")
            if self._valider_mot(ecouter, afficher, mot):
                break
            appris.append((mot, definition))

        self._dire(afficher,
                   f"Question de révision, Voline : {lecon['question']} "
                   "Tu peux y répondre quand tu seras prête.")
        if self.stop_demande:
            # stop au milieu : on reprendra à ce mot exact
            self._enregistrer_position(matiere, numero, debut + len(appris))
        else:
            self._enregistrer_position(matiere, numero + 1, 0)
        return self._bulletin(matiere, lecon, appris)

    def _lecon_du_mot(self, mot: str, definition: str) -> str:
        consigne = (
            f"Explique à Voline le mot « {mot} » en classe : signification "
            f"simple (définition de référence : {definition}) et un petit "
            "exemple d'emploi. Deux phrases maximum.")
        texte_api = self.fonction_maitresse(consigne)
        if texte_api:
            return texte_api
        return (f"Écoute bien, Voline. « {mot} », c'est {definition}. "
                f"Répète-moi : qu'est-ce que « {mot} » ?")

    def _recitation(self, mot: str) -> str:
        entree = self.discussion.connaissances.definition_de(mot)
        if entree and entree.get("definition"):
            return (f"« {mot} », c'est {entree['definition']}. "
                    "Je l'ai bien enregistré !")
        return f"Je viens d'apprendre « {mot} », je le garde en mémoire."

    def _valider_mot(self, ecouter, afficher, mot: str) -> bool:
        """Le maître valide ce que VOLINE vient d'apprendre.

        Entrée ou « oui » : on passe au mot suivant. Une autre phrase
        est prise pour une correction : la version du maître remplace
        la mienne (état FIABLE, origine ecole) et VOLINE la re-récite.
        « stop » clôt la séance. Renvoie True si la leçon doit s'arrêter.
        """
        while True:
            try:
                reponse = ecouter(
                    "Acceptes-tu ? (entrée ou oui = validé, ou écris ta "
                    "correction, stop pour finir) ").strip()
            except (EOFError, KeyboardInterrupt):
                self.stop_demande = True
                return True
            bas = reponse.lower()
            if bas == "stop":
                self.stop_demande = True
                return True
            if bas in ("", "oui", "o", "ok", "d'accord", "daccord",
                       "bien", "voilà", "yes"):
                return False
            self.discussion.apprentissage.apprendre_definition(
                mot, reponse, origine="ecole")
            self._dire(afficher,
                       f"Merci pour la correction ! « {mot} », c'est "
                       f"donc {reponse}. Voline, retiens cette version.")
            afficher(f"VOLINE : {self._recitation(mot)}")

    def _dire(self, afficher, texte_scripte: str):
        """Affiche la parole de la maîtresse (API ou script)."""
        afficher(f"MAÎTRESSE : {texte_scripte}")

    def _bulletin(self, matiere: str, lecon: dict, appris: list) -> str:
        mots = ", ".join(mot for mot, _ in appris)
        lignes = [f"\n── BULLETIN DU JOUR ({matiere}) ──",
                  f"Leçon : {lecon['titre']}",
                  f"Mots appris : {len(appris)} ({mots})",
                  "Origine : ecole — état FIABLE directement.",
                  "Tout est enregistré. À la prochaine séance !"]
        return "\n".join(lignes)
