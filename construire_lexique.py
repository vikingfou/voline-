"""Construire le grand lexique de VOLINE à partir du Wiktionnaire.

Le Wiktionnaire (dictionnaire libre de Wikimedia) contient des millions
de mots français avec leurs définitions. Ce programme télécharge la
base complète (une fois, fichier d'environ 900 Mo) et la transforme en un
petit fichier data/lexique.sqlite que VOLINE lit ensuite comme une
bibliothèque, en local, sans Internet.

    python construire_lexique.py

Étapes (c'est long, laisse tourner) :
  1. télécharge frwiktionary-latest-pages-articles.xml.bz2 (si absent) ;
  2. lit chaque page, garde les mots français (nom, verbe, adjectif...) ;
  3. nettoie les définitions (liens, modèles de mise en forme) ;
  4. enregistre le tout dans data/lexique.sqlite.
"""

import bz2
import os
import re
import sqlite3
import sys
import urllib.request

URL_DUMP = ("https://dumps.wikimedia.org/frwiktionary/latest/"
            "frwiktionary-latest-pages-articles.xml.bz2")
FICHIER_DUMP = "frwiktionary.xml.bz2"
FICHIER_SORTIE = os.path.join("data", "lexique.sqlite")

CATEGORIES = {
    "nom": "nom", "verbe": "verbe", "adjectif": "adjectif",
    "adverbe": "adverbe", "pronom": "pronom", "préposition": "preposition",
    "conjonction": "conjonction", "interjection": "interjection",
    "onomatopée": "interjection", "particule": "autre",
    "numéral": "autre", "locution": "autre",
}

MOTIF_LANGUE = re.compile(
    r"^={1,4}\s*\{\{\s*langue\s*\|\s*fr\s*\}\}\s*={1,4}", re.M)
MOTIF_CATEGORIE = re.compile(
    r"^={2,4}\s*\{\{(?:s-|s\|)\s*([a-zéè]+)", re.M | re.I)
MOTIF_DEFS = re.compile(r"^\s*#(?![*#:])\s*(.+)$", re.M)


def nettoyer(texte: str) -> str:
    """Enlève la mise en forme wiki pour ne garder que les mots."""
    texte = re.sub(r"<!--.*?-->", "", texte, flags=re.S)
    precedent = None
    while precedent != texte:          # modèles imbriqués {{a {{b}} c}}
        precedent = texte
        texte = re.sub(r"\{\{[^{}]*\}\}", "", texte)
    texte = re.sub(r"\[\[([^|\]]*)\|([^\]]*)\]\]", r"\2", texte)
    texte = re.sub(r"\[\[([^\]]*)\]\]", r"\1", texte)
    texte = texte.replace("'''", "").replace("''", "")
    texte = re.sub(r"<[^>]+>", "", texte)
    texte = re.sub(r"\s+", " ", texte).strip()
    return texte


def extraire_mots_francais(titre: str, texte: str):
    """Renvoie [(categorie, definition)] pour la partie française."""
    if ":" in titre or "/" in titre or "#" in titre:
        return []
    langue = MOTIF_LANGUE.search(texte)
    if not langue:
        return []
    suite = MOTIF_LANGUE.search(texte, langue.end())
    section_francaise = texte[langue.end(): suite.start() if suite else None]

    resultats = []
    categories = list(MOTIF_CATEGORIE.finditer(section_francaise))
    for i, morceau in enumerate(categories):
        brut = morceau.group(1).lower()
        categorie = CATEGORIES.get(brut)
        if not categorie:
            continue
        fin = categories[i + 1].start() if i + 1 < len(categories) else None
        bloc = section_francaise[morceau.end(): fin]
        definitions = []
        for brut_def in MOTIF_DEFS.findall(bloc)[:4]:
            propre = nettoyer(brut_def)
            if (not propre or propre.startswith(("=", ":"))
                    or len(propre) < 2):
                continue
            definitions.append(propre[:400])
            if len(definitions) == 3:
                break
        if definitions:
            resultats.append((categorie, " ; ".join(definitions)))
    return resultats


