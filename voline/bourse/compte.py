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
            propres.append({
                "id": int(p.get("positionID") or 0),
                "instrument": int(p.get("instrumentID") or 0),
                "sens": "achat" if p.get("isBuy") else "vente",
                "entree": float(p.get("openRate") or 0.0),
                "montant": float(p.get("initialAmountInDollars")
                                 or p.get("amount") or 0.0),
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


def lignes_positions(compte_lu: dict, noms: dict) -> list:
    """Une ligne par position reelle, lisible d'un coup d'oeil :
    « NASDAQ 100 · achat · 350,00 $ a l'entree · entree 27 744,90
    · stop 30 519,39 · objectif 27 190,00 »."""
    lignes = []
    for p in compte_lu.get("positions", []):
        nom = noms.get(p["instrument"], f"instrument {p['instrument']}")
        morceaux = [nom, p["sens"],
                    f"{_argent(p['montant'])} a l'entree",
                    f"entree {_prix(p['entree'])}"]
        if p["stop"] is not None:
            morceaux.append(f"stop {_prix(p['stop'])}"
                            + (" (suiveur)" if p["suiveur"] else ""))
        elif p["suiveur"]:
            # eToro dit « stop suiveur » mais cache le prix (sentinelle)
            morceaux.append("stop suiveur")
        if p["profit"] is not None:
            morceaux.append(f"objectif {_prix(p['profit'])}")
        lignes.append(" \u00b7 ".join(morceaux))
    return lignes


def decrire_compte(compte_lu: dict, noms: dict) -> str:
    """Le compte entier en texte, pour le tchat (et les tests)."""
    morceaux = [f"Solde reel : {solde_texte(compte_lu)}"]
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
