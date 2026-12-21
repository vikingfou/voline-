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
        except (OSError, ValueError):
            pass   # premier lancement ou fichier abime : elle repart saine

    def _sauver(self):
        try:
            os.makedirs(os.path.dirname(self.chemin) or ".", exist_ok=True)
            with open(self.chemin, "w", encoding="utf-8") as fichier:
                json.dump({"capital": self.capital,
                           "positions": self.positions,
                           "historique": self.historique[-200:],
                           "recharges": self.recharges},
                          fichier, ensure_ascii=False, indent=2)
        except OSError:
            pass   # jamais fatale : elle continue avec son etat en memoire

    # ---- lecture ------------------------------------------------------------

    def valeur_totale(self, prix=None) -> float:
        """Sa fortune : le cash + la valeur des positions au prix
        actuel (ou au prix d'entree si pas de prix donne)."""
        total = self.capital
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
        return (f"J'ai ferme ma position sur {position['symbole']} : "
                f"je {signe} {_argent(abs(profit))}."), profit

    def fermer_tout(self, prix: float, heure: str = "") -> tuple:
        """Elle sort de toutes ses positions (une par une)."""
        profit_total = 0.0
        confirmations = []
        while self.positions:
            confirmation, profit = self.fermer(0, prix, heure)
            if confirmation is None:
                break
            confirmations.append(confirmation)
            profit_total += profit or 0.0
        if not confirmations:
            return None, 0.0
        return (" ".join(confirmations), profit_total)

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
        gagnes = sum(t["profit"] for t in self.historique)
        lignes.append(f"- trades fermes : {len(self.historique)}, "
                      f"resultat cumule {fr(gagnes, '+.2f')} euros.")
        if self.recharges:
            total_recharges = sum(self.recharges)
            lignes.append(f"- vif t'a redonne {fr(total_recharges)} euros "
                          "au total pour continuer.")
        return "\n".join(lignes)
