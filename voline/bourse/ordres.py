"""Les boutons Achat / Vente de Stella : le one-clic trading de vif
sur son compte REEL.

LA REGLE, gravee dans le marbre : ce module n'est PAS la main de
VOLINE. C'est la main de vif. Il ne s'execute QUE quand vif clique
lui-meme sur les boutons Achat / Vente de la barre d'outils — jamais
sur decision du cerveau, jamais appele par discussion.py, jamais
automatique. VOLINE regarde, conseille a la voix, mais ne clique pas :
c'est son argent a lui, son clic, sa responsabilite.

Adresse (documentation officielle api-portal.etoro.com, guide
« market-orders ») :
  POST /api/v2/trading/execution/orders   (le REEL : sans /demo/)
corps {action: "open", transaction: "buy"|"sell", instrumentId,
orderType: "mkt", amount, leverage: 1} — ordre au marche, au prix
qui passe, avec les frais eToro habituels (spread inclus).
La cle doit etre une cle REEL avec les permissions Lecture + Ecriture
(une cle Lecture seule verra eToro repondre 403).
"""

import json
import urllib.error
import urllib.request
import uuid

from voline.bourse import etoro

# L'adresse du REEL, sans /demo/ : c'est l'argent vrai de vif.
CHEMIN_ORDRE = "/api/v2/trading/execution/orders"

# Le montant minimum chez eToro (en dollars) : en dessous, l'ordre est
# refuse. On filtre avant d'envoyer, pour un message clair.
MONTANT_MINIMUM = 10.0

# Les leviers proposes par eToro pour son one-clic trading : rien en
# dehors de cette liste ne part vers eToro.
LEVIERS = (1, 2, 5, 10, 20)

# eToro REFUSE (400, mot pour mot : "StopLossRate must be provided
# when Leverage is greater than 1 or for SellShort transactions") tout
# ordre avec levier > 1 ou toute vente a decouvert SANS Stop Loss.
# Donc on en pose un automatiquement : STOP_AUTO_POURCENT de distance
# sous l'achat (au-dessus de la vente), calcule sur le dernier prix du
# graphique. C'est aussi la lecon de vif : un trade sans stop n'est
# pas un trade.
STOP_AUTO_POURCENT = 0.20


def prix_stop_auto(prix: float, achat: bool) -> float:
    """Le prix du stop de securite : 20 % sous l'entree pour un achat,
    20 % au-dessus pour une vente (le risque est inverse)."""
    return prix * (1 - STOP_AUTO_POURCENT) if achat \
        else prix * (1 + STOP_AUTO_POURCENT)


