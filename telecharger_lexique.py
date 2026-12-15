"""Obtenir le grand lexique de VOLINE (le dictionnaire du Wiktionnaire).

    python telecharger_lexique.py

Le fichier prêt à l'emploi n'est pas encore hébergé : la bonne méthode
aujourd'hui est de construire le lexique toi-même, en une commande :

    python construire_lexique.py

(le script télécharge la base du Wiktionnaire, environ 900 Mo, puis
fabrique data/lexique.sqlite avec plus de 2 millions de mots —
compte une heure au total, tu peux faire autre chose entre-temps.)
"""

import sys


def principal() -> int:
    import os
    if os.path.exists(os.path.join("data", "lexique.sqlite")):
        print("data/lexique.sqlite existe déjà : rien à faire.")
        return 0
    print("Le fichier prêt à l'emploi n'est pas encore hébergé.")
    print("Construis ton grand lexique toi-même, en une commande :")
    print()
    print("    python construire_lexique.py")
    print()
    print("(téléchargement ~900 Mo puis ~10 min de construction)")
    return 0


if __name__ == "__main__":
    sys.exit(principal())
