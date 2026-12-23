"""Le peintre du graphique en chandeliers, fait main avec tkinter.

Pas de matplotlib, pas de dependance : un Canvas et des rectangles.
Deux couches bien separees :

  - des fonctions pures (bornes, position_y, fenetre_visible, zoomer,
    deplacer_fin, calcul_panneaux) : elles calculent, ne touchent pas
    a l'ecran, et se testent hors ligne ;
  - la classe GraphiqueChandeliers(tk.Canvas) qui peint : corps de
    bougie + meche, lignes superposees (MM, Bollinger), sous-panneaux
    empiles (RSI, MACD, Stochastique, Volume), axes, dernier prix.

Le graphique se navigue comme chez eToro : la molette zoome, le
clic-glisser fait defiler dans le temps. On ne peint qu'une FENETRE
de bougies (nb_visibles, fin), le reste de l'historique reste a
gauche et se decouvre en glissant.
"""

try:
    import tkinter as tk
except ImportError:  # environnement sans ecran (tests hors ligne) :
    tk = None        # seuls les calculs purs servent, le peintre dort

# Marges de dessin, en pixels
MARGE_GAUCHE = 10
MARGE_DROITE = 70   # place pour l'axe des prix
MARGE_HAUT = 12
MARGE_BAS = 28      # place pour l'axe du temps

NB_VISIBLES_DEFAUT = 200   # bougies montrees au depart
NB_VISIBLES_MIN = 15       # en dessous, on ne lit plus rien
PAS_ZOOM = 1.15            # la molette agrandit/retr recit d'autant

# Part de la hauteur donnee aux sous-panneaux (RSI, MACD...) quand
# il y en a : le reste va au panneau des prix.
PART_PANNEAUX = 0.35
HAUTEUR_PANNEAU_MIN = 40

# L'ordre d'empilement des sous-panneaux, du haut vers le bas. Les
# trois derniers sont les creations maison de VOLINE ; le tout dernier
# est l'indicateur PERSO de vif, pris dans son fichier voline.py.
ORDRE_PANNEAUX = ("rsi", "macd", "stochastique", "volume",
                  "ivol", "reversal", "voline")

TITRES_PANNEAUX = {"rsi": "RSI", "macd": "MACD",
                   "stochastique": "Stochastique", "volume": "Volume",
                   "ivol": "IVOL (indice Voline)",
                   "reversal": "Retournement (marteaux/pendus)",
                   "voline": "Voline (perso)"}


# ---- calculs purs (testables hors ligne) ---------------------------------

def couleur_bougie(bougie: dict) -> str:
    """Verte si le prix a monte, rouge s'il a baisse."""
    return "vert" if bougie["fermeture"] >= bougie["ouverture"] else "rouge"


def bornes(bougies: list, marge: float = 0.05):
    """Le plus bas et le plus haut a afficher, avec un peu d'air
    au-dessus et en-dessous pour que les bougies ne collent pas aux
    bords. Rend (0, 1) si la liste est vide."""
    if not bougies:
        return 0.0, 1.0
    mini = min(b["bas"] for b in bougies)
    maxi = max(b["haut"] for b in bougies)
    if maxi == mini:  # marche fige : on evite une division par zero
        maxi = mini * 1.01 + 1e-9
    air = (maxi - mini) * marge
    return mini - air, maxi + air


def position_y_zone(valeur: float, mini: float, maxi: float,
                    y_haut: int, y_bas: int) -> int:
    """Ou peindre ce prix entre deux lignes horizontales (y_haut et
    y_bas en pixels, le prix le plus haut etant peint le plus haut)."""
    if maxi <= mini:
        return (y_haut + y_bas) // 2
    part = (valeur - mini) / (maxi - mini)
    return int(y_haut + (y_bas - y_haut) * (1.0 - part))


