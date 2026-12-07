"""Part de la population couverte en 4G (au moins un opérateur), ARCEP T4 2024 x grille Filosofi 2021 (200 m), pour les unités du calcul France 2024
(communes 2025 + arrondissements de Paris, Lyon, Marseille). Même méthode que medianes_france/couverture_4g_france.py (carreau rattaché à l'unité qui contient
son centre ; unité sans carreau habité : couverture en son point représentatif), avec les contours 2025.

Usage : python couverture_4g_2025.py
"""
import sys
import time

import geopandas as gpd
import numpy as np
import pandas as pd

sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, "C:/These/Données2/medianes_france/scripts_et_resultats/medianes_france")
import couverture_4g_france as c4  # noqa: E402

import geo  # noqa: E402

c4.communes = lambda: geo.contours()[lambda d: ~d["code"].str.startswith("98")]
c4.OUT = geo.INTER


def main():
    c4.main()
    src = geo.INTER / "g4_communes_france.csv"
    dst = geo.INTER / "g4_unites_2025.csv"
    src.replace(dst)
    print("écrit :", dst)


if __name__ == "__main__":
    main()
