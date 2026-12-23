"""Le compte REEL de vif, tel que VOLINE le montre dans Stella.

LA REGLE, gravee dans le marbre : ce module ne fait que LIRE. Jamais
d'ordre, jamais de modification, jamais un centime qui bouge : le
compte reel de vif reste a lui, seul lui ouvre et ferme ses trades.
VOLINE affiche son solde et ses positions pour qu'il les voie depuis
Stella ; ses conseils passent par la voix (le tchat), jamais par la
main.

Deux adresses (documentation officielle api-portal.etoro.com) :
  - GET /api/v1/trading/info/portfolio          -> le compte REEL ;
  - GET /api/v1/market-data/instruments?instrumentIds=...
    -> les jolis noms des instruments (partage le quota du graphique,
    120 demandes / 60 s).
La cle est SEPAREE de la cle demo (une cle eToro ne connait qu'un seul
environnement) : cle environnement « Reel », permission « Lecture »
seulement, rangee dans config.json sous etoro_api_key_reel et
etoro_user_key_reel. Sans elle, Stella affiche un message doux qui
explique comment la creer.
"""

import json
import time

from voline.bourse import etoro

# eToro note « pas de protection » avec 0.0001 (ou moins) : sous ce
# seuil, c'est du vent, on traduit en vrai None.
_SEUIL_SENTINELLE = 0.001


# ---- configuration ---------------------------------------------------------

def cles_reel(config: dict) -> dict:
    """Les cles du compte REEL, telles que rangees dans config.json."""
    return {
        "api_key": config.get("etoro_api_key_reel", ""),
        "user_key": config.get("etoro_user_key_reel", ""),
    }


def est_configure(config: dict) -> bool:
    """Vrai si vif a range sa cle Reel (lecture seule) dans config.json."""
    k = cles_reel(config)
    return bool(k["api_key"] and k["user_key"])


# ---- aider vif quand la cle ne se fait pas voir ----------------------------

def diagnostic_config(chemin: str, contenu=None, erreur: str = "") -> str:
    """Le message doux du panneau quand la cle Reel ne se fait pas
    voir, mais PRECIS : ou vit le config.json, ce qu'on y a reellement
    lu (fichier absent, JSON casse, quelles cles eToro), et quoi
    faire. Fonction pure : stella lit le fichier, ici on ne fait que
    parler — plus jamais une erreur avalee en silence."""
    suite = ("Cree une cle environnement \u00ab Reel \u00bb (Lecture seule "
             "suffit) dans Settings > Trading > API Key Management, puis "
             "range-la dans config.json : \"etoro_api_key_reel\" et "
             "\"etoro_user_key_reel\". Une cle = un seul environnement : "
             "garde ta cle demo pour les protections. "
             "Puis clique sur Rafra\u00eechir ici.")
    if erreur:
        return (f"Je n'arrive pas a lire ton config.json ({chemin}) : "
                f"{erreur}. Une virgule ou un guillemet s'est probablement "
                f"perdu a la derniere modification.\n{suite}")
    if contenu is None:
        return (f"Je ne trouve pas config.json (je cherche ici : "
                f"{chemin}).\n{suite}")
    cles = sorted(c for c in contenu if "etoro" in str(c).lower())
    # Des noms qui RESSEMBLENT mais ne sont pas exacts ("etoro_api_key_real",
    # "cle_reel", "etoro_reel"...) : le piege classique du collage.
    cousins = sorted(
        c for c in contenu
        if c not in ("etoro_api_key_reel", "etoro_user_key_reel")
        and ("reel" in str(c).lower() or "real" in str(c).lower()))
    if cousins:
        return (f"J'ai bien lu TON config.json — le fichier que je lis est : "
                f"{chemin}.\nJ'y vois des cles qui ressemblent aux bonnes : "
                f"{', '.join(cousins)} — mais les noms EXACTS attendus sont "
                "\"etoro_api_key_reel\" et \"etoro_user_key_reel\" "
                "(tout en minuscules, _reel a la fin).\n" + suite)
    if "etoro_api_key_reel" in contenu or "etoro_user_key_reel" in contenu:
        vides = [c for c in ("etoro_api_key_reel", "etoro_user_key_reel")
                 if not str(contenu.get(c) or "").strip()]
        if vides:
            return (f"J'ai bien lu ton config.json : les cles "
                    f"{', '.join(vides)} y sont mais VALEUR VIDE — colle "
                    f"bien les deux valeurs complete.\n{suite}")
        return ("Les cles Reel sont dans ton config.json mais je ne les "
                "ai pas trouvees au chargement : clique sur Rafra\u00eechir, "
                f"ou relance Stella.\n{suite}")
    if cles:
        return (f"J'ai bien lu TON config.json — le fichier que je lis est : "
                f"{chemin}.\nJ'y vois comme cles eToro : {', '.join(cles)} "
                "— ce sont les cles DEMO. Il me manque les cles de "
                "l'environnement Reel : \"etoro_api_key_reel\" et "
                "\"etoro_user_key_reel\" (attention au nom exact).\n"
                "Si tu crois les avoir deja colles : verifie que c'etait "
                "BIEN ce fichier-la (une vieille extraction de ZIP en "
                "contient peut-etre une copie).\n" + suite)
    return (f"J'ai bien lu ton config.json ({chemin}), mais il ne "
            f"contient aucune cle eToro du tout.\n{suite}")


