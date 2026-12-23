"""Les indicateurs calcules maison, a partir des bougies de VOLINE.

Un indicateur ne s'importe pas : il se calcule. La cle API apporte
les ingredients (les prix), ici on fait la cuisine. Fonctions pures :
des bougies en entree, un nombre en sortie, testables hors ligne.

  - RSI (14)  : la force des acheteurs contre les vendeurs, 0 a 100.
                Au-dessus de 70 = surachat, en dessous de 30 = survente.
                Lissage de Wilder, comme dans les livres.
  - MM (20)   : la moyenne des 20 dernieres fermetures, la ligne de
                tendance lisse. Prix au-dessus = souffle haussier.
  - EMA       : la moyenne mobile ponderee par le recent.
  - MACD (12, 26, 9) : EMA rapide - EMA lente, plus sa ligne signal.
  - Bollinger (20, 2) : une moyenne et deux bandes a +-2 ecarts-types.
  - Stochastique (14, 3, 3) : ou se trouve la fermeture dans la
                fenetre, 0 (tout en bas) a 100 (tout en haut), %K
                lisse puis %D lisse, comme chez eToro.
  - Volume    : les quantites echangees (0 chez eToro pour les indices).

Les series dessinees (MACD, Bollinger...) rendent une liste de la
MEME longueur que les bougies, avec None aux endroits ou il n'y a
pas encore assez d'historique : le peintre saute les trous.

Les reglages (REGLAGES_DEFAUTS) disent quels indicateurs sont actifs
sur le graphique et avec quels parametres : vif les change avec le
volet de Stella, VOLINE les change avec des ordres en francais
("mets le rsi a 21", traduits par traduire_ordre_indicateur).
"""

import copy

PERIODE_RSI = 14
PERIODE_MM = 20

# Les reglages du volet indicateurs de Stella : un dictionnaire par
# indicateur, avec "actif" et ses parametres. Ne jamais modifier en
# place : partir de reglages_par_defaut().
REGLAGES_DEFAUTS = {
    "mm": {"actif": False, "periode": 20},
    "bollinger": {"actif": False, "periode": 20, "ecarts": 2},
    "volume": {"actif": False},
    "rsi": {"actif": False, "periode": 14},
    "macd": {"actif": False, "rapide": 12, "lente": 26, "signal": 9},
    "stochastique": {"actif": False, "periode": 14,
                     "lissage_k": 3, "lissage_d": 3},
    # Les deux creations maison (inexistantes chez eToro) :
    # l'IVOL, son indice personnel de 0 a 100, et l'oscillateur de
    # retournement, nourri par les marteaux et les pendus.
    "ivol": {"actif": False},
    "reversal": {"actif": False, "periode": 9, "lissage": 3},
    # L'indicateur PERSO de vif : celui qui vit dans son fichier a
    # lui, voline/bourse/voline.py. "type" choisit LA fonction (les
    # trois exemples du fichier, ou n'importe laquelle des siennes) :
    # impulsion, croisement ou force.
    "voline": {"actif": False, "type": "impulsion", "periode": 5,
               "longue": 20},
}

# Les noms de fonctions que le reglage "type" du voline accepte :
# ceux du fichier de vif (voline/bourse/voline.py). Il en ajoutera
# d'autres un jour : il n'aura qu'a allonger cette liste.
TYPES_VOLINE = ("impulsion", "croisement", "force")


# ---- reglages --------------------------------------------------------------

def reglages_par_defaut() -> dict:
    """Une copie neuve des reglages par defaut (jamais l'original)."""
    return copy.deepcopy(REGLAGES_DEFAUTS)


def completer_reglages(lus) -> dict:
    """Fusionne les reglages de config.json avec les defauts : ce qui
    manque prend sa valeur par defaut, l'inconnu est ignore."""
    reglages = reglages_par_defaut()
    if not isinstance(lus, dict):
        return reglages
    for nom, reglage in reglages.items():
        if isinstance(lus.get(nom), dict):
            for cle, valeur in lus[nom].items():
                if cle in reglage:
                    reglage[cle] = valeur
    return reglages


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
    return rsi_de_fermetures(fermetures(bougies), periode)


