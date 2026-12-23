"""Le portefeuille virtuel de VOLINE.

Son capital a elle : 1 000 euros en papier, decides par vif. Elle
ouvre des positions avec SON argent, les suit, les ferme, et vit ses
profits et ses pertes. La regle d'or, gravee : jamais d'argent reel,
jamais le compte eToro de vif. Tout vit dans data/portefeuille.json ;
les prix viennent du meme moteur que le graphique (eToro), en lecture
seule.

Fonctions pures au-dessus (traduire_ordre_trade), classe en dessous,
persistence JSON silencieuse : un fichier abime ne doit jamais empecher
VOLINE de demarrer.
"""

import json
import os

CAPITAL_INITIAL = 1000.0
# Frais simules a chaque aller-retour (spread + commission eToro
# approximes) : elle apprend a trader avec des conditions reelles.
FRAIS = 0.002
# Sa maniere de gerer le risque (decide par vif : elle module toute
# seule, mais JAMAIS plus de la moitie de sa fortune en une position).
PLAFOND_POSITION = 0.5
MONTANT_MIN = 10.0
# La regle 50/30/20 de vif : a chaque GAIN ferme, la moitie reste dans
# sa caisse de trading (reinvestissable), 30 % vont dans sa poche ETF
# (attendre le bon moment pour placer) et 20 % dans sa poche carte
# (de l'argent depensable, HORS de portee des trades). Les pertes ne
# touchent jamais les poches.
REPARTITION = {"trading": 0.5, "etf": 0.3, "carte": 0.2}


def repartir_gain(gain: float, repartition=None) -> dict:
    """Decoupe un gain ferme selon la regle 50/30/20 et rend les
    montants par poche ({"trading", "etf", "carte"}). Un gain nul
    ou negatif ne se decoupe pas : tout est nul."""
    repartition = repartition or REPARTITION
    if gain is None or gain <= 0:
        return {poche: 0.0 for poche in ("trading", "etf", "carte")}
    return {poche: round(gain * part, 2)
            for poche, part in repartition.items()}


def plafond_montant(valeur_totale: float) -> float:
    """Le plus gros montant qu'elle peut engager dans UNE position."""
    return valeur_totale * PLAFOND_POSITION


def _argent(valeur: float) -> str:
    """Un montant lisible a la francaise : 1 000,00 EUR."""
    return f"{valeur:,.2f}".replace(",", " ").replace(".", ",") + " \u20ac"


def _pourcent(valeur: float) -> str:
    return f"{valeur * 100:+.2f}".replace(".", ",") + " %"


def traduire_ordre_trade(texte: str):
    """Un ordre de trade en francais (« achete 200 euros »,
    « ferme ta position », « vends tout »), vient-il de vif OU de
    VOLINE elle-meme. Rend {"action": "ouvrir"/"fermer", "montant":
    ...} ou None si la phrase n'en est pas une.

    Garde-fou : une OUVERTURE sans montant explicite n'est PAS un
    ordre (« j'aimerais acheter une maison » doit rester de la
    conversation). Seule une fermeture est assez sans ambigue pour
    se passer de chiffre (« ferme ta position », « vends tout »)."""
    if not texte:
        return None
    p = texte.lower().replace("\u2019", "'").strip()
    import re
    m = re.search(
        r"(\d+(?:[.,]\d+)?)\s*(?:\u20ac|eur\b|euros?\b)", p)
    montant = float(m.group(1).replace(",", ".")) if m else None

    if re.search(r"\b(ach[eèè]t(?:e[sr]?|er)|ouvre[r]?|prends?|prendre)\b", p):
        if montant is None:
            return None
        return {"action": "ouvrir", "montant": montant}
    if re.search(r"\b(vend[sre]?|vendre|ferme[r]?|solde[r]?|sors?|sortir|"
                 r"coupe[r]?|cloture[r]?)\b", p):
        return {"action": "fermer", "montant": montant}
    return None


