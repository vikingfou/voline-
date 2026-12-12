"""Mémoire persistante de VOLINE, stockée localement en JSON.

Trois couches :
  - le profil : ce qu'elle sait de son utilisateur (goûts, faits de vie) ;
  - les corrections : ce qu'il lui a appris à faire ou ne pas faire ;
  - l'historique : les derniers échanges, pour suivre la conversation.

Tout vit dans data/memoire/ et reste sur le PC.
"""

import json
import os
import threading


class Memoire:
    def __init__(self, dossier: str = os.path.join("data", "memoire")):
        self.dossier = dossier
        self._verrou = threading.Lock()
        os.makedirs(dossier, exist_ok=True)
        self.profil = self._lire("profil.json", {})
        self.corrections = self._lire("corrections.json", [])
        self.historique = self._lire("historique.json", [])

    # ---- lecture/écriture de base ------------------------------------------

    def _chemin(self, nom: str) -> str:
        return os.path.join(self.dossier, nom)

    def _lire(self, nom: str, defaut):
        chemin = self._chemin(nom)
        if not os.path.exists(chemin):
            return defaut
        with open(chemin, encoding="utf-8") as fichier:
            return json.load(fichier)

    def _ecrire(self, nom: str, donnees):
        with open(self._chemin(nom), "w", encoding="utf-8") as fichier:
            json.dump(donnees, fichier, indent=2, ensure_ascii=False)

    # ---- profil -------------------------------------------------------------

    def retenir(self, cle: str, valeur: str):
        """Se souvient d'un fait sur l'utilisateur ("prénom", "sport"...)."""
        with self._verrou:
            self.profil[cle] = valeur
            self._ecrire("profil.json", self.profil)

    def oublier(self, cle: str) -> bool:
        with self._verrou:
            if cle not in self.profil:
                return False
            del self.profil[cle]
            self._ecrire("profil.json", self.profil)
            return True

    # ---- corrections --------------------------------------------------------

    def corriger(self, texte: str):
        """Retient une correction de l'utilisateur ("ne me tutoie pas"...)."""
        with self._verrou:
            if texte not in self.corrections:
                self.corrections.append(texte)
                self._ecrire("corrections.json", self.corrections)

    # ---- historique ---------------------------------------------------------

    def ajouter_echange(self, role: str, texte: str, maximum: int = 40):
        with self._verrou:
            self.historique.append({"role": role, "contenu": texte})
            self.historique = self.historique[-maximum:]
            self._ecrire("historique.json", self.historique)

    def derniers_echanges(self, nombre: int = 8) -> list:
        with self._verrou:
            return [
                {"role": e["role"], "contenu": e["contenu"]}
                for e in self.historique[-nombre:]
            ]

    # ---- résumé injecté dans le prompt système -------------------------------

    def souvenir_texte(self) -> str:
        morceaux = []
        if self.profil:
            faits = " ; ".join(f"{k} : {v}" for k, v in self.profil.items())
            morceaux.append(f"Ce que tu sais de ton interlocuteur : {faits}.")
        if self.corrections:
            regles = " ; ".join(self.corrections[-10:])
            morceaux.append(f"Corrections qu'il t'a données : {regles}.")
        return "\n".join(morceaux)

    def effacer_tout(self):
        with self._verrou:
            self.profil, self.corrections, self.historique = {}, [], []
            for nom in ("profil.json", "corrections.json", "historique.json"):
                if os.path.exists(self._chemin(nom)):
                    os.remove(self._chemin(nom))
