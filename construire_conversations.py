"""Construire la banque de discussions de VOLINE.

Là où construire_lexique.py lui donne des millions de MOTS, ce script
lui donne des millions de vraies PHRASES humaines : les sous-titres
français de films et de séries (corpus gratuit OpenSubtitles, publié
via OPUS — un simple fichier texte compressé, aucun modèle à
installer, aucune API).

Chaque paire de répliques consécutives devient un échange :

    « tu fais quoi »  ->  « rien, et toi ? »

Au final : data/conversations.sqlite. Quand Voline ne sait pas
répondre avec ses propres règles, elle cherche dans cette banque la
vraie réplique humaine la plus proche. Sans ce fichier, elle vit
exactement comme avant.

Usage :
    python construire_conversations.py            (télécharge ~300 Mo en
                                                   flux, 5 a 10 minutes)
    python construire_conversations.py 5000000    (moitié moins de
                                                   lignes, plus vite)

Vous pouvez aussi relancer avec le fichier déjà téléchargé :
    python construire_conversations.py 12000000 conversations_source.txt
"""

import gzip
import os
import re
import sqlite3
import sys
import time
import urllib.request

from voline.linguistique.analyse import normaliser, retirer_accents

URL_CORPUS = ("https://object.pouta.csc.fi/OPUS-OpenSubtitles/"
              "v2024/mono/fr.txt.gz")
FICHIER_TELECHARGE = "conversations_source.txt"
FICHIER_SORTIE = os.path.join("data", "conversations.sqlite")
LIGNES_PAR_DEFAUT = 12_000_000     # environ 12 millions de répliques
MAX_PAIRES = 500_000               # la banque finale (les plus utiles)

AGENT = "VolineBuilder/1.0 (+ construire_conversations.py)"

BALISES = re.compile(r"<[^>]+>")
ESPACES = re.compile(r"\s+")


def telecharger_corpus(chemin=FICHIER_TELECHARGE,
                       lignes_max=LIGNES_PAR_DEFAUT):
    """Télécharge le corpus de sous-titres français, en flux.

    Le fichier source fait 2 Go compressé : inutile de tout prendre.
    On décompresse au vol et on s'arrête une fois assez de répliques
    lues (lignes_max) : on ne télécharge que la partie utile (~300 Mo).
    """
    if os.path.exists(chemin):
        print(f"Corpus déjà téléchargé : {chemin}")
        return
    print(f"Téléchargement du corpus de sous-titres ({URL_CORPUS})...")
    print("C'est long mais ça ne se fait qu'une fois. Laisse tourner.")
    requete = urllib.request.Request(URL_CORPUS,
                                     headers={"User-Agent": AGENT})
    debut = time.time()
    with urllib.request.urlopen(requete, timeout=60) as reponse, \
            gzip.GzipFile(fileobj=reponse) as gz, \
            open(chemin, "wb") as sortie:
        lues = 0
        for ligne in gz:
            sortie.write(ligne)
            lues += 1
            if lues % 1_000_000 == 0:
                print(f"  {lues / 1e6:.0f} millions de répliques "
                      f"({time.time() - debut:.0f} s)...", flush=True)
            if lues >= lignes_max:
                break
    print(f"{lues} répliques récupérées en {time.time() - debut:.0f} s.")


def nettoyer_ligne(ligne: str) -> str:
    """Nettoie une réplique : balises, espaces, entités."""
    ligne = BALISES.sub(" ", ligne)
    ligne = (ligne.replace("&apos;", "'").replace("&quot;", '"')
             .replace("&amp;", "&"))
    return ESPACES.sub(" ", ligne).strip()


def acceptable(texte: str, maximum: int) -> bool:
    """Une réplique utilisable : assez de lettres, pas trop longue."""
    if not texte or len(texte) < 2 or len(texte) > 80:
        return False
    if "http" in texte or "www." in texte:
        return False
    mots = texte.split()
    if not (1 <= len(mots) <= maximum):
        return False
    lettres = sum(1 for c in texte if c.isalpha())
    return lettres / len(texte) >= 0.6


