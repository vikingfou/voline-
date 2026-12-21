"""L'assistant de connexion a cTrader : a lancer UNE bonne fois.

    python assistant_cctrader.py

Il ouvre la page d'autorisation de cTrader dans ton navigateur, tu te
connectes et tu cliques « Allow access », puis il attrape tout seul le
code qui revient et range le jeton d'acces dans bases\\.
Ensuite Stella aura les prix de ton broker en direct.

    python assistant_cctrader.py test

testera la connexion en telechargeant quelques bougies de NAS100.
"""

import sys
import threading
import webbrowser
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import parse_qs, urlparse

from voline import configuration
from voline.bourse import cctrader


def _dire(texte: str = ""):
    print(texte, flush=True)


def _demander_le_port(config: dict) -> int:
    return urlparse(cctrader.cles(config)["redirect_uri"]).port or 8899


class _AttrapeCode(BaseHTTPRequestHandler):
    """Un mini serveur local : cTrader nous renvoie le code ici."""

    code = None

    def do_GET(self):  # noqa: N802 (nom impose par http.server)
        arguments = parse_qs(urlparse(self.path).query)
        if "code" in arguments:
            _AttrapeCode.code = arguments["code"][0]
            self.send_response(200)
        else:
            self.send_response(400)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.end_headers()
        message = ("<h2>Merci ! \u2764</h2><p>VOLINE a re\u00e7u son "
                   "autorisation. Tu peux fermer cette page et "
                   "revenir dans la console.</p>" if _AttrapeCode.code
                   else "<h2>Oups, pas de code dans cette page.</h2>")
        self.wfile.write(message.encode("utf-8"))

    def log_message(self, *args):  # on reste discret dans la console
        pass


def connecter() -> int:
    config = configuration.charger_config()
    if not cctrader.est_configure(config):
        _dire("cTrader n'est pas encore configure dans config.json.")
        _dire("Ajoute ces lignes (les cles de ton application sur")
        _dire("https://openapi.ctrader.com/apps) :")
        _dire()
        _dire('  "ctrader_client_id": "ton-client-id",')
        _dire('  "ctrader_client_secret": "ton-client-secret",')
        _dire('  "ctrader_compte": "demo",')
        _dire()
        _dire("(ou \"reel\" a la place de \"demo\" pour ton compte reel)")
        _dire()
        _dire("Puis relance :  python assistant_cctrader.py")
        return 1

    port = _demander_le_port(config)
    try:
        serveur = HTTPServer(("127.0.0.1", port), _AttrapeCode)
    except OSError as erreur:
        _dire(f"[ERREUR] Impossible d'ecouter sur le port {port} : {erreur}")
        return 1

    url = cctrader.url_autorisation(config)
    _dire("1) Ton navigateur va s'ouvrir. Connecte-toi avec ton cTrader")
    _dire("   ID et clique sur « Allow access ».")
    _dire()
    _dire("Si rien ne s'ouvre, copie ce lien dans ton navigateur :")
    _dire(url)
    _dire()
    _dire("2) J'attends le retour sur http://localhost:" + str(port) + " ...")
    threading.Thread(target=webbrowser.open, args=(url,),
                     daemon=True).start()
    try:
        serveur.handle_request()  # une seule demande suffit
    except KeyboardInterrupt:
        pass
    serveur.server_close()

    if not _AttrapeCode.code:
        _dire("[ERREUR] Pas de code recu. Relance l'assistant, ou ouvre")
        _dire("le lien ci-dessus a la main et accepte l'acces.")
        return 1

    try:
        jeton = cctrader.echanger_code(_AttrapeCode.code, config)
    except Exception as erreur:
        _dire(f"[ERREUR] {erreur}")
        return 1
    cctrader.sauver_jeton(jeton)
    _dire("C'est bon ! Le jeton est range dans bases\\cctrader_jeton.json.")
    _dire("VOLINE peut maintenant lire les prix de ton broker.")
    _dire("Pour verifier tout de suite :  python assistant_cctrader.py test")
    return 0


def tester() -> int:
    config = configuration.charger_config()
    _dire("Test de connexion a cTrader (NASDAQ en 1h)...")
    try:
        bougies = cctrader.telecharger_chandeliers("NAS100", "1h", config)
    except Exception as erreur:
        _dire(f"[ECHEC] {erreur}")
        return 1
    _dire(f"[OK] {len(bougies)} bougies recues.")
    derniere = bougies[-1]
    _dire(f"     derniere : {derniere['heure']}  "
          f"ouverture {derniere['ouverture']:.2f}  "
          f"fermeture {derniere['fermeture']:.2f}")
    _dire("Tout est en ordre : Stella affichera les prix de ton broker.")
    return 0


def principal() -> int:
    if len(sys.argv) > 1 and sys.argv[1].lower() == "test":
        return tester()
    return connecter()


if __name__ == "__main__":
    sys.exit(principal())
