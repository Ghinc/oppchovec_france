"""Opp3, termes g et h de l'article (European Planning Studies, tableau 1) : « gi = 1 si la commune possède au moins un accès à un réseau de transport en commun (train, car), 0 sinon » ;
« hi = 1 si la commune dispose d'un réseau de transport en commun régulier par le bus, 0 sinon ».

Construit le fichier versionné `stage_ambroise/Données/opp3_acces_corse.json` (un enregistrement par commune corse) que lit `construire_indice_v2.py`.

Règle d'accès : la commune a au moins un arrêt (location_type 0) ou une gare (location_type 1) d'un des réseaux suivants, rattaché(e) à la commune qui le contient (contours
communaux simplifiés à 100 m ; à défaut la commune la plus proche à moins de 150 m) :
  - train : Chemins de fer de la Corse (fichier GTFS du Point d'accès national déposé le 3 mars 2026 ; gares et haltes réellement desservies, présentes dans stop_times.txt, points techniques « ADV » et « Cxxxx » écartés) ;
  - car   : Réseau interurbain - Corse du Sud (2A) (Via Strada) et Réseau interurbain - Haute Corse (2B) (lignes privées), export « Arrêts de transport en France » du
            13 janvier 2026 (le flux de Haute-Corse n'est plus en ligne : il n'est connu que par cet export).
Ne comptent pas pour g : les réseaux urbains (terme h), les autocars longue distance (BlaBlaCar Bus), les liaisons maritimes, l'arrêt d'aéroport et la navette estivale de la Restonica.

Terme h (décision du 2026-12-07, même règle que le calcul OppChoVec France 2024) : h = 1 si la commune a au moins un arrêt d'un réseau de bus urbain régulier (jeux de données
« Réseau urbain … » du Point d'accès national : Muvitarra, Via Bastia, A Citadina, A Berlina, A Balanina ; réseaux estivaux exclus), export « Arrêts de transport en France » du
9 septembre 2025, même règle de rattachement. La couronne desservie compte (Afa, Sarrola-Carcopino, Biguglia, Furiani…). Jusqu'au 2026-12-07 : h = 1 pour Ajaccio, Bastia,
Porto-Vecchio et L'Île-Rousse seulement (liste fixe, jugement de la doctorante du 2026-11-15 : desserte de la couronne partielle).

Entrées (hors dépôt) : C:/These/Données2/arrets_transport/arrets_communes.parquet (rattacher_arrets_communes.py, branche electre_tri_opp3_arrets),
                       C:/These/Données2/oppchovec_france_2024/sources/arrets_2025/arrets_20250909.csv (terme h),
                       C:/These/Données2/arrets_transport/gtfs_corse/chemins_de_fer_corse.zip, contours C:/These/Données2/medianes_france/4g/communes-100m.geojson.gz
Usage : python construire_opp3_acces.py
"""
import csv
import datetime
import gzip
import io
import json
import re
import sys
import zipfile
from pathlib import Path

import geopandas as gpd
import pandas as pd

sys.stdout.reconfigure(encoding="utf-8")
RACINE = Path(__file__).resolve().parents[2]
D = Path("C:/These/Données2/arrets_transport")
CONTOURS = Path("C:/These/Données2/medianes_france/4g/communes-100m.geojson.gz")
SORTIE = RACINE / "Données" / "opp3_acces_corse.json"
GEOJSON = RACINE / "Données" / "Commune_Corse.geojson"
FLUX_CAR = {"Réseau interurbain - Corse du Sud (2A)": "car_2A", "Réseau interurbain - Haute Corse (2B)": "car_2B"}
FICHIER_TRAIN = D / "gtfs_corse" / "chemins_de_fer_corse.zip"
EXPORT_H = Path("C:/These/Données2/oppchovec_france_2024/sources/arrets_2025/arrets_20250909.csv")
RE_URBAIN = re.compile(r"^Réseaux? urbains?\b", re.I)
RE_SAISON = re.compile(r"estiva|hivernal|saisonni", re.I)
TECHNIQUE = re.compile(r"\bADV\s?\d*$|\bC\d{3,4}$")      # points techniques du fichier ferroviaire (aiguillages, postes) : pas des gares


