"""La fenêtre de VOLINE : interface graphique en tour par tour.

Construite avec tkinter (inclus dans Python, zéro installation).
Thème sombre VOLINE. Le cerveau reste exactement le même que la
console : c'est le même objet Discussion qui répond.

Architecture prévue pour la suite : quand viendra le jour du
« cœur qui bat » (messages spontanés) et du mode arrière-plan,
cette classe saura afficher un message qui n'a pas été demandé
grâce à la méthode afficher() — rien d'autre à changer.
"""

import tkinter as tk

from voline.generation import phraseur
from voline.interface import texte

COULEURS = {
    "fond": "#14141f",
    "fond_saisie": "#1f1f2e",
    "voline": "#e94560",
    "toi": "#5bc8af",
    "systeme": "#8b8ba7",
    "texte": "#e8e8ef",
    "bouton": "#e94560",
    "bouton_actif": "#c73650",
}
POLICE = ("Segoe UI", 10)
POLICE_TITRE = ("Segoe UI", 16, "bold")
POLICE_PETITE = ("Segoe UI", 8)


class FenetreVoline:
    def __init__(self, discussion):
        self.discussion = discussion
        self.racine = tk.Tk()
        self.racine.title("VOLINE")
        self.racine.geometry("660x620")
        self.racine.configure(bg=COULEURS["fond"])
        self.racine.minsize(480, 420)
        self._construire()
        self.racine.protocol("WM_DELETE_WINDOW", self.quitter)

    # ---- construction ------------------------------------------------------

    def _construire(self):
        # Bandeau du haut
        bandeau = tk.Frame(self.racine, bg=COULEURS["fond"])
        bandeau.pack(fill="x", padx=14, pady=(12, 4))
        tk.Label(bandeau, text="VOLINE", font=POLICE_TITRE,
                 fg=COULEURS["voline"], bg=COULEURS["fond"]).pack(side="left")
        tk.Label(bandeau,
                 text=f"  ·  {self.discussion.vocabulaire.nombre_mots()} mots au vocabulaire",
                 font=POLICE_PETITE, fg=COULEURS["systeme"],
                 bg=COULEURS["fond"]).pack(side="left", pady=(8, 0))

        # Zone des messages (lecture seule, défilement automatique)
        cadre = tk.Frame(self.racine, bg=COULEURS["fond"])
        cadre.pack(fill="both", expand=True, padx=14, pady=6)
        barre = tk.Scrollbar(cadre)
        barre.pack(side="right", fill="y")
        self.messages = tk.Text(
            cadre, wrap="word", state="disabled", cursor="arrow",
            bg=COULEURS["fond_saisie"], fg=COULEURS["texte"],
            font=POLICE, padx=12, pady=10, borderwidth=0,
            yscrollcommand=barre.set)
        self.messages.pack(side="left", fill="both", expand=True)
        barre.config(command=self.messages.yview)
        self.messages.tag_configure("voline", foreground=COULEURS["voline"])
        self.messages.tag_configure("toi", foreground=COULEURS["toi"])
        self.messages.tag_configure("systeme", foreground=COULEURS["systeme"])
        self.messages.tag_configure(
            "gras", font=(POLICE[0], POLICE[1], "bold"))

        # Ligne de saisie
        bas = tk.Frame(self.racine, bg=COULEURS["fond"])
        bas.pack(fill="x", padx=14, pady=(0, 14))
        self.champ = tk.Entry(
            bas, bg=COULEURS["fond_saisie"], fg=COULEURS["texte"],
            font=POLICE, insertbackground=COULEURS["texte"],
            relief="flat", highlightthickness=1,
            highlightbackground=COULEURS["fond_saisie"])
        self.champ.pack(side="left", fill="x", expand=True, ipady=7)
        self.champ.bind("<Return>", self.envoyer)
        self.champ.focus()
        tk.Button(
            bas, text="Envoyer", command=self.envoyer,
            bg=COULEURS["bouton"], fg="white", font=("Segoe UI", 10, "bold"),
            relief="flat", padx=18, pady=4, cursor="hand2",
            activebackground=COULEURS["bouton_actif"],
            activeforeground="white").pack(side="right", padx=(10, 0))

    # ---- affichage ---------------------------------------------------------

    def afficher(self, texte_message: str, role: str = "systeme"):
        """Ajoute un message dans la zone de conversation.

        Sert aussi bien pour les échanges tour par tour que, plus tard,
        pour les messages spontanés de VOLINE (cœur qui bat).
        """
        prefixes = {"voline": "VOLINE : ", "toi": "Toi    : ",
                    "systeme": "· "}
        self.messages.configure(state="normal")
        if self.messages.index("end-1c") != "1.0":
            self.messages.insert("end", "\n\n")
        self.messages.insert("end", prefixes.get(role, ""),
                             (role, "gras") if role in ("voline", "toi")
                             else role)
        self.messages.insert("end", texte_message, role)
        self.messages.configure(state="disabled")
        self.messages.see("end")

    def afficher_information(self, texte_message: str):
        self.afficher(texte_message, "systeme")

    # ---- échanges ----------------------------------------------------------

    def envoyer(self, event=None):
        saisie = self.champ.get().strip()
        self.champ.delete(0, "end")
        if not saisie:
            return
        self.afficher(saisie, "toi")
        if saisie.startswith("/"):
            if self.executer_commande(saisie.lower()):
                return
        try:
            reponse = self.discussion.traiter(saisie)
        except Exception as erreur:  # jamais laisser la fenêtre mourir
            reponse = f"(VOLINE a buggé : {erreur})"
        self.afficher(reponse, "voline")

    def executer_commande(self, commande: str) -> bool:
        """Traite les commandes /... Renvoie False si commande inconnue."""
        if commande == "/aide":
            self.afficher_information(texte.aide_texte())
        elif commande == "/connaissances":
            self.afficher_information(
                "Connaissances de VOLINE :\n" +
                texte.connaissances_texte(self.discussion.connaissances))
        elif commande == "/profil":
            self.afficher_information(
                "Ce que VOLINE retient de toi :\n" +
                texte.profil_texte(self.discussion.memoire.donnees["profil"]))
        elif commande == "/effacer":
            self.discussion.memoire.effacer()
            self.afficher_information("Historique de conversation effacé.")
        elif commande == "/quit":
            self.quitter()
        else:
            return False
        return True

    # ---- vie de la fenêtre -------------------------------------------------

    def ouvrir(self):
        """Salue et lance la boucle graphique."""
        prenom = self.discussion.memoire.profil("prenom")
        self.afficher(phraseur.reponse_salutation(prenom), "voline")
        self.racine.mainloop()

    def quitter(self):
        self.racine.destroy()
