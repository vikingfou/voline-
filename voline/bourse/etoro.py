"""Le robinet eToro : les prix d'eToro, via leur nouvelle API publique.

eToro a ouvert son API recemment : des URL REST toutes simples en
JSON, des cles a generer dans ses reglages (Settings > Trading > API
Key Management). Bien plus simple que cTrader, et vif y est deja chez
lui.

Ce qu'il faut avant que ce robinet coule :
  - deux cles dans config.json :
      "etoro_api_key"  : la cle publique (x-api-key) ;
      "etoro_user_key" : la cle personnelle (x-user-key) ;
  - rien d'autre : ni paquet, ni installation.

Chaque demande porte un identifiant unique (x-request-id).

eToro est LA source des prix de VOLINE : c'est la seule, et c'est
volontaire (decide avec vif, il trade chez eux).
"""

import json
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid

from voline import configuration

BASE = "https://public-api.etoro.com"

# Les intervalles de vif, traduits dans les noms d'eToro. Tous les
# huit existent nativement chez eToro, du 1m a la semaine.
INTERVALES = {"1m": "OneMinute", "5m": "FiveMinutes",
              "10m": "TenMinutes", "15m": "FifteenMinutes",
              "1h": "OneHour", "4h": "FourHours",
              "1J": "OneDay", "1S": "OneWeek"}
# 500 bougies : eToro accepte jusqu'a 1000 (limite confirmee), on en
# prend la moitie pour rester leger en 4G, et surtout pour laisser de
# la marge a faire defiler : vif peut naviguer dans son historique au
# glisser, sans devoir d'abord dezoomer.
NB_BOUGIES = 500

# Les symboles Yahoo n'existent pas tels quels chez eToro : on traduit
# les plus courants.
ALIAS_SYMBOLES = {
    "^NDX": ["NSDQ100", "NDX100"],
    "^GSPC": ["SPX500"],
    "^DJI": ["DJI30"],
    "^FCHI": ["FRA40"],
    "BTC-USD": ["BTC"],
    "ETH-USD": ["ETH"],
}


# ---- configuration --------------------------------------------------------

def cles(config: dict) -> dict:
    """Les cles eToro telles qu'elles sont dans config.json."""
    return {
        "api_key": config.get("etoro_api_key", ""),
        "user_key": config.get("etoro_user_key", ""),
    }


def est_configure(config: dict) -> bool:
    """Vrai si vif a range ses deux cles eToro dans config.json."""
    k = cles(config)
    return bool(k["api_key"] and k["user_key"])


# ---- les appels ------------------------------------------------------------

def _demander(chemin: str, k: dict, params: dict = None) -> str:
    """Un appel REST a eToro ; leve une RuntimeError au message
    francais si eToro refuse."""
    url = BASE + chemin
    if params:
        url += "?" + urllib.parse.urlencode(params)
    en_tetes = {
        "x-api-key": k["api_key"],
        "x-user-key": k["user_key"],
        "x-request-id": str(uuid.uuid4()),
        "User-Agent": "VOLINE/1.0 (interface Stella)",
        "Accept": "application/json",
    }
    demande = urllib.request.Request(url, headers=en_tetes)
    try:
        with urllib.request.urlopen(demande, timeout=20) as reponse:
            return reponse.read().decode("utf-8")
    except urllib.error.HTTPError as erreur:
        if erreur.code == 401:
            raise RuntimeError(
                "eToro refuse les cles de config.json (verifie "
                "etoro_api_key et etoro_user_key ; pour le trading, "
                "la cle doit aussi avoir la permission demo, a cocher "
                "dans API Key Management).") from erreur
        if erreur.code == 403:
            raise RuntimeError(
                "eToro interdit cette demande a ta cle (403) : elle "
                "n'a probablement pas la permission qu'il faut — a "
                "cocher dans Settings > Trading > API Key Management.") \
                from erreur
        if erreur.code == 429:
            raise RuntimeError(
                "eToro demande de ralentir (trop de demandes d'un "
                "coup) : le graphique ressayera tout seul.") from erreur
        raise RuntimeError(
            f"eToro a repondu une erreur {erreur.code}.") from erreur
    except Exception as erreur:
        raise RuntimeError(
            f"Impossible de joindre eToro : {erreur}") from erreur


