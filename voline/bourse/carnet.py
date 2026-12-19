"""Le carnet de bourse de vif : ses regles, ses setups, ses trades.

Un simple fichier JSON (bases/carnet_bourse.json). VOLINE le lit pour
se souvenir de la facon de trader de vif, et peut lui rappeler ses
propres regles au moment d'un trade. C'est la memoire "elle retient"
du plan convenu : elle retient, puis elle voit, puis elle agit.
"""

import copy
import json
import os

CHEMIN_DEFAUT = "bases/carnet_bourse.json"

_VIDE = {"regles": [], "setups": [], "historique": []}


def charger(chemin: str = CHEMIN_DEFAUT) -> dict:
    """Lit le carnet ; le cree vide s'il n'existe pas encore."""
    if not os.path.exists(chemin):
        enregistrer(copy.deepcopy(_VIDE), chemin)
        return copy.deepcopy(_VIDE)
    with open(chemin, encoding="utf-8") as fichier:
        donnees = json.load(fichier)
    for cle in _VIDE:
        donnees.setdefault(cle, [])
    return donnees


def enregistrer(donnees: dict, chemin: str = CHEMIN_DEFAUT):
    os.makedirs(os.path.dirname(chemin) or ".", exist_ok=True)
    with open(chemin, "w", encoding="utf-8") as fichier:
        json.dump(donnees, fichier, indent=2, ensure_ascii=False)


class CarnetBourse:
    """Le carnet, charge en memoire et sauvegarde a chaque ajout."""

    def __init__(self, chemin: str = CHEMIN_DEFAUT):
        self.chemin = chemin
        self.donnees = charger(chemin)

    # ---- ajouts -------------------------------------------------------------

    def ajouter_regle(self, texte: str):
        if texte.strip():
            self.donnees["regles"].append(texte.strip())
            self._sauver()

    def ajouter_setup(self, texte: str):
        if texte.strip():
            self.donnees["setups"].append(texte.strip())
            self._sauver()

    def ajouter_trade(self, texte: str):
        if texte.strip():
            self.donnees["historique"].append(texte.strip())
            self._sauver()

    # ---- lecture ------------------------------------------------------------

    def en_resume(self) -> str:
        """Un petit bloc de texte a glisser au cerveau, pour qu'il se
        souvienne des regles de vif pendant la conversation. Vide si
        le carnet est vide."""
        lignes = []
        if self.donnees["regles"]:
            lignes.append("Les regles de vif :")
            lignes += ["- " + r for r in self.donnees["regles"]]
        if self.donnees["setups"]:
            lignes.append("Les setups de vif :")
            lignes += ["- " + s for s in self.donnees["setups"]]
        if self.donnees["historique"]:
            lignes.append("Ce que vif a appris de ses trades :")
            lignes += ["- " + h for h in self.donnees["historique"]]
        if not lignes:
            return ""
        return ("Carnet de bourse de vif (rappelle-lui doucement ses "
                "regles s'il semble les oublier) :\n" + "\n".join(lignes))

    def _sauver(self):
        enregistrer(self.donnees, self.chemin)
