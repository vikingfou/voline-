"""L'École de VOLINE : la maîtresse fait la classe.

    python ecole.py

Tu choisis la matière (français, bourse...), la maîtresse donne la
leçon — en direct si une API est configurée dans api.json, sinon avec
les phrases écrites du programme — et « stop » clôt la séance avec le
bulletin. Tout ce que Voline apprend est enregistré au fur et à
mesure dans ses bases (état FIABLE, origine « ecole »).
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
        numero_lecon = ecole.numero_prochaine_lecon(matiere)
        etat = "programme terminé !" if ecole.programme_termine(matiere) \
            else f"prochaine leçon : {numero_lecon + 1}"
        print(f"  {numero}. {matiere}  ({etat})")

    while True:
        try:
            choix = input("\nQuelle matière ? (numéro ou nom, /quit pour "
                          "sortir) : ").strip().lower()
        except (EOFError, KeyboardInterrupt):
            print("\nÉcole fermée. Voline n'oublie rien de ses leçons !")
            return 0
        if choix in ("/quit", "quit", "q"):
            print("École fermée. Voline n'oublie rien de ses leçons !")
            return 0
        if choix.isdigit() and 1 <= int(choix) <= len(matieres):
            matiere = matieres[int(choix) - 1]
        elif choix in matieres:
            matiere = choix
        else:
            print("Je ne reconnais pas cette matière. Choisis un numéro.")
            continue

        print("Tape « stop » à tout moment pour clôturer la séance.")
        bulletin = ecole.faire_lecon(matiere)
        if bulletin:
            print(bulletin)
        try:
            encore = input("\nAutre leçon ? (entrée pour oui, autre chose "
                           "pour non) : ").strip().lower()
        except (EOFError, KeyboardInterrupt):
            print("\nÉcole fermée. Voline n'oublie rien de ses leçons !")
            return 0
        if encore:
            print("École fermée. Voline n'oublie rien de ses leçons !")
            return 0


if __name__ == "__main__":
    sys.exit(principal())
