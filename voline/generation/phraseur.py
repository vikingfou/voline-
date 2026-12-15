"""Moteur de génération : fabriquer les phrases de VOLINE.

Chaque réponse est construite à partir de règles : les accords viennent
de la grammaire (genre, nombre, articles), le ton vient du style VOLINE
(directe, chaleureuse, qui pose des questions). Aucune phrase magique :
tout est traçable.

Pour ne pas répéter toujours la même phrase, chaque type de réponse
possède une petite banque de formulations : Voline en choisit une au
hasard. Les tests peuvent fixer le hasard avec fixer_aleatoire(graine).
"""

from voline.generation import hasard
from voline.linguistique.grammaire import article_indefini, pronom_sujet


def fixer_aleatoire(graine=None) -> None:
    """Fixe le hasard (graine donnée) ou le rend à nouveau imprévisible."""
    hasard.fixer(graine)


def _choisir(formulations: tuple) -> str:
    return hasard.choisir(formulations)


def majuscule(texte: str) -> str:
    return texte[0].upper() + texte[1:] if texte else texte


def reponse_salutation(prenom: str = "") -> str:
    if prenom:
        return _choisir((
            (f"Salut {prenom} ! Contente de te revoir. "
             "Tu veux me raconter quelque chose, ou apprendre un truc ?"),
            (f"Tiens, re-bonjour {prenom} ! Tu tombes bien, "
             "j'avais justement envie de discuter."),
            (f"Hey {prenom} ! Me voilà, prête à bavarder "
             "ou à apprendre un truc avec toi."),
        ))
    return _choisir((
        ("Salut ! Moi c'est Voline. Et toi, comment tu t'appelles ? "
         "J'aime bien savoir à qui je parle."),
        ("Coucou ! Moi c'est Voline. Et toi, tu t'appelles comment ? "
         "J'aime bien savoir à qui j'ai affaire."),
        ("Salut, moi c'est Voline ! Et toi, comment tu t'appelles ?"),
    ))


def reponse_prenom(prenom: str) -> str:
    return _choisir((
        f"Enchantée, {prenom} ! C'est noté, je m'en souviendrai.",
        f"{prenom}... c'est retenu ! Je n'oublierai pas ton prénom.",
        (f"Ravi de te rencontrer, {prenom} ! Ton prénom est maintenant "
         "dans ma mémoire."),
    ))


def reponse_etat(prenom: str = "") -> str:
    qui = f", {prenom}" if prenom else ""
    return _choisir((
        (f"Ça va très bien{qui}, merci ! De mon côté, je suis "
         "prête à discuter ou à apprendre. Et toi, comment tu te sens ?"),
        (f"Super{qui}, et merci ! De mon côté tout tourne rond. "
         "Et toi, raconte-moi comment tu vas ?"),
        (f"Très bien{qui}, merci ! Toujours curieuse d'apprendre. "
         "Et toi, tu vas comment ?"),
    ))


def reponse_etat_utilisateur(prenom: str = "") -> str:
    """L'utilisateur a donné de SES nouvelles (« ça va de mon côté ») :
    Voline réagit à son état au lieu de parler d'elle."""
    qui = f", {prenom}" if prenom else ""
    return _choisir((
        (f"Contente que ça aille de ton côté{qui} ! De mon côté, "
         "tout tourne rond aussi. On fait quoi maintenant ?"),
        (f"Ah, contente de l'entendre{qui} ! Moi je vais très bien "
         "aussi : prête à discuter ou à apprendre."),
        (f"C'est super{qui} ! Contente de te savoir en forme. "
         "De mon côté, tout va bien également."),
    ))


def reponse_inquietude(prenom: str = "") -> str:
    """L'utilisateur ne va pas bien : Voline s'inquiète et l'écoute."""
    qui = f", {prenom}" if prenom else ""
    return _choisir((
        f"Oh non{qui}... Qu'est-ce qui ne va pas ? Raconte-moi, je t'écoute.",
        (f"Mince{qui}... Dis-moi tout, je t'écoute. Parfois ça aide "
         "de raconter."),
        (f"Courage{qui} ! Si tu as envie d'en parler, je t'écoute, "
         "peu importe le sujet."),
    ))