# ---- la lecture ------------------------------------------------------------

def lire_compte(k: dict) -> dict:
    """Le compte REEL, remis au propre :
    {"cash": solde, "positions": [...], "miroirs": n}.
    Les positions sont normalisees comme celles du compte demo
    (meme forme que protections.positions_ouvertes) :
    {"id", "instrument", "sens", "entree", "montant", "stop", "profit",
    "suiveur", "heure"}. Leve une RuntimeError francais si eToro refuse.
    """
    texte = etoro._demander("/api/v1/trading/info/portfolio", k)
    try:
        brut = json.loads(texte)
        portefeuille = brut.get("clientPortfolio", {}) or {}
        cru = portefeuille.get("positions", []) or []
        miroirs = brut.get("mirrors", []) or []
        # Le solde s'appelle « credit » et vit dans clientPortfolio
        # (comme sur la reponse demo de la doc eToro).
        cash = float(portefeuille.get("credit") or brut.get("credit")
                     or 0.0)
    except (ValueError, AttributeError, TypeError):
        raise RuntimeError("eToro m'a repondu quelque chose d'illisible.")
    propres = []
    for p in cru:
        try:
            # eToro note parfois positionId / investedAmount (camelCase,
            # doc Builders) et parfois positionID / amount : on lit les
            # deux orthographes, aucune position ne se perd pour un
            # detail de casse.
            propres.append({
                "id": int(p.get("positionID") or p.get("positionId")
                          or 0),
                "instrument": int(p.get("instrumentID") or 0),
                "sens": "achat" if p.get("isBuy") else "vente",
                "entree": float(p.get("openRate") or 0.0),
                "montant": float(p.get("initialAmountInDollars")
                                 or p.get("investedAmount")
                                 or p.get("amount") or 0.0),
                "cours": (float(p["currentRate"])
                          if p.get("currentRate") is not None else None),
                "levier": float(p.get("leverage") or 1),
                "gagne": (float(p["netProfit"])
                          if p.get("netProfit") is not None else None),
                "stop": (None if p.get("isNoStopLoss")
                         else float(p.get("stopLossRate") or 0.0) or None),
                "profit": (None if p.get("isNoTakeProfit")
                           else float(p.get("takeProfitRate") or 0.0)
                           or None),
                "suiveur": bool(p.get("isTslEnabled")),
                "heure": str(p.get("openDateTime") or ""),
            })
        except (TypeError, ValueError):
            continue   # une position etrange ne bloque pas les autres
    for p in propres:
        if p["stop"] is not None and p["stop"] <= _SEUIL_SENTINELLE:
            p["stop"] = None   # la sentinelle eToro : pas de stop
        if p["profit"] is not None and p["profit"] <= _SEUIL_SENTINELLE:
            p["profit"] = None
    return {"cash": cash, "positions": propres,
            "miroirs": len(miroirs)}


def lire_historique(k: dict, limite: int = 50) -> list:
    """Les trades FERMES recemment (les gains REALISES, ce qui rentre
    dans le compte, pas le flottant) : GET /api/v1/trading/info/trade/
    history (le REEL : sans /demo/). Une liste au propre, meme forme
    que les positions + "sortie" (prix de sortie). Leve une RuntimeError
    francais si eToro refuse."""
    texte = etoro._demander("/api/v1/trading/info/trade/history", k,
                            {"limit": int(limite)})
    try:
        brut = json.loads(texte)
    except ValueError:
        raise RuntimeError("eToro m'a repondu un historique illisible.")
    if isinstance(brut, dict):
        brut = (brut.get("items") or brut.get("trades")
                or brut.get("positions") or [])
    propres = []
    for t in brut:
        try:
            propres.append({
                "id": int(t.get("positionID") or t.get("positionId")
                          or 0),
                "instrument": int(t.get("instrumentID")
                                  or t.get("instrumentId") or 0),
                "sens": "achat" if t.get("isBuy") else "vente",
                "entree": float(t.get("openRate") or 0.0),
                "sortie": (float(t["closeRate"])
                           if t.get("closeRate") is not None else None),
                "montant": float(t.get("investedAmount")
                                 or t.get("amount") or 0.0),
                "gagne": (float(t["netProfit"])
                          if t.get("netProfit") is not None else None),
                "heure": str(t.get("closeDateTime") or ""),
            })
        except (TypeError, ValueError):
            continue   # une ligne etrange ne bloque pas les autres
    return propres