def zone_rsi(valeur: float) -> str:
    """Le mot qui va avec le chiffre, pour la vue de VOLINE."""
    if valeur >= 70:
        return "surachat (au-dessus de 70)"
    if valeur <= 30:
        return "survente (en dessous de 30)"
    return "zone neutre (entre 30 et 70)"


# ---- series dessinees (listes alignees sur les bougies, None = trou) -------

def serie_ema(valeurs: list, periode: int) -> list:
    """La moyenne mobile exponentielle : la moyenne qui pese plus fort
    le recent. Rend une liste de la meme longueur que « valeurs »,
    avec None tant qu'il n'y a pas periode valeurs (le depart est la
    moyenne simple, comme dans les livres)."""
    if periode < 1 or len(valeurs) < periode:
        return [None] * len(valeurs)
    serie = [None] * (periode - 1)
    ema = sum(valeurs[:periode]) / periode
    serie.append(ema)
    multiplicateur = 2.0 / (periode + 1.0)
    for valeur in valeurs[periode:]:
        ema = (valeur - ema) * multiplicateur + ema
        serie.append(ema)
    return serie


def macd(bougies: list, rapide: int = 12, lente: int = 26,
         signal: int = 9) -> dict:
    """Le MACD : la difference entre deux EMA des fermetures, plus la
    ligne signal (EMA de la difference) et l'histogramme (difference
    des deux). Trous = None quand il n'y a pas encore assez de
    bougies."""
    fermetures_liste = fermetures(bougies)
    # Les EMA se calculent sur la liste SANS trou : on les recalcule
    # alignees en laissant des None partout ou une fermeture manque.
    ema_rapide = [None] * len(fermetures_liste)
    ema_lente = [None] * len(fermetures_liste)
    for i, fermeture in enumerate(fermetures_liste):
        if i < max(rapide, lente) - 1:
            continue
        # Fenetres glissantes : une EMA par point est couteuse, mais
        # 200 bougies restent instantanees, et ca reste simple et pur.
        ema_rapide[i] = _ema_point(fermetures_liste[:i + 1], rapide)
        ema_lente[i] = _ema_point(fermetures_liste[:i + 1], lente)
    ligne = [None if (r is None or l is None) else r - l
             for r, l in zip(ema_rapide, ema_lente)]
    # La ligne signal : EMA des points CONNUS de la ligne.
    connus = [v for v in ligne if v is not None]
    serie_signal = serie_ema(connus, signal)
    signal_aligne = [None] * len(ligne)
    j = 0
    for i, valeur in enumerate(ligne):
        if valeur is not None:
            signal_aligne[i] = serie_signal[j]
            j += 1
    histogramme = [None if (l is None or s is None) else l - s
                   for l, s in zip(ligne, signal_aligne)]
    return {"ligne": ligne, "signal": signal_aligne,
            "histogramme": histogramme}


def _ema_point(valeurs: list, periode: int):
    """Le DERNIER point d'une EMA sur une fenetre de valeurs. None si
    la fenetre est trop courte."""
    if len(valeurs) < periode:
        return None
    return serie_ema(valeurs, periode)[-1]


def bollinger(bougies: list, periode: int = 20, nb_ecarts: int = 2) -> dict:
    """Les bandes de Bollinger : une MM et deux bandes a +- nb_ecarts
    ecarts-types. Trous = None tant qu'il manque des fermetures."""
    fermetures_liste = fermetures(bougies)
    superieure = [None] * len(fermetures_liste)
    moyenne = [None] * len(fermetures_liste)
    inferieure = [None] * len(fermetures_liste)
    for i in range(periode - 1, len(fermetures_liste)):
        fenetre = fermetures_liste[i - periode + 1:i + 1]
        centre = sum(fenetre) / periode
        variance = sum((f - centre) ** 2 for f in fenetre) / periode
        ecart = variance ** 0.5
        moyenne[i] = centre
        superieure[i] = centre + nb_ecarts * ecart
        inferieure[i] = centre - nb_ecarts * ecart
    return {"superieure": superieure, "moyenne": moyenne,
            "inferieure": inferieure}


