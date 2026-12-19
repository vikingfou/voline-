"""VOLINE — version moteur linguistique, conversation en direct.

Lancement :
    python main.py

VOLINE apprend pendant que vous discutez :
    « la bourse est un marché »   -> elle enregistre (état « entendu »)
    « c'est vrai »                -> la connaissance devient « fiable »
    « c'est faux »                -> elle oublie et demande la bonne version
    « cherche chat »              -> elle consulte Internet (Wikipédia)

Commandes :
    /aide             liste des commandes
    /connaissances    tout ce que VOLINE sait, avec niveaux de confiance
    /profil           ce qu'elle sait de toi
    /effacer          vide l'historique de conversation
    /quit             quitte
"""

import os
import sys

from voline.configuration import charger_config
from voline.discussion import Discussion
from voline.moteur import ErreurMoteur, creer_moteur
from voline.personnalite import PROMPT_SYSTEME

BANNIERE = r"""
  ██╗   ██╗ ██████╗ ██╗     ██╗███╗   ██╗███████╗
  ██║   ██║██╔═══██╗██║     ██║████╗  ██║██╔════╝
  ██║   ██║██║   ██║██║     ██║██╔██╗ ██║█████╗
  ╚██╗ ██╔╝██║   ██║██║     ██║██║╚██╗██║██╔══╝
   ╚████╔╝ ╚██████╔╝███████╗██║██║ ╚████║███████╗
    ╚═══╝   ╚═════╝ ╚═════╝ ╚═╝╚═╝  ╚═══╝╚══════╝
   moteur linguistique · 100% local · cerveau GGUF optionnel
"""

AIDE = """Commandes :
  /connaissances      tout ce que VOLINE sait (avec niveaux de confiance)
  /carnet             le carnet de bourse (regles, setups, trades)
  /oublier mot        fait oublier une définition à VOLINE
  /profil             ce qu'elle sait de toi
  /effacer            vide l'historique de conversation
  /quit               quitte

Pour apprendre : « X est ... » puis « c'est vrai » (ou « c'est faux »)
Pour chercher :  « cherche mot »"""


def afficher_carnet(discussion):
    donnees = discussion.carnet.donnees
    titres = {"regles": "Mes regles", "setups": "Mes setups",
              "historique": "Mes trades et lecons"}
    vide = True
    for cle, titre in titres.items():
        print(f"  -- {titre} --")
        for entree in donnees[cle]:
            print(f"  {entree}")
            vide = False
    if vide:
        print("  (carnet vide : dis-lui tes regles, elle les retiendra)")


def afficher_connaissances(discussion):
    tout = discussion.connaissances.tout()
    if not tout:
        print("VOLINE ne connaît encore aucune définition.")
        return
    symboles = {"entendu": "entendu", "a_verifier": "à vérifier", "fiable": "FIABLE"}
    for entree in tout:
        print(f"  {entree['mot']} = {entree['definition']}  [{symboles.get(entree['etat'], entree['etat'])}]")


def afficher_profil(discussion):
    profil = discussion.memoire.donnees["profil"]
    if not profil:
        print("VOLINE ne sait encore rien de toi.")
        return
    for cle, valeur in profil.items():
        print(f"  {cle} : {valeur}")


def boucle():
    print(BANNIERE)
    print("VOLINE s'éveille...")

    # Le cerveau GGUF, s'il est présent : Voline répond alors avec un
    # vrai modele de langage en local, en gardant son école fait main.
    cerveau = None
    config = charger_config()
    try:
        print("VOLINE cherche son cerveau...")
        cerveau = creer_moteur(config, PROMPT_SYSTEME)
        print("Cerveau chargé.")
    except ErreurMoteur as erreur:
        print(f"[Cerveau absent] {erreur}")

    discussion = Discussion(cerveau=cerveau)
    print(f"Vocabulaire de départ : {discussion.vocabulaire.nombre_mots()} mots.")
    if discussion.lexique.disponible():
        print(f"Grand lexique : {discussion.lexique.nombre_mots():,} mots "
              "chargés.".replace(",", " "))
    if discussion.banque.disponible():
        print(f"Banque de discussions : "
              f"{discussion.banque.nombre_discussions():,} vraies "
              "répliques humaines.".replace(",", " "))
    else:
        print("Banque de discussions : absente. Pour de vraies "
              "conversations humaines, lance :")
        print("  python construire_conversations.py   (télécharge ~300 Mo "
              "de sous-titres, 5 a 10 min)")
    if discussion.mode_recherche == "ia":
        print("Recherche : Gemini (clé trouvée dans cle_api.txt).")
    else:
        print("Recherche : Wikipédia. Astuce : pour des réponses d'IA, crée un")
        print("  fichier cle_api.txt à la racine avec ta clé gratuite de")
        print("  https://aistudio.google.com/app/apikey")
    print("Tape /aide pour les commandes. Apprends-lui des choses !\n")

    while True:
        try:
            entree = input("Toi   : ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\nVOLINE : à plus tard, j'oublie rien de ce qu'on a appris !")
            break

        if not entree:
            continue

        commande = entree.lower()
        if commande == "/quit":
            print("VOLINE : à plus tard, j'oublie rien de ce qu'on a appris !")
            break
        if commande == "/aide":
            print(AIDE)
            continue
        if commande == "/connaissances":
            afficher_connaissances(discussion)
            continue
        if commande == "/carnet":
            afficher_carnet(discussion)
            continue
        if commande == "/profil":
            afficher_profil(discussion)
            continue
        if commande == "/effacer":
            discussion.memoire.effacer()
            print("Historique de conversation effacé.")
            continue
        if commande.startswith("/oublier "):
            mot = entree[len("/oublier "):].strip()
            if mot and discussion.apprentissage.contredire(mot):
                print(f"VOLINE a oublié « {mot} ».")
            else:
                print(f"VOLINE ne connaissait pas « {mot} ».")
            continue
        if entree.startswith("/"):
            print(f"Commande inconnue : {entree} (tape /aide)")
            continue

        try:
            reponse = discussion.traiter(entree)
        except Exception as erreur:
            print(f"[VOLINE a buggé] {erreur}")
            continue
        print(f"VOLINE : {reponse}\n")

    return 0


if __name__ == "__main__":
    sys.exit(boucle())
