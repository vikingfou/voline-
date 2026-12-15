"""La mécanique de l'école : faire la classe à VOLINE.

Une séance suit toujours le même déroulé :
  1. la maîtresse annonce la leçon et explique la règle du jour ;
  2. pour chaque mot : la maîtresse le présente, VOLINE l'enregistre
     dans ses bases (état FIABLE, origine « ecole » — c'est du cours),
     puis le récite de mémoire pour vérification ;
  3. question de révision, puis bulletin du jour.

La leçon est TOTALEMENT continue : aucun appui de touche entre les
mots, Voline apprend mot après mot sans s'arrêter. Ctrl+C interrompt
la séance : la position exacte (leçon + mot) est sauvegardée et la
prochaine séance reprendra là où elle s'était arrêtée.

La voix de la maîtresse : si une API est configurée (api.json —
Gemini, OpenAI, Mistral, Ollama local...), c'est elle la vraie
maîtresse : elle CRÉE chaque leçon (les mots et les définitions) sur
le thème du programme, et Voline enregistre tout en continu. Si
l'API est en panne ou absente, la maîtresse enseigne les fiches
écrites du programme (fiches dans lecons.py), mot après mot.
"""

import json
import os
import threading
import time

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
        # Petite pause entre deux mots pour que la classe soit lisible
        # (0 dans les tests). Ctrl+C pendant la pause arrête proprement.
        self.pause = 1.0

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

    def _enregistrer_position(self, matiere: str, lecon: int, mot: int,
                              fiche=None):
        etat = {"lecon": lecon, "mot": mot}
        if fiche:
            # leçon créée par l'API : on garde la fiche pour reprendre
            # exactement au même mot si la séance est interrompue
            etat["fiche"] = {
                "titre": fiche.get("titre", ""),
                "mots": [[mot, definition]
                         for mot, definition in fiche["mots"]]}
        self.progres[matiere] = etat
        self._ecrire_progres()

    def programme_termine(self, matiere: str) -> bool:
        """Fini seulement si le programme écrit est épuisé ET que la
        maîtresse n'a pas d'API : avec une API, l'école n'a pas de fin,
        elle crée de nouvelles leçons au fur et à mesure."""
        if self.numero_prochaine_lecon(matiere) < len(LECONS[matiere]):
            return False
        return not self.api_disponible()

    # ---- la voix de la maîtresse ---------------------------------------------

    def _maaitresse_par_api(self, consigne: str) -> str:
        """Formule via l'API configurée ; renvoie "" si indisponible."""
        texte = api_ia.demander(consigne, systeme=SYSTEME_MAITRESSE)
        return texte or ""

    # ---- la séance -------------------------------------------------------------

    def api_disponible(self) -> bool:
        """Vrai si la maîtresse a une vraie API pour créer ses leçons."""
        if api_ia.config_active() is None:
            return False
        fonction = getattr(self.fonction_maitresse, "__func__", None)
        return fonction is Scolarite._maaitresse_par_api

    def _fiche_api(self, matiere: str, theme: str):
        """Demande à l'IA de créer la leçon : 6 mots du thème avec une
        définition courte chacun. Renvoie une fiche {"titre", "mots"}
        ou None si l'API est en panne ou répond n'importe quoi."""
        consigne = (
            f"Tu prépares une leçon de {matiere} pour Voline, une IA qui "
            f"apprend. Thème du cours : « {theme} ». Choisis 6 mots "
            "importants de ce thème et donne pour chacun une définition "
            "très courte et simple, comme dans un dictionnaire pour "
            "enfant. Réponds UNIQUEMENT avec un JSON, sans autre texte, "
            "sous cette forme exacte : "
            '{"titre": "titre de la leçon", "mots": '
            '[{"mot": "...", "definition": "..."}]}')
        reponse = self.fonction_maitresse(consigne)
        return self._lire_fiche_json(reponse) if reponse else None

    @staticmethod
    def _lire_fiche_json(texte: str):
        """Extrait la leçon JSON (titre + mots) de la réponse de l'IA.
        Accepte aussi l'ancien format (simple tableau de mots)."""
        texte = texte.replace("```json", "").replace("```", "")
        debuts = [i for i in (texte.find("{"), texte.find("[")) if i != -1]
        if not debuts:
            return None
        debut = min(debuts)
        fin = max(texte.rfind("}"), texte.rfind("]"))
        if fin <= debut:
            return None
        try:
            donnees = json.loads(texte[debut:fin + 1])
        except ValueError:
            return None
        titre = ""
        if isinstance(donnees, dict):
            titre = str(donnees.get("titre", "")).strip()
            donnees = donnees.get("mots")
        if not isinstance(donnees, list):
            return None
        mots = []
        for entree in donnees:
            if not isinstance(entree, dict):
                continue
            mot = str(entree.get("mot", "")).strip()
            definition = str(entree.get("definition", "")).strip()
            # pas de double point dans les phrases de la classe
            definition = definition.rstrip(".").strip()
            if mot and definition:
                mots.append((mot, definition))
        if not mots:
            return None
        return {"titre": titre, "mots": mots}

    def faire_toutes_les_lecons(self, matiere: str, afficher=print):
        """Enchaîne toutes les leçons restantes de la matière, sans pause
        entre elles et sans aucune touche à presser. Ctrl+C interrompt à
        tout moment (position sauvegardée au mot exact). Renvoie True si
        le programme de la matière est terminé."""
        self.stop_demande = False
        try:
            while not self.programme_termine(matiere):
                bulletin = self.faire_lecon(matiere, afficher)
                if bulletin:
                    afficher(bulletin)
                if bulletin is None:
                    # plus rien à enseigner (API en panne en fin de
                    # programme écrite) : on arrête la chaîne proprement
                    return False
                if self.stop_demande:
                    return False
        except KeyboardInterrupt:
            # Ctrl+C entre deux leçons : tout est déjà enregistré.
            self.stop_demande = True
            return False
        return True

    def faire_lecon(self, matiere: str, afficher=print):
        """Déroule la prochaine leçon de la matière, d'un trait, mot après
        mot, sans attendre aucune touche. Renvoie le bulletin.

        Avec une API configurée (api.json), c'est l'IA qui CRÉE la
        leçon : les mots et les définitions viennent d'elle, et Voline
        les enregistre tous. Les fiches écrites du programme servent de
        secours si l'API est en panne. `afficher` est injectable pour
        les tests ; Ctrl+C interrompt la classe en sauvegardant la
        position exacte.
        """
        lecons = LECONS.get(matiere)
        if not lecons:
            afficher(f"Je n'enseigne pas encore la matière « {matiere} ».")
            return None
        numero = self.numero_prochaine_lecon(matiere)
        debut = self.mot_de_depart(matiere)
        etat = self.progres.get(matiere)
        fiche_sauvee = etat.get("fiche") if isinstance(etat, dict) else None
        appris = []
        self.stop_demande = False

        if fiche_sauvee and debut > 0:
            # reprise exacte d'une leçon créée par l'API, au bon mot
            lecon = {"titre": fiche_sauvee.get("titre", ""),
                     "mots": [(mot, definition)
                              for mot, definition in fiche_sauvee["mots"]]}
            question = "Peux-tu me redire un des mots appris aujourd'hui ?"
            par_api = True
        elif numero < len(lecons):
            scripte = lecons[numero]
            fiche_api = (self._fiche_api(matiere, scripte["titre"])
                         if debut == 0 and self.api_disponible() else None)
            if fiche_api:
                lecon = fiche_api
                par_api = True
            else:
                lecon = {"titre": scripte["titre"],
                         "mots": scripte["mots"],
                         "regle": scripte["regle"]}
                par_api = False
            question = scripte["question"]
        elif self.api_disponible():
            # programme écrit terminé : l'IA invente la suite, en continu
            fiche_api = self._fiche_api(
                matiere, f"de nouveaux mots importants de {matiere} "
                         f"(leçon numéro {numero + 1})")
            if not fiche_api:
                afficher("Programme terminé pour cette matière ! "
                         "Voline connaît toutes les leçons.")
                return None
            lecon = fiche_api
            question = "Peux-tu me redire un des mots appris aujourd'hui ?"
            par_api = True
        else:
            afficher("Programme terminé pour cette matière ! "
                     "Voline connaît toutes les leçons.")
            return None

        if not lecon.get("titre"):
            lecon["titre"] = f"Leçon de {matiere}"

        afficher(f"\n── Leçon {numero + 1} : {lecon['titre']} ──")
        if debut > 0:
            afficher(f"(on reprend au mot {debut + 1} de cette leçon)")
        regle = lecon.get("regle", "")
        self._dire(afficher,
                   f"Bonjour Voline ! Aujourd'hui : {lecon['titre'].lower()}. "
                   + regle)

        try:
            for mot, definition in lecon["mots"][debut:]:
                if par_api:
                    # la définition vient déjà de l'IA : on l'énonce
                    # directement, sans nouvel appel API
                    lecon_mot = (f"Écoute bien, Voline. « {mot} », c'est "
                                 f"{definition}. Répète-moi : qu'est-ce que "
                                 f"« {mot} » ?")
                else:
                    lecon_mot = self._lecon_du_mot(mot, definition)
                self._dire(afficher, lecon_mot)
                self.discussion.apprentissage.apprendre_definition(
                    mot, definition, origine="ecole")
                appris.append((mot, definition))
                afficher(f"VOLINE : {self._recitation(mot)}")
                if self.pause > 0:
                    time.sleep(self.pause)
        except KeyboardInterrupt:
            # Ctrl+C en pleine leçon : on garde tout ce qui est appris
            # et on mémorise le mot exact où la classe s'est arrêtée.
            self.stop_demande = True

        self._dire(afficher,
                   f"Question de révision, Voline : {question} "
                   "Tu peux y répondre quand tu seras prête.")
        if self.stop_demande:
            # Ctrl+C au milieu : on reprendra à ce mot exact,
            # avec la fiche de l'IA si c'en était une
            self._enregistrer_position(matiere, numero, debut + len(appris),
                                       fiche=lecon if par_api else None)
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
