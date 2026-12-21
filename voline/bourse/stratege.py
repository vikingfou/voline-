"""Le stratege de VOLINE : les filets de securite de son argent.

Elle est sa propre gerante (decide par vif) : on ne lui DONNE PAS les
regles (« achete quand le RSI est bas », c'est trop facile). Son
cerveau lit les indicateurs du marche dans son briefing et decide
toute seule d'ouvrir, de fermer ou d'attendre — voir
Discussion.consulter_gestion.

Ce module ne garde que le filet de securite, le meme qu'une vraie
maison de gestion impose a ses gerantes : un stop d'urgence. Si une
position perd trop, elle est fermee quoi qu'elle pense — pour qu'une
serie de mauvaises decisions ne vide pas son capital en une semaine.
(Si vif veut lui faire confiance a 100 %, ce seuil se regle ici.)
"""

from voline.bourse import indicateurs

# Le filet : une position qui perd 5 % est coupee, sans discussion.
STOP_URGENCE = -0.05


def _dernier_prix(bougies: list) -> float:
    return bougies[-1].get("fermeture") if bougies else None


def decider(bougies: list, portefeuille, prix: float = None,
            symbole: str = "") -> dict:
    """Le filet de securite du moment : couper une position en
    urgence, ou None. Jamais une erreur de calcul ne doit la faire
    trader au hasard."""
    try:
        return _decider(bougies, portefeuille, prix, symbole)
    except Exception:
        return None


def _decider(bougies: list, portefeuille, prix: float, symbole: str):
    prix = prix if prix is not None else _dernier_prix(bougies)
    if not bougies or not prix or prix <= 0:
        return None
    for index, position in enumerate(portefeuille.positions):
        if position["symbole"] != symbole:
            continue
        variation = (prix - position["prix_entree"]) / position["prix_entree"]
        if variation <= STOP_URGENCE:
            return {"action": "fermer", "index": index,
                    "raison": f"stop d'urgence "
                              f"({variation * 100:.1f} %)"}
    return None
