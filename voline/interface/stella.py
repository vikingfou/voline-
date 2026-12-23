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

import os
import threading
import time
import tkinter as tk

from voline.bourse import etoro_flux
from voline.bourse import indicateurs
from voline.bourse.graphique import GraphiqueChandeliers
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

SYMBOLE_DEFAUT = "^NDX"          # le NASDAQ, comme demande par vif
INTERVALLES = ("1m", "5m", "10m", "15m", "1h", "4h", "1J", "1S")
INTERVALLE_DEFAUT = "15m"
DELAI_MAJ_MS = 30_000            # le graphique se rafraichit tout seul,
                                 # en continu, sans bouton (decide par vif)

# Le volet deroulant des indicateurs (decide par vif) : un bouton
# « Indicateurs » a cote des timeframes ouvre un petit panneau ou
# chaque indicateur a son interrupteur ET ses parametres editables a
# cote du nom (style Stoch 14.3.3). Les valeurs se reglent aussi a la
# voix (« mets le rsi a 21 »), par vif OU par VOLINE elle-meme.
LIBELLES_INDICATEURS = {"mm": "MM", "bollinger": "Bollinger",
                        "volume": "Volume", "rsi": "RSI",
                        "macd": "MACD", "stochastique": "Stoch",
                        "ivol": "IVOL", "reversal": "Retournem.",
                        "voline": "Voline"}