def pages(chemin: str):
    """Lit le fichier XML du dump ligne par ligne (léger et rapide) et
    produit (titre, texte_wiki) pour chaque page."""
    titre, dans_texte, tampon = None, False, []
    with bz2.open(chemin, "rt", encoding="utf-8") as fichier:
        for ligne in fichier:
            if dans_texte:
                if "</text>" in ligne:
                    tampon.append(ligne.split("</text>")[0])
                    dans_texte = False
                    yield titre, "".join(tampon)
                    titre, tampon = None, []
                else:
                    tampon.append(ligne)
            elif titre is None:
                if "<title>" in ligne:
                    titre = ligne.split("<title>", 1)[1].rsplit(
                        "</title>", 1)[0]
            elif "<text" in ligne:
                apres = ligne.split(">", 1)[1] if ">" in ligne else ""
                if "</text>" in apres:
                    yield titre, apres.split("</text>")[0]
                    titre = None
                else:
                    tampon = [apres]
                    dans_texte = True


def telecharger_dump():
    if os.path.exists(FICHIER_DUMP):
        print("Le fichier du Wiktionnaire est déjà là, on le réutilise.")
        return
    print(f"Téléchargement du Wiktionnaire ({URL_DUMP})...")
    print("C'est long (environ 900 Mo) : laisse tourner.")
    requete = urllib.request.Request(URL_DUMP, headers={
        "User-Agent": "VolineBuilder/1.0 (lexique pour VOLINE)"})
    source = urllib.request.urlopen(requete, timeout=120)
    total = 0
    with open(FICHIER_DUMP, "wb") as sortie:
        while True:
            bloc = source.read(1024 * 1024)
            if not bloc:
                break
            sortie.write(bloc)
            total += len(bloc)
            if total % (200 * 1024 * 1024) < len(bloc):
                print(f"  {total / 1e6:.0f} Mo téléchargés...", flush=True)
    print(f"Téléchargé : {total / 1e6:.0f} Mo.")


def construire(chemin_dump=FICHIER_DUMP, chemin_sortie=FICHIER_SORTIE):
    os.makedirs(os.path.dirname(chemin_sortie), exist_ok=True)
    if os.path.exists(chemin_sortie):
        os.remove(chemin_sortie)
    base = sqlite3.connect(chemin_sortie)
    base.execute("PRAGMA journal_mode=OFF")
    base.execute("PRAGMA synchronous=OFF")
    base.execute("""CREATE TABLE lexique (
                        mot TEXT,
                        mot_min TEXT NOT NULL,
                        categorie TEXT,
                        definition TEXT)""")
    pages_lues = 0
    entrees = 0
    lot = []
    for titre, texte in pages(chemin_dump):
        pages_lues += 1
        for categorie, definition in extraire_mots_francais(titre, texte):
            lot.append((titre, titre.lower(), categorie, definition))
            entrees += 1
        if len(lot) >= 20000:
            base.executemany(
                "INSERT OR IGNORE INTO lexique VALUES (?, ?, ?, ?)", lot)
            lot.clear()
        if pages_lues % 500000 == 0:
            base.commit()
            print(f"  {pages_lues} pages lues, {entrees} mots français...",
                  flush=True)
    if lot:
        base.executemany(
            "INSERT OR IGNORE INTO lexique VALUES (?, ?, ?, ?)", lot)
    base.commit()
    print("Création de l'index...")
    base.execute("CREATE INDEX index_mot ON lexique (mot_min)")
    base.commit()
    base.close()
    taille = os.path.getsize(chemin_sortie) / 1e6
    print(f"TERMINÉ : {entrees} mots dans {chemin_sortie} ({taille:.0f} Mo).")


if __name__ == "__main__":
    chemin = sys.argv[1] if len(sys.argv) > 1 else FICHIER_DUMP
    if len(sys.argv) > 1:
        # le dump est deja fourni : pas de telechargement
        construire(chemin)
    else:
        telecharger_dump()
        construire(chemin)
    print("Voline peut maintenant lire son grand dictionnaire dans "
          "data/lexique.sqlite.")