def position_y(valeur: float, mini: float, maxi: float,
               hauteur: int, marge_haut: int = MARGE_HAUT,
               marge_bas: int = MARGE_BAS) -> int:
    """Ou peindre ce prix sur l'axe vertical (0 etant le haut du
    canevas, on inverse : le prix le plus haut est peint en haut)."""
    return position_y_zone(valeur, mini, maxi, marge_haut,
                           hauteur - marge_bas)


def calcul_pas(zone: int, nb_bougies: int) -> float:
    """L'ecart horizontal, en pixels, entre deux bougies."""
    if nb_bougies <= 0:
        return 0.0
    return zone / nb_bougies


def positions_x(nb_bougies: int, largeur: int) -> list:
    """Le centre horizontal de chaque bougie, regulierement reparti."""
    zone = largeur - MARGE_GAUCHE - MARGE_DROITE
    if nb_bougies == 0:
        return []
    pas = calcul_pas(zone, nb_bougies)
    return [int(MARGE_GAUCHE + pas * (i + 0.5)) for i in range(nb_bougies)]


def dernier_prix(bougies: list):
    """Le prix de la derniere bougie, ou None s'il n'y en a pas."""
    return bougies[-1]["fermeture"] if bougies else None


# ---- la fenetre visible (zoom et pan, comme chez eToro) -------------------

def fenetre_visible(nb_total: int, nb_visibles: int, fin) -> tuple:
    """La tranche de bougies a peindre : (debut, fin) en indices de la
    liste complete, fin etant l'indice EXCLU. fin=None veut dire « la
    derniere bougie ». Tout est ramene dans les bornes : impossible de
    sortir de l'historique par le zoom ou le pan, et la fenetre est
    toujours PLEINE (jamais de tranche vide au milieu du pan)."""
    nb_total = max(0, int(nb_total))
    nb_visibles = max(1, int(nb_visibles))
    if fin is None:
        fin = nb_total
    plancher = min(nb_visibles, nb_total)
    fin = max(plancher, min(int(fin), nb_total))
    debut = max(0, fin - nb_visibles)
    return debut, fin


def zoomer(nb_visibles: int, direction: int, nb_total: int) -> int:
    """La molette : direction +1 (vers le haut) = voir moins de bougies
    (zoom avant), -1 = en voir plus (zoom arriere). Toujours entre
    NB_VISIBLES_MIN et tout l'historique."""
    if direction > 0:
        nouveau = int(nb_visibles / PAS_ZOOM)
    else:
        nouveau = int(nb_visibles * PAS_ZOOM) + 1
    return max(NB_VISIBLES_MIN, min(nouveau, max(1, nb_total)))


def deplacer_fin(fin, nb_visibles: int, pas_pixel: float,
                 delta_pixels: int, nb_total: int):
    """Le clic-glisser : glisser a droite fait defiler vers le PASSE
    (la fenetre recule), glisser a gauche rattrape le present. fin est
    l'indice exclu de la derniere fenetre (None = la derniere bougie) ;
    rend la nouvelle fin."""
    if fin is None:
        fin = nb_total
    if pas_pixel <= 0:
        return fin
    deplacement = int(delta_pixels / pas_pixel)
    return fenetre_visible(nb_total, nb_visibles, fin - deplacement)[1]


