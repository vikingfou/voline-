"""Les indicateurs calcules maison, a partir des bougies de VOLINE.

Un indicateur ne s'importe pas : il se calcule. La cle API apporte
les ingredients (les prix), ici on fait la cuisine. Fonctions pures :
des bougies en entree, un nombre en sortie, testables hors ligne.

  - RSI (14)  : la force des acheteurs contre les vendeurs, 0 a 100.
                Au-dessus de 70 = surachat, en dessous de 30 = survente.
                Lissage de Wilder, comme dans les livres.
  - MM (20)   : la moyenne des 20 dernieres fermetures, la ligne de
                tendance lisse. Prix au-dessus = souffle haussier.
"""

PERIODE_RSI = 14
PERIODE_MM = 20


def fermetures(bougies: list) -> list:
    """Les prix de fermeture, dans l'ordre, sans bougie trouee."""
    return [b["fermeture"] for b in bougies
            if b.get("fermeture") is not None]


def moyenne_mobile(bougies: list, periode: int = PERIODE_MM):
    """La moyenne des « periode » dernieres fermetures. None s'il n'y
    a pas encore assez de bougies."""
    f = fermetures(bougies)
    if len(f) < periode:
        return None
    return sum(f[-periode:]) / periode


def rsi(bougies: list, periode: int = PERIODE_RSI):
    """Le RSI de Wilder, entre 0 et 100. None s'il n'y a pas encore
    assez de bougies (il faut au moins periode + 1 fermetures)."""
    f = fermetures(bougies)
    if len(f) < periode + 1:
        return None
    gains, pertes = [], []
    for i in range(1, len(f)):
        difference = f[i] - f[i - 1]
        gains.append(max(difference, 0.0))
        pertes.append(max(-difference, 0.0))
    gain_moyen = sum(gains[:periode]) / periode
    perte_moyenne = sum(pertes[:periode]) / periode
    # Le lissage de Wilder : chaque nouvelle bougie pese 1/periode,
    # l'historique retenu pese le reste.
    for i in range(periode, len(gains)):
        gain_moyen = (gain_moyen * (periode - 1) + gains[i]) / periode
        perte_moyenne = (perte_moyenne * (periode - 1) + pertes[i]) / periode
    if gain_moyen == 0 and perte_moyenne == 0:
        return 50.0          # marche fige : ni force d'un cote ni l'autre
    if perte_moyenne == 0:
        return 100.0         # que des hausses
    return 100.0 - 100.0 / (1.0 + gain_moyen / perte_moyenne)


def zone_rsi(valeur: float) -> str:
    """Le mot qui va avec le chiffre, pour la vue de VOLINE."""
    if valeur >= 70:
        return "surachat (au-dessus de 70)"
    if valeur <= 30:
        return "survente (en dessous de 30)"
    return "zone neutre (entre 30 et 70)"
