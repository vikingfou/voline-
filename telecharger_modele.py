"""Télécharge le cerveau de VOLINE (GGUF) depuis Hugging Face.

Une seule fois : le modèle reste ensuite sur le PC, dans
data/modeles/voline.gguf, et tout fonctionne hors ligne.

Lancement :
    pip install huggingface_hub
    python telecharger_modele.py

Pour changer de cerveau plus tard (par exemple un GGUF spécialisé
finance), mets les valeurs « depot_huggingface » et
« fichier_huggingface » dans config.json, puis relance ce script.
"""

import fnmatch
import os
import sys

from voline.configuration import charger_config, resoudre_chemin


def resoudre_joker(depot: str, motif: str) -> str:
    """Remplace un nom de fichier avec joker (ex. q4_k_m*.gguf) par le vrai nom."""
    if "*" not in motif and "?" not in motif:
        return motif
    from huggingface_hub import HfApi

    fichiers = HfApi().list_repo_files(depot)
    correspondants = [f for f in fichiers if fnmatch.fnmatch(f.lower(), motif.lower())]
    if not correspondants:
        raise RuntimeError(
            f"aucun fichier ne correspond à « {motif} » dans {depot}")
    return sorted(correspondants)[0]


def principal():
    config = charger_config()
    depot = config.get("depot_huggingface", "Qwen/Qwen2.5-3B-Instruct-GGUF")
    fichier = config.get("fichier_huggingface", "qwen2.5-3b-instruct-q4_k_m*.gguf")

    try:
        from huggingface_hub import HfApi, hf_hub_download
    except ImportError:
        print("Installe d'abord le téléchargeur :")
        print("  pip install huggingface_hub")
        return 1

    try:
        fichier = resoudre_joker(depot, fichier)
    except Exception as erreur:
        print(f"Dépôt Hugging Face inaccessible : {erreur}")
        return 1

    print(f"Cerveau choisi : {depot} → {fichier}")
    print("Téléchargement en cours (environ 2 Go, une seule fois)...\n")
    try:
        chemin = hf_hub_download(repo_id=depot, filename=fichier,
                                 local_dir=os.path.join("data", "modeles"))
    except Exception as erreur:
        print(f"Téléchargement impossible : {erreur}")
        return 1

    destination = resoudre_chemin(config.get("modele", "data/modeles/voline.gguf"))
    if os.path.abspath(chemin) != os.path.abspath(destination):
        os.makedirs(os.path.dirname(destination) or ".", exist_ok=True)
        os.replace(chemin, destination)
    taille = os.path.getsize(destination) / (1024 * 1024)
    print(f"\nCerveau de VOLINE prêt : {destination} ({taille:.0f} Mo)")
    print("Lance maintenant :  python main.py")
    return 0


if __name__ == "__main__":
    sys.exit(principal())
