"""Moteur de VOLINE : le GGUF chargé en local par llama-cpp-python.

Aucun appel réseau pendant la conversation : le cerveau vit sur le PC.
Le GGUF est un modèle préentraîné (généraliste performant ou spécialisé
finance), remplaçable à tout moment via config.json.
"""

import os


class ErreurMoteur(Exception):
    pass


MESSAGE_MODELE_MANQUANT = """Aucun cerveau GGUF trouvé pour VOLINE.

1. Lance le téléchargement :
     pip install huggingface_hub
     python telecharger_modele.py
   (le GGUF atterrit dans data/modeles/voline.gguf)
2. Ou place toi-même un GGUF dans data/modeles/ et indique son chemin
   dans config.json, clé « modele ».

Le moteur d'inférence doit être installé : pip install llama-cpp-python
"""


class Moteur:
    """Charge le GGUF et génère les réponses de VOLINE."""

    def __init__(self, config: dict, prompt_systeme: str):
        try:
            from llama_cpp import Llama
        except ImportError as erreur:
            raise ErreurMoteur(
                "llama-cpp-python n'est pas installé :\n"
                "  pip install llama-cpp-python") from erreur

        chemin = config.get("modele", "data/modeles/voline.gguf")
        if not os.path.exists(chemin):
            raise ErreurMoteur(MESSAGE_MODELE_MANQUANT)

        self.llm = Llama(
            model_path=chemin,
            n_ctx=int(config.get("contexte", 4096)),
            n_threads=int(config.get("threads", 0)) or None,
            n_gpu_layers=int(config.get("gpu_couches", -1)),
            verbose=bool(config.get("bavardage", False)),
        )
        self.prompt_systeme = prompt_systeme
        self.config = config

    def generer(self, historique: list, souvenir: str = "") -> str:
        """Répond au fil de conversation fourni (liste de dicts role/contenu)."""
        messages = [{"role": "system",
                     "content": self.prompt_systeme + (f"\n\n{souvenir}"
                                                       if souvenir else "")}]
        for echange in historique:
            role = "assistant" if echange["role"] == "assistant" else "user"
            messages.append({"role": role, "content": echange["contenu"]})

        reponse = self.llm.create_chat_completion(
            messages=messages,
            temperature=float(self.config.get("temperature", 0.8)),
            top_p=float(self.config.get("top_p", 0.95)),
            max_tokens=int(self.config.get("max_reponse", 512)),
        )
        return reponse["choices"][0]["message"]["content"].strip()


def creer_moteur(config: dict, prompt_systeme: str) -> Moteur:
    return Moteur(config, prompt_systeme)
