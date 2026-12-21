"""Le robinet cTrader : les vrais prix de son broker, sans delai.

Contrairement a Yahoo (sans cle mais avec 1 a 15 min de retard),
cTrader donne les prix du broker au tick, et des bougies 4h natives.

Ce qu'il faut avant que ce robinet coule :
  - la bibliotheque protobuf :  pip install protobuf==3.20.1
  - une application validee sur https://openapi.ctrader.com/apps ;
  - ses deux cles dans config.json :
      "ctrader_client_id": "...", "ctrader_client_secret": "..." ;
  - un jeton d'acces, obtenu une bonne fois avec :
      python assistant_cctrader.py

Yahoo reste en secours : si cTrader n'est pas configure ou fait des
siennes, Stella retombe toute seule sur Yahoo.

Le protocole : messages protobuf sur une connexion TCP chiffree, avec
un en-tete de 4 octets (taille) devant chaque message. On parle
directement au serveur, simplement, sans moteur evenementiel.
"""

import json
import os
import socket
import ssl
import struct
import time
import urllib.parse
import urllib.request

from voline import configuration

try:
    # Les messages embarques dans VOLINE : il suffit de protobuf.
    from voline.bourse.messages_cctrader import (
        OpenApiCommonMessages_pb2 as _commun)
    from voline.bourse.messages_cctrader import OpenApiMessages_pb2 as _msgs
    from voline.bourse.messages_cctrader.OpenApiModelMessages_pb2 import (
        ProtoOATrendbarPeriod)
    _PAQUET_OK = True
except ImportError:
    try:  # sinon, le paquet officiel complet s'il est installe
        from ctrader_open_api.messages import (
            OpenApiCommonMessages_pb2 as _commun)
        from ctrader_open_api.messages import OpenApiMessages_pb2 as _msgs
        from ctrader_open_api.messages.OpenApiModelMessages_pb2 import (
            ProtoOATrendbarPeriod)
        _PAQUET_OK = True
    except ImportError:  # ni l'un ni l'autre : Yahoo prendra le relais
        _PAQUET_OK = False

URL_AUTH = "https://openapi.ctrader.com/apps/auth"
URL_JETON = "https://openapi.ctrader.com/apps/token"

HOTES = {"demo": "demo.ctraderapi.com", "reel": "live.ctraderapi.com"}
PORT = 5035

# Le jeton d'acces (secret comme une cle) vit dans bases/, jamais sur
# GitHub.
CHEMIN_JETON = os.path.join("bases", "cctrader_jeton.json")

# Les symboles Yahoo n'existent pas tels quels chez un broker cTrader :
# on traduit les plus courants (les noms varient un peu selon broker).
ALIAS_SYMBOLES = {
    "^NDX": ["NAS100", "USTEC", "US100", "NDX100"],
    "^GSPC": ["US500", "SPX500"],
    "^DJI": ["US30", "USA30"],
    "^FCHI": ["FRA40", "CAC40"],
    "BTC-USD": ["BTCUSD"],
    "ETH-USD": ["ETHUSD"],
}

# Pour chaque timeframe de vif : (periode cTrader native, jours
# d'historique). Bonus cTrader : le 4h existe nativement, pas besoin
# d'assembler des 1h comme chez Yahoo.
PERIODES = {"15m": ("M15", 5), "1h": ("H1", 30),
            "4h": ("H4", 120), "1J": ("D1", 365)}


# ---- configuration --------------------------------------------------------

def cles(config: dict) -> dict:
    """Les cles cTrader telles qu'elles sont dans config.json."""
    return {
        "client_id": config.get("ctrader_client_id", ""),
        "secret": config.get("ctrader_client_secret", ""),
        "redirect_uri": config.get("ctrader_redirect_uri",
                                   "http://localhost:8899"),
        "compte": config.get("ctrader_compte", "demo"),
    }


def est_configure(config: dict) -> bool:
    """Vrai si vif a range ses deux cles dans config.json."""
    k = cles(config)
    return bool(k["client_id"] and k["secret"])


# ---- connexion (le jeton d'acces) -----------------------------------------

def url_autorisation(config: dict) -> str:
    """L'URL a ouvrir dans le navigateur pour autoriser VOLINE."""
    k = cles(config)
    return (URL_AUTH + "?client_id=" + urllib.parse.quote(k["client_id"], safe="")
            + "&redirect_uri=" + urllib.parse.quote(k["redirect_uri"], safe="")
            + "&scope=trading")


def echanger_code(code: str, config: dict) -> dict:
    """Echange le code d'autorisation contre le jeton d'acces."""
    k = cles(config)
    requete = URL_JETON + "?" + urllib.parse.urlencode({
        "grant_type": "authorization_code", "code": code,
        "redirect_uri": k["redirect_uri"], "client_id": k["client_id"],
        "client_secret": k["secret"]})
    demande = urllib.request.Request(
        requete, headers={"User-Agent": "VOLINE/1.0"})
    with urllib.request.urlopen(demande, timeout=30) as reponse:
        donnees = json.loads(reponse.read().decode("utf-8"))
    if "errorCode" in donnees:
        raise RuntimeError(
            f"cTrader a refuse le jeton : {donnees['errorCode']} "
            f"{donnees.get('description', '')}")
    return {"acces": donnees["accessToken"],
            "rafraichir": donnees.get("refreshToken", ""),
            "expire": time.time() + donnees.get("expiresIn", 86400) - 60}


