"""Le flux temps reel d'eToro : les prix pousses en direct.

Au lieu de redemander les bougies toutes les 30 secondes (le
« sondage »), on ouvre UNE connexion WebSocket avec eToro et le
serveur nous POUSSE chaque mouvement de prix des qu'il arrive.
C'est le meme principe que la plateforme eToro elle-meme.

Le protocole (doc officielle api-portal.etoro.com) :
  - connexion sur wss://ws.etoro.com/ws (messages JSON) ;
  - d'abord s'authentifier avec les DEUX cles de config.json
    (operation Authenticate), sinon tout abonnement est refuse ;
  - puis s'abonner au topic « instrument:<id> » (operation
    Subscribe) : chaque message suivant contient Bid / Ask /
    LastExecution, le prix de la derniere transaction.

Il faut juste :  pip install websocket-client
(purement Python, aucune compilation, aucun souci de version).

La reconnexion est automatique : si la connexion tombe (la 4G de vif
tousse), on attend 1 s, 2 s, 4 s... 30 s maximum, puis on recommence.
"""

import json
import threading
import uuid

try:
    import websocket  # paquet « websocket-client »
    _Expire = websocket.WebSocketTimeoutException
except ImportError:  # le flux restera optionnel : REST marche sans lui
    websocket = None

    class _Expire(Exception):
        """Doubleur pour quand le paquet manque (jamais leve)."""

URL_FLUX = "wss://ws.etoro.com/ws"

# La duree d'une bougie, en secondes, pour chaque timeframe de Stella.
DUREES_SECONDES = {"1m": 60, "5m": 300, "10m": 600, "15m": 900,
                   "1h": 3600, "4h": 14400, "1J": 86400, "1S": 604800}
DUREE_DEFAUT = DUREES_SECONDES["15m"]

# Delai maximal entre deux tentatives de reconnexion.
BACKOFF_MAX = 30


# ---- les trames (fonctions pures) ------------------------------------------

def trame_authentification(api_key: str, user_key: str) -> dict:
    """La premiere trame a envoyer apres la connexion."""
    return {"id": str(uuid.uuid4()), "operation": "Authenticate",
            "data": {"userKey": user_key, "apiKey": api_key}}


def trame_abonnement(instrument_id, snapshot: bool = True) -> dict:
    """L'abonnement aux prix d'un instrument (« snapshot » demande
    aussi l'etat actuel tout de suite, pas seulement les changements)."""
    return {"id": str(uuid.uuid4()), "operation": "Subscribe",
            "data": {"topics": [f"instrument:{instrument_id}"],
                     "snapshot": snapshot}}


# ---- la lecture des prix (fonctions pures) ---------------------------------

def lire_prix(contenu) -> dict:
    """Le contenu d'un message « Trading.Instrument.Rate » (une chaine
    JSON ou un dict) rendu dans la langue de VOLINE. None si vide."""
    if isinstance(contenu, str):
        try:
            contenu = json.loads(contenu)
        except ValueError:
            return None
    if not isinstance(contenu, dict):
        return None
    prix = contenu.get("LastExecution") or contenu.get("Bid")
    if prix in (None, ""):
        return None
    try:
        rendu = {"dernier": float(prix)}
    except (TypeError, ValueError):
        return None
    for cle, nom in (("Bid", "bid"), ("Ask", "ask")):
        valeur = contenu.get(cle)
        try:
            rendu[nom] = float(valeur) if valeur not in (None, "") else None
        except (TypeError, ValueError):
            rendu[nom] = None
    return rendu


def extraire_prix_du_paquet(texte_json: str) -> list:
    """Un paquet arrive du flux ; on en tire la liste des prix qu'il
    contient (souvent 0 ou 1). Fonction pure, testable hors ligne."""
    try:
        paquet = json.loads(texte_json)
    except (TypeError, ValueError):
        return []
    if not isinstance(paquet, dict):
        return []
    prix = []
    for message in paquet.get("messages") or []:
        if not isinstance(message, dict):
            continue
        if not str(message.get("topic", "")).startswith("instrument:"):
            continue
        lu = lire_prix(message.get("content"))
        if lu:
            prix.append(lu)
    return prix