def _envoyer(chemin: str, k: dict, donnees: dict) -> str:
    """Un appel POST a eToro (execution) ; leve une RuntimeError au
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
                                     method="POST")
    try:
        with urllib.request.urlopen(demande, timeout=20) as reponse:
            return reponse.read().decode("utf-8")
    except urllib.error.HTTPError as erreur:
        if erreur.code == 400:
            # La raison du refus peut vivre sous plusieurs formats :
            # ProblemDetails.detail, autre JSON, ou texte brut. On lit
            # TOUT et on n'avale rien — le silence a deja trop dure.
            brut = ""
            try:
                brut = erreur.read().decode("utf-8", "replace")
            except Exception:
                pass
            detail = ""
            try:
                detail = json.loads(brut).get("detail", "") or ""
            except (ValueError, AttributeError):
                pass
            if not detail:
                detail = brut[:300] if brut.strip() else "sans detail"
            raise RuntimeError(
                f"eToro refuse cet ordre (400) : {detail}") from erreur
        if erreur.code == 401:
            raise RuntimeError(
                "eToro refuse les cles Reel de config.json (verifie "
                "etoro_api_key_reel et etoro_user_key_reel).") from erreur
        if erreur.code == 403:
            raise RuntimeError(
                "eToro interdit cet ordre (403) : ta cle Reel n'a pas la "
                "permission Ecriture — cree une nouvelle cle "
                "environnement Reel avec Lecture + Ecriture dans "
                "Settings > Trading > API Key Management.") from erreur
        if erreur.code == 429:
            raise RuntimeError(
                "eToro demande de ralentir (trop d'ordres d'un coup) : "
                "reessaie dans quelques secondes.") from erreur
        raise RuntimeError(
            f"eToro a repondu une erreur {erreur.code}.") from erreur
    except Exception as erreur:
        raise RuntimeError(
            f"Impossible de joindre eToro : {erreur}") from erreur


def ouvrir_ordre(k: dict, instrument_id: int, montant: float,
                 achat: bool = True, levier: int = 1,
                 prix: float = None, stop: float = None,
                 objectif: float = None) -> dict:
    """Un ordre au marche sur le compte REEL de vif : `montant` dollars
    (pas des unites) sur l'instrument, avec le `levier` choisi par vif.
    ATTENTION : chez eToro, montant x levier = l'exposition, et elle a
    un MINIMUM (~1000 $) — 50 $ exigent donc au moins x20, x1 ne passe
    que pour ~1000 $. `stop` / `objectif` = les PRIX exacts tapes par
    vif (les pourcentages n'ont pas passe chez eToro : vif a decide de
    regler en prix) ; sans `stop`, le stop de securite de 20 %
    s'applique des que eToro l'exige (levier > 1 ou vente), calcule sur
    `prix` = dernier cours du graphique. Achat = buy, Vente = sellShort
    (eToro v2 refuse « sell » a l'ouverture, verifie par son erreur
    400). Renvoie la reponse eToro (dict). Leve RuntimeError en
    francais si eToro refuse, ValueError si la demande est bancale."""
    # vif tape en francais : « 50,5 » est un montant, pas une erreur.
    montant = float(str(montant).replace(",", ".").strip())
    if not instrument_id or int(instrument_id) <= 0:
        raise ValueError("Je ne connais pas l'instrument de ce symbole.")
    if montant < MONTANT_MINIMUM:
        raise ValueError(
            f"eToro n'accepte pas moins de {MONTANT_MINIMUM:.0f} $ "
            "par ordre.")
    levier = int(levier)
    if levier not in LEVIERS:
        raise ValueError(
            "Levier inconnu : eToro propose "
            + ", ".join(str(l) for l in LEVIERS) + ".")
    # Ses protections, en PRIX tapes par lui : on verifie au moins
    # qu'ils sont positifs, et qu'ils sont du bon cote si on connait
    # le dernier cours (inutile d'envoyer a eToro un stop qui ne
    # protege rien).
    try:
        stop = float(stop) if stop is not None else None
        objectif = float(objectif) if objectif is not None else None
    except (TypeError, ValueError):
        raise ValueError("Stop/objectif : je n'ai pas su lire le prix.")
    if prix and float(prix) > 0:
        prix = float(prix)
        if stop is not None and ((achat and stop >= prix)
                                 or (not achat and stop <= prix)):
            cote = "au-dessus" if achat else "au-dessous"
            raise ValueError(
                f"Le stop doit etre {cote} du dernier cours "
                f"({_prix_fr(prix)}), sinon il ne protege rien.")
        if objectif is not None and ((achat and objectif <= prix)
                                     or (not achat and objectif >= prix)):
            cote = "au-dessus" if achat else "au-dessous"
            raise ValueError(
                f"L'objectif doit etre {cote} du dernier cours "
                f"({_prix_fr(prix)}).")
    if (stop is not None and stop <= 0) or \
            (objectif is not None and objectif <= 0):
        raise ValueError("Stop/objectif : un prix negatif ne veut "
                         "rien dire.")
    corps = {
        "action": "open",
        # eToro v2 : ouvrir une vente a decouvert se dit « sellShort »
        # (« sell » est refuse a l'ouverture, erreur 400 verifiee).
        "transaction": "buy" if achat else "sellShort",
        "instrumentId": int(instrument_id),
        "orderType": "mkt",
        "amount": montant,
        "leverage": levier,
    }
    # Le stop : celui de vif s'il l'a tape, sinon le stop de securite
    # de 20 % des que eToro l'exige (levier > 1 ou vente a decouvert),
    # calcule depuis le dernier cours du graphique.
    besoin_stop = levier > 1 or not achat
    if stop is not None:
        corps["stopLossRate"] = round(stop, 5)
    elif besoin_stop:
        if not prix or float(prix) <= 0:
            raise ValueError(
                "Avec ce levier (ou en vente), eToro exige un stop : "
                "ouvre d'abord le graphique du symbole, je place le "
                "stop de securite a partir de son dernier prix.")
        corps["stopLossRate"] = round(
            prix_stop_auto(float(prix), achat), 5)
    if objectif is not None:
        corps["takeProfitRate"] = round(objectif, 5)
    texte = _envoyer(CHEMIN_ORDRE, k, corps)
    try:
        return json.loads(texte)
    except ValueError:
        return {"brut": texte}


def _prix_fr(valeur: float) -> str:
    """25 850,30 : format francais pour les messages d'erreur."""
    return f"{valeur:,.2f}".replace(",", " ").replace(".", ",")


# La fermeture d'une position, un clic de vif (SA main, pas celle de
# VOLINE). Adresse (documentation officielle, guide « market-orders »,
# et eToro Builders) : on ferme par IDENTIFIANT de position, jamais
# par un ordre de vente generique.
CHEMIN_FERMETURE = "/api/v1/trading/execution/market-close-orders/positions"


def fermer_position(k: dict, position_id, instrument_id) -> dict:
    """Ferme TOUTE la position `position_id` au marche, sur le compte
    REEL de vif (son clic sur la petite croix de Stella, jamais une
    decision du cerveau). Le corps DOIT porter l'InstrumentId (erreur
    400 d'eToro mot pour mot : "The instrument id does not exist" sans
    lui) et UnitsToDeduct = null (toute la position, doc officielle).
    Renvoie la reponse eToro (dict). Leve RuntimeError en francais si
    eToro refuse."""
    texte = _envoyer(
        f"{CHEMIN_FERMETURE}/{int(position_id)}", k,
        {"InstrumentId": int(instrument_id), "UnitsToDeduct": None})
    try:
        return json.loads(texte)
    except ValueError:
        return {"brut": texte}


def interroger_ordre(k: dict, order_id) -> dict:
    """Demande a eToro ce que devient un ordre (par son numero) :
    statut, details d'execution, positions ouvertes ou fermees par
    cet ordre. Lecture seule. Adresse (documentation officielle) :
    GET /api/v1/trading/info/real/orders/{orderId}. Leve une
    RuntimeError francais si eToro refuse."""
    texte = etoro._demander(
        f"/api/v1/trading/info/real/orders/{int(order_id)}", k)
    try:
        return json.loads(texte)
    except ValueError:
        return {"brut": texte}
