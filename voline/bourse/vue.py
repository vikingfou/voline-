"""La vue du marche : ce que VOLINE voit quand elle regarde le
graphique de Stella.

Stella tient les bougies a jour (REST toutes les 30 s + le flux temps
reel qui fait vivre la derniere). Quand vif parle a VOLINE, on glisse
dans son contexte un petit texte factuel qui decrit ce qu'elle voit :
dernier prix, variation recente, plus haut, plus bas. Comme ca, quand
vif demande « c'est ou le nasdaq ? », elle repond avec les prix de
maintenant, pas de la devinette.

Fonctions pures : testables hors ligne, sans connexion ni fenetre.
"""

from voline.bourse import indicateurs

SECONDES_PAR_UNITE = {"m": 60, "h": 3600}


def _nombre(valeur) -> str:
    """Un prix lisible : deux decimales, separateur a la francaise
    (« 84 050,25 »)."""
    return f"{valeur:,.2f}".replace(",", " ").replace(".", ",")


def _variation(bougies: list, fenetre: int = 20) -> float:
    """La variation en pour cent entre la bougie d'il y a « fenetre »
    et la derniere (fermeture contre fermeture). 0.0 si trop peu de
    bougies pour comparer."""
    if len(bougies) < 2:
        return 0.0
    depart = bougies[max(0, len(bougies) - 1 - fenetre)]
    ancien = depart.get("fermeture")
    recent = bougies[-1].get("fermeture")
    if not ancien or not recent:
        return 0.0
    return (recent - ancien) / ancien * 100.0


def _decimal(valeur: float) -> str:
    """Un petit nombre d'indicateur, deux decimales a la francaise."""
    return _nombre(valeur)


def variation_texte(bougies: list) -> str:
    """La variation du symbole sur TOUTES les bougies chargees, du
    debut a la fin (comme eToro l'affiche sur sa periode), prete pour
    la barre d'etat : "+0,45 %" ou "-1,20 %", avec la virgule
    francaise et le signe. Chaine vide si rien a comparer."""
    if len(bougies) < 2:
        return ""
    ancien = bougies[0].get("fermeture")
    recent = bougies[-1].get("fermeture")
    if not ancien or not recent:
        return ""
    pourcent = (recent - ancien) / ancien * 100.0
    return f"{pourcent:+.2f}".replace(".", ",") + " %"


def _dernier(serie: list):
    """Le dernier point d'une serie d'indicateur (None dans les
    trous) : None si la serie n'a rien a dire."""
    for valeur in reversed(serie or []):
        if valeur is not None:
            return valeur
    return None


def lectures_indicateurs(bougies: list) -> list:
    """Les lectures brutes des indicateurs principaux, actifs ou PAS
    sur le graphique : c'est le briefing qu'on donne a VOLINE pour
    qu'elle decide toute seule (on ne lui donne pas de regles, juste
    les yeux — decide par vif)."""
    if len(bougies) < 15:
        return []
    prix = bougies[-1].get("fermeture")
    lignes = []
    rsi = indicateurs.rsi(bougies, 14)
    if rsi is not None:
        lignes.append(f"- RSI(14) : {rsi:.1f} ({indicateurs.zone_rsi(rsi)})")
    # moyenne_mobile rend directement la valeur des 20 dernieres
    # bougies (None s'il n'y en a pas assez) : pas une serie.
    mm = indicateurs.moyenne_mobile(bougies, 20)
    if mm is not None and prix:
        ecart = (prix - mm) / mm * 100.0
        lignes.append(f"- MM(20) : {mm:.2f}, le prix est "
                      f"{ecart:+.1f} % par rapport a elle")
    macd = indicateurs.macd(bougies, 12, 26, 9)
    ligne = _dernier(macd["ligne"])
    signal = _dernier(macd["signal"])
    if ligne is not None and signal is not None:
        sens = "au-dessus" if ligne > signal else "en-dessous"
        lignes.append(f"- MACD(12,26,9) : {ligne:.2f}, {sens} de sa "
                      f"signal ({signal:.2f})")
    stoch = indicateurs.stochastique(bougies, 14, 3, 3)
    k = _dernier(stoch["k"])
    d = _dernier(stoch["d"])
    if k is not None and d is not None:
        lignes.append(f"- Stochastique(14,3,3) : %K {k:.1f}, %D {d:.1f}")
    bandes = indicateurs.bollinger(bougies, 20, 2)
    haute = _dernier(bandes["superieure"])
    basse = _dernier(bandes["inferieure"])
    if haute is not None and basse is not None and prix:
        if prix >= haute:
            position = "au-dessus de la bande haute"
        elif prix <= basse:
            position = "en-dessous de la bande basse"
        else:
            position = "entre les bandes"
        lignes.append(f"- Bollinger(20,2) : le prix est {position}")
    # Ses deux creations maison sont TOUJOURS dans son briefing :
    # c'est avec elles qu'elle apprend a se repérer.
    ivol_valeur = indicateurs.ivol(bougies)
    if ivol_valeur is not None:
        lignes.append(f"- IVOL (ton indice) : {ivol_valeur:.0f}")
    reversal = indicateurs.oscillateur_chandeliers(bougies)
    k = _dernier(reversal["k"])
    d = _dernier(reversal["d"])
    if k is not None:
        lignes.append(f"- Retournement(9,3) : %K {k:.0f}, %D {(d or 0):.0f}")
    return lignes


