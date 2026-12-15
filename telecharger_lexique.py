"""Télécharger le grand lexique de VOLINE (le dictionnaire du Wiktionnaire).

    python telecharger_lexique.py

Le fichier (quelques centaines de Mo) atterrit dans data/lexique.sqlite.
Au prochain lancement, Voline répondra à « c'est quoi ... ? » pour des
centaines de milliers de mots, en local, sans Internet. Sans ce
fichier, Voline vit exactement comme avant.
"""

import gzip
import os
import shutil
import sys
import urllib.request

URL = ("https://github.com/vikingfou/voline-/releases/download/"
       "lexique-v1/lexique.sqlite.gz")
ARCHIVE = os.path.join("data", "lexique.sqlite.gz")
SORTIE = os.path.join("data", "lexique.sqlite")


def principal() -> int:
    os.makedirs("data", exist_ok=True)
    if os.path.exists(SORTIE):
        print("data/lexique.sqlite existe déjà : rien à faire.")
        return 0
    print("Téléchargement du grand lexique...")
    requete = urllib.request.Request(URL, headers={
        "User-Agent": "Voline/1.0 (telechargement du lexique)"})
    try:
        with urllib.request.urlopen(requete, timeout=120) as source:
            with open(ARCHIVE, "wb") as sortie:
                shutil.copyfileobj(source, sortie, 1024 * 1024)
    except Exception as erreur:
        print(f"Téléchargement impossible : {erreur}")
        print("Vérifie ta connexion, ou construis le lexique toi-même :")
        print("  python construire_lexique.py   (long, ~2 Go à télécharger)")
        return 1
    print("Décompression...")
    with gzip.open(ARCHIVE, "rb") as archive:
        with open(SORTIE, "wb") as sortie:
            shutil.copyfileobj(archive, sortie, 1024 * 1024)
    os.remove(ARCHIVE)
    taille = os.path.getsize(SORTIE) / 1e6
    print(f"TERMINÉ : data/lexique.sqlite ({taille:.0f} Mo).")
    print("Relance Voline : elle connaît maintenant des centaines de "
          "milliers de mots !")
    return 0


if __name__ == "__main__":
    sys.exit(principal())
