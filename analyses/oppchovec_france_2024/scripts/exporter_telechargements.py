"""Fichiers à télécharger du site France : un classeur Excel par région et un classeur pour toutes les régions.

Pour chaque région (13, Corse comprise), une ligne par commune (ou arrondissement pour Paris, Lyon, Marseille) :
code, commune, rang, OppChoVec (poids de Betti de la région, 0-10), classe de Jenks, Opp, Cho, Vec (0-10),
intégrale de Choquet (capacité du script R, 0-10), population 2023 et les 10 indicateurs bruts.
Ce sont exactement les valeurs de l'onglet Stats et de la carte à l'ouverture (stats/<code>.json, écrit par
stats_regions_web.py) ; le code commune vient des contours de la carte.

Sorties (lues par les boutons de la section « Téléchargement » de index.html) :
  downloads/regions/<code>.xlsx            onglets « Communes » et « Lisez-moi »
  downloads/oppchovec_2024_toutes_regions.xlsx
                                           « Lisez-moi », « France » (toutes les communes avec leur région), un onglet par région
Relancer après stats_regions_web.py.
"""
import json
from pathlib import Path

import pandas as pd
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

DEPOT = Path(__file__).resolve().parents[3]
WEB = DEPOT / "stage_ambroise" / "Code" / "WEB"
SORTIE = DEPOT / "downloads"
GEO_CORSE = DEPOT / "stage_ambroise" / "Données" / "Commune_Corse.geojson"

# Colonne de stats/<code>.json -> (en-tête du fichier, format Excel, définition pour le Lisez-moi)
COLONNES = {
    "OppChoVec": ("OppChoVec (0-10)", "0.000", "Indice OppChoVec : agrégation CES (α = 2,5, β = 1,5) des trois dimensions avec les poids de Betti et al. (2008) calculés dans la région, puis min-max 0-10 dans la région"),
    "classe": ("Classe de Jenks (1-5)", "0", "Classe de la carte : 5 classes de Jenks de l'indice OppChoVec de la région (1 = la plus basse)"),
    "Opp": ("Opp (0-10)", "0.000", "Dimension Opportunités, min-max 0-10 dans la région"),
    "Cho": ("Cho (0-10)", "0.000", "Dimension Choix, min-max 0-10 dans la région"),
    "Vec": ("Vec (0-10)", "0.000", "Dimension Vécu, min-max 0-10 dans la région"),
    "Choquet": ("Intégrale de Choquet (0-10)", "0.000", "Intégrale de Choquet des trois dimensions (capacité du script R : 0,2 par dimension seule, 0,4 pour Opp + Cho, 0,8 pour Opp + Vec et Cho + Vec), min-max 0-10 dans la région"),
    "population": ("Population municipale 2023", "#,##0", "INSEE, population municipale 2023"),
    "Opp1": ("Opp1 Diplôme moyen (1-7)", "0.000", "Niveau moyen de diplôme (7 niveaux) des 18 ans et plus non scolarisés, recensement 2023"),
    "Opp2": ("Opp2 Diversité sociale (0-1)", "0.000", "Moyenne de la diversité de nuit (8 catégories socioprofessionnelles des résidents) et de jour (6 groupes des actifs à leur commune de travail + retraités), chacune 1 − Theil / ln n ; recensement 2023, MOBPRO 2023"),
    "Opp3": ("Opp3 Mobilité (0-1)", "0.000", "1/3 (part des ménages motorisés + arrêt de car ou gare + arrêt de bus urbain) ; recensement 2023, Point d'accès national (transport.data.gouv.fr)"),
    "Opp4": ("Opp4 Numérique (%)", "0.0", "1/3 (couverture 4G + éligibilité 30 Mbit/s + fibre) ; Arcep, T4 2024"),
    "Cho1": ("Cho1 Hors QPV (0-1)", "0.000", "exp(− part de la population en quartier prioritaire de la politique de la ville) ; QPV 2024, population 2020"),
    "Cho2": ("Cho2 Droit de vote (%)", "0.0", "100 × Français de 18 ans et plus / population de 16 ans et plus ; recensement 2023"),
    "Vec1": ("Vec1 Revenu fiscal moyen (€)", "#,##0", "Revenu fiscal de référence moyen par foyer fiscal ; DGFiP, IRCOM revenus 2024"),
    "Vec2": ("Vec2 Logement (0-1)", "0.000", "(exp(− personnes par pièce) + part des maisons) / 2 ; recensement 2023"),
    "Vec3": ("Vec3 Emploi (0-1)", "0.000", "Part pondérée des actifs : emploi stable 1, autres contrats 0,5, chômeurs 0 ; recensement 2023"),
    "Vec4": ("Vec4 Équipements à 20 min", "#,##0", "Nombre d'équipements de la BPE 2024 accessibles en 20 minutes en voiture (OSRM)"),
}


def codes_communes(code_region):
    """nom de l'appli -> code commune, d'après les contours de la carte."""
    chemin = GEO_CORSE if code_region == "94" else WEB / "regions" / code_region / "communes.geojson"
    geo = json.loads(chemin.read_text(encoding="utf-8"))
    codes = {}
    for f in geo["features"]:
        p = f["properties"]
        nom = p.get("nom") or p.get("NOM")
        if nom in codes:
            raise SystemExit(f"{code_region} : nom en double dans les contours : {nom}")
        codes[nom] = str(p["code"])
    return codes


