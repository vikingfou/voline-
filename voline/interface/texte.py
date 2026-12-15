"""Préparation des textes à afficher dans l'interface graphique.

Des fonctions pures, sans fenêtre : faciles à tester et réutilisables
aussi bien par la console (main.py) que par la fenêtre (fenetre.py).
"""

SYMBOLES = {"entendu": "entendu", "a_verifier": "à vérifier", "fiable": "FIABLE"}


def connaissances_texte(connaissances) -> str:
    """Tout ce que VOLINE connaît, une définition par ligne, avec son état."""
    tout = connaissances.tout()
    if not tout:
        return "VOLINE ne connaît encore aucune définition."
    lignes = []
    for entree in tout:
        etat = SYMBOLES.get(entree["etat"], entree["etat"])
        lignes.append(
            f"  {entree['mot']} = {entree['definition']}  [{etat}]")
    return "\n".join(lignes)


def profil_texte(profil: dict) -> str:
    """Ce que VOLINE retient de toi, une information par ligne."""
    if not profil:
        return "VOLINE ne sait encore rien de toi."
    return "\n".join(f"  {cle} : {valeur}" for cle, valeur in profil.items())


def aide_texte() -> str:
    """L'aide affichée dans la fenêtre."""
    return (
        "Pour apprendre : écris « X est ... » puis « c'est vrai » (ou « c'est faux »)\n"
        "Pour chercher : « cherche mot »\n"
        "Commandes : /connaissances, /profil, /effacer, /quit")