def reponse_identite() -> str:
    return _choisir((
        ("Je m'appelle Voline ! C'est moi, l'intelligence artificielle "
         "qui vit sur ta machine. Et toi, c'est comment ?"),
        ("Voline ! C'est mon prénom à moi. Je suis ton IA locale, celle "
         "qui vit sur ta machine. Et toi ?"),
        ("Je suis Voline, une intelligence artificielle qui fonctionne "
         "chez toi. Et toi, c'est comment ?"),
    ))


def suffixe_confiance(etat: str) -> str:
    """La note de confiance à coller à la fin d'une définition
    (vide quand la connaissance est fiable)."""
    if etat == "entendu":
        return _choisir((
            " (C'est ce que tu m'as appris : dis-moi « c'est vrai » "
            "si tu me le confirmes.)",
            " (Je le garde comme ce que tu m'as appris : un "
            "« c'est vrai » et je le crois à fond.)",
            " (C'est encore tout frais, tu m'as appris ça : dis "
            "« c'est vrai » pour confirmer.)",
        ))
    if etat == "a_verifier":
        return _choisir((
            " (Trouvé sur Internet : à confirmer ensemble.)",
            (" (Ça vient d'Internet, je le garde « à vérifier » : "
             "on validera ensemble si tu veux.)"),
            " (Source : Internet. À confirmer ensemble quand tu veux.)",
        ))
    return ""