def chercher_instrument_id(symbole: str, k: dict):
    """Traduit un symbole en identifiant numerique d'eToro (les
    identifiants ne changent jamais). Rend None si introuvable."""
    demande = (symbole or "").strip().upper()
    if not demande:
        return None
    essais = [demande] + ALIAS_SYMBOLES.get(demande, [])
    for nom in essais:
        texte = _demander("/api/v1/market-data/search", k,
                          {"internalSymbolFull": nom})
        identifiant = _identifiant_dans(texte, nom)
        if identifiant is not None:
            return identifiant
    return None


def _identifiant_dans(texte_json: str, nom: str):
    """Cherche le nom exact dans la reponse de recherche. Fonction
    pure, testable hors ligne."""
    try:
        donnees = json.loads(texte_json)
    except ValueError:
        return None
    for item in donnees.get("items") or []:
        if str(item.get("internalSymbolFull", "")).upper() == nom.upper():
            return item.get("instrumentId")
    return None


# ---- calculs purs (testables hors ligne) ----------------------------------

def lire_bougies(texte_json: str) -> list:
    """Lit la reponse de chandeliers d'eToro et rend les bougies de
    VOLINE. Le volume est garde quand eToro en donne un (souvent 0
    pour les indices : indicateurs.volumes_actifs le detectera)."""
    try:
        donnees = json.loads(texte_json)
    except ValueError:
        return []
    groupes = donnees.get("candles") or []
    if not groupes:
        return []
    bougies = []
    for barre in groupes[0].get("candles") or []:
        if None in (barre.get("open"), barre.get("high"),
                    barre.get("low"), barre.get("close")):
            continue  # bougie incomplete : on saute
        bougies.append({
            "heure": _heure_lisible(barre.get("fromDate", "")),
            "ouverture": float(barre["open"]),
            "haut": float(barre["high"]),
            "bas": float(barre["low"]),
            "fermeture": float(barre["close"]),
            "volume": float(barre.get("volume") or 0.0),
        })
    return bougies


def _heure_lisible(date_iso: str) -> str:
    """« 2026-03-05T10:34:00Z » devient « 05/03 10:34 », a l'heure
    locale comme partout ailleurs dans Stella."""
    try:
        horodatage = time.mktime(
            time.strptime(date_iso[:19], "%Y-%m-%dT%H:%M:%S"))
    except (TypeError, ValueError):
        return date_iso
    return time.strftime("%d/%m %H:%M", time.localtime(horodatage))


# ---- le robinet ------------------------------------------------------------

def telecharger_chandeliers(symbole: str, intervalle: str = "15m",
                            config: dict = None) -> list:
    """Les bougies d'eToro, pretes a peindre. Leve une exception au
    message francais si quelque chose manque : Stella retombera sur
    cTrader puis Yahoo."""
    if config is None:
        config = configuration.charger_config()
    k = cles(config)
    if not (k["api_key"] and k["user_key"]):
        raise RuntimeError(
            "eToro n'est pas configure : mets etoro_api_key et "
            "etoro_user_key dans config.json")
    intervalle_etoro = INTERVALES.get(intervalle, "FifteenMinutes")

    identifiant = chercher_instrument_id(symbole, k)
    if identifiant is None:
        raise RuntimeError(
            f"eToro ne connait pas « {symbole} ». Essaie un nom eToro "
            "comme NSDQ100, SPX500, AAPL ou BTC.")

    chemin = (f"/api/v1/market-data/instruments/{identifiant}/history/"
              f"candles/desc/{intervalle_etoro}/{NB_BOUGIES}")
    texte = _demander(chemin, k)
    bougies = lire_bougies(texte)
    if not bougies:
        raise RuntimeError(
            "eToro n'a renvoye aucune bougie (marche ferme ?).")
    bougies.reverse()  # eToro rend du plus recent au plus ancien :
    return bougies     # VOLINE peint de gauche a droite dans le temps
