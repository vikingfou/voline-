"""Les gardes-fous d'eToro : lire les positions du compte DEMO et
regler leurs Stop Loss / Take Profit quand vif le demande.

LA REGLE, gravee dans le marbre : ce module ne parle JAMAIS au compte
REEL. Toutes les adresses ci-dessous portent « /demo/ » : c'est la
copie de demonstration d'eToro, ou l'argent est fictif. vif reste le
seul a ouvrir et fermer ses trades ; VOLINE, elle, regle les
protections a sa place quand il le lui demande — c'est le « copilote »
decide avec vif (plus jamais revoir un +50 euros fondre a -100).

Deux adresses (documentation officielle api-portal.etoro.com) :
  - GET  /api/v1/trading/info/demo/portfolio       -> ses positions ;
  - PATCH /api/v2/trading/demo/positions/{id}      -> SL / TP, reponse
    202 (eToro execute ensuite, tout seul).
Les cles sont les memes que celles du graphique (config.json).
"""

import json
import re
import urllib.error
import urllib.request
import uuid

from voline.bourse import etoro

# La cloison de securite : DEMO, point. Pour un jour toucher au vrai
# compte (jamais sans l'accord exprès de vif ET des semaines de test),
# il faudrait retirer ce suffixe — et on ne le fera pas a la legere.
DEMO = "demo"


# ---- lire ses positions -----------------------------------------------------

def positions_ouvertes(k: dict) -> list:
    """Les positions ouvertes du compte DEMO, remises au propre :
    {"id", "instrument", "sens", "entree", "montant", "stop", "profit",
    "suiveur", "heure"}. stop/profit valent None si la protection est
    absente. Leve une RuntimeError francais si eToro refuse."""
    texte = etoro._demander("/api/v1/trading/info/demo/portfolio", k)
    try:
        brut = json.loads(texte)
        cru = brut.get("clientPortfolio", {}).get("positions", []) or []
    except (ValueError, AttributeError):
        raise RuntimeError("eToro m'a repondu quelque chose d'illisible.")
    propres = []
    for p in cru:
        try:
            propres.append({
                "id": int(p.get("positionID") or 0),
                "instrument": int(p.get("instrumentID") or 0),
                "sens": "achat" if p.get("isBuy") else "vente",
                "entree": float(p.get("openRate") or 0.0),
                "montant": float(p.get("initialAmountInDollars")
                                 or p.get("amount") or 0.0),
                "stop": (None if p.get("isNoStopLoss")
                         else float(p.get("stopLossRate") or 0.0) or None),
                # eToro note « pas de protection » avec 0.0001 ou moins :
                # on traduit ce screengnog en vrai None.
                "profit": (None if p.get("isNoTakeProfit")
                           else float(p.get("takeProfitRate") or 0.0)
                           or None),
                "suiveur": bool(p.get("isTslEnabled")),
                "heure": str(p.get("openDateTime") or ""),
            })
        except (TypeError, ValueError):
            continue   # une position etrange ne bloque pas les autres
    for p in propres:
        if p["stop"] is not None and p["stop"] <= 0.001:
            p["stop"] = None   # la sentinelle eToro : pas de stop
    return propres


def choisir_position(positions: list, instrument=None):
    """Laquelle des positions vif veut-il regler ? S'il cite un
    instrument (traduit en identifiant eToro), on prend celle-la ; sinon
    s'il n'en a qu'une seule, c'est evidemment elle ; sinon None (on
    demandera de preciser). Fonction pure."""
    if not positions:
        return None
    if instrument is not None:
        for position in positions:
            if position["instrument"] == instrument:
                return position
        return None
    if len(positions) == 1:
        return positions[0]
    return None


# ---- regler une protection ---------------------------------------------------

