"""Moteur d'apprentissage : intégrer les nouvelles informations.

Il fait le lien entre ce qui arrive (une phrase entendue, un résultat
de recherche) et la base de connaissances, en gérant les niveaux de
confiance et l'enrichissement du vocabulaire.
"""

from voline.connaissances.base import ETAT_A_VERIFIER, ETAT_ENTENDU, ETAT_FIABLE


class Integrateur:
    def __init__(self, connaissances, vocabulaire):
        self.connaissances = connaissances
        self.vocabulaire = vocabulaire

    def apprendre_definition(self, mot: str, definition: str,
                             origine: str = "utilisateur") -> str:
        """Enregistre une définition. Un mot nouveau entre au vocabulaire
        comme nom de genre inconnu (il se précisera plus tard)."""
        mot = mot.strip().lower()
        definition = definition.strip()
        if not mot or not definition:
            return ""
        self.vocabulaire.apprendre_nom(mot)
        if origine == "ecole":
            etat = ETAT_FIABLE      # du cours, pas de l'ouïe-dire
        elif origine in ("internet", "ia", "wiktionnaire", "cerveau"):
            etat = ETAT_A_VERIFIER
        else:
            etat = ETAT_ENTENDU
        self.connaissances.definir(mot, definition, etat=etat, origine=origine)
        return etat

    def apprendre_fait(self, sujet: str, information: str):
        self.connaissances.retenir_fait(sujet, information, etat=ETAT_ENTENDU)

    def valider(self, mot: str) -> bool:
        return self.connaissances.valider(mot)

    def contredire(self, mot: str) -> bool:
        return self.connaissances.contredire(mot)
