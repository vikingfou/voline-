"""Le test express d'eToro : verifie que les cles de config.json
donnent acces aux prix.

    python test_etoro.py
"""

import sys

from voline import configuration
from voline.bourse import etoro


def principal() -> int:
    config = configuration.charger_config()
    if not etoro.est_configure(config):
        print("eToro n'est pas configure : ajoute etoro_api_key et")
        print("etoro_user_key dans config.json (cles a generer sur")
        print("www.etoro.com, dans Settings > Trading > API Key")
        print("Management).")
        return 1
    print("Test de connexion a eToro (NASDAQ 100 en 15m)...")
    try:
        bougies = etoro.telecharger_chandeliers("NSDQ100", "15m", config)
    except Exception as erreur:
        print(f"[ECHEC] {erreur}")
        return 1
    print(f"[OK] {len(bougies)} bougies recues.")
    derniere = bougies[-1]
    print(f"     derniere : {derniere['heure']}  "
          f"ouverture {derniere['ouverture']:.2f}  "
          f"fermeture {derniere['fermeture']:.2f}")
    print("Tout est en ordre : Stella affichera les prix d'eToro.")
    return 0


if __name__ == "__main__":
    sys.exit(principal())