def cle_de(texte: str) -> str:
    """La clé de recherche : minuscules, sans accents ni ponctuation."""
    return retirer_accents(normaliser(texte))


def echanges(chemin=FICHIER_TELECHARGE, lignes_max=LIGNES_PAR_DEFAUT):
    """Yield les paires (réplique, réponse) du corpus."""
    with open(chemin, encoding="utf-8", errors="ignore") as f:
        precedente = ""
        lues = 0
        for ligne in f:
            lues += 1
            if lues > lignes_max:
                break
            propre = nettoyer_ligne(ligne)
            if lues % 1_000_000 == 0:
                print(f"  {lues / 1e6:.0f} millions de répliques lues...",
                      flush=True)
            if not (precedente and propre):
                precedente = propre
                continue
            if acceptable(precedente, 12) and acceptable(propre, 20):
                yield precedente, propre
            precedente = propre


def _inserer(base, lot) -> int:
    avant = base.total_changes
    base.executemany(
        """INSERT INTO paires (norme, prefixe, question, reponse, frequence)
           VALUES (?, ?, ?, ?, 1)
           ON CONFLICT(norme, reponse) DO UPDATE SET
               frequence = frequence + 1""", lot)
    return base.total_changes - avant


def construire(chemin_corps=FICHIER_TELECHARGE, lignes_max=LIGNES_PAR_DEFAUT,
               chemin_sortie=FICHIER_SORTIE):
    os.makedirs(os.path.dirname(chemin_sortie) or ".", exist_ok=True)
    if os.path.exists(chemin_sortie):
        os.remove(chemin_sortie)
    base = sqlite3.connect(chemin_sortie)
    base.execute("PRAGMA journal_mode=OFF")
    base.execute("PRAGMA synchronous=OFF")
    base.execute("""CREATE TABLE paires (
                        norme TEXT NOT NULL,
                        prefixe TEXT NOT NULL,
                        question TEXT NOT NULL,
                        reponse TEXT NOT NULL,
                        frequence INTEGER NOT NULL DEFAULT 1)""")
    base.execute("CREATE UNIQUE INDEX index_paire ON paires (norme, reponse)")
    base.execute("CREATE INDEX index_prefixe ON paires (prefixe)")
    debut = time.time()
    lot = []
    total = 0
    for question, reponse in echanges(chemin_corps, lignes_max):
        norme = cle_de(question)
        if not norme:
            continue
        prefixe = " ".join(norme.split()[:2])
        lot.append((norme, prefixe, question, reponse))
        if len(lot) >= 20000:
            total += _inserer(base, lot)
            lot = []
            if total % 500000 < 20000:
                print(f"  {total} échanges uniques "
                      f"({time.time() - debut:.0f} s)...", flush=True)
    if lot:
        total += _inserer(base, lot)
    base.commit()
    print(f"{total} échanges uniques collectés. Sélection des meilleurs...")

    base.execute(
        """CREATE TABLE conversations AS
           SELECT norme, prefixe, question, reponse, f FROM (
               SELECT norme, prefixe, question, reponse, SUM(frequence) f,
                      ROW_NUMBER() OVER (
                          PARTITION BY norme
                          ORDER BY SUM(frequence) DESC) rang
               FROM paires GROUP BY norme, reponse)
           WHERE rang = 1
           ORDER BY f DESC LIMIT ?""", (MAX_PAIRES,))
    base.execute("CREATE INDEX index_conv_norme ON conversations (norme)")
    base.execute("CREATE INDEX index_conv_prefixe ON conversations (prefixe)")
    base.execute("DROP TABLE paires")
    base.commit()
    nombre = base.execute(
        "SELECT COUNT(*) FROM conversations").fetchone()[0]
    base.close()
    print(f"TERMINÉ : {nombre} discussions dans {chemin_sortie} "
          f"({time.time() - debut:.0f} s).")
    print("Voline l'utilisera automatiquement au prochain lancement.")


if __name__ == "__main__":
    lignes = int(sys.argv[1]) if len(sys.argv) > 1 else LIGNES_PAR_DEFAUT
    telecharger_corpus(lignes_max=lignes)
    construire(lignes_max=lignes)