def stochastique(bougies: list, periode: int = 14,
                 lissage_k: int = 3, lissage_d: int = 3) -> dict:
    """Le stochastique a la 14.3.3 : %K brut dit ou la fermeture se
    trouve entre le plus bas et le plus haut des « periode » dernieres
    bougies (0 = tout en bas, 100 = tout en haut), puis %K est lisse
    sur lissage_k points, et %D est le %K relisse sur lissage_d
    points. Marche fige = 50."""
    k_brut = [None] * len(bougies)
    for i in range(periode - 1, len(bougies)):
        fenetre = bougies[i - periode + 1:i + 1]
        plus_bas = min(b["bas"] for b in fenetre)
        plus_haut = max(b["haut"] for b in fenetre)
        fermeture = fenetre[-1]["fermeture"]
        if plus_haut == plus_bas:
            k_brut[i] = 50.0  # marche fige : au milieu, comme le RSI
        else:
            k_brut[i] = (fermeture - plus_bas) / (plus_haut - plus_bas) * 100.0
    return {"k": _lisser(k_brut, lissage_k),
            "d": _lisser(_lisser(k_brut, lissage_k), lissage_d)}


def _lisser(serie: list, fenetre: int) -> list:
    """La moyenne mobile sur « fenetre » points CONSECUTIFS d'une
    serie a trous (None) : des trous cassent la moyenne, on repart a
    zero. fenetre 1 = la serie ne bouge pas."""
    if fenetre <= 1:
        return list(serie)
    sortie = [None] * len(serie)
    compteur = 0
    somme = 0.0
    for i, valeur in enumerate(serie):
        if valeur is None:
            compteur, somme = 0, 0.0
            continue
        somme += valeur
        compteur += 1
        if compteur == fenetre:
            sortie[i] = somme / fenetre
            somme -= serie[i - fenetre + 1]
            compteur = fenetre - 1
    return sortie


# ---- volume ----------------------------------------------------------------

def volumes(bougies: list) -> list:
    """Les volumes des bougies (0.0 quand la bougie n'en dit rien)."""
    return [float(b.get("volume") or 0.0) for b in bougies]


def volumes_actifs(bougies: list) -> bool:
    """Vrai si au moins une bougie annonce un volume : les indices
    eToro renvoient 0 partout, autant ne pas peindre un panneau vide."""
    return any(v > 0 for v in volumes(bougies))


# ---- le pont vers le peintre et la vue -------------------------------------

def calques(bougies: list, reglages: dict) -> dict:
    """Tout ce que le graphique doit dessiner, calcule une seule fois :
    "superposes" (lignes sur le panneau des prix, liste alignee sur
    les bougies avec None dans les trous) et "panneaux" (sous-panneaux
    empiles en bas : RSI, MACD, Stochastique, Volume)."""
    superposes, panneaux = {}, {}
    reglage = reglages.get("mm") or {}
    if reglage.get("actif"):
        periode = int(reglage.get("periode", PERIODE_MM))
        fermetures_liste = fermetures(bougies)
        superposes["mm"] = _serie_glissante(fermetures_liste, periode,
                                            _moyenne_fenetre)
    reglage = reglages.get("bollinger") or {}
    if reglage.get("actif"):
        bandes = bollinger(bougies, int(reglage.get("periode", 20)),
                           float(reglage.get("ecarts", 2)))
        superposes["bollinger_superieure"] = bandes["superieure"]
        superposes["bollinger_moyenne"] = bandes["moyenne"]
        superposes["bollinger_inferieure"] = bandes["inferieure"]
    reglage = reglages.get("rsi") or {}
    if reglage.get("actif"):
        periode = int(reglage.get("periode", PERIODE_RSI))
        fermetures_liste = fermetures(bougies)
        panneaux["rsi"] = _serie_glissante(fermetures_liste, periode + 1,
                                           lambda f: rsi_de_fermetures(
                                               f, periode))
    reglage = reglages.get("macd") or {}
    if reglage.get("actif"):
        panneaux["macd"] = macd(bougies, int(reglage.get("rapide", 12)),
                                int(reglage.get("lente", 26)),
                                int(reglage.get("signal", 9)))
    reglage = reglages.get("stochastique") or {}
    if reglage.get("actif"):
        panneaux["stochastique"] = stochastique(
            bougies, int(reglage.get("periode", 14)),
            int(reglage.get("lissage_k", reglage.get("lissage", 3))),
            int(reglage.get("lissage_d", 3)))
    reglage = reglages.get("volume") or {}
    if reglage.get("actif") and volumes_actifs(bougies):
        panneaux["volume"] = volumes(bougies)
    reglage = reglages.get("ivol") or {}
    if reglage.get("actif"):
        panneaux["ivol"] = serie_ivol(bougies)
    reglage = reglages.get("reversal") or {}
    if reglage.get("actif"):
        panneaux["reversal"] = oscillateur_chandeliers(
            bougies, int(reglage.get("periode", 9)),
            int(reglage.get("lissage", 3)))
    reglage = reglages.get("voline") or {}
    if reglage.get("actif"):
        panneaux["voline"] = calque_voline(bougies, reglage)
    return {"superposes": superposes, "panneaux": panneaux}


