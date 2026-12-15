"""Mémoire conversationnelle : le fil de nos échanges, le profil.

Elle conserve le contexte récent (pour revenir sur ce qui a été dit)
et ce que VOLINE sait de son interlocuteur (prénom...).
"""

import json
import os
import threading


class MemoireConversation:
    def __init__(self, chemin: str):
        self.chemin = chemin
        self._verrou = threading.Lock()
        os.makedirs(os.path.dirname(chemin) or ".", exist_ok=True)
        self.donnees = self._lire()

    def _lire(self) -> dict:
        if not os.path.exists(self.chemin):
            return {"profil": {}, "historique": []}
        with open(self.chemin, encoding="utf-8") as fichier:
            return json.load(fichier)

    def _ecrire(self):
        with open(self.chemin, "w", encoding="utf-8") as fichier:
            json.dump(self.donnees, fichier, indent=2, ensure_ascii=False)

    # ---- profil -------------------------------------------------------------

    def retenir(self, cle: str, valeur: str):
        with self._verrou:
            self.donnees["profil"][cle] = valeur
            self._ecrire()

    def profil(self, cle: str, defaut: str = "") -> str:
        return self.donnees["profil"].get(cle, defaut)

    # ---- historique ---------------------------------------------------------

    def ajouter(self, role: str, texte: str, maximum: int = 50):
        with self._verrou:
            self.donnees["historique"].append({"role": role, "contenu": texte})
            self.donnees["historique"] = self.donnees["historique"][-maximum:]
            self._ecrire()

    def derniers(self, nombre: int = 5) -> list:
        return list(self.donnees["historique"][-nombre:])

    def effacer(self):
        with self._verrou:
            self.donnees["historique"] = []
            self._ecrire()