def faire_vivre(bougies: list, prix: dict) -> list:
    """Pousse le prix tout frais dans la derniere bougie : sa
    fermeture devient ce prix, son haut et son bas s'etirent si le
    prix sort du cadre. La bougie respire, comme sur eToro. Fonction
    pure : la liste passee n'est pas modifiee."""
    if not bougies or not prix:
        return list(bougies)
    valeur = prix["dernier"]
    derniere = dict(bougies[-1])
    derniere["fermeture"] = valeur
    derniere["haut"] = max(derniere.get("haut", valeur), valeur)
    derniere["bas"] = min(derniere.get("bas", valeur), valeur)
    return list(bougies[:-1]) + [derniere]


# ---- le client -------------------------------------------------------------

class FluxEtoro(threading.Thread):
    """Le fil qui garde la connexion ouverte et repousse chaque prix
    a Stella via sur_prix. Daemon : il meurt avec la fenetre."""

    def __init__(self, api_key: str, user_key: str, instrument_id,
                 sur_prix, sur_etat=None, arret: threading.Event = None):
        super().__init__(daemon=True)
        self.api_key = api_key
        self.user_key = user_key
        self.instrument_id = instrument_id
        self.sur_prix = sur_prix          # sur_prix(prix: dict)
        self.sur_etat = sur_etat          # sur_etat(texte) ou None
        self.arret = arret or threading.Event()

    # -- helpers -------------------------------------------------------------

    def _dire(self, texte: str):
        if self.sur_etat:
            try:
                self.sur_etat(texte)
            except Exception:
                pass

    def _envoyer(self, ws, trame: dict):
        ws.send(json.dumps(trame))

    def _attendre_authentification(self, ws, trame: dict):
        """Envoie l'authentification et lit les reponses jusqu'au
        verdict. Leve une RuntimeError au message francais si eToro
        refuse les cles (inutile de ressayer : meme combat)."""
        self._envoyer(ws, trame)
        while True:
            recu = ws.recv()
            if not recu or isinstance(recu, (bytes, bytearray)):
                continue  # marqueur binaire du serveur, pas un message
            reponse = json.loads(recu)
            if reponse.get("success") is True:
                return
            if reponse.get("success") is False:
                raise RuntimeError(
                    "eToro refuse les cles du flux temps reel ("
                    f"{reponse.get('errorMessage') or 'raison inconnue'}). "
                    "Verifie etoro_api_key et etoro_user_key.")
            # autre message passe avant le verdict : on continue a lire

    def _boucle(self, ws):
        """La boucle de lecture d'une connexion. Rend quand il faut
        reconnecter."""
        self._attendre_authentification(ws, trame_authentification(
            self.api_key, self.user_key))
        self._envoyer(ws, trame_abonnement(self.instrument_id))
        self._dire("temps reel connecte")
        ws.settimeout(5)
        while not self.arret.is_set():
            try:
                texte = ws.recv()
            except _Expire:
                continue  # rien de neuf depuis 5 s : on remonte verifier
            except Exception:
                if self.arret.is_set():
                    return
                raise
            if not texte or isinstance(texte, (bytes, bytearray)):
                continue  # le marqueur binaire qui ouvre chaque session
            for prix in extraire_prix_du_paquet(texte):
                try:
                    self.sur_prix(prix)
                except Exception:
                    pass

    # -- le fil --------------------------------------------------------------

    def run(self):
        if websocket is None:
            self._dire("flux indisponible : pip install websocket-client")
            return
        backoff = 1
        while not self.arret.is_set():
            try:
                ws = websocket.create_connection(URL_FLUX, timeout=10)
            except Exception:
                if self.arret.wait(backoff):
                    return
                backoff = min(backoff * 2, BACKOFF_MAX)
                continue
            try:
                self._boucle(ws)
                ws.close()
            except RuntimeError as erreur:
                # cles refusees : pas la peine d'insister
                self._dire(str(erreur))
                ws.close()
                return
            except Exception:
                ws.close()
            if self.arret.is_set():
                return
            self._dire(f"connexion perdue, reprise dans {backoff} s")
            if self.arret.wait(backoff):
                return
            backoff = min(backoff * 2, BACKOFF_MAX)