def calque_voline(bougies: list, reglages: dict) -> list:
    """L'indicateur PERSO de vif, pris dans SON fichier
    (voline/bourse/voline.py) et aligne sur les bougies.

    Le reglage "type" nomme la fonction a appeler (impulsion,
    croisement, force...). Une fonction inconnue retombe sur
    impulsion ; une fonction qui plante rend une liste de None, car
    un indicateur qui mord ne doit jamais effacer le graphique."""
    from voline.bourse import voline as perso
    n = len(bougies)
    nom_type = str((reglages or {}).get("type", "impulsion"))
    if nom_type not in TYPES_VOLINE or not callable(getattr(perso,
                                                            nom_type, None)):
        nom_type = "impulsion"
    fonction = getattr(perso, nom_type)
    periode = int((reglages or {}).get("periode", 5))
    try:
        if nom_type == "croisement":
            return fonction(bougies, courte=periode,
                            longue=int((reglages or {}).get("longue", 20)))
        try:
            return fonction(bougies, periode=periode)
        except TypeError:
            return fonction(bougies)   # les siens sans parametre
    except Exception:
        return [None] * n


# ---- les creations maison de VOLINE ----------------------------------------

def score_chandelier(bougie: dict, variation_recente: float) -> float:
    """Le retournement que raconte UNE bougie, note entre -2 et +2.

    Un MARTEAU (longue ombre basse, petit corps en haut) apres une
    baisse : +1. Un PENDU (meme forme) apres une hausse : -1.
    L'etoile filante (longue ombre haute) suit la meme logique inversee.
    Un doji (corps minuscule) : 0, personne ne sait. La variation
    recente (fermeture contre fermeture d'il y a 5 bougies) donne le
    contexte : la meme forme ne veut pas dire la meme chose selon la
    tendance qui l'a precedee."""
    ouverture = float(bougie.get("ouverture") or 0.0)
    fermeture = float(bougie.get("fermeture") or 0.0)
    haut = float(bougie.get("haut") or 0.0)
    bas = float(bougie.get("bas") or 0.0)
    corps = abs(fermeture - ouverture)
    amplitude = haut - bas
    if amplitude <= 0:
        return 0.0
    ombre_basse = min(ouverture, fermeture) - bas
    ombre_haute = haut - max(ouverture, fermeture)
    baisse = variation_recente <= -0.01
    hausse = variation_recente >= 0.01

    # Doji : indecision. Seuil volontairement bas (5 %) pour ne pas
    # avaler les vrais marteaux, dont le corps est souvent petit.
    if corps <= 0.05 * amplitude:
        return 0.0
    if ombre_basse >= 2.0 * corps and ombre_haute <= corps:
        if baisse:
            return 1.0        # marteau apres une baisse : rebond possible
        if hausse:
            return -1.0       # pendu apres une hausse : prudence
    if ombre_haute >= 2.0 * corps and ombre_basse <= corps:
        if hausse:
            return -1.0       # etoile filante apres une hausse
        if baisse:
            return 1.0        # marteau inverse apres une baisse
    return 0.0


def oscillateur_chandeliers(bougies: list, periode: int = 9,
                            lissage: int = 3) -> dict:
    """L'oscillateur de retournement, fait maison : un stochastique,
    mais nourri par les CHANDELIERS de retournement au lieu du prix.

    Chaque bougie est notee entre -2 et +2 (marteau, pendu, etoile
    filante, doji) ; la moyenne glissante de ces notes, amplifiee,
    donne %K entre -100 et +100 ; %D est %K lisse. Les CROISEMENTS
    se lisent comme un stochastique : %K qui passe au-dessus de %D
    en terrain negatif = les marteaux gagnent du terrain ; l'inverse,
    ce sont les pendus qui reprennent la main."""
    notes = []
    fermetures_liste = fermetures(bougies)
    for i, bougie in enumerate(bougies):
        if i < 5 or not fermetures_liste[i - 5]:
            notes.append(None)
            continue
        variation = (fermetures_liste[i] - fermetures_liste[i - 5]) \
            / fermetures_liste[i - 5]
        notes.append(score_chandelier(bougie, variation))
    k = _serie_glissante(notes, periode,
                         lambda f: None if any(x is None for x in f)
                         else (sum(f) / len(f)) * 50.0)
    d = _lisser(k, lissage)
    return {"k": k, "d": d}


