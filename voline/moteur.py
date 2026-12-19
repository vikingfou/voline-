"""Le cerveau GGUF : un vrai modele de langage, en local.

Voline peut fonctionner sans ce module (moteur linguistique pur). Si
un fichier GGUF est present dans data/modeles/voline.gguf, elle
l'utilise pour comprendre et repondre naturellement, sans Internet.

Le modele reste remplacable : n'importe quel GGUF compatible llama.cpp
conviendra. Un modele « francais » (CroissantLLM, Luciole...) parlera
un francais plus naturel ; un modele generaliste (Qwen) sera plus
intelligent mais bavard en anglais.
"""

import json as _json
import os
import urllib.error
import urllib.request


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

    def generer(self, texte: str, historique=None, contexte: str = "") -> str:
        """Repond a une phrase, en tenant compte des derniers echanges."""
        historique = list(historique or [])[-self.nb_echanges:]
        messages = [{"role": "system",
                     "content": self.prompt_systeme + _ajouter(contexte)}]
        for echange in historique:
            role = "assistant" if echange.get("role") == "voline" else "user"
            contenu = echange.get("contenu", echange.get("texte", ""))
            messages.append({"role": role, "content": contenu})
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


class MoteurServeur:
    """Cerveau fourni par llama-server ou Ollama.

    llama-server tourne a cote, dans sa propre fenetre, et met le GGUF
    sur la carte graphique. Voline lui parle par le reseau local (HTTP)
    — rien d'externe, tout reste sur ta machine.

    modele : le nom du modele a demander au serveur (Ollama l'exige).
    Vide = on demande au serveur son premier modele installe.
    """

    def __init__(self, url: str, prompt_systeme: str,
                 temperature: float = 0.8, top_p: float = 0.95,
                 max_reponse: int = 512, nb_echanges: int = 8,
                 modele: str = ""):
        self.url = url.rstrip("/")
        self.modele = modele.strip()
        if not self.modele:
            self.modele = self._premier_modele()
        self.prompt_systeme = prompt_systeme
        self.temperature = temperature
        self.top_p = top_p
        self.max_reponse = max_reponse
        self.nb_echanges = nb_echanges

    def _premier_modele(self) -> str:
        """Demande au serveur le nom de son premier modele installe."""
        try:
            with urllib.request.urlopen(self.url + "/v1/models",
                                        timeout=5) as reponse:
                liste = _json.loads(reponse.read().decode("utf-8"))
            donnees = liste.get("data") or []
            return str(donnees[0].get("id", "")) if donnees else ""
        except Exception:
            return ""

    def generer(self, texte: str, historique=None, contexte: str = "") -> str:
        messages = [{"role": "system",
                     "content": self.prompt_systeme + _ajouter(contexte)}]
        for echange in list(historique or [])[-self.nb_echanges:]:
            role = "assistant" if echange.get("role") == "voline" else "user"
            messages.append({"role": role,
                             "content": echange.get("contenu", "")})
        messages.append({"role": "user", "content": texte})
        requete = urllib.request.Request(
            self.url + "/v1/chat/completions",
            data=_json.dumps({
                "model": self.modele,
                "messages": messages,
                "temperature": self.temperature,
                "top_p": self.top_p,
                "max_tokens": self.max_reponse,
            }).encode("utf-8"),
            headers={"Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(requete, timeout=300) as reponse:
                sortie = _json.loads(reponse.read().decode("utf-8"))
        except urllib.error.HTTPError as erreur:
            detail = ""
            try:
                detail = erreur.read().decode("utf-8", "replace")[:300]
            except Exception:
                pass
            raise ErreurMoteur(
                f"Le serveur du cerveau a refuse la demande "
                f"(HTTP {erreur.code}) : {detail}") from erreur
        contenu = (sortie.get("choices") or [{}])[0].get("message", {})\
            .get("content", "")
        return contenu.strip()


def _ajouter(contexte: str) -> str:
    """Renvoie le contexte supplementaire (carnet de bourse...) a
    coller a la suite du prompt systeme, ou une chaine vide."""
    return "\n\n" + contexte.strip() if contexte and contexte.strip() else ""


def serveur_disponible(url: str) -> bool:
    """Vrai si llama-server repond a cette adresse."""
    try:
        with urllib.request.urlopen(url.rstrip("/") + "/v1/models",
                                    timeout=3):
            return True
    except (urllib.error.URLError, OSError):
        return False


def creer_moteur(config: dict, prompt_systeme: str):
    """Fabrique le bon cerveau selon la config :
    - cle « serveur » renseignee -> llama-server (GPU, recommande)
    - sinon -> fichier GGUF local via llama-cpp-python.
    """
    from voline.configuration import resoudre_chemin

    url = str(config.get("serveur") or "").strip()
    if url:
        if not serveur_disponible(url):
            raise ErreurMoteur(
                f"Le serveur du cerveau ne repond pas a {url}\n"
                "Lance d'abord lancer_serveur.bat (sa fenetre doit "
                "rester ouverte).")
        return MoteurServeur(
            url, prompt_systeme,
            temperature=config.get("temperature", 0.8),
            top_p=config.get("top_p", 0.95),
            max_reponse=config.get("max_reponse", 512),
            nb_echanges=config.get("nb_echanges_memoire", 8),
            modele=config.get("serveur_modele", ""))

    chemin = resoudre_chemin(config.get("modele",
                                        "data/modeles/voline.gguf"))
    if not cerveau_disponible(chemin):
        raise ErreurMoteur(MESSAGE_CERVEAU_MANQUANT)
    return MoteurGGUF(
        chemin, prompt_systeme,
        contexte=config.get("contexte", 4096),
        threads=config.get("threads", 0),
        temperature=config.get("temperature", 0.8),
        top_p=config.get("top_p", 0.95),
        max_reponse=config.get("max_reponse", 512),
        nb_echanges=config.get("nb_echanges_memoire", 8),
        n_gpu_layers=config.get("gpu", -1))