def lire_gtfs(z, nom):
    chemin = next(n for n in z.namelist() if n.split("/")[-1] == nom)
    with z.open(chemin) as f:
        return list(csv.DictReader(io.TextIOWrapper(f, encoding="utf-8-sig")))


def gares_desservies():
    z = zipfile.ZipFile(FICHIER_TRAIN)
    stops = lire_gtfs(z, "stops.txt")
    desservis = {r["stop_id"] for r in lire_gtfs(z, "stop_times.txt")}
    parents = {r["stop_id"]: r.get("parent_station", "") for r in stops}
    servis = desservis | {parents[s] for s in desservis if parents.get(s)}
    t = pd.DataFrame([r for r in stops if r["stop_id"] in servis and (r.get("location_type") or "0") in ("0", "1") and not TECHNIQUE.search(r["stop_name"])])
    t["lat"], t["lon"] = t["stop_lat"].astype(float), t["stop_lon"].astype(float)
    return t[["stop_id", "stop_name", "lat", "lon"]], len(stops)


def rattacher(df, com):
    p = gpd.GeoDataFrame(df.copy(), geometry=gpd.points_from_xy(df["lon"], df["lat"]), crs=4326).to_crs(2154)
    j = gpd.sjoin(p[["geometry"]], com[["code", "geometry"]], how="left", predicate="within")
    code = j[~j.index.duplicated(keep="first")]["code"].reindex(p.index)
    sans = code.isna()
    if sans.any():
        pn = gpd.sjoin_nearest(p.loc[sans, ["geometry"]], com[["code", "geometry"]], how="left", max_distance=150, distance_col="d")
        pn = pn[~pn.index.duplicated(keep="first")]
        code.loc[pn.index] = pn["code"].values
    return code