def _pnL_de(objet):
    """Le gain flottant cache dans un bloc eToro : unrealizedPnL.pnL
    (ou pnl, ou la valeur directe). None s'il n'y est pas."""
    if not isinstance(objet, dict):
        return None
    bloc = objet.get("unrealizedPnL")
    if isinstance(bloc, dict):
        for cle in ("pnL", "pnl", "value"):
            if bloc.get(cle) is not None:
                try:
                    return float(bloc[cle])
                except (TypeError, ValueError):
                    pass
    elif bloc is not None:
        try:
            return float(bloc)
        except (TypeError, ValueError):
            pass
    return None


def lire_pnl(k: dict) -> dict:
    """Les gains flottants TELS QUE eToro les calcule lui-meme : GET
    /api/v1/trading/info/real/pnl (le REEL : sans /demo/). C'est LA
    que vit le P/L : le portefeuille seul ne le raconte pas, ce qui a
    laisse le panneau muet. Renvoie {"total": x ou None,
    "par_position": {positionID: valeur}}. Leve une RuntimeError
    francais si eToro refuse."""
    texte = etoro._demander("/api/v1/trading/info/real/pnl", k)
    try:
        brut = json.loads(texte)
    except ValueError:
        raise RuntimeError("eToro m'a repondu un P/L illisible.")
    par_position = {}
    for p in (brut.get("positions") if isinstance(brut, dict) else None) or []:
        try:
            identifiant = int(p.get("positionID") or p.get("positionId")
                              or 0)
        except (TypeError, ValueError):
            continue
        valeur = _pnL_de(p)
        if identifiant and valeur is not None:
            par_position[identifiant] = valeur
    return {"total": _pnL_de(brut), "par_position": par_position}


def noms_instruments(identifiants: list, k: dict) -> dict:
    """Traduit des identifiants eToro en jolis noms :
    {28: "NASDAQ 100", ...}. Demande une seule fois, tous ensemble
    (le quota market-data est partage avec le graphique)."""
    ids = sorted({int(i) for i in identifiants if i})
    if not ids:
        return {}
    texte = etoro._demander("/api/v1/market-data/instruments", k,
                            {"instrumentIds": ",".join(str(i) for i in ids)})
    try:
        brut = json.loads(texte)
        donnees = brut.get("instrumentDisplayDatas", []) or []
    except (ValueError, AttributeError):
        return {}
    noms = {}
    for d in donnees:
        try:
            identifiant = int(d.get("instrumentID") or 0)
        except (TypeError, ValueError):
            continue
        nom = d.get("instrumentDisplayName") or d.get("symbolFull") or ""
        if identifiant and nom:
            noms[identifiant] = str(nom)
    return noms


# ---- l'affichage (fonctions pures, testables sans ecran) -------------------

def _argent(valeur: float) -> str:
    """1 234,56 $ : espace pour les milliers, virgule francaise."""
    return f"{valeur:,.2f}".replace(",", " ").replace(".", ",") + " $"


def _prix(valeur) -> str:
    """27 744,90 : comme _argent, sans le symbole."""
    if valeur is None:
        return "?"
    return f"{valeur:,.2f}".replace(",", " ").replace(".", ",")


def solde_texte(compte_lu: dict) -> str:
    """La grosse ligne du panneau : « 1 234,56 $ »."""
    return _argent(compte_lu.get("cash") or 0.0)


def calcule_profit(position: dict):
    """Le gain/perte FLOTTANT d'une position, en dollars : celui que
    raconte eToro (netProfit) s'il le donne, sinon CALCULE par nous :
    unites = montant x levier / entree, puis unites x (cours - entree)
    pour un achat (l'inverse pour une vente). None si on ne peut ni le
    lire ni le calculer (on n'affiche jamais un chiffre invente)."""
    if position.get("gagne") is not None:
        return float(position["gagne"])
    cours = position.get("cours")
    entree = position.get("entree")
    montant = position.get("montant")
    if not cours or not entree or not montant or entree <= 0:
        return None
    unites = float(montant) * float(position.get("levier") or 1) \
        / float(entree)
    ecart = (float(cours) - float(entree)
             if position.get("sens") == "achat"
             else float(entree) - float(cours))
    return unites * ecart


