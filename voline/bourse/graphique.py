"""Le peintre du graphique en chandeliers, fait main avec tkinter.

Pas de matplotlib, pas de dependance : un Canvas et des rectangles.
Deux couches bien separees :

  - des fonctions pures (bornes, position_y, couleur_bougie) : elles
    calculent, ne touchent pas a l'ecran, et se testent hors ligne ;
  - la classe GraphiqueChandeliers(tk.Canvas) qui peint : corps de
    bougie + meche, axe des prix a droite, axe du temps en bas, ligne
    du dernier prix.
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


def position_y(valeur: float, mini: float, maxi: float,
               hauteur: int, marge_haut: int = MARGE_HAUT,
               marge_bas: int = MARGE_BAS) -> int:
    """Ou peindre ce prix sur l'axe vertical (0 etant le haut du
    canevas, on inverse : le prix le plus haut est peint en haut)."""
    zone = hauteur - marge_haut - marge_bas
    part = (valeur - mini) / (maxi - mini) if maxi > mini else 0.5
    return int(marge_haut + zone * (1.0 - part))


def positions_x(nb_bougies: int, largeur: int) -> list:
    """Le centre horizontal de chaque bougie, regulierement reparti."""
    zone = largeur - MARGE_GAUCHE - MARGE_DROITE
    if nb_bougies == 0:
        return []
    pas = zone / nb_bougies
    return [int(MARGE_GAUCHE + pas * (i + 0.5)) for i in range(nb_bougies)]


def dernier_prix(bougies: list):
    """Le prix de la derniere bougie, ou None s'il n'y en a pas."""
    return bougies[-1]["fermeture"] if bougies else None


# ---- le peintre (il ne s'eveille que si tkinter est disponible) -----------

if tk is not None:

    class GraphiqueChandeliers(tk.Canvas):
        """Un canevas qui peint les bougies, et se repeint tout seul
        quand on agrandit la fenetre."""

        def __init__(self, parent, couleurs: dict):
            super().__init__(parent, bg=couleurs["panneau"],
                             highlightthickness=0)
            self.couleurs = couleurs
            self.bougies = []
            self._message = None
            self.bind("<Configure>", lambda event: self.peindre())

        # ---- entrees ------------------------------------------------------

        def afficher(self, bougies: list):
            """Nouvelles bougies recues : on les garde et on repeint."""
            self.bougies = bougies
            self._message = None
            self.peindre()

        def message(self, texte: str):
            """Un mot pour vif a la place du graphique (chargement,
            erreur reseau 4G, symbole inconnu...)."""
            self._message = texte
            self.peindre()

        # ---- peinture -----------------------------------------------------

        def peindre(self):
            self.delete("all")
            if self._message is not None or not self.bougies:
                self._peindre_message()
                return
            largeur = self.winfo_width() or 800
            hauteur = self.winfo_height() or 400
            mini, maxi = bornes(self.bougies)
            self._peindre_grille_prix(mini, maxi, largeur, hauteur)
            self._peindre_bougies(mini, maxi, largeur, hauteur)
            self._peindre_temps(hauteur)
            self._peindre_dernier_prix(mini, maxi, largeur, hauteur)

        def _peindre_message(self):
            self.create_text(
                (self.winfo_width() or 800) // 2,
                (self.winfo_height() or 400) // 2,
                text=self._message or "(aucune bougie)",
                fill=self.couleurs["sombre"], font=("Segoe UI", 10),
                justify="center", width=420)

        def _peindre_grille_prix(self, mini, maxi, largeur, hauteur):
            """5 lignes horizontales avec leur etiquette de prix a
            droite."""
            for i in range(5):
                valeur = mini + (maxi - mini) * i / 4
                y = position_y(valeur, mini, maxi, hauteur)
                self.create_line(MARGE_GAUCHE, y, largeur - MARGE_DROITE, y,
                                 fill=self.couleurs["bordure"])
                etiquette = (f"{valeur:.0f}" if valeur >= 100
                             else f"{valeur:.2f}")
                self.create_text(largeur - MARGE_DROITE + 8, y, anchor="w",
                                 text=etiquette,
                                 fill=self.couleurs["sombre"],
                                 font=("Segoe UI", 8))

        def _peindre_bougies(self, mini, maxi, largeur, hauteur):
            centres = positions_x(len(self.bougies), largeur)
            zone = largeur - MARGE_GAUCHE - MARGE_DROITE
            demi_corps = max(1, min(8, int(zone / len(self.bougies) / 2) - 1))
            for bougie, centre in zip(self.bougies, centres):
                couleur = self.couleurs[couleur_bougie(bougie)]
                haut_y = position_y(bougie["haut"], mini, maxi, hauteur)
                bas_y = position_y(bougie["bas"], mini, maxi, hauteur)
                # la meche : une fine ligne verticale
                self.create_line(centre, haut_y, centre, bas_y,
                                 fill=couleur, width=1)
                # le corps : un petit rectangle
                y_ouverture = position_y(bougie["ouverture"], mini, maxi,
                                         hauteur)
                y_fermeture = position_y(bougie["fermeture"], mini, maxi,
                                         hauteur)
                haut_corps, bas_corps = sorted((y_ouverture, y_fermeture))
                if bas_corps - haut_corps < 2:
                    bas_corps = haut_corps + 2  # doji : au moins visible
                self.create_rectangle(centre - demi_corps, haut_corps,
                                      centre + demi_corps, bas_corps,
                                      fill=couleur, outline=couleur)

        def _peindre_temps(self, hauteur):
            """Une etiquette d'heure tous les six emplacements."""
            centres = positions_x(len(self.bougies),
                                  self.winfo_width() or 800)
            y = hauteur - MARGE_BAS // 2 + 4
            for i in range(0, len(centres), 6):
                self.create_text(centres[i], y,
                                 text=self.bougies[i]["heure"],
                                 fill=self.couleurs["sombre"],
                                 font=("Segoe UI", 8))

        def _peindre_dernier_prix(self, mini, maxi, largeur, hauteur):
            prix = dernier_prix(self.bougies)
            if prix is None:
                return
            y = position_y(prix, mini, maxi, hauteur)
            couleur = self.couleurs[couleur_bougie(self.bougies[-1])]
            self.create_line(MARGE_GAUCHE, y, largeur - MARGE_DROITE, y,
                             fill=couleur, dash=(4, 3))
            self.create_rectangle(largeur - MARGE_DROITE + 2, y - 9,
                                  largeur - 4, y + 9,
                                  fill=couleur, outline=couleur)
            self.create_text(largeur - MARGE_DROITE + 6, y, anchor="w",
                             text=f"{prix:.2f}", fill="#0d1117",
                             font=("Segoe UI", 8, "bold"))
