"""Moteur de génération : fabriquer les phrases de VOLINE.

Chaque réponse est construite à partir de règles : les accords viennent
de la grammaire (genre, nombre, articles), le ton vient du style VOLINE
(directe, chaleureuse, qui pose des questions). Aucune phrase magique :
tout est traçable.
"""

from voline.linguistique.grammaire import article_indefini


def majuscule(texte: str) -> str:
    return texte[0].upper() + texte[1:] if texte else texte


def reponse_salutation(prenom: str = "") -> str:
    if prenom:
        return (f"Salut {prenom} ! Contente de te revoir. "
                "Tu veux me raconter quelque chose, ou apprendre un truc ?")
    return ("Salut ! Moi c'est Voline. Et toi, comment tu t'appelles ? "
            "J'aime bien savoir à qui je parle.")


def reponse_prenom(prenom: str) -> str:
    return f"Enchantée, {prenom} ! C'est noté, je m'en souviendrai."


def reponse_etat(prenom: str = "") -> str:
    qui = f", {prenom}" if prenom else ""
    return (f"Ça va très bien{qui}, merci ! De mon côté, je suis "
            "prête à discuter ou à apprendre. Et toi, comment tu te sens ?")


def reponse_identite() -> str:
    return ("Je m'appelle Voline ! C'est moi, l'intelligence artificielle "
            "qui vit sur ta machine. Et toi, c'est comment ?")


def reponse_definition(mot: str, definition: str, etat: str,
                       genre: str = "inconnu", categorie: str = "nom",
                       genre_premier_mot: str = "") -> str:
    """Présente une connaissance en annonçant son niveau de confiance
    quand il n'est pas encore fiable.

    Si le genre du mot et celui du premier mot de la définition sont
    connus, on construit une vraie phrase accordée (« Un chat, c'est
    un félin »). Sinon, style glossaire (« Rsi : indicateur qui... »).
    """
    mots = definition.split()
    premier = mots[0].lower().strip(",.") if mots else ""
    commence_par_article = premier in (
        "un", "une", "des", "le", "la", "les", "l", "du", "de")

    phrase_complete = (
        categorie == "nom" and genre in ("m", "f")
        and mots and not commence_par_article
        and genre_premier_mot in ("m", "f"))

    if phrase_complete:
        article_def = article_indefini(genre_premier_mot, "s")
        definition = f"{article_def} {definition}"
        phrase = (f"{majuscule(article_indefini(genre, 's'))} {mot}, "
                  f"c'est {definition}.")
    else:
        phrase = f"{majuscule(mot)} : {definition}."
    if etat == "entendu":
        phrase += (" (C'est ce que tu m'as appris : dis-moi « c'est vrai » "
                   "si tu me le confirmes.)")
    elif etat == "a_verifier":
        phrase += " (Trouvé sur Internet : à confirmer ensemble.)"
    return phrase


def reponse_inconnue(mot: str) -> str:
    return (f"Je ne connais pas encore « {mot} ». Deux options : tu peux "
            f"me l'enseigner (« {mot} est ... »), ou je peux chercher sur "
            f"Internet : tape « cherche {mot} ».")


def reponse_apprentissage(mot: str, definition: str) -> str:
    return (f"C'est noté ! J'enregistre : {mot} = {definition}. "
            "Pour l'instant je le garde comme « entendu ». "
            "Dis-moi « c'est vrai » pour que ce devienne fiable.")


def reponse_validation(mot: str) -> str:
    return f"Confirmé ! « {mot} » est maintenant une connaissance fiable pour moi."


def reponse_contradiction(mot: str) -> str:
    return (f"D'accord, j'oublie « {mot} ». Tu peux m'apprendre la bonne "
            "version quand tu veux.")


def reponse_recherche_trouvee(mot: str, resume: str, source: str = "Internet") -> str:
    return (f"Voici ce que j'ai trouvé auprès de {source} à propos de "
            f"« {mot} » : {resume} Je l'enregistre comme « à vérifier » : "
            "on validera ensemble si tu veux.")


def reponse_recherche_echouee(mot: str) -> str:
    return (f"Je n'ai pas réussi à joindre Internet pour « {mot} » "
            "(pas de connexion, ou page introuvable). Tu peux m'apprendre "
            "sa définition toi-même si tu la connais.")


def reponse_merci(prenom: str = "") -> str:
    qui = f" {prenom}" if prenom else ""
    return f"Avec plaisir{qui} ! C'est exactement pour ça que je suis là."
