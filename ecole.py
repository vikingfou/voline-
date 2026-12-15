"""L'École de VOLINE : la maîtresse fait la classe.

    python ecole.py

Tu choisis la matière (français, bourse...), la maîtresse donne la
leçon — en direct si une API est configurée dans api.json, sinon avec
les phrases écrites du programme — et enchaîne toute seule, mot après
mot, sans que tu aies rien à presser. Ctrl+C clôt la séance : tout ce
que Voline a appris est déjà enregistré dans ses bases (état FIABLE,
origine « ecole »), et la prochaine séance reprendra au mot exact.
"""

import sys

from voline.discussion import Discussion
from voline.ecole.scolarite import Scolarite

BANNIERE = r"""
  ╔══════════════════════════════════╗
  ║        L'ÉCOLE DE VOLINE         ║
  ║   la maîtresse fait la classe    ║
  ╚══════════════════════════════════╝
"""


def principal() -> int:
    print(BANNIERE)
    discussion = Discussion()
    ecole = Scolarite(discussion)

    from voline import api_ia
    config_api = api_ia.config_active()
    if config_api:
        config = f"Maîtresse en direct : API « {config_api['type']} »"
    else:
        config = "Maîtresse avec les leçons écrites (aucune API détectée)"
    print(f"Vocabulaire de départ : {discussion.vocabulaire.nombre_mots()} mots.")
    print(config + "\n")

    print("Matières :")
    matieres = ecole.matieres()
    for numero, matiere in enumerate(matieres, start=1):
        if ecole.programme_termine(matiere):
            etat = "programme terminé !"
        else:
            numero_lecon = ecole.numero_prochaine_lecon(matiere)
            mot = ecole.mot_de_depart(matiere)
            etat = (f"leçon {numero_lecon + 1}, reprise au mot {mot + 1}"
                    if mot else f"prochaine leçon : {numero_lecon + 1}")
        print(f"  {numero}. {matiere}  ({etat})")
    print(f"  tout. toutes les matières, enchaînées")

    while True:
        try:
            choix = input("\nQuelle matière ? (numéro, nom ou « tout », "
                          "/quit pour sortir) : ").strip().lower()
        except (EOFError, KeyboardInterrupt):
            print("\nÉcole fermée. Voline n'oublie rien de ses leçons !")
            return 0
        if choix in ("/quit", "quit", "q"):
            print("École fermée. Voline n'oublie rien de ses leçons !")
            return 0
        if choix == "tout":
            print("La maîtresse enchaîne toute seule — Ctrl+C pour arrêter "
                  "et tout garder en mémoire.")
            for matiere in matieres:
                if ecole.programme_termine(matiere):
                    continue
                fini = ecole.faire_toutes_les_lecons(matiere)
                if not fini:
                    break
            print("\nProgramme du jour accompli !")
            try:
                encore = input("Encore ? (oui / non) : ").strip().lower()
            except (EOFError, KeyboardInterrupt):
                print("\nÉcole fermée. Voline n'oublie rien de ses leçons !")
                return 0
            if encore in ("non", "n", "stop", "q", "/quit"):
                print("École fermée. Voline n'oublie rien de ses leçons !")
                return 0
            continue
        if choix.isdigit() and 1 <= int(choix) <= len(matieres):
            matiere = matieres[int(choix) - 1]
        elif choix in matieres:
            matiere = choix
        else:
            print("Je ne reconnais pas cette matière. Choisis un numéro.")
            continue

        if ecole.programme_termine(matiere):
            print("Programme déjà terminé pour cette matière !")
            continue
        print("La maîtresse enchaîne toute seule — Ctrl+C pour arrêter "
              "et tout garder en mémoire.")
        ecole.faire_toutes_les_lecons(matiere)
        try:
            encore = input("\nEncore ? (oui / non) : ").strip().lower()
        except (EOFError, KeyboardInterrupt):
            print("\nÉcole fermée. Voline n'oublie rien de ses leçons !")
            return 0
        if encore in ("non", "n", "stop", "q", "/quit"):
            print("École fermée. Voline n'oublie rien de ses leçons !")
            return 0


if __name__ == "__main__":
    sys.exit(principal())
