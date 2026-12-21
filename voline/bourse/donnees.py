"""Le robinet de donnees boursieres : Yahoo Finance, sans cle d'API.

On demande des chandeliers (bougies) a l'API publique de Yahoo Finance :
    https://query1.finance.yahoo.com/v8/finance/chart/^NDX?interval=15m&range=5d

Points importants :
  - Yahoo exige un en-tete User-Agent, sinon il refuse la demande ;
  - certaines bougies ont des valeurs nulles (marche ferme) : on les ignore ;
  - Yahoo n'a pas de bougies de 4 heures : on les fabrique en assemblant
    4 bougies d'une heure (fonction agreger, pure et testable).
"""

import json
import time
import urllib.request

URL_MODELE = ("https://query1.finance.yahoo.com/v8/finance/chart/{symbole}"
              "?interval={intervalle}&range={plage}")

# Pour chaque choix de vif : (intervalle Yahoo, plage demandee, taille
# d'assemblage). Yahoo n'a pas de 4h, donc on prend des 1h et on les
# regroupe par 4.
CHOIX_INTERVALE = {
    "15m": ("15m", "5d", 1),
    "1h": ("1h", "1mo", 1),
    "4h": ("1h", "3mo", 4),
    "1J": ("1d", "2y", 1),
}

EN_TETES = {
    "User-Agent": ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                   "VOLINE/1.0 (interface Stella)"),
}


def lire_chandeliers(texte_json: str) -> list:
    """Lit la reponse de Yahoo et rend une liste de bougies :
    [{"heure": ..., "ouverture": ..., "haut": ..., "bas": ...,
      "fermeture": ...}, ...]

    Fonction pure : meme texte en entree, meme liste en sortie, aucun
    acces reseau. Les bougies a valeurs manquantes (None chez Yahoo)
    sont ignorees.
    """
    donnees = json.loads(texte_json)
    resultat = (donnees.get("chart", {}).get("result") or [None])[0]
    if not resultat:
        return []
    horodatages = resultat.get("timestamp") or []
    citation = (resultat.get("indicators", {}).get("quote") or [{}])[0]
    ouvertures = citation.get("open") or []
    hauts = citation.get("high") or []
    bas = citation.get("low") or []
    fermetures = citation.get("close") or []

    bougies = []
    for i, horodatage in enumerate(horodatages):
        if i >= len(ouvertures):
            break
        ouverture = ouvertures[i]
        haut = hauts[i] if i < len(hauts) else None
        bas_i = bas[i] if i < len(bas) else None
        fermeture = fermetures[i] if i < len(fermetures) else None
        if None in (ouverture, haut, bas_i, fermeture):
            continue  # marche ferme ou donnee manquante : on saute
        bougies.append({
            "heure": time.strftime("%d/%m %H:%M", time.localtime(horodatage)),
            "ouverture": float(ouverture),
            "haut": float(haut),
            "bas": float(bas_i),
            "fermeture": float(fermeture),
        })
    return bougies


def agreger(bougies: list, taille: int) -> list:
    """Regroupe les bougies par paquets de `taille` : 4 bougies d'une
    heure deviennent une bougie de 4 heures. Fonction pure."""
    if taille <= 1:
        return bougies
    groupees = []
    for debut in range(0, len(bougies) - taille + 1, taille):
        paquet = bougies[debut:debut + taille]
        groupees.append({
            "heure": paquet[0]["heure"],
            "ouverture": paquet[0]["ouverture"],
            "haut": max(b["haut"] for b in paquet),
            "bas": min(b["bas"] for b in paquet),
            "fermeture": paquet[-1]["fermeture"],
        })
    return groupees


def telecharger_chandeliers(symbole: str, intervalle: str = "15m") -> list:
    """Demande les bougies a Yahoo Finance et les rend pretes a peindre.
    Leve une exception (message en francais) si le reseau ou Yahoo fait
    des siennes : l'interface affichera le message sans mourir."""
    if intervalle not in CHOIX_INTERVALE:
        intervalle = "15m"
    intervalle_yahoo, plage, taille = CHOIX_INTERVALE[intervalle]
    url = URL_MODELE.format(symbole=urllib.request.quote(symbole,
                                                          safe="^.-="),
                            intervalle=intervalle_yahoo, plage=plage)
    demande = urllib.request.Request(url, headers=EN_TETES)
    try:
        with urllib.request.urlopen(demande, timeout=20) as reponse:
            texte = reponse.read().decode("utf-8")
    except Exception as erreur:
        raise RuntimeError(
            f"Impossible de joindre Yahoo Finance : {erreur}") from erreur
    bougies = lire_chandeliers(texte)
    if not bougies:
        raise RuntimeError(
            f"Yahoo Finance n'a aucune bougie pour « {symbole} » "
            f"(symbole inconnu ou marche ferme).")
    return agreger(bougies, taille)