def lire_jeton() -> dict:
    chemin = configuration.resoudre_chemin(CHEMIN_JETON)
    if not os.path.exists(chemin):
        return {}
    with open(chemin, encoding="utf-8") as fichier:
        return json.load(fichier)


def sauver_jeton(jeton: dict):
    chemin = configuration.resoudre_chemin(CHEMIN_JETON)
    os.makedirs(os.path.dirname(chemin), exist_ok=True)
    with open(chemin, "w", encoding="utf-8") as fichier:
        json.dump(jeton, fichier, indent=2)


def _jeton_frais(config: dict) -> str:
    """Le jeton d'acces, tout neuf : on le rafraichit s'il est vieux."""
    jeton = lire_jeton()
    if not jeton.get("acces"):
        raise RuntimeError(
            "Aucun jeton cTrader : lance  python assistant_cctrader.py  "
            "une bonne fois pour autoriser VOLINE.")
    if jeton.get("expire", 0) > time.time():
        return jeton["acces"]
    if not jeton.get("rafraichir"):
        raise RuntimeError(
            "Le jeton cTrader a expire : relance  "
            "python assistant_cctrader.py")
    k = cles(config)
    requete = URL_JETON + "?" + urllib.parse.urlencode({
        "grant_type": "refresh_token",
        "refresh_token": jeton["rafraichir"],
        "client_id": k["client_id"], "client_secret": k["secret"]})
    demande = urllib.request.Request(
        requete, headers={"User-Agent": "VOLINE/1.0"})
    with urllib.request.urlopen(demande, timeout=30) as reponse:
        donnees = json.loads(reponse.read().decode("utf-8"))
    if "errorCode" in donnees:
        raise RuntimeError(
            "Le jeton cTrader n'a pas pu etre rafraichi : relance  "
            "python assistant_cctrader.py")
    jeton = {"acces": donnees["accessToken"],
             "rafraichir": donnees.get("refreshToken",
                                       jeton["rafraichir"]),
             "expire": time.time() + donnees.get("expiresIn", 86400) - 60}
    sauver_jeton(jeton)
    return jeton["acces"]


# ---- calculs purs (testables hors ligne) ---------------------------------

def trouver_symbole(symbols, symbole: str):
    """Retrouve l'identifiant d'un symbole dans la liste du broker.
    `symbols` est une liste d'objets avec .symbolName et .symbolId.
    Accepte les noms Yahoo grace au tableau d'alias."""
    demande = (symbole or "").strip().upper()
    if not demande:
        return None
    noms = [demande] + [a.upper() for a in ALIAS_SYMBOLES.get(demande, [])]
    # d'abord le nom exact (ou un alias), puis un nom qui commence par
    # la demande
    for sym in symbols:
        if sym.symbolName.upper() in noms:
            return sym.symbolId
    for sym in symbols:
        if sym.symbolName.upper().startswith(demande):
            return sym.symbolId
    return None


def depuis_trendbar(bar) -> dict:
    """Traduit une bougie cTrader en bougie de VOLINE. Les prix
    cTrader sont des entiers en 1/100000, avec des deltas autour du
    plus bas."""
    plus_bas = bar.low / 100000.0
    return {
        "heure": time.strftime("%d/%m %H:%M",
                               time.localtime(bar.utcTimestampInMinutes * 60)),
        "ouverture": (bar.low + bar.deltaOpen) / 100000.0,
        "haut": (bar.low + bar.deltaHigh) / 100000.0,
        "bas": plus_bas,
        "fermeture": (bar.low + bar.deltaClose) / 100000.0,
    }


# ---- le client TCP, tout simple ------------------------------------------