PARAMS_INDICATEURS = {
    "mm": ("periode",),
    "bollinger": ("periode", "ecarts"),
    "volume": (),
    "rsi": ("periode",),
    "macd": ("rapide", "lente", "signal"),
    "stochastique": ("periode", "lissage_k", "lissage_d"),
    "ivol": (),
    "reversal": ("periode", "lissage"),
    # Le perso de vif : "type" choisit la fonction de son fichier
    # voline.py (impulsion, croisement, force), "periode" sa fenetre.
    "voline": ("type", "periode"),
}
PETITS_NOMS_PARAMS = {"lissage_k": "K", "lissage_d": "D",
                      "periode": "per", "ecarts": "ec", "rapide": "rap",
                      "lente": "lent", "signal": "sig", "lissage": "lis",
                      "type": "type"}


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
        self._construire_graphique()

        cadre_capital = self._panneau(
            gauche, "\U0001f49c Capital virtuel de VOLINE")
        cadre_capital.grid(row=1, column=0, sticky="ew", pady=(8, 0))
        self._construire_capital(cadre_capital)

        # Le vrai compte de vif, juste dessous : il voit son solde et
        # ses positions reelles depuis Stella. LECTURE SEULE : la cle
        # qui alimente ce panneau n'a que la permission Lecture, et le
        # module ne sait rien faire d'autre que regarder.
        cadre_compte = self._panneau(gauche, "Mon compte eToro (r\u00e9el)")
        cadre_compte.grid(row=2, column=0, sticky="ew", pady=(8, 0))
        self._construire_compte(cadre_compte)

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

    # ---- zone graphique (etape 2 : vraies bougies en direct) ----------------

    def _construire_graphique(self):
        # La barre d'outils : symbole, timeframes, actualisation.
        barre = tk.Frame(self.cadre_graphique, bg=COULEURS["panneau"])
        barre.pack(fill="x", padx=10, pady=(0, 6))

        self.champ_symbole = tk.Entry(
            barre, width=9, bg=COULEURS["saisie"], fg=COULEURS["texte"],
            font=POLICE, insertbackground=COULEURS["texte"], relief="flat",
            highlightthickness=1, highlightbackground=COULEURS["bordure"])
        self.champ_symbole.insert(0, SYMBOLE_DEFAUT)
        self.champ_symbole.pack(side="left")
        self.champ_symbole.bind("<Return>",
                                lambda event: self.charger_graphique())

        self.boutons_intervalle = {}
        for nom in INTERVALLES:
            bouton = tk.Button(
                barre, text=nom, relief="flat", cursor="hand2",
                font=POLICE_PETITE, padx=6,
                command=lambda n=nom: self.choisir_intervalle(n))
            bouton.pack(side="left", padx=(6, 0))
            self.boutons_intervalle[nom] = bouton

        self.etat_graphique = tk.Label(
            barre, text="", font=POLICE_PETITE,
            fg=COULEURS["sombre"], bg=COULEURS["panneau"])
        self.etat_graphique.pack(side="right", padx=(0, 8))
        # Pas de bouton Actualiser : le graphique se rafraichit tout
        # seul, en continu (DELAI_MAJ_MS), comme demande par vif.

        # Le volet deroulant des indicateurs : un seul bouton, le
        # panneau s'ouvre en dessous quand on clique.
        self.bouton_volet = tk.Button(
            barre, text="Indicateurs \u25be", relief="flat",
            cursor="hand2", font=POLICE_PETITE, padx=8,
            bg=COULEURS["panneau_clair"], fg=COULEURS["sombre"],
            command=self.basculer_volet)
        self.bouton_volet.pack(side="left", padx=(6, 0))

        # ---- le one-clic trading de vif (SA main, pas celle de
        # VOLINE) : montant + Achat + Vente, sur son compte REEL.
        # Rien de tout ca n'est branche au cerveau : elle ne clique
        # jamais toute seule, c'est grave dans voline/bourse/ordres.py.
        self._ordre_en_cours = False
        tk.Label(barre, text="  montant $", font=POLICE_PETITE,
                 fg=COULEURS["sombre"],
                 bg=COULEURS["panneau"]).pack(side="right")
        self.champ_montant = tk.Entry(
            barre, width=6, bg=COULEURS["saisie"], fg=COULEURS["texte"],
            font=POLICE_PETITE, insertbackground=COULEURS["texte"],
            relief="flat", highlightthickness=1,
            highlightbackground=COULEURS["bordure"], justify="right")
        self.champ_montant.insert(0, str(
            self._config_graphique().get("montant_un_clic", 50)))
        self.champ_montant.pack(side="right", padx=(6, 4))
        tk.Button(barre, text="Vente", relief="flat", cursor="hand2",
                  font=POLICE_PETITE, padx=8,
                  bg=COULEURS["rouge"], fg="white",
                  activebackground=COULEURS["rouge"],
                  activeforeground="white",
                  command=lambda: self.clic_trader(False)
                  ).pack(side="right", padx=(6, 0))
        tk.Button(barre, text="Achat", relief="flat", cursor="hand2",
                  font=POLICE_PETITE, padx=8,
                  bg=COULEURS["vert"], fg="white",
                  activebackground=COULEURS["vert"],
                  activeforeground="white",
                  command=lambda: self.clic_trader(True)
                  ).pack(side="right", padx=(0, 0))
        # Le levier du one-clic, choisi par vif (1 = juste son argent) :
        # une petite liste deroulante, retenue d'une session a l'autre.
        self.levier_choisi = tk.StringVar(
            value=str(self._config_graphique().get("levier_un_clic", 1)))
        tk.OptionMenu(barre, self.levier_choisi,
                      *[str(l) for l in (1, 2, 5, 10, 20)]
                      ).pack(side="right", padx=(6, 0))
        tk.Label(barre, text="levier", font=POLICE_PETITE,
                 fg=COULEURS["sombre"],
                 bg=COULEURS["panneau"]).pack(side="right")
        # Ses protections en PRIX, decide avec vif : les pourcentages
        # n'ont pas passe chez eToro, donc il tape le prix EXACT du stop
        # et de l'objectif — envoyes tels quels a eToro. Vides = pas de
        # protection (sauf si eToro l'exige : stop de securite auto).
        config_un_clic = self._config_graphique()
        self.champ_objectif = tk.Entry(
            barre, width=8, bg=COULEURS["saisie"], fg=COULEURS["texte"],
            font=POLICE_PETITE, insertbackground=COULEURS["texte"],
            relief="flat", highlightthickness=1,
            highlightbackground=COULEURS["bordure"], justify="right")
        self.champ_objectif.insert(0, str(
            config_un_clic.get("prix_objectif_un_clic", "")))
        self.champ_objectif.pack(side="right", padx=(6, 2))
        tk.Label(barre, text="objectif", font=POLICE_PETITE,
                 fg=COULEURS["sombre"],
                 bg=COULEURS["panneau"]).pack(side="right")
        self.champ_stop = tk.Entry(
            barre, width=8, bg=COULEURS["saisie"], fg=COULEURS["texte"],
            font=POLICE_PETITE, insertbackground=COULEURS["texte"],
            relief="flat", highlightthickness=1,
            highlightbackground=COULEURS["bordure"], justify="right")
        self.champ_stop.insert(0, str(
            config_un_clic.get("prix_stop_un_clic", "")))
        self.champ_stop.pack(side="right", padx=(6, 2))
        tk.Label(barre, text="stop", font=POLICE_PETITE,
                 fg=COULEURS["sombre"],
                 bg=COULEURS["panneau"]).pack(side="right")

        # Le canevas peint par notre peintre fait main. Il se navigue
        # a la molette (zoom) et au clic-glisser (defilement), comme
        # chez eToro.
        self.graphique = GraphiqueChandeliers(self.cadre_graphique, COULEURS)
        self.graphique.pack(fill="both", expand=True, padx=10, pady=(0, 10))

        self.intervalle = INTERVALLE_DEFAUT
        self._marquer_intervalle()
        self._chargement_graphique = False
        self._maj_auto = None
        # Les reglages des indicateurs, repris de config.json s'ils y
        # sont (vif les y retrouve d'une session a l'autre).
        self.reglages_indicateurs = indicateurs.completer_reglages(
            self._config_graphique().get("indicateurs"))
        self.volet = None               # le panneau deroulant, s'il est ouvert
        self.entrees_indicateurs = {}   # nom -> {parametre: Entry}
        self.boutons_indicateurs = {}   # nom -> interrupteur, dans le volet
        self._marquer_indicateurs()
        # Le flux temps reel d'eToro (WebSocket) et son etat.
        self._flux = None
        self._flux_arret = None
        self._flux_cle = None          # (symbole, intervalle) du flux
        self._identifiants = {}        # symbole -> instrumentId eToro
        self._bougies = []
        self._derniere_peinture = 0.0
        self._dernier_prix_vivant = None   # le prix du flux, s'il vit
        # Son portefeuille a elle : 1 000 euros en papier, decides par
        # vif. Elle trade toute seule avec son cerveau, jamais du reel.
        from voline.bourse import portefeuille as module_portefeuille
        self.portefeuille = module_portefeuille.Portefeuille(
            os.path.join(self.discussion.dossier_donnees,
                         "portefeuille.json"))
        self._derniere_decision = 0.0
        self._cooldown_trade = 0.0   # pas deux trades a la seconde
        self._gestion_en_cours = False   # son cerveau deliberait-il ?

    def _marquer_intervalle(self):
        """Le timeframe choisi en violet, les autres discrets."""
        for nom, bouton in self.boutons_intervalle.items():
            actif = nom == self.intervalle
            bouton.configure(
                bg=COULEURS["violet"] if actif else COULEURS["panneau_clair"],
                fg="white" if actif else COULEURS["sombre"])

    def choisir_intervalle(self, nom: str):
        if nom not in INTERVALLES:
            return
        self.intervalle = nom
        self._marquer_intervalle()
        self.charger_graphique()

    # ---- le volet deroulant des indicateurs ----------------------------------

    def _marquer_indicateurs(self):
        """Les interrupteurs du volet : actifs en violet. Le bouton du
        volet lui-meme s'allume des qu'un indicateur est affiche."""
        for nom, bouton in self.boutons_indicateurs.items():
            actif = self.reglages_indicateurs.get(nom, {}).get("actif")
            bouton.configure(
                bg=COULEURS["violet"] if actif else COULEURS["panneau_clair"],
                fg="white" if actif else COULEURS["sombre"])
        un_actif = any(reglage.get("actif")
                       for reglage in self.reglages_indicateurs.values())
        if hasattr(self, "bouton_volet"):
            self.bouton_volet.configure(
                bg=COULEURS["violet"] if un_actif
                else COULEURS["panneau_clair"],
                fg="white" if un_actif else COULEURS["sombre"])

    # ---- le panneau deroulant (reglages fins) --------------------------------

    def basculer_volet(self):
        """Ouvre ou referme le petit panneau des reglages."""
        if self.volet is not None and self.volet.winfo_exists():
            self._fermer_volet()
        else:
            self._ouvrir_volet()

    def _ouvrir_volet(self):
        self._fermer_volet()
        volet = tk.Toplevel(self.racine)
        volet.overrideredirect(True)   # sans barre de titre : un volet
        volet.configure(bg=COULEURS["panneau"],
                        highlightbackground=COULEURS["bordure"],
                        highlightthickness=1)
        tk.Label(volet, text="  Indicateurs du graphique  ",
                 font=POLICE_PETITE, fg=COULEURS["sombre"],
                 bg=COULEURS["panneau"]).pack(anchor="w", pady=(4, 2))
        self.boutons_indicateurs = {}
        self.entrees_indicateurs = {}
        for nom in LIBELLES_INDICATEURS:
            ligne = tk.Frame(volet, bg=COULEURS["panneau"])
            ligne.pack(fill="x", padx=8, pady=2)
            bouton = tk.Button(
                ligne, text=LIBELLES_INDICATEURS[nom], width=9,
                relief="flat", cursor="hand2", font=POLICE_PETITE,
                command=lambda n=nom: self.basculer_indicateur(n))
            bouton.pack(side="left")
            self.boutons_indicateurs[nom] = bouton
            # Les parametres, editables a cote du nom : Enter applique.
            self.entrees_indicateurs[nom] = {}
            for parametre in PARAMS_INDICATEURS[nom]:
                tk.Label(ligne, text=PETITS_NOMS_PARAMS.get(parametre,
                                                            parametre),
                         font=POLICE_PETITE, fg=COULEURS["sombre"],
                         bg=COULEURS["panneau"]).pack(side="left",
                                                      padx=((6, 1)))
                entree = tk.Entry(
                    ligne, width=5, font=POLICE_PETITE,
                    bg=COULEURS["saisie"], fg=COULEURS["texte"],
                    insertbackground=COULEURS["texte"], relief="flat",
                    highlightthickness=1,
                    highlightbackground=COULEURS["bordure"])
                entree.insert(0, str(
                    self.reglages_indicateurs[nom].get(parametre, "")))
                entree.pack(side="left")
                entree.bind("<Return>",
                            lambda event, n=nom: self.appliquer_parametres(n))
                self.entrees_indicateurs[nom][parametre] = entree
        # Entree marche partout dans le volet, meme hors d'un champ :
        # on applique TOUTES les lignes d'un coup (le pave numerique
        # aussi, avec sa touche Entree a lui).
        volet.bind("<Return>", lambda event: self.appliquer_tous())
        volet.bind("<KP_Enter>", lambda event: self.appliquer_tous())
        pied = tk.Frame(volet, bg=COULEURS["panneau"])
        pied.pack(fill="x", padx=8, pady=(2, 4))
        tk.Button(pied, text="Appliquer \u2713", command=self.appliquer_tous,
                  relief="flat", cursor="hand2", font=POLICE_PETITE,
                  bg=COULEURS["violet"], fg="white",
                  activebackground="#8957e5").pack(side="right")
        tk.Label(pied, text="  Entree = enregistrer  ·  Echap = fermer  ",
                 font=POLICE_PETITE, fg=COULEURS["sombre"],
                 bg=COULEURS["panneau"]).pack(side="left")
        # Le volet s'ouvre juste sous son bouton.
        self.racine.update_idletasks()
        x = self.bouton_volet.winfo_rootx()
        y = (self.bouton_volet.winfo_rooty()
             + self.bouton_volet.winfo_height() + 2)
        volet.geometry(f"+{x}+{y}")
        volet.bind("<Escape>", lambda event: self._fermer_volet())
        volet.transient(self.racine)
        self.volet = volet
        self._marquer_indicateurs()

    def _fermer_volet(self):
        if self.volet is not None:
            try:
                self.volet.destroy()
            except Exception:
                pass
            self.volet = None
        self.boutons_indicateurs = {}
        self.entrees_indicateurs = {}

    def appliquer_tous(self):
        """Applique toutes les lignes du volet d'un coup (bouton
        \u00ab Appliquer \u2713 \u00bb ou Entree n'importe ou dans le volet)."""
        for nom in list(self.entrees_indicateurs):
            self.appliquer_parametres(nom, silencieux=True)
        self._etat_graphique(" \u00b7 indicateurs regles \u2713")

    def appliquer_parametres(self, nom: str, silencieux: bool = False):
        """Les champs du volet : on lit les valeurs tapees a cote du
        nom et on les applique (Enter dans un champ, ou bouton)."""
        reglage = self.reglages_indicateurs.get(nom)
        if not reglage:
            return
        for parametre, entree in self.entrees_indicateurs.get(nom,
                                                              {}).items():
            texte = entree.get().strip().replace(",", ".")
            if parametre == "type":
                # Le champ du voline perso contient un NOM de fonction
                # (impulsion, croisement, force), pas un nombre.
                if texte in indicateurs.TYPES_VOLINE:
                    reglage[parametre] = texte
                continue
            try:
                valeur = float(texte)
            except ValueError:
                continue   # champ vide ou bizarre : on garde l'ancien
            if parametre == "ecarts":
                reglage[parametre] = valeur
            elif valeur >= 1:
                reglage[parametre] = int(valeur)
        self._sauver_reglages()
        self._peindre_graphique()
        self._marquer_indicateurs()
        # On rafraichit ce que VOLINE dira de ces parametres.
        self._rafraichir_champs_volet(nom)
        if not silencieux:
            self._etat_graphique(
                f" \u00b7 {self.nom_indicateur(nom)} regle \u2713")

    def _rafraichir_champs_volet(self, nom: str):
        """Reaffiche les vraies valeurs dans les champs (apres un
        arrondi, par exemple)."""
        for parametre, entree in self.entrees_indicateurs.get(nom,
                                                              {}).items():
            entree.delete(0, "end")
            entree.insert(0, str(
                self.reglages_indicateurs[nom].get(parametre, "")))

    def basculer_indicateur(self, nom: str):
        """Un clic sur le volet : l'indicateur s'allume ou s'eteint."""
        if nom not in self.reglages_indicateurs:
            return
        reglage = self.reglages_indicateurs[nom]
        reglage["actif"] = not reglage.get("actif")
        self._marquer_indicateurs()
        self._sauver_reglages()
        self._peindre_graphique()

    def _sauver_reglages(self):
        """Les reglages dans config.json : vif les retrouve au
        prochain demarrage, sans jamais toucher a ses cles eToro."""
        from voline import configuration
        configuration.enregistrer_valeurs(
            {"indicateurs": self.reglages_indicateurs})

    def _peindre_graphique(self):
        """Repeint le graphique avec les indicateurs actifs calcules
        maison. Une erreur de calcul n'efface jamais les bougies, mais
        elle ne reste plus silencieuse : le probleme s'affiche dans la
        barre d'etat (c'est comme ca qu'on a perdu du temps a deviner)."""
        if not self._bougies:
            return
        try:
            calques = indicateurs.calques(self._bougies,
                                          self.reglages_indicateurs)
        except Exception as erreur:
            calques = None
            self._etat_graphique(f" \u00b7 indicateurs en erreur : {erreur}")
        self.graphique.afficher(self._bougies, calques)

    def nom_indicateur(self, nom: str) -> str:
        """Le nom complet avec ses parametres, du style « RSI(21) »."""
        reglage = self.reglages_indicateurs.get(nom) or {}
        if nom == "mm":
            return f"MM({reglage.get('periode', 20)})"
        if nom == "bollinger":
            return (f"Bollinger({reglage.get('periode', 20)}, "
                    f"{reglage.get('ecarts', 2)} écarts)")
        if nom == "rsi":
            return f"RSI({reglage.get('periode', 14)})"
        if nom == "macd":
            return (f"MACD({reglage.get('rapide', 12)}, "
                    f"{reglage.get('lente', 26)}, {reglage.get('signal', 9)})")
        if nom == "stochastique":
            return (f"Stochastique({reglage.get('periode', 14)}, "
                    f"{reglage.get('lissage_k', reglage.get('lissage', 3))}, "
                    f"{reglage.get('lissage_d', 3)})")
        if nom == "ivol":
            return "IVOL"
        if nom == "reversal":
            return (f"Retournement({reglage.get('periode', 9)}, "
                    f"{reglage.get('lissage', 3)})")
        if nom == "voline":
            return (f"Voline {reglage.get('type', 'impulsion')}"
                    f"({reglage.get('periode', 5)})")
        return LIBELLES_INDICATEURS.get(nom, nom)

    def regler_indicateur(self, texte: str):
        """Un ordre de reglage en francais (« mets le rsi a 21 »,
        « active le macd », « desactive les bandes de bollinger »),
        vient-il de vif OU de VOLINE elle-meme. Rend une confirmation
        si l'ordre a ete execute, None si la phrase n'en etait pas une."""
        ordre = indicateurs.traduire_ordre_indicateur(texte)
        if ordre is None:
            return None
        nom = ordre["nom"]
        reglage = self.reglages_indicateurs.get(nom)
        if reglage is None:
            return None
        activer = ordre.get("activer")
        parametre = ordre["parametre"]
        valeur = ordre["valeur"]
        # « met l'impulsion a 10 » ou « active la force » : le nom cite
        # emporte aussi la fonction a brancher dans son fichier.
        if ordre.get("type"):
            reglage["type"] = ordre["type"]
        if (isinstance(valeur, (int, float)) and valeur is not None
                and valeur <= 0 and parametre != "actif"):
            return (f"Un {parametre} de {valeur:g} ne veut rien dire : "
                    "donne-moi un nombre positif.")
        if activer is not None:
            reglage["actif"] = activer
        if parametre == "type":
            reglage[parametre] = valeur   # un nom de fonction, pas un nombre
        elif parametre != "actif":
            reglage[parametre] = int(valeur) if float(valeur).is_integer() \
                else valeur
        self._marquer_indicateurs()
        self._sauver_reglages()
        self._peindre_graphique()

    def _instrument_cite(self, texte: str, k: dict):
        """Le symbole que vif cite dans sa phrase (« mets le stop de
        ma position NSDQ100 a 27500 »), traduit en identifiant eToro.
        Rend None s'il n'y a pas de symbole reconnu."""
        import re as _re
        from voline.bourse import etoro
        for candidat in _re.findall(r"\b[A-Z][A-Z0-9]{1,9}(?:-[A-Z0-9]+)?\b",
                                    texte or ""):
            identifiant = etoro.chercher_instrument_id(candidat, k)
            if identifiant is not None:
                return identifiant
        return None

    def regler_protections(self, texte: str):
        """Une demande de protection sur le compte DEMO eToro de vif
        (« mets le stop a 27500 », « take profit a 29000 », « stop
        suiveur », « retire le take profit »). Elle lit ses positions,
        choisit la bonne et envoie le reglement a eToro. Rend une
        confirmation, une question si l'ordre est flou, ou None si la
        phrase n'en etait pas une. DEMO uniquement : le compte reel de
        vif reste hors de portee, decide avec lui."""
        from voline.bourse import etoro
        from voline.bourse import protections
        # Le diagnostic : « montre mes positions demo » — elle lit le
        # compte DEMO et raconte ce qu'elle voit, ou POURQUOI elle ne
        # peut pas (cles sans permission, eToro down...).
        import re as _re2
        if (_re2.search(r"montre|liste|affiche|voir|quelles?", texte or "",
                        _re2.IGNORECASE)
                and _re2.search(r"positions?|portefeuille|trades?",
                                texte, _re2.IGNORECASE)):
            config = self._config_graphique()
            if not etoro.est_configure(config):
                return ("Je ne peux pas lire ton compte DEMO : il me "
                        "faut tes cles eToro dans config.json.")
            try:
                positions = protections.positions_ouvertes(
                    etoro.cles(config))
            except Exception as erreur:
                return (f"Je n'arrive pas a lire ton compte DEMO eToro "
                        f": {erreur}")
            return ("Voici ce que je vois sur ton compte DEMO :\n"
                    + protections.decrire_positions(positions))
        ordre = protections.traduire_ordre_protection(texte)
        if ordre is None:
            return None
        config = self._config_graphique()
        if not etoro.est_configure(config):
            return ("Je ne peux pas toucher a tes protections : je "
                    "n'ai pas tes cles eToro dans config.json.")
        k = etoro.cles(config)
        positions = protections.positions_ouvertes(k)
        instrument = self._instrument_cite(texte, k)
        position = protections.choisir_position(positions, instrument)
        if position is None:
            if not positions:
                return ("Je ne vois aucune position ouverte sur ton "
                        "compte DEMO : rien a proteger pour le "
                        "moment.")
            return ("Tu as plusieurs positions ouvertes sur ta DEMO, "
                    "dis-moi laquelle je regle (cite son symbole) :\n"
                    + protections.decrire_positions(positions))
        cible = ordre["cible"]
        supprimer = ordre["supprimer"]
        info_stop = ordre.get("stop")
        info_profit = ordre.get("profit")
        if not supprimer and \
                (info_stop is None or info_stop["valeur"] is None) and \
                (info_profit is None or info_profit["valeur"] is None):
            return ("D'accord, mais a quel prix (ou quel pourcentage "
                    "de ton entree) ?")
        # Un pourcentage se convertit depuis le prix d'entree, dans le
        # bon sens : stop de 10 % sur un achat = 10 % SOUS l'entree,
        # sur une vente = 10 % AU-DESSUS (et l'inverse pour l'objectif).
        stop = protections.convertir_protection(
            info_stop, position["sens"], position["entree"], True)
        profit = protections.convertir_protection(
            info_profit, position["sens"], position["entree"], False)
        suiveur = ordre["suiveur"] if info_stop is not None else None
        try:
            protections.modifier_protections(
                k, position["id"], stop=stop, profit=profit,
                suiveur=suiveur,
                clear_stop=supprimer and cible != "profit",
                clear_profit=supprimer and cible != "stop")
        except Exception as erreur:
            return f"Je n'ai pas reussi a regler ta protection : {erreur}"
        entree = f"{position['entree']:g}"
        if supprimer:
            quoi = "le stop" if cible == "stop" else (
                "l'objectif" if cible == "profit"
                else "le stop et l'objectif")
            return (f"C'est fait : j'ai retire {quoi} de ta position "
                    f"(entree a {entree}) sur ton compte DEMO.")
        morceaux = []
        if stop is not None:
            detail = ""
            if info_stop["pourcent"]:
                detail = f" ({info_stop['valeur']:g} % de ton entree)"
            morceaux.append(f"stop a {stop:.2f}{detail}"
                            .replace(".", ",")
                            + (" (suiveur)" if ordre["suiveur"] else ""))
        if profit is not None:
            detail = ""
            if info_profit["pourcent"]:
                detail = f" ({info_profit['valeur']:g} % de ton entree)"
            morceaux.append(f"objectif a {profit:.2f}{detail}"
                            .replace(".", ","))
        return ("C'est fait : sur ta position DEMO (entree a "
                f"{entree}), je viens de poser "
                + " et ".join(morceaux) + ".")
        nom_complet = self.nom_indicateur(nom)
        if not reglage.get("actif"):
            return (f"C'est fait : {nom_complet} est regle, mais pas "
                    "affiche (clique sur le volet, ou dis « active "
                    f"{LIBELLES_INDICATEURS.get(nom, nom)} »).")
        return f"C'est fait : {nom_complet} est maintenant sur le graphique."

    def charger_graphique(self):
        """Demande les bougies a eToro, dans un fil a part pour ne pas
        geler la fenetre pendant le telechargement (connexion 4G)."""
        if self._chargement_graphique:
            return
        symbole = self.champ_symbole.get().strip().upper() or SYMBOLE_DEFAUT
        intervalle = self.intervalle
        self._chargement_graphique = True
        self.etat_graphique.configure(text="chargement...")
        threading.Thread(target=self._telecharger_graphique,
                         args=(symbole, intervalle), daemon=True).start()

    def _telecharger_graphique(self, symbole: str, intervalle: str):
        try:
            bougies = self._bougies_de_la_source(symbole, intervalle)
            identifiant = self._identifiant_flux(symbole)
        except Exception as erreur:
            bougies, erreur_texte, identifiant = None, str(erreur), None
        else:
            erreur_texte = None
        self.racine.after(0, self._afficher_bougies, symbole, intervalle,
                          bougies, erreur_texte, identifiant)

    def _identifiant_flux(self, symbole: str):
        """L'identifiant numerique eToro du symbole, cherche une seule
        fois puis retenu (les identifiants ne changent jamais)."""
        if symbole in self._identifiants:
            return self._identifiants[symbole]
        from voline.bourse import etoro
        identifiant = etoro.chercher_instrument_id(
            symbole, etoro.cles(self._config_graphique()))
        if identifiant is not None:
            self._identifiants[symbole] = identifiant
        return identifiant

    def _bougies_de_la_source(self, symbole: str, intervalle: str):
        """La source des prix de Stella : eToro, et uniquement eToro.
        C'est la ou vif trade, c'est la seule robinetterie conservee."""
        from voline.bourse import etoro
        config = self._config_graphique()
        if not etoro.est_configure(config):
            raise RuntimeError(
                "eToro n'est pas configure : ajoute etoro_api_key et "
                "etoro_user_key dans config.json.")
        return etoro.telecharger_chandeliers(symbole, intervalle, config)

    def _config_graphique(self):
        if hasattr(self.discussion, "config"):
            return self.discussion.config
        from voline.configuration import charger_config
        return charger_config()

    def _afficher_bougies(self, symbole: str, intervalle: str,
                          bougies, erreur_texte, identifiant=None):
        # La demande peut etre perimee si vif a change de symbole entre
        # temps : dans ce cas on ignore la reponse.
        self._chargement_graphique = False
        if (symbole != self.champ_symbole.get().strip().upper()
                or intervalle != self.intervalle):
            return
        if erreur_texte:
            self.etat_graphique.configure(text="echec")
            self.graphique.message(
                f"Impossible de charger {symbole} :\n{erreur_texte}\n\n"
                "Le graphique ressayera tout seul dans 30 secondes.")
        else:
            self._bougies = list(bougies)
            self._peindre_graphique()
            self._rafraichir_capital()
            self._essayer_decision()
            self._etat_graphique()
            # La bougie vit maintenant en direct : on ouvre le flux.
            self._demarrer_flux(symbole, intervalle, identifiant)
        self._programmer_maj_graphique()

    def _etat_graphique(self, suffixe: str = ""):
        symbole = self.champ_symbole.get().strip().upper() or SYMBOLE_DEFAUT
        # La variation sur toutes les bougies chargees, comme la
        # periode qu'eToro affiche : "+0,45 %" a cote du symbole.
        from voline.bourse import vue
        pourcent = vue.variation_texte(self._bougies)
        morceau = f" \u00b7 {pourcent}" if pourcent else ""
        texte = (f"{symbole} \u00b7 {self.intervalle} \u00b7 "
                 f"{len(self._bougies)} bougies{morceau}{suffixe}")
        self.etat_graphique.configure(text=texte)

    def _programmer_maj_graphique(self):
        """Un seul rafraichissement automatique a la fois : on annule
        l'ancien rendez-vous avant d'en prendre un nouveau."""
        if self._maj_auto is not None:
            try:
                self.racine.after_cancel(self._maj_auto)
            except Exception:
                pass
        self._maj_auto = self.racine.after(DELAI_MAJ_MS,
                                           self.charger_graphique)

    # ---- le flux temps reel (WebSocket eToro) --------------------------------

    def _demarrer_flux(self, symbole: str, intervalle: str, identifiant):
        """Ouvre (ou rouvre) le tuyau des prix en direct. Sans
        identifiant, ou si le paquet websocket-client manque, le
        graphique reste au rafraichissement de 30 secondes."""
        self._arreter_flux()
        if not identifiant:
            return
        from voline.bourse import etoro, etoro_flux
        k = etoro.cles(self._config_graphique())
        cle = (symbole, intervalle)
        arret = threading.Event()
        self._flux_arret = arret
        self._flux_cle = cle
        self._flux = etoro_flux.FluxEtoro(
            k["api_key"], k["user_key"], identifiant,
            sur_prix=lambda prix: self.racine.after(
                0, self._prix_vivant, prix),
            sur_etat=lambda texte: self.racine.after(
                0, self._etat_flux, texte),
            arret=arret)
        self._flux.start()

    def _arreter_flux(self):
        if self._flux_arret is not None:
            self._flux_arret.set()
        self._flux = None
        self._flux_arret = None
        self._flux_cle = None

    def _prix_vivant(self, prix: dict):
        """Un prix arrive du tuyau : la derniere bougie respire, et on
        repeint (modere : au plus 3 peintures par seconde)."""
        if not self._bougies:
            return
        self._bougies = etoro_flux.faire_vivre(self._bougies, prix)
        self._dernier_prix_vivant = prix["dernier"]
        maintenant = time.monotonic()
        if maintenant - self._derniere_peinture < 0.3:
            return
        self._derniere_peinture = maintenant
        self._peindre_graphique()
        self._rafraichir_capital()
        # La vraie decision vient de son cerveau a intervalles
        # reguliers : plus aucun filet automatique (decide par vif,
        # elle est libre de gerer son argent comme elle l'entend).
        self._essayer_decision()
        valeur = prix["dernier"]
        self._etat_graphique(
            f" \u00b7 {valeur:.2f} \u00b7 en direct")

    def _etat_flux(self, texte: str):
        # Un mot du fil du flux (connexion, reprise...) : on le montre
        # doucement, sans ecraser le nombre de bougies.
        if texte == "temps reel connecte":
            self._etat_graphique(" \u00b7 en direct")
        elif "reprise" in texte or "indisponible" in texte or "refuse" in texte:
            self._etat_graphique(f" \u00b7 {texte}")

    # ---- zone capital virtuel (etape 4 : ses positions) ----------------------

    def _construire_capital(self, cadre):
        ligne = tk.Frame(cadre, bg=COULEURS["panneau"])
        ligne.pack(fill="x", padx=10, pady=(0, 2))
        self.etat_capital = tk.Label(ligne, text="", font=("Segoe UI", 20,
                                                            "bold"),
                                     fg=COULEURS["texte"],
                                     bg=COULEURS["panneau"])
        self.etat_capital.pack(side="left")
        tk.Label(ligne, text="  son capital \u00e0 elle, elle d\u00e9cide",
                 font=POLICE_PETITE, fg=COULEURS["sombre"],
                 bg=COULEURS["panneau"]).pack(side="left", pady=(10, 0))
        ligne2 = tk.Frame(cadre, bg=COULEURS["panneau"])
        ligne2.pack(fill="x", padx=10, pady=(0, 2))
        self.etat_positions = tk.Label(ligne2, text="", font=POLICE_PETITE,
                                       fg=COULEURS["sombre"],
                                       bg=COULEURS["panneau"],
                                       justify="left", anchor="w")
        self.etat_positions.pack(side="left", fill="x", expand=True)
        # Si elle a tout perdu, vif peut la recharger d'un clic : ses
        # 1 000 euros repartent, comme une cagnotte qu'on remplit.
        tk.Button(ligne2, text="Lui redonner 1 000 \u20ac",
                  command=self.recapitaliser, relief="flat",
                  cursor="hand2", font=POLICE_PETITE,
                  bg=COULEURS["panneau_clair"], fg=COULEURS["sombre"],
                  activebackground=COULEURS["violet"],
                  activeforeground="white").pack(side="right")
        # L'historique de ses trades, juste a cote de son argent :
        # les positions ouvertes au-dessus, les trades fermes dessous.
        self.liste_trades = tk.Listbox(
            cadre, height=6, font=POLICE_PETITE, borderwidth=0,
            highlightthickness=0, activestyle="none",
            bg=COULEURS["panneau"], fg=COULEURS["sombre"])
        self.liste_trades.pack(fill="x", padx=10, pady=(0, 10))
        self._rafraichir_capital()

    def _rafraichir_capital(self):
        """Son argent en direct : fortune, cash, positions, profit."""
        from voline.bourse import portefeuille
        prix = self._dernier_prix_vivant
        if prix is None and self._bougies:
            prix = self._bougies[-1].get("fermeture")
        fortune = self.portefeuille.valeur_totale(prix)
        profit = fortune - self.portefeuille.valeur_totale(None) \
            if self.portefeuille.positions else 0.0
        gagne = fortune - self.portefeuille.capital_initial
        self.etat_capital.configure(
            text=f"{fortune:,.2f} \u20ac".replace(",", " ").replace(".", ","),
            fg=COULEURS["vert"] if gagne >= 0 else COULEURS["rouge"])
        texte = f"cash {self.portefeuille.capital:,.2f} \u20ac".replace(",", " ")\
            .replace(".", ",")
        if self.portefeuille.positions:
            texte += (f"  \u00b7  {len(self.portefeuille.positions)} position(s) "
                      f"({profit:+,.2f} \u20ac)".replace(",", " ")
                      .replace(".", ","))
        gagnes_fermes = sum(t["profit"] for t in self.portefeuille.historique)
        texte += (f"  \u00b7  trades fermes : {gagnes_fermes:+,.2f} \u20ac"
                  .replace(",", " ").replace(".", ","))
        self.etat_positions.configure(text=texte)
        self._rafraichir_liste_trades()

    def _rafraichir_liste_trades(self):
        """Ses trades en direct : les positions ouvertes au-dessus,
        l'historique des trades fermes en dessous."""
        liste = self.liste_trades
        liste.delete(0, "end")
        prix = self._dernier_prix_vivant
        if prix is None and self._bougies:
            prix = self._bougies[-1].get("fermeture")
        for position in self.portefeuille.positions:
            variation = (prix - position["prix_entree"]) \
                / position["prix_entree"] * 100.0 if prix else 0.0
            couleur = COULEURS["vert"] if variation >= 0 else COULEURS["rouge"]
            liste.insert("end", f"\u25cf {position['symbole']}  "
                                f"{position['montant']:,.2f} \u20ac ".replace(",", " ")
                                .replace(".", ",")
                                + f"({variation:+.1f} %)")
            liste.itemconfig("end", fg=couleur)
        for trade in reversed(self.portefeuille.historique[-20:]):
            profit = trade["profit"]
            couleur = COULEURS["vert"] if profit >= 0 else COULEURS["rouge"]
            signe = "\u2713" if profit >= 0 else "\u2717"
            liste.insert("end", f"{signe} {trade['symbole']}  "
                                f"{profit:+,.2f} \u20ac".replace(",", " ")
                                .replace(".", ","))
            liste.itemconfig("end", fg=couleur)
        if not liste.size():
            liste.insert("end", "(pas encore de trade)")

    def recapitaliser(self):
        """Le clic de vif : elle repart avec ses 1 000 euros. Elle le
        sait (le message passe dans le tchat), et son porte-monnaie se
        repeint."""
        montant, message = self.portefeuille.recapitaliser()
        if not montant:
            self._rafraichir_capital()
            return
        self._rafraichir_capital()
        self.afficher(message, "systeme")

    # ---- son vrai compte eToro (lecture seule) -------------------------------

    def _construire_compte(self, cadre):
        self._chargement_compte = False
        self._fermeture_en_cours = False
        self._tache_compte = None
        ligne = tk.Frame(cadre, bg=COULEURS["panneau"])
        ligne.pack(fill="x", padx=10, pady=(0, 2))
        self.etat_compte = tk.Label(ligne, text="", font=("Segoe UI", 14,
                                                          "bold"),
                                    fg=COULEURS["texte"],
                                    bg=COULEURS["panneau"])
        self.etat_compte.pack(side="left")
        # Ce qu'il gagne ou perd, EN FLOTTANT, raconte a cote du solde.
        self.etat_profit = tk.Label(ligne, text="", font=POLICE_PETITE,
                                    bg=COULEURS["panneau"])
        self.etat_profit.pack(side="left", padx=(10, 0), pady=(6, 0))
        # Et ce qu'il a REALISE (trades fermes) + le total du jour :
        # a cote du solde, comme demande, en vert ou rouge.
        self.etat_realise = tk.Label(ligne, text="", font=POLICE_PETITE,
                                     bg=COULEURS["panneau"])
        self.etat_realise.pack(side="left", padx=(8, 0), pady=(6, 0))
        self.etat_jour = tk.Label(ligne, text="", font=POLICE_PETITE,
                                  bg=COULEURS["panneau"])
        self.etat_jour.pack(side="left", padx=(8, 0), pady=(6, 0))
        tk.Label(ligne, text="  tes clics, son affichage",
                 font=POLICE_PETITE, fg=COULEURS["sombre"],
                 bg=COULEURS["panneau"]).pack(side="left", pady=(6, 0))
        tk.Button(ligne, text="Rafra\u00eechir",
                  command=self.charger_compte, relief="flat",
                  cursor="hand2", font=POLICE_PETITE,
                  bg=COULEURS["panneau_clair"], fg=COULEURS["sombre"],
                  activebackground=COULEURS["violet"],
                  activeforeground="white").pack(side="right")
        # L'heure de la derniere mise a jour : la preuve visible que le
        # panneau vit tout seul (toutes les 15 secondes).
        self.etat_maj = tk.Label(ligne, text="", font=POLICE_PETITE,
                                 fg=COULEURS["sombre"],
                                 bg=COULEURS["panneau"])
        self.etat_maj.pack(side="right", padx=(0, 8), pady=(6, 0))
        # Une RANGE par position : la ligne + une petite croix rouge
        # pour fermer d'un clic (SA main, comme Achat/Vente).
        self.cadre_positions = tk.Frame(cadre, bg=COULEURS["panneau"])
        self.cadre_positions.pack(fill="x", padx=10, pady=(0, 10))
        self.charger_compte()

    def charger_compte(self, auto=False):
        """Son compte REEL, dans un fil a part (comme le graphique :
        jamais geler la fenetre pendant le telechargement en 4G).
        `auto` = le rafraichissement tout seul : plus discret, et il
        n'ecrase JAMAIS le panneau par une erreur passagere."""
        if self._chargement_compte:
            return
        from voline.bourse import compte
        config = self._config_graphique()
        if not compte.est_configure(config):
            if not auto:
                self._afficher_compte(None, self._consigne_cles_reel())
            return
        self._chargement_compte = True
        if not auto:
            self.etat_compte.configure(text="chargement...")
        threading.Thread(target=self._telecharger_compte, args=(auto,),
                         daemon=True).start()

    def _reprogrammer_compte(self):
        """Le temps reel : le panneau se rafraichit tout seul toutes
        les 15 secondes (dans le quota eToro : 4 demandes/minute)."""
        if self._tache_compte is not None:
            try:
                self.racine.after_cancel(self._tache_compte)
            except Exception:
                pass
        self._tache_compte = self.racine.after(
            15000, lambda: self.charger_compte(auto=True))

    def _consigne_cles_reel(self):
        """Le message quand la cle Reel ne se fait pas voir — mais
        PRECIS : dit quel config.json a ete lu, s'il se lit, et quelles
        cles eToro il contient vraiment. Fini le flou."""
        import json
        from voline import configuration
        from voline.bourse import compte
        chemin = configuration.resoudre_chemin("config.json")
        if not os.path.isfile(chemin):
            return compte.diagnostic_config(chemin, contenu=None)
        try:
            with open(chemin, "r", encoding="utf-8") as fichier:
                lu = json.load(fichier)
        except ValueError as erreur:
            return compte.diagnostic_config(chemin,
                                            erreur=f"JSON casse ({erreur})")
        except OSError as erreur:
            return compte.diagnostic_config(chemin, erreur=str(erreur))
        if not isinstance(lu, dict):
            return compte.diagnostic_config(
                chemin, erreur="le fichier ne contient pas un objet JSON "
                               "en accolades")
        return compte.diagnostic_config(chemin, contenu=lu)

    def _telecharger_compte(self, auto=False):
        from voline.bourse import compte
        k = compte.cles_reel(self._config_graphique())
        try:
            compte_lu = compte.lire_compte(k)
            noms = compte.noms_instruments(
                [p["instrument"] for p in compte_lu["positions"]], k)
            # LE P/L OFFICIEL : il vit dans /real/pnl, pas dans le
            # portefeuille (c'est pour ca que le panneau est reste
            # muet). On colle le chiffre d'eToro sur chaque position
            # qui n'en a pas encore. Si l'appel bute, le reste vit.
            pnl = {"total": None, "par_position": {}}
            try:
                pnl = compte.lire_pnl(k)
                for p in compte_lu["positions"]:
                    if p["gagne"] is None and p["id"] in pnl["par_position"]:
                        p["gagne"] = pnl["par_position"][p["id"]]
            except Exception:
                pass
            # Les trades FERMES (gains realises) : si eToro boude sur
            # cet appel-la, le reste du panneau ne meurt pas avec.
            historique = []
            try:
                historique = compte.lire_historique(k)
                manquants = [t["instrument"] for t in historique
                             if t["instrument"] not in noms]
                if manquants:
                    noms.update(compte.noms_instruments(manquants, k))
            except Exception:
                historique = []
        except Exception as erreur:
            self.racine.after(0, self._afficher_compte, None, str(erreur),
                              auto)
            return
        self.racine.after(0, self._afficher_compte,
                          (compte_lu, noms, historique, pnl), None, auto)

    def _afficher_compte(self, paquet, erreur_texte, auto=False):
        """Le resultat arrive du fil : on repeint le panneau ici, sur
        le fil de l'interface. Les erreurs se voient DANS le panneau
        (jamais avalees en silence) — SAUF en rafraichissement auto :
        la on garde le panneau precedent plutot que de l'effacer pour
        un rate passager de la 4G."""
        self._chargement_compte = False
        self._reprogrammer_compte()
        for enfant in self.cadre_positions.winfo_children():
            enfant.destroy()
        if erreur_texte:
            if auto:
                return   # le panneau d'avant reste affiche
            self.etat_compte.configure(text="echec", fg=COULEURS["rouge"])
            tk.Label(self.cadre_positions, text=erreur_texte,
                     font=POLICE_PETITE, fg=COULEURS["rouge"],
                     bg=COULEURS["panneau"],
                     justify="left").pack(anchor="w")
            return
        from voline.bourse import compte
        compte_lu, noms, historique, pnl = paquet
        self.etat_compte.configure(text=compte.solde_texte(compte_lu),
                                   fg=COULEURS["texte"])
        self.etat_maj.configure(
            text=f"maj {time.strftime('%H:%M:%S')}")
        # Son gain/perte FLOTTANT total : le chiffre OFFICIEL d'eToro
        # (/real/pnl) s'il est la, sinon notre calcul maison.
        flottant = None
        if pnl.get("total") is not None:
            flottant = compte.profit_texte({"gagne": pnl["total"]})
        if flottant is None:
            flottant = compte.profit_total_texte(compte_lu)
        if flottant is not None:
            couleur = COULEURS["vert"] if flottant.startswith("+") \
                else COULEURS["rouge"]
            self.etat_profit.configure(text=f"P/L {flottant}",
                                       fg=couleur)
        else:
            self.etat_profit.configure(text="")
        positions = compte_lu.get("positions", [])
        if positions:
            for p in positions:
                self._rangee_position(p, noms)
        else:
            tk.Label(self.cadre_positions, text="(aucune position ouverte)",
                     font=POLICE_PETITE, fg=COULEURS["sombre"],
                     bg=COULEURS["panneau"]).pack(anchor="w")
            if compte_lu.get("miroirs"):
                tk.Label(self.cadre_positions,
                         text=f"(+ {compte_lu['miroirs']} copie(s) de trading)",
                         font=POLICE_PETITE, fg=COULEURS["sombre"],
                         bg=COULEURS["panneau"]).pack(anchor="w")
        # Ses gains REALISES + le total DU JOUR, a cote du solde :
        # ce qui est vraiment rentre dans le compte, aujourd'hui et en
        # tout (distingue du flottant d'au-dessus).
        realise = compte.profit_total_texte({"positions": historique}) \
            if historique else None
        if realise is not None:
            couleur = COULEURS["vert"] if realise.startswith("+") \
                else COULEURS["rouge"]
            self.etat_realise.configure(text=f"réalisé {realise}",
                                        fg=couleur)
        else:
            self.etat_realise.configure(text="")
        jour = compte.profit_du_jour(historique) if historique else None
        if jour is not None:
            couleur = COULEURS["vert"] if jour.startswith("+") \
                else COULEURS["rouge"]
            self.etat_jour.configure(text=f"jour {jour}", fg=couleur)
        else:
            self.etat_jour.configure(text="")
        if historique:
            tk.Label(self.cadre_positions, text="— fermés —",
                     font=POLICE_PETITE, fg=COULEURS["sombre"],
                     bg=COULEURS["panneau"]).pack(anchor="w", pady=(4, 0))
            for trade in historique:
                self._rangee_historique(trade, noms)

    def _rangee_historique(self, trade, noms):
        """Une ligne de trade ferme : vert si gagnant, rouge si perdant.
        Pas de croix ici : c'est deja de l'histoire."""
        from voline.bourse import compte
        rangee = tk.Frame(self.cadre_positions, bg=COULEURS["panneau"])
        rangee.pack(fill="x")
        flottant = compte.profit_texte(trade)
        couleur = COULEURS["sombre"]
        if flottant is not None:
            couleur = COULEURS["vert"] if flottant.startswith("+") \
                else COULEURS["rouge"]
        tk.Label(rangee, text=compte.ligne_historique(trade, noms),
                 font=POLICE_PETITE, fg=couleur,
                 bg=COULEURS["panneau"]).pack(side="left")

    def _rangee_position(self, position, noms):
        """Une ligne de position + SA petite croix rouge : vif ferme
        d'un clic (SA main, jamais une decision de VOLINE)."""
        from voline.bourse import compte
        rangee = tk.Frame(self.cadre_positions, bg=COULEURS["panneau"])
        rangee.pack(fill="x")
        flottant = compte.profit_texte(position)
        couleur = COULEURS["sombre"]
        if flottant is not None:
            couleur = COULEURS["vert"] if flottant.startswith("+") \
                else COULEURS["rouge"]
        tk.Label(rangee, text=compte.ligne_position(position, noms),
                 font=POLICE_PETITE, fg=couleur,
                 bg=COULEURS["panneau"]).pack(side="left")
        nom = noms.get(position["instrument"],
                       f"instrument {position['instrument']}")
        tk.Button(rangee, text="\u2715", relief="flat", cursor="hand2",
                  font=POLICE_PETITE, padx=4, fg=COULEURS["rouge"],
                  bg=COULEURS["panneau"],
                  activebackground=COULEURS["panneau_clair"],
                  activeforeground=COULEURS["rouge"],
                  command=lambda: self.clic_fermer(
                      position["id"], nom,
                      position["instrument"])).pack(side="right")

    def clic_fermer(self, position_id, nom, instrument_id):
        """La croix : vif ferme SA position d'un clic. Comme Achat et
        Vente, c'est SA main — le cerveau ne l'appelle jamais. Toute
        erreur se raconte dans le tchat (jamais un silence)."""
        try:
            from voline.bourse import compte
            config = self._config_graphique()
            if not compte.est_configure(config):
                self.afficher("Pour fermer une position, il me faut ta "
                              "cle Reel (Lecture + Ecriture) dans "
                              "config.json.", "systeme")
                return
            if self._fermeture_en_cours:
                self.afficher("Une fermeture est deja en cours : un "
                              "instant.", "systeme")
                return
            self._fermeture_en_cours = True
            self.afficher(f"\u00b7 Fermeture de {nom} (position n\u00b0 "
                          f"{position_id}) : parti (ton clic, ta main).",
                          "systeme")
            threading.Thread(target=self._fermer_position_fond,
                             args=(config, position_id, nom, instrument_id),
                             daemon=True).start()
        except Exception as erreur:
            self._fermeture_en_cours = False
            self.afficher(f"\u274c La croix a bute : {erreur}", "systeme")

    def _fermer_position_fond(self, config, position_id, nom,
                              instrument_id):
        from voline.bourse import compte, ordres
        k = compte.cles_reel(config)
        try:
            reponse = ordres.fermer_position(k, position_id, instrument_id)
        except Exception as erreur:
            self.racine.after(0, self._apres_fermeture,
                              position_id, nom, None, str(erreur))
            return
        self.racine.after(0, self._apres_fermeture,
                          position_id, nom, reponse, None)

    def _apres_fermeture(self, position_id, nom, reponse, erreur):
        """Le sort de la fermeture se voit dans le tchat, et le panneau
        se met a jour tout seul quelques secondes plus tard."""
        self._fermeture_en_cours = False
        import json
        if erreur:
            self.afficher(f"\u274c Fermeture impossible ({nom}) : {erreur}",
                          "systeme")
            return
        try:
            cru = json.dumps(reponse, ensure_ascii=False)[:300]
        except (TypeError, ValueError):
            cru = str(reponse)[:300]
        self.afficher(f"\U0001f534 {nom} : fermeture demandee (position "
                      f"n\u00b0 {position_id}, ton clic, ta main).\n"
                      f"\u00b7 reponse eToro : {cru}\n"
                      "\u00b7 eToro la traite en quelques secondes : le "
                      "panneau se rafraichit tout seul.", "systeme")
        self.charger_compte()
        # eToro debite la fermeture en plusieurs secondes (ordre
        # asynchrone) : on reverifie PLUSIEURS fois (2 s, 6 s, 12 s)
        # au lieu d'une seule, pour que la position disparaisse du
        # panneau sans jamais avoir a cliquer Rafraichir a la main.
        for delai in (2.0, 6.0, 12.0):
            minuteur = threading.Timer(
                delai, lambda: self.racine.after(0, self.charger_compte))
            minuteur.daemon = True
            minuteur.start()

    # ---- le one-clic trading de vif (SA main) ------------------------------

    def _montant_un_clic(self):
        """Le montant tape par vif ("50" ou "50,5") en float, ou None
        avec un message visible si c'est du n'importe quoi."""
        brut = self.champ_montant.get().strip().replace(",", ".")
        try:
            montant = float(brut)
        except ValueError:
            self.etat_graphique.configure(text="montant invalide")
            return None
        if montant <= 0:
            self.etat_graphique.configure(text="montant invalide")
            return None
        return montant

    def clic_trader(self, achat: bool):
        """LE clic de vif sur Achat / Vente : un ordre REEL part tout
        de suite (son choix : vrai un-clic, zero confirmation). Anti
        double-clic inclus : un ordre a la fois, jamais deux par
        accident. Tourne dans un fil : jamais geler la fenetre."""
        if self._ordre_en_cours:
            return
        try:
            self._lancer_ordre(achat)
        except Exception as erreur:
            # JAMAIS de clic silencieux : si le bouton bute, le tchat
            # le dit (tkinter avale sinon les erreurs sans un mot).
            self._ordre_en_cours = False
            self.afficher(f"\u274c Le bouton a bute : {erreur}", "systeme")

    def _prix_du_champ(self, champ):
        """Un prix tape par vif ("23750" ou "23 750,5", vide = aucun)
        en float, ou None avec un message visible."""
        brut = champ.get().strip().replace(",", ".").replace(" ", "")
        if not brut:
            return None
        try:
            prix = float(brut)
        except ValueError:
            self.etat_graphique.configure(text="prix invalide")
            return "invalide"   # distinct de None (= pas de protection)
        if prix <= 0:
            return None   # vide de sens : pas de protection a ce niveau
        return prix

    def _lancer_ordre(self, achat: bool):
        from voline.bourse import compte, ordres
        montant = self._montant_un_clic()
        if montant is None:
            return
        prix_stop = self._prix_du_champ(self.champ_stop)
        if prix_stop == "invalide":
            return
        prix_objectif = self._prix_du_champ(self.champ_objectif)
        if prix_objectif == "invalide":
            return
        config = self._config_graphique()
        if not compte.est_configure(config):
            self.afficher("Pour trader en un clic, il me faut ta cle "
                          "Reel (Lecture + Ecriture) dans config.json : "
                          "etoro_api_key_reel et etoro_user_key_reel.",
                          "systeme")
            return
        symbole = self.champ_symbole.get().strip().upper() or SYMBOLE_DEFAUT
        self._ordre_en_cours = True
        sens = "ACHAT" if achat else "VENTE"
        protections = ""
        if prix_stop is not None:
            protections += f" stop {prix_stop:g}"
        if prix_objectif is not None:
            protections += f" objectif {prix_objectif:g}"
        self.etat_graphique.configure(
            text=f"ordre {sens} {montant:g} $ (x{self.levier_choisi.get()})"
                 f"{protections} en cours...")
        threading.Thread(target=self._envoyer_ordre,
                         args=(config, symbole, montant, achat,
                               self.levier_choisi.get(),
                               prix_stop, prix_objectif),
                         daemon=True).start()

    def _envoyer_ordre(self, config, symbole, montant, achat, levier,
                       prix_stop, prix_objectif):
        from voline.bourse import compte, etoro, ordres
        k = compte.cles_reel(config)
        identifiant = None
        # Le dernier prix du graphique : il sert a placer le stop de
        # securite quand eToro l'exige (levier > 1, vente) et a
        # verifier que le stop/objectif tapes sont du bon cote.
        prix = self._dernier_prix_vivant \
            or (self._bougies[-1].get("fermeture") if self._bougies
                else None)
        try:
            identifiant = self._identifiant_flux(symbole)
            if identifiant is None:
                raise RuntimeError(
                    f"Je ne trouve pas le symbole {symbole} chez eToro : "
                    "verifie son orthographe (ex. NSDQ100, BTC, AAPL).")
            reponse = ordres.ouvrir_ordre(k, identifiant, montant, achat,
                                          levier, prix,
                                          prix_stop, prix_objectif)
        except Exception as erreur:
            self.racine.after(0, self._apres_ordre, symbole, montant,
                              achat, identifiant, None, str(erreur), prix,
                              prix_stop, prix_objectif)
            return
        self.racine.after(0, self._apres_ordre, symbole, montant,
                          achat, identifiant, reponse, None, prix,
                          prix_stop, prix_objectif)

    def _apres_ordre(self, symbole, montant, achat, identifiant,
                     reponse, erreur, prix=None, prix_stop=None,
                     prix_objectif=None):
        """Le retour de l'ordre arrive du fil : on raconte TOUT dans le
        tchat (ordre parti, prix, erreurs ET protections), jamais un
        silence."""
        import json
        self._ordre_en_cours = False
        sens = "Achat" if achat else "Vente"
        qui = f" (instrument n\u00b0 {identifiant})" if identifiant else ""
        if erreur:
            self.etat_graphique.configure(text="echec ordre")
            self.afficher(f"\u274c {sens} non passe{qui} : {erreur}",
                          "systeme")
            return
        # Ses habitudes sont retenues d'une session a l'autre.
        from voline import configuration
        habitudes = {"montant_un_clic": montant,
                     "levier_un_clic": int(self.levier_choisi.get() or 1)}
        if prix_stop is not None:
            habitudes["prix_stop_un_clic"] = prix_stop
        if prix_objectif is not None:
            habitudes["prix_objectif_un_clic"] = prix_objectif
        configuration.enregistrer_valeurs(habitudes)
        self.etat_graphique.configure(
            text=f"{sens} {montant:g} $ envoy\u00e9")
        identifiant_ordre = ""
        statut = ""
        if isinstance(reponse, dict):
            identifiant_ordre = str(reponse.get("orderId")
                                    or reponse.get("OrderID") or "")
            statut = str(reponse.get("orderStatus")
                         or reponse.get("OrderStatus") or "")
        # eToro peut ACCEPTER la demande mais REJETER l'ordre dans sa
        # reponse (ordreStatus "Rejected"...) : on n'annonce plus
        # « passe » sans avoir LUI la reponse de sa propre bouche.
        if statut and "reject" in statut.lower():
            extrait = json.dumps(reponse, ensure_ascii=False)[:300]
            self.etat_graphique.configure(text="ordre refuse")
            self.afficher(
                f"\u274c {sens} de {montant:g} $ REFUSE par eToro. "
                f"Sa reponse : {extrait}", "systeme")
            return
        coeur = (f"\U0001f7e2 {sens} R\u00c9EL pass\u00e9 : {montant:g} $ "
                 f"de {symbole}{qui} (ton clic, ta main).")
        if identifiant_ordre:
            coeur += f" Ordre n\u00b0 {identifiant_ordre}."
        # Les protections, dites avec leurs PRIX : ceux tapes par vif,
        # ou le stop de securite des que eToro l'exige (levier > 1 ou
        # vente).
        from voline.bourse import ordres
        morceaux = []
        if prix_stop is not None:
            morceaux.append(f"Stop a {prix_stop:,.2f}"
                            .replace(",", " ").replace(".", ","))
        elif prix and (int(self.levier_choisi.get() or 1) > 1
                       or not achat):
            morceaux.append(
                f"Stop de securite a "
                f"{ordres.prix_stop_auto(float(prix), achat):,.2f}"
                .replace(",", " ").replace(".", ","))
        if prix_objectif is not None:
            morceaux.append(f"objectif a {prix_objectif:,.2f}"
                            .replace(",", " ").replace(".", ","))
        if morceaux:
            coeur += " " + " \u00b7 ".join(morceaux) + "."
        if statut:
            coeur += f" Statut eToro : {statut}."
        # La reponse brute (courte) se voit TOUJOURS : plus jamais un
        # « ca a marche » pris sur le foi d'un silence.
        try:
            extrait = json.dumps(reponse, ensure_ascii=False)[:300]
        except (TypeError, ValueError):
            extrait = str(reponse)[:300]
        self.afficher(coeur + f"\n\u00b7 reponse eToro : {extrait}",
                      "systeme")
        # Et le panneau compte se rafraichit tout seul : le trade
        # apparait sous ses yeux sans attendre un clic.
        self.charger_compte()
        # ORDRES EVANOUIS, adieu : quelques secondes apres
        # l'acceptation, on redemande a eToro ce que devient l'ordre
        # (statut, position ouverte, rejet tardif) — plus jamais un
        # orderId perdu de vue.
        if identifiant_ordre:
            minuteur = threading.Timer(
                5.0, self._verifier_ordre, args=(identifiant_ordre,))
            minuteur.daemon = True
            minuteur.start()

    def _verifier_ordre(self, order_id):
        """Le suivi d'ordre, dans un fil (jamais sur l'interface) : on
        demande a eToro le sort de l'ordre, par son numero."""
        from voline.bourse import compte, ordres
        try:
            k = compte.cles_reel(self._config_graphique())
            etat = ordres.interroger_ordre(k, order_id)
        except Exception as erreur:
            self.racine.after(0, self._apres_verif_ordre,
                              order_id, None, str(erreur))
            return
        self.racine.after(0, self._apres_verif_ordre,
                          order_id, etat, None)

    def _apres_verif_ordre(self, order_id, etat, erreur):
        """Le sort de l'ordre se voit dans le tchat : statut, position
        creee, ou la raison d'un rejet tardif."""
        if erreur:
            self.afficher(f"\u00b7 Ordre n\u00b0 {order_id} : impossible de "
                          f"savoir son sort ({erreur})", "systeme")
            return
        import json
        try:
            texte = json.dumps(etat, ensure_ascii=False)[:400]
        except (TypeError, ValueError):
            texte = str(etat)[:400]
        cru = texte.lower()
        if "reject" in cru:
            self.afficher(f"\u274c Ordre n\u00b0 {order_id} REJETE par eToro. "
                          f"Sa reponse : {texte}", "systeme")
        elif "positionid" in cru or "position_id" in cru:
            self.afficher(f"\U0001f7e2 Ordre n\u00b0 {order_id} execute : la "
                          f"position est ouverte.\n\u00b7 detail : {texte}",
                          "systeme")
            self.charger_compte()
        else:
            self.afficher(f"\u00b7 Ordre n\u00b0 {order_id} : {texte}",
                          "systeme")

    # ---- sa vie de gerante (trades papier autonomes) --------------------------

    def _essayer_decision(self, force: bool = False):
        """Elle gere toute seule : au plus une consultation de son
        cerveau toutes les deux minutes (on ne lui donne pas de
        regles, elle lit les indicateurs et elle pense). Tourne dans
        un fil : le cerveau met des secondes a repondre."""
        maintenant = time.monotonic()
        if not force and maintenant - self._derniere_decision < 120.0:
            return
        if maintenant < self._cooldown_trade or not self._bougies:
            return
        if self._gestion_en_cours or self.discussion.cerveau is None:
            return
        self._derniere_decision = maintenant
        self._gestion_en_cours = True
        threading.Thread(target=self._decider_en_fond,
                         daemon=True).start()

    def _decider_en_fond(self):
        from voline.bourse import vue
        try:
            briefing = (self._vue_marche() + "\n"
                        + "\n".join(vue.lectures_indicateurs(self._bougies)))
            phrase = self.discussion.consulter_gestion(briefing)
        except Exception:
            phrase = ""
        self.racine.after(0, self._appliquer_decision, phrase)

    def _appliquer_decision(self, phrase: str):
        """Sa phrase de gestion arrive du cerveau : si elle contient
        un ordre (« j'achete 300 euros », « je ferme ma position »),
        la main l'execute et l'annonce. Sinon elle attendait : rien."""
        self._gestion_en_cours = False
        if not phrase:
            return
        from voline.bourse import portefeuille
        ordre = portefeuille.traduire_ordre_trade(phrase)
        if ordre is None:
            return
        symbole = self.champ_symbole.get().strip().upper() or SYMBOLE_DEFAUT
        prix = self._dernier_prix_vivant \
            or (self._bougies[-1].get("fermeture") if self._bougies else None)
        heure = self._bougies[-1].get("heure", "") if self._bougies else ""
        if ordre["action"] == "ouvrir":
            confirmation, _ = self.portefeuille.ouvrir(
                symbole, float(ordre.get("montant") or 0.0), prix, heure)
        else:
            if not self.portefeuille.positions:
                return
            confirmation, _ = self.portefeuille.fermer_tout(prix, heure)
        if confirmation is None:
            return
        self._cooldown_trade = time.monotonic() + 300.0
        self._rafraichir_capital()
        self.afficher(f"{phrase}\n({confirmation})", "voline")

    def executer_trade(self, action: dict, symbole: str):
        """Elle agit sur son argent : ouverture ou fermeture papier,
        annoncee dans le tchat pour que vif voie ce qu'elle fait."""
        heure = self._bougies[-1].get("heure", "") if self._bougies else ""
        prix = self._dernier_prix_vivant \
            or (self._bougies[-1].get("fermeture") if self._bougies else None)
        raison = action.get("raison", "")
        if action["action"] == "ouvrir":
            confirmation, _ = self.portefeuille.ouvrir(
                symbole, float(action.get("montant") or 0.0), prix, heure)
        else:
            confirmation, _ = self.portefeuille.fermer(
                int(action.get("index", 0)), prix, heure)
        if confirmation is None:
            return
        self._cooldown_trade = time.monotonic() + 300.0
        self._rafraichir_capital()
        texte = confirmation + (f" ({raison}.)" if raison else "")
        self.afficher(texte, "voline")

    def trader_sur_ordre(self, texte: str):
        """La main du portefeuille : un ordre en francais, venu de vif
        OU annonce par VOLINE dans sa reponse. Rend une confirmation,
        ou None si la phrase n'en etait pas une."""
        from voline.bourse import portefeuille
        ordre = portefeuille.traduire_ordre_trade(texte)
        if ordre is None:
            return None
        symbole = self.champ_symbole.get().strip().upper() or SYMBOLE_DEFAUT
        prix = self._dernier_prix_vivant \
            or (self._bougies[-1].get("fermeture") if self._bougies else None)
        heure = self._bougies[-1].get("heure", "") if self._bougies else ""
        if ordre["action"] == "ouvrir":
            confirmation, raison = self.portefeuille.ouvrir(
                symbole, float(ordre["montant"] or 0.0), prix, heure)
        else:
            if not self.portefeuille.positions:
                return None   # rien a fermer : la phrase n'etait sans doute
                              # pas un ordre, la conversation continue
            confirmation, _ = self.portefeuille.fermer_tout(prix, heure)
        if confirmation is None:
            return raison or "Trade impossible pour le moment."
        self._cooldown_trade = time.monotonic() + 300.0
        self._rafraichir_capital()
        return confirmation + " (papier, jamais du reel)"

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
        # VOLINE obtient le libre acces a ce que montre le graphique :
        # a chaque question, elle lira l'etat du marche en direct.
        self.discussion.vue_marche = self._vue_marche
        # Et elle peut regler les indicateurs elle-meme, comme vif :
        # « mets le rsi a 21 » venant d'elle ou de lui, c'est pareil.
        self.discussion.action_indicateurs = self.regler_indicateur
        # Sa main d'argent : « achete 200 euros » venant d'elle ou de
        # lui execute un trade PAPIER sur son portefeuille a elle.
        self.discussion.action_portefeuille = self.trader_sur_ordre
        # Sa main des protections : « mets le stop a 27500 » regle le
        # Stop Loss / Take Profit d'une position du compte DEMO eToro
        # de vif. DEMO uniquement, jamais le compte reel.
        self.discussion.action_protections = self.regler_protections
        self.saluer()
        self.charger_graphique()
        self.charger_compte()
        self.racine.mainloop()

    def _vue_marche(self) -> str:
        """Ce que VOLINE "voit" : la description du graphique en
        cours, dernier prix vivant et indicateurs actifs inclus
        (appele par le cerveau)."""
        if not self._bougies:
            return ""
        from voline.bourse import vue
        symbole = self.champ_symbole.get().strip().upper() or SYMBOLE_DEFAUT
        prix = self._dernier_prix_vivant \
            or self._bougies[-1].get("fermeture")
        return (vue.decrire(symbole, self.intervalle, self._bougies,
                            self._dernier_prix_vivant,
                            reglages=self.reglages_indicateurs)
                + "\n" + self.portefeuille.en_resume(prix))

    def quitter(self):
        self._fermer_volet()
        self._arreter_flux()
        if getattr(self, "_tache_compte", None) is not None:
            try:
                self.racine.after_cancel(self._tache_compte)
            except Exception:
                pass
        self.racine.destroy()