def profit_texte(position: dict):
    """« +12,40 $ » ou « -3,10 $ » (voir calcule_profit). None si rien
    a afficher."""
    gagne = calcule_profit(position)
    if gagne is None:
        return None
    signe = "+" if gagne >= 0 else "-"
    return signe + _argent(abs(gagne))


def profit_total_texte(compte_lu: dict):
    """La somme des gains/pertes flottants de toutes les positions :
    « +9,30 $ », ou None si aucune valeur (lue ou calculee)."""
    valeurs = [calcule_profit(p)
               for p in compte_lu.get("positions", [])]
    valeurs = [v for v in valeurs if v is not None]
    if not valeurs:
        return None
    total = sum(valeurs)
    signe = "+" if total >= 0 else "-"
    return signe + _argent(abs(total))


def ligne_position(position: dict, noms: dict) -> str:
    """Une position en une ligne lisible d'un coup d'oeil :
    « NASDAQ 100 · achat · +12,40 $ · 200,00 $ a l'entree · entree
    25 850,30 · stop 24 000,00 · objectif 27 190,00 »."""
    p = position
    nom = noms.get(p["instrument"], f"instrument {p['instrument']}")
    morceaux = [nom, p["sens"]]
    flottant = profit_texte(p)
    if flottant is not None:
        morceaux.append(flottant)
    morceaux.append(f"{_argent(p['montant'])} a l'entree")
    morceaux.append(f"entree {_prix(p['entree'])}")
    if p["stop"] is not None:
        morceaux.append(f"stop {_prix(p['stop'])}"
                        + (" (suiveur)" if p["suiveur"] else ""))
    elif p["suiveur"]:
        # eToro dit « stop suiveur » mais cache le prix (sentinelle)
        morceaux.append("stop suiveur")
    if p["profit"] is not None:
        morceaux.append(f"objectif {_prix(p['profit'])}")
    return " \u00b7 ".join(morceaux)


def lignes_positions(compte_lu: dict, noms: dict) -> list:
    """Une ligne par position reelle (voir ligne_position)."""
    return [ligne_position(p, noms)
            for p in compte_lu.get("positions", [])]


def profit_du_jour(historique: list, aujourdhui: str = None):
    """Le total REALISE de la journee : somme des trades fermes dont
    la date de fermeture est aujourd'hui. « +9,30 $ », ou None si
    rien de ferme aujourd'hui."""
    if aujourdhui is None:
        aujourdhui = time.strftime("%Y-%m-%d")
    valeurs = [float(t["gagne"]) for t in historique
               if t.get("gagne") is not None
               and str(t.get("heure") or "").startswith(aujourdhui)]
    if not valeurs:
        return None
    total = sum(valeurs)
    signe = "+" if total >= 0 else "-"
    return signe + _argent(abs(total))


def ligne_historique(trade: dict, noms: dict) -> str:
    """Un trade ferme en une ligne : « NASDAQ 100 · achat · +12,40 $
    · 200,00 $ · entree 25 850,30 -> sortie 25 900,10 · 2026-12-22
    21:30 »."""
    nom = noms.get(trade["instrument"],
                   f"instrument {trade['instrument']}")
    morceaux = [nom, trade["sens"]]
    flottant = profit_texte(trade)
    if flottant is not None:
        morceaux.append(flottant)
    morceaux.append(_argent(trade["montant"]))
    morceaux.append(f"entree {_prix(trade['entree'])}"
                    f" -> sortie {_prix(trade['sortie'])}")
    if trade.get("heure"):
        # "2026-12-22T21:30:00Z" -> "2026-12-22 21:30" (assez pour lui)
        morceaux.append(trade["heure"][:16].replace("T", " "))
    return " \u00b7 ".join(morceaux)


def decrire_compte(compte_lu: dict, noms: dict) -> str:
    """Le compte entier en texte, pour le tchat (et les tests)."""
    morceaux = [f"Solde reel : {solde_texte(compte_lu)}"]
    flottant = profit_total_texte(compte_lu)
    if flottant is not None:
        morceaux.append(f"En cours (non realise) : {flottant}")
    positions = compte_lu.get("positions", [])
    if not positions:
        morceaux.append("Aucune position ouverte sur ton compte reel.")
    else:
        morceaux.append(f"{len(positions)} position(s) ouverte(s) :")
        morceaux.extend("* " + ligne
                        for ligne in lignes_positions(compte_lu, noms))
    if compte_lu.get("miroirs"):
        morceaux.append(f"(+ {compte_lu['miroirs']} copie(s) de trading, "
                        "gerees depuis eToro, pas par moi)")
    return "\n".join(morceaux)