def ivol(bougies: list) -> float:
    """L'Indice VOLINE : SON chiffre a elle, de 0 a 100, la reponse
    condensee a une seule question — est-ce le moment d'entrer ?

    50 = neutre. En dessous de 30 : terrain d'achat. Au-dessus de 70 :
    terrain de sortie. Il assemble quatre voix avec des poids doigts
    : la tendance (prix contre MM20, poids 30), le momentum (MACD
    contre son signal, poids 25), la temperature (RSI, poids 25) et
    la position dans les Bollinger (poids 20)."""
    if len(bougies) < 2:
        return None
    prix = bougies[-1].get("fermeture")
    if not prix:
        return None
    score = 0.0
    mm = moyenne_mobile(bougies, 20)
    if mm:
        score += 30.0 if prix > mm else -30.0
    macd_dernier = macd(bougies, 12, 26, 9)
    ligne = _dernier_valeur(macd_dernier["ligne"])
    signal = _dernier_valeur(macd_dernier["signal"])
    if ligne is not None and signal is not None:
        score += 25.0 if ligne > signal else -25.0
    valeur_rsi = rsi(bougies, 14)
    if valeur_rsi is not None:
        score += max(-25.0, min(25.0, (valeur_rsi - 50.0) * 0.5))
    bandes = bollinger(bougies, 20, 2)
    haute = _dernier_valeur(bandes["superieure"])
    basse = _dernier_valeur(bandes["inferieure"])
    if haute is not None and basse is not None and haute > basse:
        position = (prix - basse) / (haute - basse)
        score += max(-20.0, min(20.0, (position - 0.5) * 40.0))
    return max(0.0, min(100.0, 50.0 + score))


def serie_ivol(bougies: list) -> list:
    """L'IVOL a chaque instant, aligne sur les bougies (None tant qu'il
    n'y a pas assez d'historique pour que les quatre voix parlent).

    Les composantes sont calculees UNE fois sur toute la liste (elles
    sont causales : la valeur a l'index i ne depend que des bougies
    passees, donc c'est exactement le meme chiffre qu'en recalculant
    sur chaque tranche — mais en une fraction de seconde au lieu de
    plusieurs secondes, ce qui compte a chaque rafraichissement du
    graphique)."""
    n = len(bougies)
    if n < 2:
        return [None] * n
    fermetures_liste = fermetures(bougies)
    mm = _serie_glissante(fermetures_liste, 20, _moyenne_fenetre)
    m = macd(bougies, 12, 26, 9)
    rsis = _serie_glissante(fermetures_liste, 15,
                            lambda w: rsi_de_fermetures(w, 14))
    bandes = bollinger(bougies, 20, 2)
    serie = []
    for i in range(n):
        if i + 1 < 26:   # la MACD lente exige 26 bougies
            serie.append(None)
            continue
        serie.append(_ivol_de(
            fermetures_liste[i], mm[i], m["ligne"][i], m["signal"][i],
            rsis[i], bandes["superieure"][i], bandes["inferieure"][i]))
    return serie


def _ivol_de(prix, mm, ligne, signal, valeur_rsi, haute, basse) -> float:
    """L'assemblage des quatre voix en un chiffre de 0 a 100."""
    score = 0.0
    if mm:
        score += 30.0 if prix > mm else -30.0
    if ligne is not None and signal is not None:
        score += 25.0 if ligne > signal else -25.0
    if valeur_rsi is not None:
        score += max(-25.0, min(25.0, (valeur_rsi - 50.0) * 0.5))
    if haute is not None and basse is not None and haute > basse:
        position = (prix - basse) / (haute - basse)
        score += max(-20.0, min(20.0, (position - 0.5) * 40.0))
    return max(0.0, min(100.0, 50.0 + score))


