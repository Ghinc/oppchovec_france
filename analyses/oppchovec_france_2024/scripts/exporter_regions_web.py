"""Exporte, pour chacune des 12 régions de France métropolitaine autres que la Corse, les fichiers que lit l'appli (même format que pour la Corse) :
  stage_ambroise/Code/WEB/regions/<code région>/data_scores_0_10.json     indicateurs et scores (min-max dans la région, poids égaux), clé = nom de la commune
  stage_ambroise/Code/WEB/regions/<code région>/communes.geojson          contours (propriétés code, nom ; coordonnées à 4 décimales, simplifiées à ~30 m)
  stage_ambroise/Code/WEB/regions/<code région>/seuils_jenks_optimal_gvf.json   5 classes de Jenks (même calcul que calculer_jenks_5_classes.py)
et stage_ambroise/Code/WEB/regions/regions.js (liste des régions, emprise de chacune) ; la Corse garde les fichiers de l'appli.

Noms : un nom porté par plusieurs communes de la même région reçoit le numéro de son département entre parenthèses (« Sainte-Colombe (33) »).
Les unités sans les 10 indicateurs (9 en France, voir resume.txt) ne sont pas exportées.

Usage : python exporter_regions_web.py   (après oppchovec_france_2024.py)
"""
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import shapely
from jenkspy import jenks_breaks

sys.stdout.reconfigure(encoding="utf-8")
import geo  # noqa: E402

RACINE = Path(__file__).resolve().parents[3]
WEB = RACINE / "stage_ambroise" / "Code" / "WEB"
SORTIE = WEB / "regions"
RESULTATS = Path(__file__).resolve().parents[1] / "resultats" / "oppchovec_france_2024.csv"
INDICATEURS = ["Opp1", "Opp2", "Opp3", "Opp4", "Cho1", "Cho2", "Vec1", "Vec2", "Vec3", "Vec4"]
SCORES = ["OppChoVec", "Score_Opp", "Score_Cho", "Score_Vec", "OppChoVec_0_10", "Score_Opp_0_10", "Score_Cho_0_10", "Score_Vec_0_10"]
VARIABLES_JENKS = ["OppChoVec_0_10", "Score_Opp_0_10", "Score_Cho_0_10", "Score_Vec_0_10"]
CORSE = "94"


def gvf(data, breaks):
    classes = np.digitize(data, breaks[1:-1])
    sdam = sum(np.sum((data[classes == i - 1] - data[classes == i - 1].mean()) ** 2) for i in range(1, len(breaks)) if np.any(classes == i - 1))
    sdat = np.sum((data - data.mean()) ** 2)
    return (sdat - sdam) / sdat if sdat > 0 else 0


def seuils(d):
    out = {"metadata": {"description": "Seuils de Jenks avec 5 classes fixées", "methode": "Jenks Natural Breaks", "nb_classes": 5, "note": "Tous les seuils sont garantis <= 10"}}
    for v in VARIABLES_JENKS:
        arr = d[v].to_numpy(dtype=float)
        b = jenks_breaks(arr, n_classes=5)
        out[v] = {"breaks": [min(float(x), 10.0) for x in b[1:-1]], "gvf": float(gvf(arr, b)), "nb_classes": 5, "min": float(arr.min()), "max": float(arr.max())}
    return out


def main():
    r = pd.read_csv(RESULTATS, dtype={"code": str, "dep": str, "region": str}, encoding="utf-8-sig", low_memory=False).set_index("code")
    r = r.dropna(subset=INDICATEURS + SCORES)
    contours = geo.contours().to_crs(4326).set_index("code")
    regions = []
    for reg, d in r.groupby("region"):
        nom_reg = geo.NOMS_REGIONS[reg]
        g = contours.loc[d.index, "geometry"]
        minx, miny, maxx, maxy = g.total_bounds
        regions.append({"code": reg, "nom": nom_reg, "communes": int(len(d)), "bornes": [[round(miny, 4), round(minx, 4)], [round(maxy, 4), round(maxx, 4)]]})
        if reg == CORSE:
            continue
        doublon = d["nom"].duplicated(keep=False)
        noms = d["nom"].where(~doublon, d["nom"] + " (" + d["dep"] + ")")
        assert not noms.duplicated().any()
        data = {noms[c]: {**{k: float(d.loc[c, k]) for k in SCORES}, **{k: float(d.loc[c, k]) for k in INDICATEURS}} for c in d.index}
        geom = shapely.set_precision(shapely.make_valid(shapely.simplify(g.values, 0.0003, preserve_topology=True)), 0.0001)
        feats = [{"type": "Feature", "properties": {"code": c, "nom": noms[c]}, "geometry": shapely.geometry.mapping(x)} for c, x in zip(d.index, geom)]
        dossier = SORTIE / reg
        dossier.mkdir(parents=True, exist_ok=True)
        (dossier / "data_scores_0_10.json").write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
        (dossier / "communes.geojson").write_text(json.dumps({"type": "FeatureCollection", "features": feats}, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
        (dossier / "seuils_jenks_optimal_gvf.json").write_text(json.dumps(seuils(d), ensure_ascii=False, indent=1), encoding="utf-8")
        taille = sum(f.stat().st_size for f in dossier.iterdir()) / 1e6
        print(f"{reg} {nom_reg} : {len(d)} communes, {int(doublon.sum())} noms complétés du département, {taille:.1f} Mo")
    regions.sort(key=lambda x: x["nom"])
    js = ("// Généré par analyses/oppchovec_france_2024/scripts/exporter_regions_web.py : régions proposées dans le menu « Région » (OppChoVec 2024, min-max dans chaque région)\n"
          "window.REGIONS_OPPCHOVEC = " + json.dumps(regions, ensure_ascii=False, indent=1) + ";\n")
    (SORTIE / "regions.js").write_text(js, encoding="utf-8")
    print("écrit :", SORTIE)


if __name__ == "__main__":
    main()