class Portefeuille:
    """Son argent de papier : le cash, les positions ouvertes, et
    l'histoire de ses trades fermes."""

    def __init__(self, chemin: str, capital_initial: float = CAPITAL_INITIAL):
        self.chemin = chemin
        self.capital_initial = capital_initial
        self.capital = capital_initial     # le cash libre
        self.positions = []                # les positions ouvertes
        self.historique = []               # les trades fermes
        self.recharges = []                # les coups de pouce de vif
        self.poches = {"etf": 0.0, "carte": 0.0}   # la regle 50/30/20
        self._charger()

    # ---- persistence -------------------------------------------------------

    def _charger(self):
        try:
            with open(self.chemin, encoding="utf-8") as fichier:
                etat = json.load(fichier)
            self.capital = float(etat.get("capital", self.capital_initial))
            self.positions = list(etat.get("positions", []))
            self.historique = list(etat.get("historique", []))
            self.recharges = list(etat.get("recharges", []))
            poches = etat.get("poches") or {}
            self.poches = {"etf": float(poches.get("etf", 0.0)),
                           "carte": float(poches.get("carte", 0.0))}
        except (OSError, ValueError):
            pass   # premier lancement ou fichier abime : elle repart saine

    def _sauver(self):
        try:
            os.makedirs(os.path.dirname(self.chemin) or ".", exist_ok=True)
            with open(self.chemin, "w", encoding="utf-8") as fichier:
                json.dump({"capital": self.capital,
                           "positions": self.positions,
                           "historique": self.historique[-200:],
                           "recharges": self.recharges,
                           "poches": self.poches},
                          fichier, ensure_ascii=False, indent=2)
        except OSError:
            pass   # jamais fatale : elle continue avec son etat en memoire

    # ---- lecture ------------------------------------------------------------

    def valeur_totale(self, prix=None) -> float:
        """Sa fortune : le cash + la valeur des positions au prix
        actuel (ou au prix d'entree si pas de prix donne)."""
        total = self.capital + self.poches.get("etf", 0.0) \
            + self.poches.get("carte", 0.0)
        for position in self.positions:
            prix_actuel = prix if prix else position["prix_entree"]
            total += position["quantite"] * prix_actuel
        return total

    def profit_flottant(self, prix=None) -> float:
        """Le profit/perte latente de ses positions ouvertes."""
        return self.valeur_totale(prix) - self.valeur_totale(None) \
            if prix else 0.0

    # ---- actions ------------------------------------------------------------

    def ouvrir(self, symbole: str, montant: float, prix: float,
               heure: str = "") -> tuple:
        """Elle engage une part de son cash dans une position (achat
        seul : elle vend plus tard, comme vif au debut). Rend
        (confirmation, None) ou (None, raison du refus)."""
        if prix is None or prix <= 0:
            return None, "Je ne connais pas le prix, j'attendrais."
        fortune = self.valeur_totale(prix)
        montant = min(max(montant, 0.0), plafond_montant(fortune),
                      self.capital)
        if montant < MONTANT_MIN:
            return None, ("Je n'ai pas assez de cash libre pour ouvrir, "
                          "je garde mes positions.")
        frais = montant * FRAIS
        quantite = (montant - frais) / prix
        self.capital -= montant
        self.positions.append({
            "symbole": symbole, "montant": montant,
            "prix_entree": prix, "quantite": quantite, "heure": heure})
        self._sauver()
        return (f"J'ai investi {_argent(montant)} sur {symbole} "
                f"a {prix:g} ({quantite:.6g} unites)."), None

    def fermer(self, index: int, prix: float, heure: str = "") -> tuple:
        """Elle ferme la position numero index. Rend (confirmation,
        profit) ou (None, raison du refus)."""
        if not 0 <= index < len(self.positions):
            return None, "aucune position a cet endroit"
        position = self.positions.pop(index)
        if prix is None or prix <= 0:
            prix = position["prix_entree"]
        valeur = position["quantite"] * prix
        frais = valeur * FRAIS
        net = valeur - frais
        profit = net - position["montant"]
        self.capital += net
        # La regle 50/30/20 : les poches ETF et carte se servent dans
        # le cash, seule la part trading reste investissable.
        parts = repartir_gain(profit)
        moisson = parts["etf"] + parts["carte"]
        self.capital -= moisson
        self.poches["etf"] = round(self.poches.get("etf", 0.0)
                                   + parts["etf"], 2)
        self.poches["carte"] = round(self.poches.get("carte", 0.0)
                                     + parts["carte"], 2)
        self.historique.append({
            "symbole": position["symbole"],
            "montant": position["montant"],
            "prix_entree": position["prix_entree"],
            "prix_sortie": prix,
            "profit": profit,
            "heure_entree": position.get("heure", ""),
            "heure_sortie": heure})
        self._sauver()
        signe = "gagne" if profit >= 0 else "perds"
        message = (f"J'ai ferme ma position sur {position['symbole']} : "
                   f"je {signe} {_argent(abs(profit))}.")
        if parts["etf"] or parts["carte"]:
            message += (f" Je mets {_argent(parts['etf'])} de cote pour "
                        f"mon ETF et {_argent(parts['carte'])} sur ma "
                        "poche carte.")
        return message, profit

    def fermer_tout(self, prix: float, heure: str = "") -> tuple:
        """Elle sort de toutes ses positions de trading (une par
        une). Ses positions ETF, c'est son epargne longue : elles
        survivent a un « vends tout », seule une fermeture explicite
        (position par position) peut y toucher."""
        profit_total = 0.0
        confirmations = []
        while any(not p.get("etf") for p in self.positions):
            index = next(i for i, p in enumerate(self.positions)
                         if not p.get("etf"))
            confirmation, profit = self.fermer(index, prix, heure)
            if confirmation is None:
                break
            confirmations.append(confirmation)
            profit_total += profit or 0.0
        if not confirmations:
            return None, 0.0
        if any(p.get("etf") for p in self.positions):
            confirmations.append("(je garde mon ETF, c'est mon epargne "
                                 "longue)")
        return (" ".join(confirmations), profit_total)

    def investir_etf(self, symbole: str, prix: float,
                     heure: str = "") -> tuple:
        """Elle place sa poche ETF dans un ETF choisi par vif : le
        montant est TOUTE la poche (si elle depasse le minimum). Ce
        n'est pas un trade de speculation : c'est son epargne longue.
        Rend (confirmation, None) ou (None, raison du refus)."""
        montant = round(self.poches.get("etf", 0.0), 2)
        if montant < MONTANT_MIN:
            return None, ("Sa poche ETF est encore vide (ou trop petite) : "
                          "elle se remplit a chaque gain ferme.")
        if prix is None or prix <= 0:
            return None, "Je ne connais pas le prix de cet ETF, j'attendrais."
        frais = montant * FRAIS
        quantite = (montant - frais) / prix
        self.poches["etf"] = 0.0
        self.positions.append({
            "symbole": symbole, "montant": montant,
            "prix_entree": prix, "quantite": quantite, "heure": heure,
            "etf": True})
        self._sauver()
        return (f"J'ai place {_argent(montant)} de ma poche ETF dans "
                f"{symbole} a {prix:g}. C'est mon epargne longue, "
                "je n'y touche plus."), None

    def depenser_carte(self, montant: float, libelle: str = "") -> tuple:
        """Elle depense sa poche carte (simule la carte eToro de vif :)
        l'argent sort du portefeuille, il est VRAIMENT parti. Rend
        (message, reste) ou (None, raison du refus)."""
        montant = round(float(montant or 0.0), 2)
        if montant <= 0:
            return None, "il faut un montant a depenser"
        if montant > self.poches.get("carte", 0.0) + 0.005:
            return None, (f"Sa poche carte ne contient que "
                          f"{_argent(self.poches.get('carte', 0.0))}.")
        self.poches["carte"] = round(self.poches["carte"] - montant, 2)
        self._sauver()
        detail = f" pour {libelle}" if libelle else ""
        return (f"Elle a depense {_argent(montant)}{detail} avec sa carte "
                f": il lui reste {_argent(self.poches['carte'])} dessus."), \
            self.poches["carte"]

    def recapitaliser(self) -> tuple:
        """vif lui redonne de l'argent : on complete jusqu'a son
        capital de depart (1 000 euros). Rend (montant recu, message)
        ou (0.0, raison du refus). Ce n'est PAS un gain : c'est vif
        qui recharge la machine, comme on rechargerait une cagnotte."""
        if self.valeur_totale() >= self.capital_initial:
            return 0.0, ("Sa fortune est encore au-dessus de ses "
                         "1 000 euros : pas besoin de la recharger.")
        manque = self.capital_initial - self.valeur_totale()
        manque = round(manque, 2)
        self.capital += manque
        self.recharges.append(manque)
        self._sauver()
        return manque, (f"vif lui a redonne {_argent(manque)} : "
                        f"sa fortune reprend {self.capital_initial:g} "
                        "euros de carburant.")

    # ---- ce qu'elle raconte --------------------------------------------------

    def en_resume(self, prix=None) -> str:
        """L'etat de son argent, en texte court : c'est ce que VOLINE
        lit a chaque message pour savoir ce qu'elle possede."""
        def fr(valeur: float, modele: str = ".2f") -> str:
            return format(valeur, modele).replace(".", ",")

        fortune = self.valeur_totale(prix)
        lignes = ["[Ton portefeuille a toi :] fortune "
                  f"{fr(fortune)} euros "
                  f"(cash {fr(self.capital)})."]
        if self.positions:
            for position in self.positions:
                actuel = prix if prix else position["prix_entree"]
                variation = (actuel - position["prix_entree"]) \
                    / position["prix_entree"]
                lignes.append(
                    f"- {position['symbole']} : "
                    f"{fr(position['montant'])} euros investis a "
                    f"{fr(position['prix_entree'], 'g')}, maintenant "
                    f"{fr(variation * 100, '+.1f')} %.")
        else:
            lignes.append("- aucune position ouverte.")
        if self.poches.get("etf") or self.poches.get("carte"):
            lignes.append(f"- ta regle 50/30/20 m'a donne une poche ETF de "
                          f"{fr(self.poches.get('etf', 0.0))} euros (a "
                          "placer quand tu me dis ou) et une poche carte de "
                          f"{fr(self.poches.get('carte', 0.0))} euros (hors "
                          "de portee de mes trades).")
        gagnes = sum(t["profit"] for t in self.historique)
        lignes.append(f"- trades fermes : {len(self.historique)}, "
                      f"resultat cumule {fr(gagnes, '+.2f')} euros.")
        if self.recharges:
            total_recharges = sum(self.recharges)
            lignes.append(f"- vif t'a redonne {fr(total_recharges)} euros "
                          "au total pour continuer.")
        return "\n".join(lignes)
