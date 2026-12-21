"""STELLA : l'interface graphique complete de VOLINE.

Concue avec tkinter (inclus dans Python, zero installation), theme
sombre style plateforme de trading, d'apres le croquis de vif :

  - centre/gauche : le graphique en chandeliers (en direct, etape 2) ;
  - bas gauche    : le capital virtuel de VOLINE (etape 4) ;
  - droite haut   : l'historique des conversations ;
  - droite bas    : le tchat avec VOLINE (des maintenant vivant).

Le cerveau reste exactement le meme objet Discussion que la console
et fenetre.py : un seul esprit, plusieurs visages.
"""

import threading
import tkinter as tk

from voline.generation import phraseur

COULEURS = {
    "fond": "#0d1117",
    "panneau": "#161b22",
    "panneau_clair": "#1c2128",
    "bordure": "#30363d",
    "texte": "#e6edf3",
    "sombre": "#8b949e",
    "violet": "#a371f7",
    "vert": "#3fb950",
    "rouge": "#f85149",
    "saisie": "#0d1117",
}
POLICE = ("Segoe UI", 10)
POLICE_TITRE = ("Segoe UI", 15, "bold")
POLICE_PETITE = ("Segoe UI", 8)
POLICE_PANNEAU = ("Segoe UI", 10, "bold")

LARGEUR_COLONNE_DROITE = 340