class _Client:
    """Ouvre la connexion chiffree, envoie un message, attend la
    reponse. Synchronise : parfait pour un fil de fond dans Stella."""

    def __init__(self, hote: str, timeout: int = 20):
        brut = socket.create_connection((hote, PORT), timeout=timeout)
        self.sock = ssl.create_default_context().wrap_socket(
            brut, server_hostname=hote)
        self.timeout = timeout

    def fermer(self):
        try:
            self.sock.close()
        except OSError:
            pass

    def envoyer(self, message):
        enveloppe = _commun.ProtoMessage(
            payloadType=message.payloadType,
            payload=message.SerializeToString())
        donnees = enveloppe.SerializeToString()
        self.sock.sendall(struct.pack(">I", len(donnees)) + donnees)

    def recevoir(self, type_attendu):
        """Attend le message du type demande ; les battements de coeur
        du serveur sont ignores, les erreurs sont traduites en
        francais."""
        limite = time.time() + self.timeout
        while time.time() < limite:
            self.sock.settimeout(max(1, limite - time.time()))
            taille = self._lire_exactement(4)
            if taille is None:
                break
            (taille,) = struct.unpack(">I", taille)
            brut = self._lire_exactement(taille)
            if brut is None:
                break
            message = _commun.ProtoMessage()
            message.ParseFromString(brut)
            if (message.payloadType
                    == _commun.ProtoHeartbeatEvent().payloadType):
                continue
            # cTrader a deux sortes d'erreurs : commune (50) et
            # Open API (2142). Les deux sont traduites en francais.
            if message.payloadType == _msgs.ProtoOAErrorRes().payloadType:
                erreur = _msgs.ProtoOAErrorRes()
                erreur.ParseFromString(message.payload)
                raise RuntimeError(
                    f"cTrader a refuse : {erreur.errorCode} "
                    f"{erreur.description}".strip())
            if message.payloadType == _commun.ProtoErrorRes().payloadType:
                erreur = _commun.ProtoErrorRes()
                erreur.ParseFromString(message.payload)
                raise RuntimeError(
                    f"cTrader a refuse : {erreur.errorCode} "
                    f"{erreur.description}".strip())
            if message.payloadType == type_attendu().payloadType:
                reponse = type_attendu()
                reponse.ParseFromString(message.payload)
                return reponse
        raise RuntimeError(
            "cTrader n'a pas repondu a temps (connexion 4G trop lente "
            "ou serveur occupe).")

    def _lire_exactement(self, n: int):
        morceaux = b""
        while len(morceaux) < n:
            morceau = self.sock.recv(n - len(morceaux))
            if not morceau:
                return None
            morceaux += morceau
        return morceaux


# ---- le robinet -----------------------------------------------------------

def telecharger_chandeliers(symbole: str, intervalle: str = "15m",
                            config: dict = None) -> list:
    """Les bougies du broker, pretes a peindre. Leve une exception au
    message francais si quelque chose manque : Stella retombera sur
    Yahoo et affichera la raison."""
    if not _PAQUET_OK:
        raise RuntimeError(
            "La bibliotheque protobuf est absente : ouvre une console "
            "et tape  pip install protobuf==3.20.1")
    if config is None:
        config = configuration.charger_config()
    k = cles(config)
    if not (k["client_id"] and k["secret"]):
        raise RuntimeError(
            "cTrader n'est pas configure : mets ctrader_client_id et "
            "ctrader_client_secret dans config.json")
    jeton = _jeton_frais(config)
    nom_periode, jours = PERIODES.get(intervalle, PERIODES["15m"])
    periode = getattr(ProtoOATrendbarPeriod, nom_periode)
    fin = int(time.time() * 1000)
    debut = fin - jours * 24 * 3600 * 1000
    hote = HOTES.get(k["compte"], HOTES["demo"])

    client = _Client(hote)
    try:
        client.envoyer(_msgs.ProtoOAApplicationAuthReq(
            clientId=k["client_id"], clientSecret=k["secret"]))
        client.recevoir(_msgs.ProtoOAApplicationAuthRes)

        client.envoyer(_msgs.ProtoOAGetAccountListByAccessTokenReq(
            accessToken=jeton))
        comptes = client.recevoir(
            _msgs.ProtoOAGetAccountListByAccessTokenRes).ctidTraderAccount
        veut_reel = k["compte"] == "reel"
        compte = next((c for c in comptes if bool(c.isLive) == veut_reel),
                      None)
        if compte is None:
            trouves = ", ".join("reel" if c.isLive else "demo"
                                for c in comptes) or "aucun"
            raise RuntimeError(
                f"Aucun compte cTrader « {k['compte']} » sur ton cTrader "
                f"ID (trouves : {trouves}). Change ctrader_compte dans "
                "config.json, ou cree le compte dans cTrader.")

        client.envoyer(_msgs.ProtoOAAccountAuthReq(
            ctidTraderAccountId=compte.ctidTraderAccountId,
            accessToken=jeton))
        client.recevoir(_msgs.ProtoOAAccountAuthRes)

        client.envoyer(_msgs.ProtoOASymbolsListReq(
            ctidTraderAccountId=compte.ctidTraderAccountId))
        liste = client.recevoir(_msgs.ProtoOASymbolsListRes)
        identifiant = trouver_symbole(liste.symbol, symbole)
        if identifiant is None:
            raise RuntimeError(
                f"Ton broker ne connait pas « {symbole} ». Essaie un "
                "nom cTrader comme NAS100, US500 ou BTCUSD.")

        client.envoyer(_msgs.ProtoOAGetTrendbarsReq(
            ctidTraderAccountId=compte.ctidTraderAccountId,
            period=periode, fromTimestamp=debut, toTimestamp=fin,
            symbolId=identifiant))
        reponse = client.recevoir(_msgs.ProtoOAGetTrendbarsRes)
    finally:
        client.fermer()

    bougies = [depuis_trendbar(bar) for bar in reponse.trendbar]
    if not bougies:
        raise RuntimeError(
            "cTrader n'a renvoye aucune bougie (marche ferme ?).")
    return bougies