def _dernier_valeur(serie: list):
    """Le dernier point non-None d'une serie (None sinon)."""
    for valeur in reversed(serie or []):
        if valeur is not None:
            return valeur
    return None


def _serie_glissante(valeurs: list, fenetre: int, calcul) -> list:
    """Applique « calcul » sur chaque fenetre glissante de « fenetre »
    valeurs. Trous = None tant que la fenetre n'est pas pleine."""
    serie = [None] * len(valeurs)
    for i in range(fenetre - 1, len(valeurs)):
        serie[i] = calcul(valeurs[i - fenetre + 1:i + 1])
    return serie


def _moyenne_fenetre(valeurs: list) -> float:
    return sum(valeurs) / len(valeurs)


def rsi_de_fermetures(fermetures_liste: list, periode: int = PERIODE_RSI):
    """Le RSI sur une liste de fermetures toute prete (utilise par les
    series glissantes, et par rsi() pour les bougies)."""
    if len(fermetures_liste) < periode + 1:
        return None
    gains, pertes = [], []
    for i in range(1, len(fermetures_liste)):
        difference = fermetures_liste[i] - fermetures_liste[i - 1]
        gains.append(max(difference, 0.0))
        pertes.append(max(-difference, 0.0))
    gain_moyen = sum(gains[:periode]) / periode
    perte_moyenne = sum(pertes[:periode]) / periode
    for i in range(periode, len(gains)):
        gain_moyen = (gain_moyen * (periode - 1) + gains[i]) / periode
        perte_moyenne = (perte_moyenne * (periode - 1) + pertes[i]) / periode
    if gain_moyen == 0 and perte_moyenne == 0:
        return 50.0
    if perte_moyenne == 0:
        return 100.0
    return 100.0 - 100.0 / (1.0 + gain_moyen / perte_moyenne)


# ---- les ordres de reglage (vif ET voline) ---------------------------------

VERBES_REGLER = {"met", "mets", "mettre", "passe", "passer", "regle",
                 "regler", "regle", "fixe", "fixer", "metsmets"}
VERBES_ACTIVER = {"active", "activer", "allume", "allumer", "affiche",
                  "afficher", "ajoute", "ajouter"}
VERBES_DESACTIVER = {"desactive", "desactiver", "eteins", "eteindre",
                     "retire", "retirer", "enleve", "enlever", "cache",
                     "cacher", "supprime", "supprimer"}

NOMS_INDICATEURS = {
    "mm": "mm", "moyenne": "mm", "moyenne-mobile": "mm", "ma": "mm",
    "bollinger": "bollinger", "bandes": "bollinger", "bande": "bollinger",
    "volume": "volume", "volumes": "volume",
    "rsi": "rsi",
    "macd": "macd",
    "stochastique": "stochastique", "stoch": "stochastique",
    "stochastiques": "stochastique",
    "ivol": "ivol", "indice voline": "ivol", "indice": "ivol",
    "reversal": "reversal", "retournement": "reversal",
    "oscillateur": "reversal", "chandeliers": "reversal",
    "marteau": "reversal",
    # L'indicateur perso de vif : on peut l'appeler par son fichier,
    # ou par le nom de l'une de ses fonctions.
    "voline": "voline", "perso": "voline", "impulsion": "voline",
    "croisement": "voline", "force": "voline",
    "accelerateur": "voline",
}

# Le nom du parametre par defaut quand vif donne juste un nombre
# (absent pour le volume et l'IVOL, qui n'ont aucun parametre).
PARAMETRE_DEFAUT = {"mm": "periode", "bollinger": "periode",
                    "rsi": "periode", "macd": "rapide",
                    "stochastique": "periode", "volume": None,
                    "reversal": "periode", "ivol": None,
                    "voline": "periode"}

PARAMETRES_PAR_INDICATEUR = {
    "mm": {"periode"},
    "bollinger": {"periode", "ecarts", "ecart", "ecarts-types"},
    "rsi": {"periode"},
    "macd": {"rapide", "lente", "signal"},
    "stochastique": {"periode", "lissage", "lissage_k", "lissage_d"},
    "volume": set(),
    "voline": {"periode", "longue"},
}