def tableau_region(stats):
    t = pd.DataFrame(stats["communes"], columns=stats["colonnes"])
    codes = codes_communes(stats["code"])
    t.insert(0, "code", [codes.get(n) for n in t["nom"]])
    if t["code"].isna().any():
        raise SystemExit(f"{stats['region']} : communes sans code : {list(t.loc[t['code'].isna(), 'nom'])[:10]}")
    t = t.sort_values(["OppChoVec", "nom"], ascending=[False, True]).reset_index(drop=True)
    t.insert(2, "rang", t["OppChoVec"].rank(ascending=False, method="min").astype(int))
    t = t[["code", "nom", "rang"] + list(COLONNES)]
    return t.rename(columns={"code": "Code commune", "nom": "Commune", "rang": "Rang OppChoVec",
                             **{k: v[0] for k, v in COLONNES.items()}})


def mettre_en_forme(ws, formats=None, largeur_max=48):
    """En-tête en gras et figé, largeurs de colonnes, formats des nombres (en-tête -> format)."""
    for c in ws[1]:
        c.font = Font(bold=True, color="FFFFFF")
        c.fill = PatternFill("solid", fgColor="2F5D8A")
        c.alignment = Alignment(wrap_text=True, vertical="center")
    ws.freeze_panes = "C2" if formats else "A2"
    ws.row_dimensions[1].height = 32
    for j, col in enumerate(ws.iter_cols(min_row=1, max_row=min(ws.max_row, 300)), start=1):
        entete = col[0].value
        larg = max(len(str(c.value)) if c.value is not None else 0 for c in col)
        ws.column_dimensions[get_column_letter(j)].width = min(max(10, larg + 2), largeur_max)
        if formats and entete in formats:
            for (c,) in ws.iter_rows(min_row=2, min_col=j, max_col=j):
                c.number_format = formats[entete]


FORMATS = {v[0]: v[1] for v in COLONNES.values()} | {"Rang OppChoVec": "0"}


def lisez_moi_region(stats):
    pk = stats["pk"]
    lignes = [
        ("Région", stats["region"]),
        ("Communes", stats["n"]),
        ("Millésimes", "données 2023 à 2025 selon l'indicateur (voir ci-dessous)"),
        ("Normalisation", "min-max sur les communes de la région : les scores ne se comparent qu'à l'intérieur de la région"),
        ("Poids de Betti (Opp / Cho / Vec)", f"{pk['Opp']:.3f} / {pk['Cho']:.3f} / {pk['Vec']:.3f}".replace(".", ",")),
        ("Seuils de Jenks de l'indice", " | ".join(f"{s:.2f}".replace(".", ",") for s in stats["jenks"])),
        ("", ""),
    ] + [(v[0], v[2]) for v in COLONNES.values()]
    return pd.DataFrame(lignes, columns=["Élément", "Valeur"])


def ecrire(chemin, onglets):
    chemin.parent.mkdir(parents=True, exist_ok=True)
    with pd.ExcelWriter(chemin, engine="openpyxl") as w:
        for nom, (t, formats) in onglets.items():
            t.to_excel(w, sheet_name=nom, index=False)
            mettre_en_forme(w.sheets[nom], formats, largeur_max=48 if formats else 120)


def main():
    js = (WEB / "regions" / "regions.js").read_text(encoding="utf-8")
    regions = json.loads(js[js.index("["):js.rindex("]") + 1])
    toutes, resume, onglets_regions = [], [], {}
    for r in regions:
        stats = json.loads((WEB / "stats" / f"{r['code']}.json").read_text(encoding="utf-8"))
        t = tableau_region(stats)
        ecrire(SORTIE / "regions" / f"{r['code']}.xlsx",
               {"Communes": (t, FORMATS), "Lisez-moi": (lisez_moi_region(stats), None)})
        onglets_regions[stats["region"][:31]] = (t, FORMATS)
        toutes.append(t.assign(**{"Région": stats["region"]}))
        pk = stats["pk"]
        resume.append((stats["region"], r["code"], stats["n"], pk["Opp"], pk["Cho"], pk["Vec"]))
        print(f"{r['code']} {stats['region']} : {len(t)} communes")

    france = pd.concat(toutes, ignore_index=True)
    france = france[["Région"] + [c for c in france.columns if c != "Région"]]
    lisez_moi = pd.DataFrame(
        [("Contenu", "OppChoVec 2024 pour les 13 régions de France métropolitaine (Paris, Lyon, Marseille par arrondissement) : "
                     "un onglet par région, et l'onglet « France » qui les réunit."),
         ("Attention", "Chaque région est normalisée à part (min-max 0-10 et poids de Betti de la région) : "
                       "un score ne se compare qu'aux communes de la même région, pas d'une région à l'autre."),
         ("", "")]
        + [(v[0], v[2]) for v in COLONNES.values()], columns=["Élément", "Valeur"])
    poids = pd.DataFrame(resume, columns=["Région", "Code région", "Communes", "Poids Opp", "Poids Cho", "Poids Vec"])
    ecrire(SORTIE / "oppchovec_2024_toutes_regions.xlsx",
           {"Lisez-moi": (lisez_moi, None),
            "Poids par région": (poids, {"Poids Opp": "0.000", "Poids Cho": "0.000", "Poids Vec": "0.000", "Communes": "#,##0"}),
            "France": (france, FORMATS), **onglets_regions})
    print(f"Toutes les régions : {len(france)} communes")


if __name__ == "__main__":
    main()