def main():
    communes = json.loads(GEOJSON.read_text(encoding="utf-8"))["features"]
    noms = {f["properties"]["code"] if "code" in f["properties"] else f["properties"]["INSEE_COM"]: f["properties"].get("nom", f["properties"].get("NOM", "")) for f in communes}
    a = pd.read_parquet(D / "arrets_communes.parquet", columns=["dataset_custom_title", "stop_id", "stop_name", "location_type", "code", "groupe30"])
    a = a[a["dataset_custom_title"].isin(FLUX_CAR) & a["code"].isin(noms)]
    car = a.assign(reseau=a["dataset_custom_title"].map(FLUX_CAR))

    with gzip.open(CONTOURS) as f:
        com = gpd.read_file(f)
    com = com[com["code"].str.match(r"^2[AB]")][["code", "geometry"]].to_crs(2154).reset_index(drop=True)
    train, declares = gares_desservies()
    train["code"] = rattacher(train, com)
    hors = int(train["code"].isna().sum())
    train = train.dropna(subset=["code"])

    u = pd.read_csv(EXPORT_H, dtype=str, low_memory=False, usecols=["dataset_custom_title", "stop_id", "stop_lat", "stop_lon"])
    u = u[u["dataset_custom_title"].str.contains(RE_URBAIN, na=False) & ~u["dataset_custom_title"].str.contains(RE_SAISON, na=False)].copy()
    u["lat"], u["lon"] = pd.to_numeric(u["stop_lat"], errors="coerce"), pd.to_numeric(u["stop_lon"], errors="coerce")
    u = u.dropna(subset=["lat", "lon"])
    u = u[u["lat"].between(41.3, 43.1) & u["lon"].between(8.5, 9.6)]                      # emprise de la Corse
    u["code"] = rattacher(u, com)
    u = u.dropna(subset=["code"])
    u["reseau"] = u["dataset_custom_title"].str.replace(RE_URBAIN, "", regex=True).str.strip()

    sortie = {}
    for c in sorted(noms):
        n_car2a = int(((car["code"] == c) & (car["reseau"] == "car_2A")).sum())
        n_car2b = int(((car["code"] == c) & (car["reseau"] == "car_2B")).sum())
        gares = sorted(set(train.loc[train["code"] == c, "stop_name"]))
        uc = u[u["code"] == c]
        sortie[c] = {"g": int(n_car2a + n_car2b + len(gares) > 0), "arrets_car_2A": n_car2a, "arrets_car_2B": n_car2b, "gares": gares,
                     "h": int(len(uc) > 0), "arrets_urbains": int(len(uc)), "reseaux_urbains": sorted(set(uc["reseau"]))}
    n_g = sum(v["g"] for v in sortie.values())
    doc = {
        "description": "Opp3, termes g et h (article EPS, tableau 1). g : 1 si la commune a au moins un arrêt de car interurbain ou une gare desservie, 0 sinon. Arrêts comptés en lignes de l'export "
                       "(un même arrêt peut figurer deux fois, une par sens) ; gares = noms des gares et haltes desservies des Chemins de fer de la Corse. h : 1 si la commune a au moins un arrêt "
                       "d'un réseau de bus urbain régulier (export du 9 septembre 2025), 0 sinon.",
        "construit_le": str(datetime.date.today()), "script": "stage_ambroise/Code/Python/construire_opp3_acces.py",
        "sources": {
            "car_2A": "Réseau interurbain - Corse du Sud (2A), Via Strada, Collectivité de Corse ; export « Arrêts de transport en France » du Point d'accès national du 13 janvier 2026 "
                      "(https://transport.data.gouv.fr/datasets/arrets-de-transport-en-france, ressource 81333)",
            "car_2B": "Réseau interurbain - Haute Corse (2B), lignes privées, Collectivité de Corse ; même export du 13 janvier 2026 (flux retiré du Point d'accès national depuis)",
            "train": "Chemins de fer de la Corse, fichier GTFS du Point d'accès national déposé le 3 mars 2026 (https://static.data.gouv.fr/resources/gtfs-transport-horaires-chemins-de-fer-corse-1/"
                     "20260303-151209/chemin-de-fer-de-la-corse.zip), téléchargé le 31 octobre 2026 ; gares et haltes présentes dans stop_times.txt",
            "h": "Réseaux urbains Muvitarra, Via Bastia, A Citadina, A Berlina, A Balanina : export « Arrêts de transport en France » du Point d'accès national du 9 septembre 2025 "
                 "(ressource 81333, 81333.20250909.084307.387696.csv), téléchargé le 7 décembre 2026",
        },
        "regle_de_rattachement": "arrêt rattaché à la commune dont le contour (simplifié à 100 m) le contient ; à défaut à la commune la plus proche à moins de 150 m",
        "non_comptes": "réseaux urbains (terme h), autocars longue distance (BlaBlaCar Bus), liaisons maritimes, arrêt d'aéroport, navette estivale de la Restonica",
        "bilan": {"communes": len(sortie), "communes_g_1": n_g, "communes_avec_car": sum(v["arrets_car_2A"] + v["arrets_car_2B"] > 0 for v in sortie.values()),
                  "communes_avec_gare": sum(bool(v["gares"]) for v in sortie.values()), "gares_declarees": declares, "gares_desservies": int(len(train) + hors),
                  "gares_hors_corse_ou_non_rattachees": hors,
                  "communes_h_1": sum(v["h"] for v in sortie.values())},
        "communes": sortie,
    }
    SORTIE.write_text(json.dumps(doc, ensure_ascii=False, indent=1), encoding="utf-8")
    print(doc["bilan"])


if __name__ == "__main__":
    main()
