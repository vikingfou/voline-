"""LES INDICATEURS PERSO DE VIF — son fichier a lui.

C'est ICI que vif cree ses propres indicateurs, ceux qui n'existent
ni chez eToro ni dans indicateurs.py. Chaque indicateur est une
fonction toute simple, et pour en ajouter un il suffit de copier un
exemple, de changer le calcul, et de lui donner un nom a lui.

LA REGLE (la meme partout) : un indicateur CALCULE et AFFICHE, il ne
trade JAMAIS tout seul. Il regarde des bougies, il raconte un nombre
ou un signal, et c'est vif (ou VOLINE qu'il solicite) qui decide.

LA RECETTE d'un indicateur (comme dans indicateurs.py) :
  - il prend `bougies` : une liste de bougies, chaque bougie est un
    dictionnaire avec "ouverture", "plus_haut", "plus_bas",
    "fermeture", "volume" ;
  - il renvoie une liste de MEME LONGUEUR que `bougies` : une valeur
    par bougie, et None quand il n'a pas encore assez d'historique
    (les trous sont normaux, le graphique les saute) ;
  - il ne leve JAMAIS d'exception sur des donnees etranges : une
    bougie bizarre vaut None, pas un plantage.

Les trois exemples ci-dessous marchent tels quels et servent de
modeles : impulsion (un accelerateur), croisement (un signal
achat/vente comme un stochastique), force (qui pese les hausses
contre les baisses). Copie, modifie, renomme — c'est ta maison.
"""

# Petite fabrique shared : la liste des fermetures d'une serie de
# bougies, en ignorant poliment les bougies incompletes.


def _fermetures(bougies):
    valeurs = []
    for bougie in bougies:
        try:
            valeurs.append(float(bougie["fermeture"]))
        except (KeyError, TypeError, ValueError):
            valeurs.append(None)
    return valeurs


def impulsion(bougies, periode=5):
    """EXEMPLE 1 — l'accelerateur.

    De combien de pour cent le prix a bouge sur les `periode` dernieres
    bougies. Positif = ca monte et ca accelere, negatif = ca freine.
    Un stochastique alternative, mais lisible d'un coup d'oeil :
      +2,0 % sur 5 bougies = forte poussee haussiere.
    """
    fermetures = _fermetures(bougies)
    serie = [None] * len(fermetures)
    for i in range(len(fermetures)):
        if i < periode:
            continue   # pas encore assez d'historique
        avant = fermetures[i - periode]
        present = fermetures[i]
        if not avant or not present:
            continue   # trou dans les donnees : None, pas de plantage
        serie[i] = (present - avant) / avant * 100.0
    return serie


def croisement(bougies, courte=5, longue=20):
    """EXEMPLE 2 — le signal, comme un stochastique qui croise.

    Deux moyennes mobiles : une rapide et une lente. Quand la rapide
    PASSE AU-DESSUS de la lente, +1 (signal achat) ; quand elle passe
    au-DESSOUS, -1 (signal vente) ; entre les deux croisements, 0.
    C'est le meme esprit que le stochastique %K/%D de eToro, mais avec
    TES reglages et TES regles.
    """
    fermetures = _fermetures(bougies)
    moyenne_courte = _glissante(fermetures, courte)
    moyenne_longue = _glissante(fermetures, longue)
    serie = [0] * len(fermetures)
    precedent = 0
    for i in range(len(fermetures)):
        ici, labas = moyenne_courte[i], moyenne_longue[i]
        if ici is None or labas is None:
            serie[i] = None
            continue
        if precedent == 0:
            serie[i] = 0
        elif precedent <= 0 and ici > labas:
            serie[i] = 1    # la rapide vient de passer au-dessus
        elif precedent >= 0 and ici < labas:
            serie[i] = -1   # la rapide vient de passer au-dessous
        else:
            serie[i] = 0
        precedent = ici - labas
    return serie


def force(bougies, periode=14):
    """EXEMPLE 3 — la balance haussiers/baissiers.

    Sur les `periode` dernieres bougies : la somme des variations des
    bougies qui montent, divisee par celle de celles qui baissent.
    Resultat entre 0 et 100 : au-dessus de 70 les hausses dominent
    (comme une zone de surachat), sous 30 ce sont les baisses.
    """
    fermetures = _fermetures(bougies)
    serie = [None] * len(fermetures)
    for i in range(len(fermetures)):
        if i < periode:
            continue
        hausses, baisses = 0.0, 0.0
        for j in range(i - periode + 1, i + 1):
            avant, present = fermetures[j - 1], fermetures[j]
            if not avant or not present:
                continue
            mouvement = present - avant
            if mouvement > 0:
                hausses += mouvement
            else:
                baisses -= mouvement   # on rend la baisse positive
        if hausses + baisses == 0:
            serie[i] = 50.0   #equilibre parfait : personne ne pousse
        else:
            serie[i] = hausses / (hausses + baisses) * 100.0
    return serie


def _glissante(valeurs, fenetre):
    """Moyenne mobile simple sur `fenetre` points (None tant qu'il n'y
    a pas assez d'historique) — le meme moteur que indicateurs.py."""
    serie = [None] * len(valeurs)
    for i in range(len(valeurs)):
        if i + 1 < fenetre:
            continue
        tranche = valeurs[i + 1 - fenetre:i + 1]
        if any(v is None for v in tranche):
            continue
        serie[i] = sum(tranche) / len(tranche)
    return serie
