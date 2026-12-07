"""Rattache les arrêts de l'export « Arrêts de transport en France » du 9 septembre 2025 (Point d'accès national) aux unités du calcul (communes 2025, arrondissements
de Paris, Lyon et Marseille) : commune qui contient l'arrêt, à défaut la plus proche à moins de 150 m (contours simplifiés à 100 m), comme diagnostic_arrets.py.

Ajoute le réseau de chaque arrêt dans les agrégats régionaux (préfixe de l'identifiant d'arrêt).
Sortie : intermediaires/arrets_20250909_unites.parquet

Usage : python arrets_2025.py
"""
import sys

import geopandas as gpd
import pandas as pd

import geo

sys.stdout.reconfigure(encoding="utf-8")


def reseau(stop_id):
    p = str(stop_id).split(":")
    if len(p) >= 5 and p[0] == "FR":
        return p[-1]
    return p[0]


def main():
    a = pd.read_csv(geo.SRC / "arrets_2025" / "arrets_20250909.csv", dtype=str, low_memory=False)
    a["lat"] = pd.to_numeric(a["stop_lat"], errors="coerce")
    a["lon"] = pd.to_numeric(a["stop_lon"], errors="coerce")
    a = a[a["lat"].notna() & a["lon"].notna()].copy()
    a["reseau"] = a["stop_id"].map(reseau)
    p = gpd.GeoDataFrame(a, geometry=gpd.points_from_xy(a["lon"], a["lat"]), crs=4326).to_crs(2154)
    com = geo.contours()
    j = gpd.sjoin(p[["geometry"]], com[["code", "geometry"]], how="left", predicate="within")
    j = j[~j.index.duplicated()]
    p["code"] = j["code"]
    sans = p["code"].isna()
    if sans.any():
        n = gpd.sjoin_nearest(p.loc[sans, ["geometry"]], com[["code", "geometry"]], how="left", max_distance=150, distance_col="d")
        n = n[~n.index.duplicated()]
        p.loc[sans, "code"] = n["code"]
    print(f"{len(p)} arrêts géolocalisés ; rattachés à une unité : {int(p['code'].notna().sum())} ; hors France métropolitaine ou en mer : {int(p['code'].isna().sum())}")
    out = pd.DataFrame(p.drop(columns="geometry"))
    out.to_parquet(geo.INTER / "arrets_20250909_unites.parquet")
    print("écrit :", geo.INTER / "arrets_20250909_unites.parquet")


if __name__ == "__main__":
    main()
