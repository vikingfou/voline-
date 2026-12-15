"""Le programme scolaire de VOLINE.

Chaque leçon est une fiche de préparation de la maîtresse :
  - "titre"   : le sujet du jour ;
  - "regle"   : la règle expliquée par la maîtresse ;
  - "mots"    : [(mot, definition a enregistrer), ...] — ce que VOLINE
                doit retenir. Ces definitions sont FIABLES et d'origine
                "ecole" : c'est du cours, pas de l'ouïe-dire ;
  - "question": la question de revision posee a VOLINE en fin de lecon.

Les definitions doivent rester courtes et simples : elles deviennent
des phrases que VOLINE re-cite elle-meme.
"""

LECONS = {
    "francais": [
        {
            "titre": "Les adjectifs et l'accord",
            "regle": ("Un adjectif précise un nom. Il s'accorde : au "
                      "féminin, la plupart prennent un -e (une tendance "
                      "forte), au pluriel un -s (des marchés risqués). "
                      "Certaines formes sont irrégulières : beau devient "
                      "belle, nouveau devient nouvelle."),
            "mots": [
                ("fiable", "quelque chose sur quoi on peut compter, qui ne "
                           "trompe pas"),
                ("forte", "qui a beaucoup de force ou d'intensité, au "
                          "féminin"),
                ("haute", "qui est élevé, au féminin"),
                ("basse", "qui est peu élevé, au féminin"),
                ("rapide", "qui va vite"),
                ("dangereuse", "qui peut faire du mal, au féminin"),
            ],
            "question": "Comment dit-on le contraire de rapide ?",
        },
        {
            "titre": "Les émotions",
            "regle": ("Les émotions sont des noms qui décrivent ce qu'on "
                      "ressent. Les connaître permet de comprendre ce que "
                      "les gens vivent, et de le dire avec les bons mots."),
            "mots": [
                ("espoir", "le sentiment qui porte à attendre quelque "
                           "chose de bien"),
                ("peur", "le sentiment qu'on ressent face à un danger"),
                ("joie", "le grand bonheur qu'on ressent dans un moment "
                         "agréable"),
                ("tristesse", "le sentiment qu'on ressent quand on est "
                              "malheureux"),
                ("courage", "la force qui permet d'affronter ce qui fait "
                            "peur"),
                ("patience", "la qualité de celui qui sait attendre sans "
                             "se fâcher"),
            ],
            "question": "Quel mot va avec « attendre sans se fâcher » ?",
        },
        {
            "titre": "La négation",
            "regle": ("Pour dire le contraire d'une phrase, on entoure le "
                      "verbe avec « ne ... pas » : « je sais » devient "
                      "« je ne sais pas ». Avec jamais ou rien, la phrase "
                      "reste négative sans « pas » : « je ne vois rien »."),
            "mots": [
                ("jamais", "à aucun moment, à aucune occasion"),
                ("rien", "aucune chose"),
                ("erreur", "ce qu'on fait quand on se trompe"),
                ("vérité", "ce qui est conforme à la réalité"),
            ],
            "question": "Comment dit-on « je sais » en négatif ?",
        },
        {
            "titre": "Les pronoms",
            "regle": ("Un pronom remplace un nom pour ne pas le répéter. "
                      "À chaque personne correspond son pronom : je parle "
                      "de moi, tu de toi, il ou elle de quelqu'un d'autre, "
                      "nous d'un groupe qui parle de lui-même."),
            "mots": [
                ("pronom", "un mot qui remplace un nom : je, tu, il, elle..."),
                ("je", "le pronom de celui qui parle"),
                ("tu", "le pronom de la personne à qui l'on parle"),
                ("il", "le pronom de celui ou ce dont on parle, au masculin"),
                ("elle", "le pronom de celle ou ce dont on parle, au féminin"),
                ("nous", "le pronom d'un groupe qui parle de lui-même"),
            ],
            "question": "Quel pronom remplace « Marie » ?",
        },
        {
            "titre": "Les mots de liaison",
            "regle": ("Les mots de liaison relient les idées entre elles. "
                      "Avec eux, on explique pourquoi, on oppose, on "
                      "enchaîne : c'est ce qui rend une explication claire "
                      "au lieu d'une suite de phrases sans lien."),
            "mots": [
                ("donc", "mot de liaison qui annonce la conséquence"),
                ("parce que", "mot de liaison qui donne la cause"),
                ("mais", "mot de liaison qui oppose deux idées"),
                ("ensuite", "mot de liaison qui indique ce qui vient après"),
                ("d'abord", "mot de liaison qui indique ce qui vient en "
                            "premier"),
                ("pourtant", "mot de liaison qui marque une surprise face "
                             "à ce qu'on attendait"),
            ],
            "question": "Quel mot de liaison donne la cause ?",
        },
        {
            "titre": "Les mots des questions",
            "regle": ("Pour poser une question, on utilise des mots "
                      "interrogatifs. Chacun cherche une information "
                      "précise : une personne, un lieu, un moment, une "
                      "cause ou une quantité."),
            "mots": [
                ("qui", "mot interrogatif qui cherche une personne"),
                ("où", "mot interrogatif qui cherche un lieu"),
                ("quand", "mot interrogatif qui cherche un moment"),
                ("pourquoi", "mot interrogatif qui cherche une cause"),
                ("combien", "mot interrogatif qui cherche une quantité"),
                ("comment", "mot interrogatif qui cherche une manière de "
                            "faire"),
            ],
            "question": "Quel mot interrogatif cherche une cause ?",
        },
    ],
    "bourse": [
        {
            "titre": "Le marché et ses acteurs",
            "regle": ("La bourse est un lieu d'échange. On y achète et "
                      "vends des titres : actions, obligations, devises. "
                      "Le prix naît de la rencontre entre acheteurs et "
                      "vendeurs."),
            "mots": [
                ("action", "un titre qui représente une part d'une "
                           "entreprise"),
                ("obligation", "un titre de dette : on prête de l'argent "
                               "et on est remboursé avec intérêt"),
                ("dividende", "la part des bénéfices qu'une entreprise "
                              "verse à ses actionnaires"),
                ("acheteur", "celui qui veut acquérir un titre à un prix "
                             "donné"),
                ("vendeur", "celui qui propose de céder un titre à un "
                            "prix donné"),
                ("courtier", "l'intermédiaire qui transmet les ordres au "
                             "marché"),
            ],
            "question": "Qui transmet les ordres au marché ?",
        },
        {
            "titre": "Lire un graphique",
            "regle": ("Un graphique de bourse montre le prix dans le "
                      "temps. Chaque bougie résume une période : ouverture, "
                      "clôture, plus haut, plus bas. Les tendances, les "
                      "supports et les résistances aident à lire ce "
                      "mouvement."),
            "mots": [
                ("tendance", "la direction générale dans laquelle évolue "
                             "un prix"),
                ("support", "un niveau de prix où les acheteurs reviennent "
                            "et font remonter le cours"),
                ("résistance", "un niveau de prix où les vendeurs reviennent "
                               "et font redescendre le cours"),
                ("bougie", "la représentation d'une période : ouverture, "
                           "clôture, plus haut et plus bas"),
                ("volume", "la quantité de titres échangés sur une "
                           "période"),
                ("hausse", "un mouvement de prix qui monte"),
                ("baisse", "un mouvement de prix qui descend"),
            ],
            "question": "Comment s'appelle le niveau où les acheteurs "
                        "reviennent ?",
        },
        {
            "titre": "Gérer le risque",
            "regle": ("Sur les marchés, la première règle n'est pas de "
                      "gagner mais de ne pas tout perdre. On définit avant "
                      "chaque trade ce qu'on accepte de perdre, et on "
                      "regarde le gain espéré par rapport à ce risque."),
            "mots": [
                ("capital", "l'argent dont on dispose pour investir"),
                ("perte", "l'argent qu'on perd sur une position"),
                ("profit", "l'argent qu'on gagne sur une position"),
                ("levier", "un outil qui multiplie l'exposition, et donc "
                           "le risque comme le gain possible"),
                ("liquidité", "la facilité à acheter ou vendre sans faire "
                              "bouger le prix"),
                ("discipline", "la qualité de celui qui suit son plan "
                               "sans se laisser porter par les émotions"),
            ],
            "question": "Que doit-on définir avant d'ouvrir un trade ?",
        },
        {
            "titre": "Les indicateurs",
            "regle": ("Un indicateur est un calcul fait sur les prix "
                      "passés pour aider à lire le marché. Aucun "
                      "indicateur ne devine l'avenir : il montre seulement "
                      "ce qui s'est déjà passé, sous une forme plus facile "
                      "à comparer."),
            "mots": [
                ("indicateur", "un calcul fait sur les prix pour aider à "
                               "lire le marché"),
                ("rsi", "un indicateur de 0 à 100 qui montre si un prix "
                        "monte ou baisse trop vite"),
                ("macd", "un indicateur qui compare deux moyennes pour "
                         "repérer les changements de tendance"),
                ("atr", "un indicateur qui mesure à quel point les prix "
                        "bougent beaucoup"),
                ("moyenne", "la valeur obtenue en additionnant plusieurs "
                            "prix puis en divisant par leur nombre"),
                ("volatilité", "l'ampleur des mouvements d'un prix dans "
                               "le temps"),
            ],
            "question": "Que mesure l'ATR ?",
        },
        {
            "titre": "Les ordres et les trades",
            "regle": ("On ne pose pas un trade au hasard : on passe un "
                      "ordre, on définit où l'on sort, et on connaît le "
                      "vocabulaire de la position. Bien nommer les "
                      "choses, c'est déjà bien gérer son risque."),
            "mots": [
                ("ordre", "l'instruction donnée pour acheter ou vendre"),
                ("stop", "l'ordre qui ferme une position pour limiter "
                         "une perte"),
                ("position", "un trade ouvert, en achat ou en vente"),
                ("lot", "la quantité standard d'un trade"),
                ("pip", "le plus petit mouvement de prix d'une devise"),
                ("spread", "le petit écart entre le prix d'achat et le "
                           "prix de vente"),
            ],
            "question": "Quel ordre limite une perte ?",
        },
    ],
}
