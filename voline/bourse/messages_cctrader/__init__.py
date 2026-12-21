"""Les messages du protocole cTrader Open API, embarques dans VOLINE.

Ces fichiers sont generes a partir des definitions officielles de
Spotware (https://github.com/spotware/openapi-proto-messages,
licence MIT, (c) Spotware). Les embarquer evite d'installer le paquet
complet ctrader-open-api et sa dependance Twisted, qui refuse de se
compiler sans les outils Microsoft Visual C++ sur certains Windows.

Pour que ces fichiers fonctionnent, il suffit de :
    pip install protobuf==3.20.1
"""
