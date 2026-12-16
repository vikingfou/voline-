"""Le cerveau GGUF : un vrai modele de langage, en local.

Voline peut fonctionner sans ce module (moteur linguistique pur). Si
un fichier GGUF est present dans data/modeles/voline.gguf, elle
l'utilise pour comprendre et repondre naturellement, sans Internet.

Le modele reste remplacable : n'importe quel GGUF compatible llama.cpp
conviendra. Un modele « francais » (CroissantLLM, Luciole...) parlera
un francais plus naturel ; un modele generaliste (Qwen) sera plus
intelligent mais bavard en anglais.
"""

import os


class ErreurMoteur(Exception):
    """Le cerveau GGUF est absent, illisible ou incompatible."""


MESSAGE_CERVEAU_MANQUANT = """Aucun cerveau GGUF trouve pour VOLINE.

1. Telecharge un modele (voir README, section « Le cerveau GGUF »),
   par exemple CroissantLLM (872 Mo, dedie au francais) :
     https://huggingface.co/croissantllm/CroissantLLMChat-v0.1-GGUF
2. Place le fichier .gguf dans data/modeles/ sous le nom voline.gguf
   (ou indique son chemin dans config.json, cle « modele »).
3. Installe le lecteur si besoin :
     pip install llama-cpp-python
"""


def cerveau_disponible(chemin: str) -> bool:
    """Vrai si un fichier GGUF existe a cet endroit."""
    return os.path.isfile(chemin) and os.path.getsize(chemin) > 0


class MoteurGGUF:
    """Enveloppe llama-cpp-python : charge le GGUF une fois, repond.

    n_gpu_layers : -1 = tout le cerveau sur la carte graphique (si le
    lecteur CUDA est installe), 0 = processeur seulement. Avec un
    lecteur CPU, la valeur est simplement ignoree.
    """

    def __init__(self, chemin: str, prompt_systeme: str,
                 contexte: int = 4096, threads: int = 0,
                 temperature: float = 0.8, top_p: float = 0.95,
                 max_reponse: int = 512, nb_echanges: int = 8,
                 n_gpu_layers: int = -1):
        if not cerveau_disponible(chemin):
            raise ErreurMoteur(
                f"Aucun cerveau GGUF a l'emplacement : {chemin}")
        self.prompt_systeme = prompt_systeme
        self.temperature = temperature
        self.top_p = top_p
        self.max_reponse = max_reponse
        self.nb_echanges = nb_echanges
        try:
            import llama_cpp  # import paresseux : optionnel
        except ImportError as erreur:
            raise ErreurMoteur(
                "Le lecteur de cerveau est absent. Installe-le avec :\n"
                "    pip install llama-cpp-python") from erreur
        try:
            self.llm = llama_cpp.Llama(
                model_path=chemin,
                n_ctx=max(512, contexte),
                n_threads=threads or None,
                n_gpu_layers=n_gpu_layers,
                verbose=False,
            )
        except Exception as erreur:
            raise ErreurMoteur(
                f"Impossible de charger le cerveau GGUF : {erreur}") from erreur

    # ---- conversation -------------------------------------------------------

    def generer(self, texte: str, historique=None) -> str:
        """Repond a une phrase, en tenant compte des derniers echanges."""
        historique = list(historique or [])[-self.nb_echanges:]
        messages = [{"role": "system", "content": self.prompt_systeme}]
        for echange in historique:
            role = "assistant" if echange.get("role") == "voline" else "user"
            messages.append({"role": role, "content": echange.get("texte", "")})
        messages.append({"role": "user", "content": texte})
        sortie = self.llm.create_chat_completion(
            messages=messages,
            temperature=self.temperature,
            top_p=self.top_p,
            max_tokens=self.max_reponse,
        )
        contenu = (sortie.get("choices") or [{}])[0].get("message", {})\
            .get("content", "")
        return contenu.strip()