def _envoyer(chemin: str, k: dict, donnees: dict) -> str:
    """Un appel PATCH a eToro (demo) ; leve une RuntimeError au
    message francais si eToro refuse."""
    url = etoro.BASE + chemin
    corps = json.dumps(donnees).encode("utf-8")
    en_tetes = {
        "x-api-key": k["api_key"],
        "x-user-key": k["user_key"],
        "x-request-id": str(uuid.uuid4()),
        "User-Agent": "VOLINE/1.0 (interface Stella)",
        "Accept": "application/json",
        "Content-Type": "application/json",
    }
    demande = urllib.request.Request(url, data=corps, headers=en_tetes,
                                     method="PATCH")
    try:
        with urllib.request.urlopen(demande, timeout=20) as reponse:
            return reponse.read().decode("utf-8")
    except urllib.error.HTTPError as erreur:
        if erreur.code == 400:
            detail = ""
            try:
                detail = json.loads(erreur.read().decode("utf-8")) \
                    .get("detail", "")
            except Exception:
                pass
            raise RuntimeError(
                "eToro refuse ces valeurs "
                f"({detail or 'montant invalide pour cette position'}).") \
                from erreur
        if erreur.code == 401:
            raise RuntimeError(
                "eToro refuse tes cles pour le trading (401) : il "
                "faut une cle avec la permission demo, a cocher dans "
                "Settings > Trading > API Key Management.") from erreur
        if erreur.code == 403:
            raise RuntimeError(
                "eToro interdit ce reglement a ta cle (403) : elle "
                "n'a pas la permission demo d'ecriture — a cocher dans "
                "API Key Management.") from erreur
        if erreur.code == 404:
            raise RuntimeError(
                "eToro ne connait pas cette position (deja fermee ?).") \
                from erreur
        if erreur.code == 409:
            raise RuntimeError(
                "Cette position est fermee : plus rien a regler.") \
                from erreur
        if erreur.code == 429:
            raise RuntimeError(
                "eToro demande de ralentir (trop de demandes d'un "
                "coup) : ressayer dans une minute.") from erreur
        raise RuntimeError(
            f"eToro a repondu une erreur {erreur.code}.") from erreur
    except Exception as erreur:
        raise RuntimeError(
            f"Impossible de joindre eToro : {erreur}") from erreur


def modifier_protections(k: dict, identifiant: int, stop=None,
                         profit=None, suiveur=None, clear_stop=False,
                         clear_profit=False) -> dict:
    """Regle le Stop Loss et/ou le Take Profit d'une position DEMO.
    suiveur=True arme le stop suiveur (il monte avec le prix) ;
    suiveur=False le fige. clear_stop / clear_profit retirent la
    protection au lieu de la poser. Rend la reponse d'eToro
    (operationId...) — le 202 veut dire « recu, j'execute ». Au moins
    une demande : sinon ValueError."""
    if (stop is None and profit is None and suiveur is None
            and not clear_stop and not clear_profit):
        raise ValueError("il faut au moins une protection a regler")
    donnees = {}
    if stop is not None:
        donnees["stopLossRate"] = stop
    if profit is not None:
        donnees["takeProfitRate"] = profit
    if suiveur is not None:
        donnees["stopLossType"] = "trailing" if suiveur else "fixed"
    if clear_stop:
        donnees["clearStopLoss"] = True
    if clear_profit:
        donnees["clearTakeProfit"] = True
    texte = _envoyer(f"/api/v2/trading/{DEMO}/positions/{identifiant}",
                     k, donnees)
    try:
        return json.loads(texte)
    except ValueError:
        return {}


# ---- l'oreille : comprendre la phrase de vif --------------------------------

RE_STOP = re.compile(r"\bstop(?:[ -]?loss)?\b|\bsl\b", re.IGNORECASE)
RE_PROFIT = re.compile(r"take[ -]?profit|\btp\b|objectif", re.IGNORECASE)
RE_SUIVEUR = re.compile(r"suiveu?r?s?|suivre|suit|mobile|trailing",
                        re.IGNORECASE)
RE_SUPPRIMER = re.compile(r"retire|supprime|enleve|enl[eè]ve|sans stop",
                          re.IGNORECASE)
