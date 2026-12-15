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

import sys

from voline.discussion import Discussion

BANNIERE = r"""
  ██╗   ██╗ ██████╗ ██╗     ██╗███╗   ██╗███████╗
  ██║   ██║██╔═══██╗██║     ██║████╗  ██║██╔════╝
  ██║   ██║██║   ██║██║     ██║██╔██╗ ██║█████╗
  ╚██╗ ██╔╝██║   ██║██║     ██║██║╚██╗██║██╔══╝
   ╚████╔╝ ╚██████╔╝███████╗██║██║ ╚████║███████╗
    ╚═══╝   ╚═════╝ ╚═════╝ ╚═╝╚═╝  ╚═══╝╚══════╝
   moteur linguistique · sans LLM · 100% Python pur
"""

AIDE = """Commandes :
  /connaissances      tout ce que VOLINE sait (avec niveaux de confiance)
  /profil             ce qu'elle sait de toi
  /effacer            vide l'historique de conversation
  /quit               quitte

Pour apprendre : « X est ... » puis « c'est vrai » (ou « c'est faux »)
Pour chercher :  « cherche mot »"""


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
    discussion = Discussion()
    print(f"Vocabulaire de départ : {discussion.vocabulaire.nombre_mots()} mots.")
    if discussion.lexique.disponible():
        print(f"Grand lexique : {discussion.lexique.nombre_mots():,} mots "
              "chargés.".replace(",", " "))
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
        if commande == "/profil":
            afficher_profil(discussion)
            continue
        if commande == "/effacer":
            discussion.memoire.effacer()
            print("Historique de conversation effacé.")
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