def calcul_panneaux(hauteur: int, noms: tuple) -> tuple:
    """La facon de partager l'ecran : rend (zone_principale,
    {nom: (debut, fin)}) en pixels. Sans sous-panneau, le panneau des
    prix prend tout. Sinon il garde environ 65 % et les sous-panneaux
    se partagent le bas, chacun avec sa propre echelle."""
    bas = hauteur - MARGE_BAS
    if not noms:
        return (MARGE_HAUT, bas), {}
    hauteur_panneaux = max(HAUTEUR_PANNEAU_MIN * len(noms),
                           int((bas - MARGE_HAUT) * PART_PANNEAUX))
    chaque = max(HAUTEUR_PANNEAU_MIN, hauteur_panneaux // len(noms))
    fin_principale = bas - chaque * len(noms)
    principale = (MARGE_HAUT, fin_principale)
    panneaux = {}
    for i, nom in enumerate(noms):
        debut = fin_principale + i * chaque
        panneaux[nom] = (debut, debut + chaque)
    return principale, panneaux


def bornes_serie(series: list, defaut=(0.0, 1.0)) -> tuple:
    """Le min et le max sur plusieurs series alignees (en ignorant les
    None), pour caler l'echelle d'un sous-panneau."""
    valeurs = [v for serie in series for v in serie if v is not None]
    if not valeurs:
        return defaut
    mini, maxi = min(valeurs), max(valeurs)
    if maxi == mini:
        maxi = mini + 1e-9
    return mini, maxi


# ---- le peintre (il ne s'eveille que si tkinter est disponible) -----------

if tk is not None:

    class GraphiqueChandeliers(tk.Canvas):
        """Un canevas qui peint les bougies, se repeint tout seul quand
        on agrandit la fenetre, et se navigue a la molette et au
        clic-glisser, comme chez eToro."""

        def __init__(self, parent, couleurs: dict):
            super().__init__(parent, bg=couleurs["panneau"],
                             highlightthickness=0)
            self.couleurs = couleurs
            self.bougies = []
            self.calques = {"superposes": {}, "panneaux": {}}
            self._message = None
            # La fenetre visible : combien de bougies, jusqu'ou (fin =
            # indice exclu ; None = la derniere).
            self.nb_visibles = NB_VISIBLES_DEFAUT
            self.fin = None
            self.sur_interaction = None   # previent Stella apres un zoom/pan
            self._glisser_debut_x = None
            self._glisser_fin_debut = None
            self.bind("<Configure>", lambda event: self.peindre())
            self.bind("<MouseWheel>", self._molette)
            self.bind("<ButtonPress-1>", self._glisser_debut)
            self.bind("<B1-Motion>", self._glisser)
            self.bind("<ButtonRelease-1>", self._glisser_fin)

        # ---- entrees ------------------------------------------------------

        def afficher(self, bougies: list, calques=None):
            """Nouvelles bougies recues (et calques a dessiner) : on
            garde et on repeint."""
            self.bougies = bougies
            self.calques = calques or {"superposes": {}, "panneaux": {}}
            self._message = None
            # Si la fenetre etait plus grande que le nouvel historique,
            # on la ralonge (zoom arriere automatique, jamais d'ecran vide).
            if bougies and self.nb_visibles > len(bougies):
                self.nb_visibles = len(bougies)
            self.peindre()

        def definir_vue(self, nb_visibles=None, fin=None):
            """Change la fenetre visible (zoom, pan) et repeint."""
            if nb_visibles is not None:
                self.nb_visibles = max(1, int(nb_visibles))
            self.fin = fin
            self.peindre()
            self._prevenir()

        def message(self, texte: str):
            """Un mot pour vif a la place du graphique (chargement,
            erreur reseau 4G, symbole inconnu...)."""
            self._message = texte
            self.peindre()

        # ---- navigation ---------------------------------------------------

        def _molette(self, event):
            """Zoom : la molette voit moins de bougies (avant) ou plus
            (arriere), comme chez eToro. event.delta vaut +-120 sous
            Windows."""
            if not self.bougies:
                return
            self.nb_visibles = zoomer(self.nb_visibles,
                                      1 if event.delta > 0 else -1,
                                      len(self.bougies))
            self.peindre()
            self._prevenir()

        def _glisser_debut(self, event):
            self._glisser_debut_x = event.x
            self._glisser_fin_debut = self.fin

        def _glisser(self, event):
            """Glisser : on fait defiler l'historique sous le doigt."""
            if (not self.bougies
                    or self._glisser_debut_x is None
                    or event.x == self._glisser_debut_x):
                return
            largeur = self.winfo_width() or 800
            pas = calcul_pas(largeur - MARGE_GAUCHE - MARGE_DROITE,
                             self.nb_visibles)
            self.fin = deplacer_fin(self._glisser_fin_debut, self.nb_visibles,
                                    pas, event.x - self._glisser_debut_x,
                                    len(self.bougies))
            self.peindre()

        def _glisser_fin(self, event):
            if self._glisser_debut_x is not None:
                self._glisser_debut_x = None
                self._prevenir()

        def _prevenir(self):
            if self.sur_interaction is not None:
                try:
                    self.sur_interaction()
                except Exception:
                    pass

        # ---- peinture -----------------------------------------------------

        def peindre(self):
            self.delete("all")
            if self._message is not None or not self.bougies:
                self._peindre_message()
                return
            largeur = self.winfo_width() or 800
            hauteur = self.winfo_height() or 400
            debut, fin = fenetre_visible(len(self.bougies),
                                         self.nb_visibles, self.fin)
            tranche = self.bougies[debut:fin]
            if not tranche:
                self._peindre_message()
                return
            noms_panneaux = tuple(nom for nom in ORDRE_PANNEAUX
                                  if nom in self.calques.get("panneaux", {}))
            principale, panneaux_px = calcul_panneaux(hauteur, noms_panneaux)
            centres = positions_x(len(tranche), largeur)
            self._peindre_principale(tranche, debut,
                                     self.calques.get("superposes", {}),
                                     centres, largeur, principale)
            for nom in noms_panneaux:
                y_debut, y_fin = panneaux_px[nom]
                self._peindre_panneau(nom, self.calques["panneaux"][nom],
                                      debut, centres, largeur,
                                      y_debut, y_fin)
            bas_dessin = (panneaux_px[noms_panneaux[-1]][0]
                          if noms_panneaux else principale[1])
            self._peindre_temps(debut, len(tranche), hauteur)

        def _peindre_message(self):
            self.create_text(
                (self.winfo_width() or 800) // 2,
                (self.winfo_height() or 400) // 2,
                text=self._message or "(aucune bougie)",
                fill=self.couleurs["sombre"], font=("Segoe UI", 10),
                justify="center", width=420)

        def _peindre_principale(self, tranche: list, debut_index: int,
                                superposes: dict, centres: list,
                                largeur: int, zone: tuple):
            y_haut, y_bas = zone
            mini, maxi = bornes(tranche)
            # Les lignes de prix et leurs etiquettes a droite.
            for i in range(5):
                valeur = mini + (maxi - mini) * i / 4
                y = position_y_zone(valeur, mini, maxi, y_haut, y_bas)
                self.create_line(MARGE_GAUCHE, y, largeur - MARGE_DROITE, y,
                                 fill=self.couleurs["bordure"])
                etiquette = (f"{valeur:.0f}" if valeur >= 100
                             else f"{valeur:.2f}")
                self.create_text(largeur - MARGE_DROITE + 8, y, anchor="w",
                                 text=etiquette,
                                 fill=self.couleurs["sombre"],
                                 font=("Segoe UI", 8))
            self._peindre_bougies(tranche, centres, mini, maxi,
                                  y_haut, y_bas)
            for nom, couleur in (("mm", "#d29922"),                 # jaune or
                                 ("bollinger_moyenne", "#58a6ff"),  # bleu
                                 ("bollinger_superieure", "#58a6ff"),
                                 ("bollinger_inferieure", "#58a6ff")):
                serie = superposes.get(nom)
                if serie:
                    self._peindre_ligne(
                        self._tranche(serie, debut_index), centres,
                        mini, maxi, y_haut, y_bas, couleur)
            self._peindre_dernier_prix(tranche, mini, maxi, largeur,
                                       y_haut, y_bas)

        def _peindre_bougies(self, tranche, centres, mini, maxi,
                             y_haut, y_bas):
            zone = (self.winfo_width() or 800) - MARGE_GAUCHE - MARGE_DROITE
            demi_corps = max(1, min(8, int(calcul_pas(zone, len(tranche))
                                        / 2) - 1))
            for bougie, centre in zip(tranche, centres):
                couleur = self.couleurs[couleur_bougie(bougie)]
                haut_y = position_y_zone(bougie["haut"], mini, maxi,
                                         y_haut, y_bas)
                bas_y = position_y_zone(bougie["bas"], mini, maxi,
                                        y_haut, y_bas)
                # la meche : une fine ligne verticale
                self.create_line(centre, haut_y, centre, bas_y,
                                 fill=couleur, width=1)
                # le corps : un petit rectangle
                y_ouverture = position_y_zone(bougie["ouverture"], mini,
                                              maxi, y_haut, y_bas)
                y_fermeture = position_y_zone(bougie["fermeture"], mini,
                                              maxi, y_haut, y_bas)
                haut_corps, bas_corps = sorted((y_ouverture, y_fermeture))
                if bas_corps - haut_corps < 2:
                    bas_corps = haut_corps + 2  # doji : au moins visible
                self.create_rectangle(centre - demi_corps, haut_corps,
                                      centre + demi_corps, bas_corps,
                                      fill=couleur, outline=couleur)

        def _peindre_ligne(self, serie: list, centres: list, mini, maxi,
                           y_haut: int, y_bas: int, couleur: str):
            """Une ligne de valeurs alignee sur la fenetre (None = trou
            que l'on saute)."""
            points = []
            segments = []
            for valeur, centre in zip(serie, centres):
                if valeur is None:
                    if len(points) > 1:
                        segments.append(points)
                    points = []
                    continue
                y = position_y_zone(valeur, mini, maxi, y_haut, y_bas)
                points.extend((centre, y))
            if len(points) > 1:
                segments.append(points)
            for segment in segments:
                self.create_line(*segment, fill=couleur, width=1)

        def _peindre_panneau(self, nom: str, donnees, debut_index: int,
                             centres: list, largeur: int,
                             y_debut: int, y_fin: int):
            """Un sous-panneau (RSI, MACD, Stochastique, Volume) avec sa
            propre echelle, son titre, et un filet au-dessus."""
            self.create_line(MARGE_GAUCHE, y_debut, largeur - MARGE_DROITE,
                             y_debut, fill=self.couleurs["bordure"])
            self.create_text(MARGE_GAUCHE + 4, y_debut + 8, anchor="w",
                             text=TITRES_PANNEAUX.get(nom, nom),
                             fill=self.couleurs["sombre"],
                             font=("Segoe UI", 8))
            if nom == "rsi":
                self._peindre_rsi(donnees, debut_index, centres,
                                  y_debut, y_fin)
            elif nom == "macd":
                self._peindre_macd(donnees, debut_index, centres,
                                   y_debut, y_fin)
            elif nom == "stochastique":
                self._peindre_stochastique(donnees, debut_index, centres,
                                           y_debut, y_fin)
            elif nom == "volume":
                self._peindre_volume(donnees, debut_index, centres,
                                     y_debut, y_fin)
            elif nom == "ivol":
                self._peindre_ivol(donnees, debut_index, centres,
                                   y_debut, y_fin)
            elif nom == "reversal":
                self._peindre_reversal(donnees, debut_index, centres,
                                       y_debut, y_fin)
            elif nom == "voline":
                self._peindre_voline(donnees, debut_index, centres,
                                     y_debut, y_fin)

        def _peindre_ivol(self, valeurs: list, debut_index: int, centres,
                          y_debut: int, y_fin: int):
            """L'Indice VOLINE, 0-100 : en dessous de 30 c'est son
            terrain d'achat, au-dessus de 70 son terrain de sortie."""
            self._peindre_niveau(y_debut, y_fin, 30.0)
            self._peindre_niveau(y_debut, y_fin, 70.0)
            self._peindre_ligne(valeurs, centres, 0.0, 100.0,
                                y_debut, y_fin, self.couleurs["violet"])

        def _peindre_reversal(self, donnees: dict, debut_index: int,
                              centres, y_debut: int, y_fin: int):
            """L'oscillateur de retournement, de -100 a +100 : la ligne
            du zero est le champ de bataille marteaux/pendus."""
            tranche_k = self._tranche(donnees.get("k", []), debut_index)
            tranche_d = self._tranche(donnees.get("d", []), debut_index)
            y_zero = position_y_zone(0.0, -100.0, 100.0, y_debut, y_fin)
            self.create_line(MARGE_GAUCHE, y_zero,
                             (self.winfo_width() or 800) - MARGE_DROITE,
                             y_zero, fill=self.couleurs["bordure"],
                             dash=(3, 3))
            self._peindre_ligne(tranche_k, centres, -100.0, 100.0,
                                y_debut, y_fin, self.couleurs["violet"])
            self._peindre_ligne(tranche_d, centres, -100.0, 100.0,
                                y_debut, y_fin, "#d29922")

        def _peindre_voline(self, valeurs: list, debut_index: int,
                            centres, y_debut: int, y_fin: int):
            """L'indicateur PERSO de vif (son fichier voline.py) : la
            ligne violette se cale toute seule sur les valeurs du panneau
            visible (des pourcents, des signaux +-1, du 0-100... peu
            importe : l'echelle s'adapte), avec la ligne du zero en
            pointille quand la serie passe des deux cotes."""
            tranche = self._tranche(valeurs, debut_index)
            mini, maxi = bornes_serie([tranche])
            if mini <= 0 <= maxi:
                y_zero = position_y_zone(0.0, mini, maxi, y_debut, y_fin)
                self.create_line(MARGE_GAUCHE, y_zero,
                                 (self.winfo_width() or 800) - MARGE_DROITE,
                                 y_zero, fill=self.couleurs["bordure"],
                                 dash=(3, 3))
            self._peindre_ligne(tranche, centres, mini, maxi,
                                y_debut, y_fin, self.couleurs["violet"])

        def _tranche(self, serie: list, debut_index: int) -> list:
            """La partie de la serie alignee sur la fenetre visible."""
            if len(serie) >= len(self.bougies):
                return serie[debut_index:debut_index + self.nb_visibles]
            return serie

        def _peindre_rsi(self, valeurs: list, debut_index: int, centres,
                         y_debut: int, y_fin: int):
            tranche = self._tranche(valeurs, debut_index)
            self._peindre_niveau(y_debut, y_fin, 70.0)
            self._peindre_niveau(y_debut, y_fin, 30.0)
            self._peindre_ligne(tranche, centres, 0.0, 100.0,
                                y_debut, y_fin, self.couleurs["violet"])

        def _peindre_stochastique(self, donnees: dict, debut_index: int,
                                  centres, y_debut: int, y_fin: int):
            tranche_k = self._tranche(donnees.get("k", []), debut_index)
            tranche_d = self._tranche(donnees.get("d", []), debut_index)
            self._peindre_niveau(y_debut, y_fin, 80.0)
            self._peindre_niveau(y_debut, y_fin, 20.0)
            self._peindre_ligne(tranche_k, centres, 0.0, 100.0,
                                y_debut, y_fin, self.couleurs["violet"])
            self._peindre_ligne(tranche_d, centres, 0.0, 100.0,
                                y_debut, y_fin, "#d29922")

        def _peindre_niveau(self, y_debut: int, y_fin: int, valeur: float):
            """Un pointille horizontal (seuil 30/70/20/80...)."""
            y = position_y_zone(valeur, 0.0, 100.0, y_debut, y_fin)
            self.create_line(MARGE_GAUCHE, y,
                             (self.winfo_width() or 800) - MARGE_DROITE, y,
                             fill=self.couleurs["bordure"], dash=(3, 3))

        def _peindre_macd(self, donnees: dict, debut_index: int,
                          centres, y_debut: int, y_fin: int):
            tranche_ligne = self._tranche(donnees.get("ligne", []),
                                          debut_index)
            tranche_signal = self._tranche(donnees.get("signal", []),
                                           debut_index)
            tranche_hist = self._tranche(donnees.get("histogramme", []),
                                         debut_index)
            mini, maxi = bornes_serie([tranche_ligne, tranche_signal,
                                       tranche_hist])
            # La ligne du zero, repere des croisements.
            y_zero = position_y_zone(0.0, mini, maxi, y_debut, y_fin)
            self.create_line(MARGE_GAUCHE, y_zero,
                             (self.winfo_width() or 800) - MARGE_DROITE,
                             y_zero, fill=self.couleurs["bordure"])
            # L'histogramme : une barre par bougie, verte au-dessus du
            # zero, rouge en dessous.
            zone = (self.winfo_width() or 800) - MARGE_GAUCHE - MARGE_DROITE
            demi = max(1, min(6, int(calcul_pas(zone, len(centres)) / 2) - 1))
            for valeur, centre in zip(tranche_hist, centres):
                if valeur is None:
                    continue
                y = position_y_zone(valeur, mini, maxi, y_debut, y_fin)
                couleur = (self.couleurs["vert"] if valeur >= 0
                           else self.couleurs["rouge"])
                self.create_rectangle(centre - demi, min(y, y_zero),
                                      centre + demi, max(y, y_zero),
                                      fill=couleur, outline=couleur)
            self._peindre_ligne(tranche_ligne, centres, mini, maxi,
                                y_debut, y_fin, self.couleurs["violet"])
            self._peindre_ligne(tranche_signal, centres, mini, maxi,
                                y_debut, y_fin, "#d29922")

        def _peindre_volume(self, valeurs: list, debut_index: int,
                            centres, y_debut: int, y_fin: int):
            tranche = self._tranche(valeurs, debut_index)
            plus_haut_volume = max((v for v in tranche if v is not None),
                                   default=None)
            if not plus_haut_volume:
                return
            zone = (self.winfo_width() or 800) - MARGE_GAUCHE - MARGE_DROITE
            demi = max(1, min(6, int(calcul_pas(zone, len(centres)) / 2) - 1))
            bougies_visibles = self.bougies[debut_index:
                                            debut_index + len(tranche)]
            for valeur, bougie, centre in zip(tranche, bougies_visibles,
                                              centres):
                if not valeur:
                    continue
                hauteur = max(1, int((y_fin - y_debut - 4)
                                     * valeur / plus_haut_volume))
                couleur = self.couleurs[couleur_bougie(bougie)]
                self.create_rectangle(centre - demi, y_fin - hauteur,
                                      centre + demi, y_fin,
                                      fill=couleur, outline=couleur)

        def _peindre_temps(self, debut_index: int, nb_visibles: int,
                           hauteur: int):
            """Une etiquette d'heure tous les six emplacements, en bas
            du canevas."""
            centres = positions_x(nb_visibles, self.winfo_width() or 800)
            y = hauteur - MARGE_BAS // 2 + 4
            for i, centre in enumerate(centres):
                if i % 6:
                    continue
                indice = debut_index + i
                if indice >= len(self.bougies):
                    break
                self.create_text(centre, y,
                                 text=self.bougies[indice]["heure"],
                                 fill=self.couleurs["sombre"],
                                 font=("Segoe UI", 8))

        def _peindre_dernier_prix(self, tranche, mini, maxi, largeur,
                                  y_haut: int, y_bas: int):
            prix = dernier_prix(tranche)
            if prix is None:
                return
            y = position_y_zone(prix, mini, maxi, y_haut, y_bas)
            couleur = self.couleurs[couleur_bougie(tranche[-1])]
            self.create_line(MARGE_GAUCHE, y, largeur - MARGE_DROITE, y,
                             fill=couleur, dash=(4, 3))
            self.create_rectangle(largeur - MARGE_DROITE + 2, y - 9,
                                  largeur - 4, y + 9,
                                  fill=couleur, outline=couleur)
            self.create_text(largeur - MARGE_DROITE + 6, y, anchor="w",
                             text=f"{prix:.2f}", fill="#0d1117",
                             font=("Segoe UI", 8, "bold"))