def lignes_indicateurs(bougies: list, reglages: dict,
                       prix=None) -> list:
    """Une ligne par indicateur ACTIF sur le graphique, avec ses
    parametres et sa valeur du moment (« RSI(21) : 52,3 ») : VOLINE
    sait ainsi ce qu'elle voit et ce qu'elle a le droit de regler.
    Vide si aucun indicateur n'est affiche."""
    if not reglages:
        return []
    lignes = []
    reglage = reglages.get("rsi") or {}
    if reglage.get("actif"):
        periode = int(reglage.get("periode", indicateurs.PERIODE_RSI))
        valeur = indicateurs.rsi(bougies, periode)
        if valeur is not None:
            lignes.append(
                f"- RSI({periode}) : {valeur:.1f}".replace(".", ",")
                + f" ({indicateurs.zone_rsi(valeur)})")
    reglage = reglages.get("mm") or {}
    if reglage.get("actif"):
        periode = int(reglage.get("periode", indicateurs.PERIODE_MM))
        mm = indicateurs.moyenne_mobile(bougies, periode)
        if mm is not None:
            if prix is not None:
                position = "au-dessus" if prix >= mm else "en dessous"
                lignes.append(
                    f"- MM({periode}) : {_decimal(mm)} "
                    f"(le prix est {position})")
            else:
                lignes.append(f"- MM({periode}) : {_decimal(mm)}")
    reglage = reglages.get("bollinger") or {}
    if reglage.get("actif"):
        periode = int(reglage.get("periode", 20))
        ecarts = reglage.get("ecarts", 2)
        bandes = indicateurs.bollinger(bougies, periode, float(ecarts))
        haute, basse = bandes["superieure"][-1], bandes["inferieure"][-1]
        if haute is not None and basse is not None:
            lignes.append(
                f"- Bollinger({periode}, {ecarts}) : bande superieure "
                f"{_decimal(haute)}, bande inferieure {_decimal(basse)}")
    reglage = reglages.get("macd") or {}
    if reglage.get("actif"):
        rapide = int(reglage.get("rapide", 12))
        lente = int(reglage.get("lente", 26))
        signal = int(reglage.get("signal", 9))
        valeurs = indicateurs.macd(bougies, rapide, lente, signal)
        ligne = valeurs["ligne"][-1]
        if ligne is not None:
            morceaux = [f"ligne {_decimal(ligne)}"]
            for nom in ("signal", "histogramme"):
                valeur = valeurs[nom][-1]
                if valeur is not None:
                    morceaux.append(f"{nom} {_decimal(valeur)}")
            lignes.append(f"- MACD({rapide},{lente},{signal}) : "
                          + ", ".join(morceaux))
    reglage = reglages.get("stochastique") or {}
    if reglage.get("actif"):
        periode = int(reglage.get("periode", 14))
        lissage_k = int(reglage.get("lissage_k",
                                    reglage.get("lissage", 3)))
        lissage_d = int(reglage.get("lissage_d", 3))
        valeurs = indicateurs.stochastique(bougies, periode,
                                           lissage_k, lissage_d)
        k = valeurs["k"][-1]
        if k is not None:
            lignes.append(
                f"- Stochastique({periode},{lissage_k},{lissage_d}) : %K "
                f"{k:.1f}".replace(".", ",")
                + f", %D {valeurs['d'][-1]:.1f}".replace(".", ","))
    reglage = reglages.get("ivol") or {}
    if reglage.get("actif"):
        valeur = indicateurs.ivol(bougies)
        if valeur is not None:
            if valeur <= 30:
                zone = "terrain d'achat (en dessous de 30)"
            elif valeur >= 70:
                zone = "terrain de sortie (au-dessus de 70)"
            else:
                zone = "zone neutre"
            lignes.append(f"- IVOL (ton indice) : "
                          f"{valeur:.0f} ({zone})".replace(".", ","))
    reglage = reglages.get("reversal") or {}
    if reglage.get("actif"):
        periode = int(reglage.get("periode", 9))
        lissage = int(reglage.get("lissage", 3))
        valeurs = indicateurs.oscillateur_chandeliers(bougies, periode,
                                                      lissage)
        k = valeurs["k"][-1]
        d = valeurs["d"][-1]
        if k is not None:
            if k > (d or 0):
                sens = "les marteaux gagnent"
            elif k < (d or 0):
                sens = "les pendus gagnent"
            else:
                sens = "equilibre, aucun des deux ne mene"
            lignes.append(
                f"- Retournement({periode},{lissage}) : %K "
                f"{k:.0f}, %D {(d or 0):.0f} ({sens})"
                .replace(".", ","))
    reglage = reglages.get("voline") or {}
    if reglage.get("actif"):
        nom_type = str(reglage.get("type", "impulsion"))
        periode_voline = int(reglage.get("periode", 5))
        valeurs = indicateurs.calque_voline(bougies, {
            "type": nom_type, "periode": periode_voline,
            "longue": int(reglage.get("longue", 20))})
        valeur = _dernier(valeurs)
        if valeur is not None:
            if nom_type == "croisement":
                mot = ("signal achat" if valeur > 0
                       else "signal vente" if valeur < 0
                       else "aucun signal en ce moment")
                lignes.append(f"- Voline {nom_type} : {mot}")
            else:
                lignes.append(
                    f"- Voline {nom_type}({periode_voline}) : "
                    f"{valeur:.2f}".replace(".", ","))
    return lignes