class Stella:
    def __init__(self, discussion, traiter_en_fond=True):
        self.discussion = discussion
        self.traiter_en_fond = traiter_en_fond
        self.racine = tk.Tk()
        self.racine.title("STELLA")
        self.racine.geometry("1180x720")
        self.racine.minsize(900, 560)
        self.racine.configure(bg=COULEURS["fond"])
        self._construire()
        self.racine.protocol("WM_DELETE_WINDOW", self.quitter)

    # ---- construction ------------------------------------------------------

    def _construire(self):
        self.racine.columnconfigure(0, weight=1)
        self.racine.rowconfigure(1, weight=1)

        self._construire_bandeau()
        self._construire_principal()

    def _construire_bandeau(self):
        bandeau = tk.Frame(self.racine, bg=COULEURS["fond"])
        bandeau.grid(row=0, column=0, sticky="ew", padx=12, pady=(10, 6))
        tk.Label(bandeau, text="\u2b50 STELLA", font=POLICE_TITRE,
                 fg=COULEURS["violet"], bg=COULEURS["fond"]).pack(side="left")
        tk.Label(bandeau,
                 text="  l'interface de VOLINE  \u00b7  graphique en direct "
                      "\u00b7 capital virtuel",
                 font=POLICE_PETITE, fg=COULEURS["sombre"],
                 bg=COULEURS["fond"]).pack(side="left", pady=(8, 0))

    def _construire_principal(self):
        principal = tk.Frame(self.racine, bg=COULEURS["fond"])
        principal.grid(row=1, column=0, sticky="nsew", padx=12, pady=(0, 12))
        principal.columnconfigure(0, weight=1)
        principal.columnconfigure(1, weight=0,
                                  minsize=LARGEUR_COLONNE_DROITE)
        principal.rowconfigure(0, weight=1)

        # --- colonne de gauche : graphique + capital virtuel ---------------
        gauche = tk.Frame(principal, bg=COULEURS["fond"])
        gauche.grid(row=0, column=0, sticky="nsew", padx=(0, 8))
        gauche.rowconfigure(0, weight=1)
        gauche.columnconfigure(0, weight=1)

        self.cadre_graphique = self._panneau(gauche, "Graphique en direct")
        self.cadre_graphique.grid(row=0, column=0, sticky="nsew")
        self._dessiner_graphique_vide()

        cadre_capital = self._panneau(
            gauche, "\U0001f49c Capital virtuel de VOLINE")
        cadre_capital.grid(row=1, column=0, sticky="ew", pady=(8, 0))
        self._construire_capital(cadre_capital)

        # --- colonne de droite : historique + tchat ------------------------
        droite = tk.Frame(principal, bg=COULEURS["fond"])
        droite.grid(row=0, column=1, sticky="nsew")
        droite.rowconfigure(1, weight=1)
        droite.columnconfigure(0, weight=1)

        cadre_historique = self._panneau(droite, "Historique")
        cadre_historique.grid(row=0, column=0, sticky="nsew")
        self._construire_historique(cadre_historique)

        cadre_tchat = self._panneau(droite, "VOLINE \U0001f49c")
        cadre_tchat.grid(row=1, column=0, sticky="nsew", pady=(8, 0))
        self._construire_tchat(cadre_tchat)

    def _panneau(self, parent, titre: str) -> tk.Frame:
        """Un cadre borde avec son petit titre en haut."""
        cadre = tk.Frame(parent, bg=COULEURS["panneau"],
                         highlightbackground=COULEURS["bordure"],
                         highlightthickness=1)
        tk.Label(cadre, text=titre, font=POLICE_PANNEAU,
                 fg=COULEURS["sombre"], bg=COULEURS["panneau"],
                 anchor="w").pack(fill="x", padx=10, pady=(6, 2))
        return cadre

    # ---- zone graphique (etape 2 : vraies bougies) --------------------------

    def _dessiner_graphique_vide(self):
        canevas = tk.Canvas(self.cadre_graphique, bg=COULEURS["panneau"],
                            highlightthickness=0)
        canevas.pack(fill="both", expand=True, padx=10, pady=(0, 10))
        self.canevas_graphique = canevas
        canevas.bind("<Configure>", self._redessiner_placeholder)

    def _redessiner_placeholder(self, event=None):
        canevas = self.canevas_graphique
        canevas.delete("all")
        largeur = canevas.winfo_width() or 800
        hauteur = canevas.winfo_height() or 400
        # Une grille discrete, pour deja sentir la plateforme de trading.
        for x in range(0, largeur, 80):
            canevas.create_line(x, 0, x, hauteur, fill=COULEURS["bordure"])
        for y in range(0, hauteur, 60):
            canevas.create_line(0, y, largeur, y, fill=COULEURS["bordure"])
        canevas.create_text(largeur // 2, hauteur // 2,
                            text="Graphique en chandeliers \u2014 \u00e9tape 2\n"
                                 "bougies vertes et rouges, en direct",
                            fill=COULEURS["sombre"], font=POLICE,
                            justify="center")

    # ---- zone capital virtuel (etape 4 : ses positions) ----------------------

    def _construire_capital(self, cadre):
        ligne = tk.Frame(cadre, bg=COULEURS["panneau"])
        ligne.pack(fill="x", padx=10, pady=(0, 10))
        tk.Label(ligne, text="1 000 \u20ac", font=("Segoe UI", 20, "bold"),
                 fg=COULEURS["texte"], bg=COULEURS["panneau"]).pack(side="left")
        tk.Label(ligne, text="  son capital \u00e0 elle, elle d\u00e9cide",
                 font=POLICE_PETITE, fg=COULEURS["sombre"],
                 bg=COULEURS["panneau"]).pack(side="left", pady=(10, 0))

    # ---- zone historique -----------------------------------------------------

    def _construire_historique(self, cadre):
        boite = tk.Frame(cadre, bg=COULEURS["panneau"])
        boite.pack(fill="both", expand=True, padx=10, pady=(0, 10))
        barre = tk.Scrollbar(boite)
        barre.pack(side="right", fill="y")
        self.historique = tk.Listbox(
            boite, bg=COULEURS["panneau_clair"], fg=COULEURS["texte"],
            font=POLICE_PETITE, borderwidth=0, highlightthickness=0,
            selectbackground=COULEURS["panneau_clair"],
            activestyle="none", yscrollcommand=barre.set)
        self.historique.pack(side="left", fill="both", expand=True)
        barre.config(command=self.historique.yview)
        self._remplir_historique()

    def _remplir_historique(self):
        """Les derniers echanges, relus depuis la memoire de VOLINE."""
        self.historique.delete(0, "end")
        echanges = self.discussion.memoire.derniers(50)
        for echange in reversed(echanges):
            role = echange.get("role", "?")
            texte = echange.get("contenu", "").replace("\n", " ")[:60]
            prefixe = "VOLINE" if role == "voline" else "vif"
            self.historique.insert("end", f"{prefixe} : {texte}")
        if not echanges:
            self.historique.insert("end", "(pas encore de conversation)")

    # ---- zone tchat (des maintenant branchee au cerveau) ---------------------

    def _construire_tchat(self, cadre):
        # L'ordre d'empilement compte : on place d'abord la ligne de
        # saisie en bas (side="bottom"), PUIS la zone des messages qui
        # prend tout le reste. Comme ca la saisie reste toujours
        # visible, meme quand la fenetre est petite.
        bas = tk.Frame(cadre, bg=COULEURS["panneau"])
        bas.pack(side="bottom", fill="x", padx=10, pady=(0, 10))

        boite = tk.Frame(cadre, bg=COULEURS["panneau"])
        boite.pack(fill="both", expand=True, padx=10, pady=(0, 8))
        boite.rowconfigure(0, weight=1)
        boite.columnconfigure(0, weight=1)
        barre = tk.Scrollbar(boite)
        barre.grid(row=0, column=1, sticky="ns")
        self.messages = tk.Text(
            boite, wrap="word", state="disabled", cursor="arrow",
            bg=COULEURS["panneau_clair"], fg=COULEURS["texte"],
            font=POLICE, padx=10, pady=8, borderwidth=0,
            yscrollcommand=barre.set)
        self.messages.grid(row=0, column=0, sticky="nsew")
        barre.config(command=self.messages.yview)
        for role, couleur in (("voline", COULEURS["violet"]),
                              ("toi", COULEURS["vert"]),
                              ("systeme", COULEURS["sombre"])):
            self.messages.tag_configure(role, foreground=couleur)

        self.champ = tk.Entry(
            bas, bg=COULEURS["saisie"], fg=COULEURS["texte"], font=POLICE,
            insertbackground=COULEURS["texte"], relief="flat",
            highlightthickness=1, highlightbackground=COULEURS["bordure"])
        self.champ.pack(side="left", fill="x", expand=True, ipady=7)
        self.champ.bind("<Return>", self.envoyer)
        self.champ.focus()
        tk.Button(bas, text="\u27a4", command=self.envoyer,
                  bg=COULEURS["violet"], fg="white",
                  font=("Segoe UI", 11, "bold"), relief="flat",
                  padx=12, cursor="hand2",
                  activebackground="#8957e5").pack(side="right", padx=(8, 0))

    # ---- affichage et echanges ----------------------------------------------

    def afficher(self, texte_message: str, role: str = "systeme"):
        prefixes = {"voline": "VOLINE : ", "toi": "vif : ",
                    "systeme": "\u00b7 "}
        self.messages.configure(state="normal")
        if self.messages.index("end-1c") != "1.0":
            self.messages.insert("end", "\n\n")
        self.messages.insert("end", prefixes.get(role, ""), role)
        self.messages.insert("end", texte_message, role)
        self.messages.configure(state="disabled")
        self.messages.see("end")

    def envoyer(self, event=None):
        if getattr(self, "_en_cours", False):
            return
        saisie = self.champ.get().strip()
        self.champ.delete(0, "end")
        if not saisie:
            return
        self.afficher(saisie, "toi")
        if self.traiter_en_fond:
            # Le cerveau peut mettre quelques secondes a repondre :
            # on ne gelle pas la fenetre pendant ce temps.
            self._en_cours = True
            self.champ.configure(state="disabled")
            threading.Thread(target=self._traiter, args=(saisie,),
                             daemon=True).start()
        else:
            self._traiter(saisie)

    def _traiter(self, saisie: str):
        try:
            reponse = self.discussion.traiter(saisie)
        except Exception as erreur:  # jamais laisser la fenetre mourir
            reponse = f"(VOLINE a bugge : {erreur})"
        self.racine.after(0, self._afficher_reponse, reponse)

    def _afficher_reponse(self, reponse: str):
        self.afficher(reponse, "voline")
        self._remplir_historique()
        self._en_cours = False
        self.champ.configure(state="normal")
        self.champ.focus()

    # ---- vie de la fenetre ----------------------------------------------------

    def saluer(self):
        prenom = self.discussion.memoire.profil("prenom")
        self.afficher(phraseur.reponse_salutation(prenom), "voline")

    def ouvrir(self):
        self.saluer()
        self.racine.mainloop()

    def quitter(self):
        self.racine.destroy()
