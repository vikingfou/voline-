"""Le stratege de VOLINE : comment elle decide toute seule.

Elle est sa propre gerante (decide par vif) : elle surveille le
marche en continu, et elle ouvre ou ferme des positions avec son
argent de papier quand les conditions lui plaisent. Sa strategie est
ecrite noir sur blanc ici (pas dans un cerveau GGUF, trop aleatoire
pour de l'argent, meme en papier) — elle restera explicable : chaque
decision porte sa raison.

Sa v1, volontairement simple :
- elle achete le repli : RSI en survente (moins de 30) AMORCE D'UN
  REBOND (la derniere bougie est verte) — jamais un couteau qui tombe ;
- elle lache moins de 25 % de sa fortune par position (et jamais
  plus de 40 % meme en forte survente : le plafond de 50 % du
  portefeuille reste le mur) ;
- elle coupe une position a +2 % (objectif) ou -2 % (stop), ou si le
  RSI passe en surachat (plus de 70).
"""

from voline.bourse import indicateurs
from voline.bourse.portefeuille import (FRAIS, plafond_montant,
                                        MONTANT_MIN)

OBJECTIF = 0.02    # +2 % : elle prend son profit
STOP = -0.02       # -2 % : elle coupe la perte
SURACHAT = 70.0
SURVENTE = 30.0
PART_NORMALE = 0.25
PART_FORT = 0.40


def _dernier_prix(bougies: list) -> float:
    return bougies[-1].get("fermeture") if bougies else None


def decider(bougies: list, portefeuille, prix: float = None,
            symbole: str = "") -> dict:
    """Sa decision du moment : une action a faire, ou None. Jamais
    une erreur de calcul ne doit la faire trader au hasard."""
    try:
        return _decider(bougies, portefeuille, prix, symbole)
    except Exception:
        return None


def _decider(bougies: list, portefeuille, prix: float, symbole: str):
    prix = prix if prix is not None else _dernier_prix(bougies)
    if not bougies or not prix or prix <= 0:
        return None
    rsi = indicateurs.rsi(bougies, 14)
    derniere = bougies[-1]
    rebond = (derniere.get("fermeture", 0)
              > derniere.get("ouverture", 0))

    # D'abord ses positions ouvertes : les gerer passe avant tout.
    for index, position in enumerate(portefeuille.positions):
        if position["symbole"] != symbole:
            continue
        variation = (prix - position["prix_entree"]) / position["prix_entree"]
        if variation >= OBJECTIF:
            return {"action": "fermer", "index": index,
                    "raison": f"objectif de profit atteint "
                              f"(+{variation * 100:.1f} %)"}
        if variation <= STOP:
            return {"action": "fermer", "index": index,
                    "raison": f"stop de perte (-{abs(variation) * 100:.1f} %)"}
        if rsi is not None and rsi > SURACHAT:
            return {"action": "fermer", "index": index,
                    "raison": f"surachat (RSI {rsi:.0f}), je prends mon gain"}

    # Pas de position : elle regarde si c'est le moment d'entrer.
    if portefeuille.capital < MONTANT_MIN:
        return None
    if rsi is None or rsi >= SURVENTE:
        return None
    if not rebond:
        return None   # un couteau qui tombe, elle ne l'attrape pas
    fortune = portefeuille.valeur_totale(prix)
    part = PART_FORT if rsi < 25 else PART_NORMALE
    montant = min(fortune * part, plafond_montant(fortune),
                  portefeuille.capital)
    if montant < MONTANT_MIN:
        return None
    return {"action": "ouvrir", "montant": round(montant, 2),
            "raison": f"survente (RSI {rsi:.0f}) avec la tendance "
                      f"qui tient, j'entre doucement"}
