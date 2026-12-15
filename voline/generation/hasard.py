"""Le hasard de Voline : un seul générateur pour toute la génération.

Les banques de formulations, les mots de liaison et les questions
spontanées piochent toutes ici. Les tests peuvent figer le hasard avec
fixer(graine) pour rendre les réponses déterministes.
"""

import random

_ALEA = random.Random()


def fixer(graine=None) -> None:
    """Fixe le hasard (graine donnée) ou le rend à nouveau imprévisible."""
    global _ALEA
    _ALEA = random.Random(graine)


def choisir(choix: tuple):
    return _ALEA.choice(choix)
