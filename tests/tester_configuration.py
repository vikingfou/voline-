"""Tests de la configuration de VOLINE."""

import json
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from voline.configuration import charger_config, ErreurConfiguration, resoudre_chemin


RACINE = resoudre_chemin(".")
CHEMIN_CONFIG = os.path.join(RACINE, "config.json")


class TestConfiguration(unittest.TestCase):
    def deplacer_config(self):
        self.cache = CHEMIN_CONFIG + ".cache-test"
        os.rename(CHEMIN_CONFIG, self.cache)
        self.addCleanup(os.rename, self.cache, CHEMIN_CONFIG)

    def test_defauts_sans_config_json(self):
        self.deplacer_config()
        config = charger_config()
        self.assertEqual(config["temperature"], 0.8)
        self.assertEqual(config["contexte"], 4096)
        self.assertEqual(config["modele"], "data/modeles/voline.gguf")
        self.assertEqual(config["depot_huggingface"], "Qwen/Qwen2.5-3B-Instruct-GGUF")

    def test_config_json_complete_les_defauts(self):
        self.deplacer_config()
        with open(CHEMIN_CONFIG, "w", encoding="utf-8") as fichier:
            json.dump({"temperature": 0.3, "supplement": "ok"}, fichier)
        config = charger_config()
        self.assertEqual(config["temperature"], 0.3)
        self.assertEqual(config["supplement"], "ok")
        self.assertEqual(config["contexte"], 4096)

    def test_config_json_corrompue_leve_erreur(self):
        self.deplacer_config()
        with open(CHEMIN_CONFIG, "w", encoding="utf-8") as fichier:
            fichier.write("{pas du json")
        with self.assertRaises(ErreurConfiguration):
            charger_config()

    def test_resoudre_chemin_relatif_a_la_racine(self):
        self.assertEqual(
            resoudre_chemin("data/memoire"),
            os.path.normpath(os.path.join(RACINE, "data", "memoire")))
        self.assertEqual(resoudre_chemin("/absolu/x.gguf"), "/absolu/x.gguf")


if __name__ == "__main__":
    unittest.main()
