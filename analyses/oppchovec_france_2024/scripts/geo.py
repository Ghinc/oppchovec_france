"""Géographie de référence du calcul France 2024 : communes de France métropolitaine au 1er janvier 2025 (géographie du recensement 2023),
Paris, Lyon et Marseille remplacées par leurs 45 arrondissements municipaux (décision de la doctorante, 2026-12-07).

Contours : Etalab, contours administratifs 2025 (communes, 100 m) ; arrondissements : geo.api.gouv.fr (type arrondissement-municipal).
Table de passage : INSEE, table de passage annuelle 2025 (codes des années antérieures -> code au 1er janvier 2025).
"""
import gzip
import json
from pathlib import Path

import geopandas as gpd
import pandas as pd

RACINE = Path("C:/These/Données2/oppchovec_france_2024")
SRC = RACINE / "sources"
INTER = RACINE / "intermediaires"
INTER.mkdir(exist_ok=True)
PLM = {"75056": "751", "69123": "6938", "13055": "132"}          # commune -> début des codes de ses arrondissements

# régions (au 1er janvier 2016) par département de France métropolitaine
REGIONS = {
    "84": "01 03 07 15 26 38 42 43 63 69 73 74", "27": "21 25 39 58 70 71 89 90", "53": "22 29 35 56", "24": "18 28 36 37 41 45",
    "94": "2A 2B", "44": "08 10 51 52 54 55 57 67 68 88", "32": "02 59 60 62 80", "11": "75 77 78 91 92 93 94 95",
    "28": "14 27 50 61 76", "75": "16 17 19 23 24 33 40 47 64 79 86 87", "76": "09 11 12 30 31 32 34 46 48 65 66 81 82",
    "52": "44 49 53 72 85", "93": "04 05 06 13 83 84",
}
NOMS_REGIONS = {"84": "Auvergne-Rhône-Alpes", "27": "Bourgogne-Franche-Comté", "53": "Bretagne", "24": "Centre-Val de Loire", "94": "Corse",
                "44": "Grand Est", "32": "Hauts-de-France", "11": "Île-de-France", "28": "Normandie", "75": "Nouvelle-Aquitaine",
                "76": "Occitanie", "52": "Pays de la Loire", "93": "Provence-Alpes-Côte d'Azur"}
DEP_REG = {d: r for r, ds in REGIONS.items() for d in ds.split()}


def est_arm(code):
    code = str(code)
    return (code.startswith("751") and code != "75100" and len(code) == 5) or code.startswith("6938") or (code.startswith("132") and 13201 <= int(code) <= 13216)


def commune_de_arm(code):
    code = str(code)
    for com, p in PLM.items():
        if code.startswith(p) and est_arm(code):
            return com
    return code


def contours():
    """GeoDataFrame (code, nom, geometry, Lambert-93) des unités : communes métropolitaines 2025 hors PLM + 45 arrondissements."""
    with gzip.open(SRC / "contours_2025" / "communes-100m.geojson.gz") as f:
        c = gpd.read_file(f)
    c = c[~c["code"].str.startswith("97") & ~c["code"].isin(PLM)][["code", "nom", "geometry"]]
    a = gpd.read_file(SRC / "contours_2025" / "arrondissements_municipaux_geoapi.geojson")[["code", "nom", "geometry"]]
    u = pd.concat([c.to_crs(2154), a.set_crs(4326, allow_override=True).to_crs(2154)], ignore_index=True)
    return gpd.GeoDataFrame(u, geometry="geometry", crs=2154)


def table_passage():
    """{ancien code commune (2003-2024) : code au 1er janvier 2025} (France métropolitaine), d'après la table de passage annuelle 2025 de l'INSEE."""
    t = pd.read_excel(SRC / "cog" / "table_passage_annuelle_2025.xlsx", sheet_name="COM", header=5, dtype=str)
    cible = "CODGEO_2025"
    m = {}
    for col in [c for c in t.columns if c.startswith("CODGEO_") and c != cible]:
        for a, b in zip(t[col], t[cible]):
            if isinstance(a, str) and isinstance(b, str):
                m.setdefault(a, b)
    for b in t[cible].dropna():
        m[b] = b
    return m


def vers_2025(codes, passage=None):
    """Convertit des codes communes (géographies antérieures) en codes 2025 ; arrondissements laissés tels quels."""
    passage = passage or table_passage()
    return pd.Series([c if est_arm(c) else passage.get(c, c) for c in codes], index=getattr(codes, "index", None))


def unites_reference():
    """Liste ordonnée des codes des unités (communes du recensement 2023 hors PLM + arrondissements) avec région."""
    rp = pd.read_csv(Path("C:/These/Données2/medianes_france/rp2023/base_cc_logement_2023.csv"), sep=";", usecols=["CODGEO", "LIBGEO"], dtype=str)
    rp = rp[~rp["CODGEO"].isin(PLM)]
    arm = json.loads((SRC / "contours_2025" / "arrondissements_municipaux_centres.json").read_text(encoding="utf-8"))
    u = pd.concat([rp.rename(columns={"CODGEO": "code", "LIBGEO": "nom"}),
                   pd.DataFrame({"code": [x["code"] for x in arm], "nom": [x["nom"] for x in arm]})], ignore_index=True)
    u["dep"] = u["code"].str[:2]
    u["region"] = u["dep"].map(DEP_REG)
    assert u["region"].notna().all(), u[u.region.isna()]
    return u.set_index("code")