# Les noms dont le parametre par defaut a un autre nom parlant : chez
# bollinger, « met les bandes a 3 » parle des ECARTS (les bandes), pas
# de la periode.
NOMBRE_SPECIFIQUE = {"bollinger": "ecarts"}


def traduire_ordre_indicateur(texte: str):
    """Lit une phrase de reglage et rend ce qu'il faut faire, par
    exemple {"nom": "rsi", "parametre": "periode", "valeur": 21,
    "activer": True}, ou {"nom": "macd", "parametre": "actif",
    "valeur": False}, ou None si la phrase n'en est pas une.

    Compris : « met le rsi a 21 », « passe la mm a 50 », « met le macd
    lente a 30 », « active le volume », « desactive les bandes de
    bollinger », « met les bandes de bollinger a 25 ».
    """
    mots = [mot.strip(",.?!:;'«»").lower() for mot in (texte or "").split()]
    mots = [mot for mot in mots if mot]
    # L'apostrophe du milieu (« l'impulsion », « l'rsi ») : on eclate
    # les mots pour retrouver l'indicateur cache dedans.
    eclatees = []
    for mot in mots:
        eclatees.extend(mot.split("'"))
    mots = [mot for mot in eclatees if mot]
    if not mots:
        return None

    verbe = None
    for mot in mots:
        if mot in VERBES_ACTIVER:
            verbe = ("activer", True)
            break
        if mot in VERBES_DESACTIVER:
            verbe = ("activer", False)
            break
        if mot in VERBES_REGLER:
            verbe = ("regler", None)
            break
    if verbe is None:
        return None

    nom = None
    for mot in mots:
        if mot in NOMS_INDICATEURS:
            nom = NOMS_INDICATEURS[mot]
            break
    if nom is None:
        return None

    # L'indicateur perso de vif : « met l'impulsion a 10 » ou « active
    # la force » disent AUSSI quelle fonction brancher dans son fichier
    # voline.py. Le nom cite l'emporte sur le type actuel.
    type_voulu = None
    if nom == "voline":
        for mot in mots:
            if mot in TYPES_VOLINE:
                type_voulu = mot
                break

    # Un nom de parametre precis (« le macd lente a 30 ») ?
    parametre = None
    for i, mot in enumerate(mots):
        if mot in PARAMETRES_PAR_INDICATEUR.get(nom, set()):
            if nom == "bollinger" and mot in ("ecart", "ecarts-types"):
                mot = "ecarts"
            if nom == "stochastique" and mot == "lissage":
                # « lissage k » ou « lissage d » ? Le vieux nom tout
                # seul rejoint le %K, comme avant.
                suivant = mots[i + 1] if i + 1 < len(mots) else ""
                mot = "lissage_d" if suivant in ("d", "d%", "ligne_d") \
                    else "lissage_k"
            parametre = mot
            break

    # Un nombre ? (accepte « 21 », « 21,5 » et « 21.5 »)
    nombre = None
    for mot in mots:
        if _est_nombre(mot):
            nombre = float(mot.replace(",", "."))
            break

    extra = {"type": type_voulu} if type_voulu else {}
    if verbe[0] == "activer":
        if nombre is not None:
            # « active la mm a 50 » : on fait les deux.
            parametre = parametre or PARAMETRE_DEFAUT[nom]
            return {"nom": nom, "parametre": parametre,
                    "valeur": nombre, "activer": True, **extra}
        return {"nom": nom, "parametre": "actif",
                "valeur": verbe[1], "activer": None, **extra}

    # Verbe « regler » : il faut un nombre ET un parametre existant
    # (le volume n'a rien a regler : on ne repond rien).
    if nombre is None:
        return None
    if parametre is None:
        parametre = NOMBRE_SPECIFIQUE.get(nom, PARAMETRE_DEFAUT[nom])
        if parametre is None:
            return None
    return {"nom": nom, "parametre": parametre, "valeur": nombre,
            "activer": True, **extra}


def _est_nombre(mot: str) -> bool:
    """Vrai si le mot est un nombre du style « 21 », « 21,5 » ou
    « 21.5 » (pas « 1m », pas un mot quelconque)."""
    corps = mot.replace(",", ".")
    if corps.count(".") > 1:
        return False
    parties = corps.split(".")
    return all(partie.isdigit() for partie in parties) \
        and any(partie for partie in parties)