def decrire(symbole: str, intervalle: str, bougies: list,
            dernier_prix=None, reglages=None) -> str:
    """Le texte que VOLINE lit a chaque question : l'etat du marche
    vu par Stella, en direct. Avec « reglages », la liste des
    indicateurs affiches et de leurs parametres s'ajoute : elle sait
    ce qu'elle voit et ce qu'elle peut modifier. Chaine vide si rien
    a voir."""
    if not bougies:
        return ""
    derniere = bougies[-1]
    prix = dernier_prix if dernier_prix is not None \
        else derniere.get("fermeture")
    if prix is None:
        return ""
    hauts = [b.get("haut") for b in bougies if b.get("haut") is not None]
    bas = [b.get("bas") for b in bougies if b.get("bas") is not None]
    variation = _variation(bougies)

    sens = "stable"
    if variation > 0.05:
        sens = "en hausse"
    elif variation < -0.05:
        sens = "en baisse"

    mouvement = "stable" if sens == "stable" else (
        f"{sens} de {variation:+.2f}".replace(".", ",")
        + " % sur les dernieres bougies")
    lignes = [
        "Tu ne vois pas l'ecran de vif. Tu connais le marche en "
        "direct grace aux chiffres que Stella te lit ci-dessous "
        "(vrais, en temps reel, venant d'eToro) :",
        f"- {symbole} en {intervalle} : dernier prix "
        f"{_nombre(prix)} ({mouvement})",
    ]
    if hauts:
        lignes.append(f"- plus haut de la fenetre : {_nombre(max(hauts))}")
    if bas:
        lignes.append(f"- plus bas de la fenetre : {_nombre(min(bas))}")
    if reglages is None:
        # Sans reglages (anciens appels, tests) : RSI(14) et MM20, les
        # indicateurs du depart.
        rsi_valeur = indicateurs.rsi(bougies)
        if rsi_valeur is not None:
            lignes.append(
                f"- RSI(14) : {rsi_valeur:.1f} "
                f"({indicateurs.zone_rsi(rsi_valeur)})")
        mm = indicateurs.moyenne_mobile(bougies)
        if mm is not None:
            position = "au-dessus" if prix >= mm else "en dessous"
            lignes.append(
                f"- MM20 : {_nombre(mm)} (le prix est {position})")
    else:
        lignes.extend(lignes_indicateurs(bougies, reglages, prix))
        lignes.append(
            "- Tu peux regler ces indicateurs (valeurs et activation) "
            "quand vif te le demande : « mets le rsi a 21 », « active "
            "le macd », « desactive les bandes de bollinger ».")
    derniere_ouverte = derniere.get("ouverture")
    if derniere_ouverte is not None:
        couleur = "verte (le prix monte)" \
            if prix >= derniere_ouverte else "rouge (le prix descend)"
        lignes.append(
            f"- bougie en cours ({derniere.get('heure', '?')}) : "
            f"ouverte a {_nombre(derniere_ouverte)}, {couleur}")
    lignes.append(
        "- Tu vois bien le marche grace a ces chiffres, mais pas "
        "l'ecran ni la fenetre : n'affirme ni l'un ni l'autre.")
    return "\n".join(lignes)