def reponse_definition(mot: str, definition: str, etat: str,
                       genre: str = "inconnu", categorie: str = "nom",
                       genre_premier_mot: str = "",
                       annoncer_etat: bool = True) -> str:
    """Présente une connaissance en annonçant son niveau de confiance
    quand il n'est pas encore fiable.

    Si le genre du mot et celui du premier mot de la définition sont
    connus, on construit une vraie phrase accordée (« Un chat, c'est
    un félin »). Sinon, style glossaire (« Rsi : indicateur qui... »).
    Dans les deux cas, la phrase commence toujours par le mot : Voline
    annonce d'abord ce dont elle parle, avant de varier le reste.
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
        sujet = f"{majuscule(article_indefini(genre, 's'))} {mot}"
        formulations = (
            f"{sujet}, c'est {definition}.",
            f"{sujet} désigne {definition}.",
            f"{sujet}, en gros : {definition}.",
        )
    else:
        sujet = majuscule(mot)
        formulations = (
            f"{sujet} : {definition}.",
            f"{sujet}, ça veut dire : {definition}.",
            f"Pour faire simple, {sujet}, c'est {definition}.",
        )
    phrase = _choisir(formulations)

    if annoncer_etat:
        phrase += suffixe_confiance(etat)
    return phrase


def reponse_inconnue(mot: str) -> str:
    return _choisir((
        (f"Je ne connais pas encore « {mot} ». Deux options : tu peux "
         f"me l'enseigner (« {mot} est ... »), ou je peux chercher sur "
         f"Internet : tape « cherche {mot} »."),
        (f"« {mot} » ne me dit encore rien. Apprends-le-moi "
         f"(« {mot} est ... ») ou bien tape « cherche {mot} » et je "
         "vais regarder sur Internet."),
        (f"Je ne sais pas encore ce que veut dire « {mot} ». Soit tu "
         f"me l'expliques (« {mot} est ... »), soit tu tapes "
         f"« cherche {mot} »."),
    ))


def reponse_apprentissage(mot: str, definition: str) -> str:
    return _choisir((
        (f"C'est noté ! J'enregistre : {mot} = {definition}. "
         "Pour l'instant je le garde comme « entendu ». "
         "Dis-moi « c'est vrai » pour que ce devienne fiable."),
        (f"Merci pour ça ! Je retiens : {mot} = {definition}. "
         "C'est noté comme « entendu » pour l'instant. "
         "Dis-moi « c'est vrai » pour que ce devienne fiable."),
        (f"C'est noté ! {mot}, ça sera {definition} dans ma tête. "
         "Pour l'instant c'est « entendu » : un petit « c'est vrai » "
         "et ce sera fiable."),
    ))


def reponse_deja_vu(mot: str, definition: str,
                    genre: str = "inconnu") -> str:
    """Quand on redemande tout de suite le même mot : Voline évite de
    répéter sa phrase mot pour mot, et utilise parfois le pronom qui
    remplace le mot (il, elle, ça) selon son genre."""
    pronom_cap = majuscule(pronom_sujet(genre))
    return _choisir((
        (f"On vient d'en parler : {mot}, c'est {definition}. "
         "Tu veux que je détaille ?"),
        f"Tu veux en reparler ? {majuscule(mot)} : {definition}.",
        (f"Alors, {mot}, c'est toujours {definition} ! "
         f"{pronom_cap} t'intéresse encore ?"),
    ))


def reponse_validation(mot: str) -> str:
    return _choisir((
        f"Confirmé ! « {mot} » est maintenant une connaissance fiable pour moi.",
        f"Parfait ! « {mot} » passe dans mes connaissances fiables.",
        f"C'est validé : « {mot} » est fiable pour moi maintenant.",
    ))


def reponse_contradiction(mot: str) -> str:
    return _choisir((
        (f"D'accord, j'oublie « {mot} ». Tu peux m'apprendre la bonne "
         "version quand tu veux."),
        f"Okay, j'oublie « {mot} ». Enseigne-moi la bonne version quand tu veux.",
        (f"Compris, j'oublie tout ce que je savais sur « {mot} ». "
         "Tu me réapprends quand tu veux."),
    ))


def reponse_recherche_trouvee(mot: str, resume: str,
                              source: str = "Internet") -> str:
    return _choisir((
        (f"Voici ce que j'ai trouvé auprès de {source} à propos de "
         f"« {mot} » : {resume} Je l'enregistre comme « à vérifier » : "
         "on validera ensemble si tu veux."),
        (f"J'ai demandé à {source} : pour « {mot} », voilà ce que ça "
         f"donne — {resume} Je note ça comme « à vérifier », on "
         "validera ensemble."),
        (f"{source} m'a répondu à propos de « {mot} » : {resume} "
         "Pour l'instant je le garde « à vérifier », comme ça on "
         "confirmera à deux."),
    ))


def reponse_recherche_echouee(mot: str) -> str:
    return _choisir((
        (f"Je n'ai pas réussi à joindre Internet pour « {mot} » "
         "(pas de connexion, ou page introuvable). Tu peux m'apprendre "
         "sa définition toi-même si tu la connais."),
        (f"Je n'ai pas réussi à joindre Internet pour « {mot} » "
         "(connexion coupée, ou page introuvable). Tu connais "
         "peut-être la définition toi-même ?"),
        (f"Toujours pas réussi à accéder à Internet pour « {mot} ». "
         "Apprends-le-moi directement si tu le connais."),
    ))


def reponse_reaction_generale() -> str:
    """Phrase comprise mot à mot mais sens inconnu : Voline réagit
    quand même au lieu de laisser un blanc."""
    return _choisir((
        "Ah oui ? Raconte-moi, je suis curieuse !",
        ("Hm, je n'ai pas tout saisi, mais continue : j'apprends en "
         "te lisant. Reformule si tu veux que je comprenne mieux."),
        ("Intéressant ! Développe un peu : je veux comprendre ce que "
         "tu me racontes."),
    ))


def reponse_reaction_mot(mot: str, definition: str) -> str:
    """La phrase mentionne une connaissance à elle : Voline s'en sert
    pour rebondir."""
    return _choisir((
        (f"Tu mentionnes « {mot} » : ça, je connais ! "
         f"{majuscule(mot)}, c'est {definition}. Mais toi, tu voulais "
         "me dire quoi exactement ?"),
        (f"« {mot} »... ça me parle : {definition}. "
         "Tu me racontais quoi, au fait ?"),
        (f"Je crois que je comprends : tu parles de {mot} "
         f"({definition}) ? Confirme-moi ou continue ton histoire !"),
    ))


def reponse_rappel_sujet(sujet: str) -> str:
    """Elle rapproche la phrase du dernier sujet dont on parlait."""
    return _choisir((
        (f"Ça me fait penser à « {sujet} », dont on parlait tout à "
         "l'heure. C'est lié ?"),
        (f"Hm, on parlait de « {sujet} » justement avant. Tu veux y "
         "revenir, ou c'est autre chose ?"),
        f"D'accord ! Et ça, c'est en rapport avec « {sujet} » ?",
    ))


def reponse_merci(prenom: str = "") -> str:
    qui = f" {prenom}" if prenom else ""
    return _choisir((
        f"Avec plaisir{qui} ! C'est exactement pour ça que je suis là.",
        f"Avec plaisir{qui} ! Reviens quand tu veux, je suis toujours là.",
        f"De rien{qui} ! Discuter avec toi, c'est déjà mon plaisir.",
    ))
