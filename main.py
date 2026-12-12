"""VOLINE — conversation en direct, dans le terminal.

Lancement :
    python main.py

Commandes pendant la discussion :
    /aide               affiche les commandes
    /profil             montre ce que VOLINE sait de toi
    /retiens cle valeur  fait retenir un fait (« /retiens prenom Antonin »)
    /correction texte   fait retenir une correction
    /oublier cle        efface un fait du profil
    /memoire effacer    efface toute la mémoire
    /quit               quitte VOLINE
"""

import sys

from voline.configuration import charger_config, ErreurConfiguration, resoudre_chemin
from voline.memoire import Memoire
from voline.moteur import creer_moteur, ErreurMoteur, MESSAGE_MODELE_MANQUANT
from voline.personnalite import PROMPT_SYSTEME

BANNIERE = r"""
  ██╗   ██╗ ██████╗ ██╗     ██╗███╗   ██╗███████╗
  ██║   ██║██╔═══██╗██║     ██║████╗  ██║██╔════╝
  ██║   ██║██║   ██║██║     ██║██╔██╗ ██║█████╗
  ╚██╗ ██╔╝██║   ██║██║     ██║██║╚██╗██║██╔══╝
   ╚████╔╝ ╚██████╔╝███████╗██║██║ ╚████║███████╗
    ╚═══╝   ╚═════╝ ╚═════╝ ╚═╝╚═╝  ╚═══╝╚══════╝
     IA locale · cerveau GGUF · mémoire persistante
"""

AIDE = """Commandes :
  /profil              ce que VOLINE sait de toi
  /retiens cle valeur   retient un fait (« /retiens prenom Antonin »)
  /correction texte     retient une correction
  /oublier cle          efface un fait du profil
  /memoire effacer      efface toute la mémoire
  /quit                 quitte"""


def afficher_profil(memoire: Memoire):
    if not memoire.profil and not memoire.corrections:
        print("VOLINE ne sait encore rien de toi.")
        return
    for cle, valeur in memoire.profil.items():
        print(f"  {cle} : {valeur}")
    for correction in memoire.corrections:
        print(f"  correction : {correction}")


def traiter_commande(entree: str, memoire: Memoire) -> bool:
    """Exécute une commande. Renvoie False pour quitter."""
    parties = entree.split(maxsplit=2)
    commande = parties[0].lower()

    if commande == "/quit":
        print("VOLINE : à plus tard... ne fais pas de bêtises sans moi.")
        return False
    if commande == "/aide":
        print(AIDE)
    elif commande == "/profil":
        afficher_profil(memoire)
    elif commande == "/retiens":
        if len(parties) < 3:
            print("Utilisation : /retiens cle valeur")
        else:
            memoire.retenir(parties[1], parties[2])
            print(f"Retenu : {parties[1]} → {parties[2]}")
    elif commande == "/correction":
        if len(parties) < 2:
            print("Utilisation : /correction texte")
        else:
            memoire.corriger(parties[1])
            print("Correction retenue.")
    elif commande == "/oublier":
        if len(parties) < 2:
            print("Utilisation : /oublier cle")
        elif memoire.oublier(parties[1]):
            print(f"Oublié : {parties[1]}")
        else:
            print(f"Je n'avais rien retenu sous « {parties[1]} ».")
    elif commande == "/memoire" and len(parties) > 1 and parties[1] == "effacer":
        memoire.effacer_tout()
        print("Mémoire entièrement effacée.")
    else:
        print(f"Commande inconnue : {commande} (tape /aide)")
    return True


def boucle():
    print(BANNIERE)

    try:
        config = charger_config()
        memoire = Memoire(dossier=resoudre_chemin("data/memoire"))
    except ErreurConfiguration as erreur:
        print(f"[ERREUR] Configuration : {erreur}")
        input("Appuyez sur une touche pour continuer...")
        return 1

    print("VOLINE charge son cerveau... (quelques secondes)")
    try:
        moteur = creer_moteur(
            {**config, "modele": resoudre_chemin(config["modele"])},
            PROMPT_SYSTEME)
    except ErreurMoteur as erreur:
        print(f"[ERREUR] VOLINE ne peut pas démarrer.\n\n{erreur or MESSAGE_MODELE_MANQUANT}")
        input("Appuyez sur une touche pour continuer...")
        return 1

    print("VOLINE est prête. Tape /aide pour les commandes, /quit pour partir.\n")

    while True:
        try:
            entree = input("Toi   : ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\nVOLINE : à plus tard !")
            break

        if not entree:
            continue
        if entree.startswith("/"):
            if not traiter_commande(entree, memoire):
                break
            continue

        historique = memoire.derniers_echanges(config["nb_echanges_memoire"])
        try:
            reponse = moteur.generer(historique, memoire.souvenir_texte())
        except Exception as erreur:
            print(f"[VOLINE a buggé] {erreur}")
            continue

        memoire.ajouter_echange("user", entree)
        memoire.ajouter_echange("assistant", reponse)
        print(f"VOLINE : {reponse}\n")

    return 0


if __name__ == "__main__":
    sys.exit(boucle())