RE_NOMBRE = re.compile(
    r"(\d+(?:[ \u00a0]\d{3})*(?:[.,]\d+)?)\s*(?:€|eur\b|euros?\b|%)?")


def _nombre(texte: str):
    m = RE_NOMBRE.search(texte)
    if not m:
        return None
    return float(m.group(1).replace(" ", "").replace("\u00a0", "")
                 .replace(",", "."))


def _segment(texte: str, cible, autres) -> dict:
    """La valeur (et « % » ou pas) qui suit une protection dans la
    phrase, en s'arretant a la protection suivante s'il y en a une.
    Rend {"valeur": float ou None, "pourcent": bool}."""
    m = cible.search(texte)
    if m is None:
        return {"valeur": None, "pourcent": False}
    fin = len(texte)
    for autre in autres:
        n = autre.search(texte, m.end())
        if n:
            fin = min(fin, n.start())
    segment = texte[m.start():fin]
    nombre = RE_NOMBRE.search(segment)
    if nombre is None:
        return {"valeur": None, "pourcent": False}
    return {
        "valeur": _nombre(segment),
        "pourcent": "%" in nombre.group(0),
    }


def traduire_ordre_protection(texte: str):
    """Comprend « mets le stop a 27500 », « take profit a 29000 »,
    « stop suiveur », « retire le take profit », « stop loss a 10 % »...
    Rend {"cible": "stop"/"profit"/"les deux", "stop": {"valeur",
    "pourcent"}, "profit": idem, "suiveur": bool, "supprimer": bool}
    ou None si la phrase n'en est pas une. Chaque protection a SA
    propre valeur : « stop a 10 % et take profit a 2 % » se lit bien
    deux fois."""
    if not texte:
        return None
    if not RE_STOP.search(texte) and not RE_PROFIT.search(texte):
        return None
    stop = _segment(texte, RE_STOP, [RE_PROFIT])
    profit = _segment(texte, RE_PROFIT, [RE_STOP])
    if RE_STOP.search(texte) and RE_PROFIT.search(texte):
        cible = "les deux"
    elif RE_STOP.search(texte):
        cible = "stop"
    else:
        cible = "profit"
    supprimer = bool(RE_SUPPRIMER.search(texte))
    suiveur = (bool(RE_SUIVEUR.search(texte)) and cible != "profit"
               and not supprimer)
    return {
        "cible": cible,
        "stop": stop if RE_STOP.search(texte) else None,
        "profit": profit if RE_PROFIT.search(texte) else None,
        "suiveur": suiveur,
        "supprimer": supprimer,
    }


def convertir_protection(info: dict, sens: str, entree: float,
                         pour_le_stop: bool):
    """Transforme une valeur de protection en PRIX concret. Un
    pourcentage se calcule depuis le prix d'entree : un stop de 10 %
    sur un ACHAT se place 10 % SOUS l'entree, sur une VENTE 10 %
    AU-DESSUS — et l'inverse pour un objectif. Un prix brut passe
    tel quel. Rend None si rien a convertir."""
    if not info or info.get("valeur") is None:
        return None
    valeur = info["valeur"]
    if not info.get("pourcent"):
        return valeur
    part = valeur / 100.0
    en_dessous = (sens == "achat") == pour_le_stop
    return entree * (1 - part) if en_dessous else entree * (1 + part)


def decrire_positions(positions: list) -> str:
    """La liste de ses positions DEMO, lisible, pour demander a vif
    laquelle regler quand plusieurs sont ouvertes. Fonction pure."""
    if not positions:
        return "aucune position ouverte sur ton compte DEMO"
    lignes = []
    for p in positions:
        stop = (f"stop a {p['stop']:g}" + (" (suiveur)" if p["suiveur"] else "")
                if p["stop"] is not None else "sans stop")
        profit = (f"objectif a {p['profit']:g}"
                  if p["profit"] is not None else "sans objectif")
        lignes.append(
            f"- instrument {p['instrument']} ({p['sens']}, entree "
            f"{p['entree']:g}, {stop}, {profit})")
    return "\n".join(lignes)
