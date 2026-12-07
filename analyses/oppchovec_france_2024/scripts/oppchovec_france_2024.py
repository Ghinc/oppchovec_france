"""OppChoVec 2024 pour toute la France métropolitaine, normalisé à l'échelle de chaque région (13 régions), avec la formule du site du 4 décembre 2026
(branche demo_outil_evolution fd32f0c = indice de la thèse : construire_indice_v2.py + regenerer_data_scores.py).

Unités : communes au 1er janvier 2025 (géographie du recensement 2023) ; Paris, Lyon et Marseille découpées en 45 arrondissements municipaux.
Millésimes : 2023 à 2025, sauf Cho1 (population en QPV au 1er janvier 2020, seule référence publiée).

Indicateurs (mêmes formules que l'appli) :
  Opp1  niveau de diplôme moyen (7 niveaux) des 15 ans et plus non scolarisés, 15-17 ans non scolarisés retirés du niveau 1 ; RP 2023.
  Opp2  (nuit + jour) / 2, chacune = 1 - Theil / ln n ; nuit : 8 CSP des habitants de 15 ans et plus (RP 2023) ; jour : 6 groupes d'actifs occupés à leur
        commune de travail (MOBPRO 2023) + retraités à leur commune de résidence.
  Opp3  (v + g + h) / 3 ; v = part des ménages avec au moins une voiture (RP 2023) ; g, h : arrêts de transport du 9 septembre 2025 (opp3_gh.py, règle nationale).
  Opp4  (4G + débit >= 30 Mbit/s + fibre) / 3 ; 4G : ARCEP T4 2024 x grille Filosofi 2021 (couverture_4g_2025.py) ; débit et fibre : ARCEP T4 2024 (offres filaires).
  Cho1  exp(- part de la population municipale en QPV) ; QPV 2024 au 1/1/2020 / population municipale 2020.
  Cho2  Français de 18 ans et plus / population de 16 ans et plus, en % (cho2_droit_de_vote.py) ; RP 2023, NAT1 et POP1.
  Vec1  revenu fiscal moyen par foyer (IRCOM revenus 2024) ; secret statistique : moyenne du département.
  Vec2  (exp(-personnes par pièce) + part de maisons) / 2 ; RP 2023.
  Vec3  (0,5 x autres contrats + CDI, fonctionnaires, non-salariés) / (chômeurs + ces deux groupes) ; RP 2023.
  Vec4  équipements de la BPE 2025 à 20 minutes ou moins en voiture du centre (OSRM).

Agrégation (regenerer_data_scores.recalculer, poids égaux) : min-max de chaque indicateur sur les unités de la région ; Score_Opp, Score_Cho, Score_Vec =
moyennes ; OppChoVec = 1/3 x (somme des Score^1,5)^(2,5/1,5) ; versions 0-10 = min-max x 10 dans la région.

Usage : python oppchovec_france_2024.py
"""
import json
import math
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.stdout.reconfigure(encoding="utf-8")
APPLI = Path(__file__).resolve().parents[3] / "stage_ambroise"   # appli de ce dépôt (branche oppchovec_france_h_couronne)
sys.path.insert(0, str(APPLI / "Code" / "Python"))
from calculer_diversite_jour import lire_mobpro  # noqa: E402,F401
from cho2_droit_de_vote import cho2, effectifs_nat1_large, effectifs_pop1_large  # noqa: E402
from construire_serie_temporelle import opp2_nuit_jour  # noqa: E402
from regenerer_data_scores import DIMENSIONS, INDICATEURS, recalculer  # noqa: E402

import geo  # noqa: E402
import opp3_gh  # noqa: E402

RP_COM = Path("C:/These/Données2/medianes_france/rp2023")
RP_ARM = geo.INTER / "rp2023_arm"
SRC = Path("C:/These/Données2/indice_v2_sources")
RES = Path(__file__).resolve().parents[1] / "resultats"           # analyses/oppchovec_france_2024/resultats (les sources restent dans C:/These/Données2/oppchovec_france_2024)
RES.mkdir(exist_ok=True)
NIVEAUX = {"DIPLMIN": 1, "BEPC": 2, "CAPBEP": 3, "BAC": 4, "SUP2": 5, "SUP34": 6, "SUP5": 7}


def lire(nom, unites):
    """Base du recensement 2023 : communes (sans Paris, Lyon, Marseille entiers) + arrondissements, réindexée sur les unités."""
    parts = []
    for d in (RP_COM, RP_ARM):
        x = pd.read_csv(d / nom, sep=";", dtype={"CODGEO": str}, low_memory=False).set_index("CODGEO")
        for col in x.columns:
            if col != "LIBGEO":
                x[col] = pd.to_numeric(x[col], errors="coerce")
        parts.append(x[~x.index.isin(geo.PLM)])
    x = pd.concat(parts)
    manquent = set(unites) - set(x.index)
    if manquent:
        sys.exit(f"{nom} : unités absentes {sorted(manquent)[:10]}")
    return x.reindex(unites)


def vers_unites(serie_ou_df, passage, unites, plm="repartir"):
    """Données additives (effectifs) d'une géographie antérieure -> unités 2025 (somme des communes fusionnées).
    Paris, Lyon, Marseille donnés en entier (code commune) : plm='repartir' copie la valeur (pour des parts déjà calculées, pas pour des effectifs)."""
    s = serie_ou_df.copy()
    s.index = [c if geo.est_arm(c) else passage.get(c, c) for c in s.index]
    s = s.groupby(level=0).sum(min_count=1)
    if plm == "repartir":
        for com in geo.PLM:
            if com in s.index:
                for u in [u for u in unites if geo.commune_de_arm(u) == com]:
                    if u not in s.index:
                        s.loc[u] = s.loc[com]
    return s.reindex(unites)


def indicateurs(u):
    unites = list(u.index)
    passage = geo.table_passage()
    I, C = {}, {}

    # Opp1
    d = lire("base_cc_diplomes_formation_2023.csv", unites)
    eff = pd.DataFrame({n: d[f"P23_NSCOL15P_{k}"] for k, n in NIVEAUX.items()})
    retire = (d["P23_POP1517"] - d["P23_SCOL1517"]).clip(lower=0).clip(upper=eff[1])
    eff[1] = eff[1] - retire
    I["Opp1"] = (eff * eff.columns.to_numpy()).sum(axis=1) / eff.sum(axis=1)

    # Opp2 : nuit (8 CSP des habitants) + jour (MOBPRO 2023 à la commune de travail, arrondissements compris, + retraités)
    d = lire("base_cc_evol_struct_pop_2023.csv", unites)
    cs = [c for c in d.columns if c.startswith("C23_POP15P_STAT_GSEC")]
    assert len(cs) == 8, cs
    x = d[cs].astype(float)
    x.columns = [f"cs{i}" for i in range(1, 9)]
    m = pd.read_parquet(SRC / "mobpro_2023" / "RP2023_mobpro.parquet", columns=["DCLT", "GS", "IPONDI"])
    m["groupe"] = m["GS"].astype(int)
    m = m[m["groupe"].between(1, 6)]
    trav = m.pivot_table(index="DCLT", columns="groupe", values="IPONDI", aggfunc="sum", fill_value=0.0)
    absents_mobpro = sorted(set(trav.index) - set(unites) - {"99999"})
    trav = trav.reindex(unites).fillna(0.0).reindex(columns=range(1, 7), fill_value=0.0)
    trav.columns = [f"j{k}" for k in range(1, 7)]
    trav["j7"] = x["cs7"]
    I["Opp2"], comp2 = opp2_nuit_jour(x, trav)
    C["Opp2_nuit"], C["Opp2_jour"] = comp2["nuit"], comp2["jour"]
    C["mobpro_lieux_de_travail_hors_unites"] = len(absents_mobpro)

    # Opp3 et Vec2 : logement
    lg = lire("base_cc_logement_2023.csv", unites)
    v = 100 * lg["P23_RP_VOIT1P"] / lg["P23_RP"]
    gh, bilan_gh = opp3_gh.termes_gh(unites)
    I["Opp3"] = (v / 100 + gh["g"] + gh["h"]) / 3
    C["Opp3_voiture"], C["Opp3_g"], C["Opp3_h"] = v, gh["g"], gh["h"]
    ppp = lg["P23_PMEN"] / lg["P23_NBPI_RP"]
    maisons = lg["P23_RPMAISON"] / lg["P23_RP"]
    I["Vec2"] = (np.exp(-ppp) + maisons) / 2

    # Vec3
    ce = lire("base_cc_caract_emp_2023.csv", unites)
    ac = lire("base_cc_emploi_pop_active_2023.csv", unites)
    autre_h = next(k for k in ce.columns if k.startswith("(P23_HSAL15P_CDD)"))
    autre_f = next(k for k in ce.columns if k.startswith("(P23_FSAL15P_CDD)"))
    chom = ac["P23_CHOM1564"]
    stable = ce["P23_HSAL15P_CDI"] + ce["P23_FSAL15P_CDI"] + ce["P23_NSAL15P"]
    autres = ce[autre_h] + ce[autre_f]
    I["Vec3"] = (0.5 * autres + stable) / (chom + stable + autres)

    # Cho2
    pop = lire("TD_POP1_2023.csv", unites)
    nat = lire("TD_NAT1_2023.csv", unites)
    c2 = cho2(**effectifs_pop1_large(pop), **effectifs_nat1_large(nat))
    I["Cho2"] = c2["valeur"]
    C["Cho2_plafond_utilise"] = int(c2["plafond_utilise"].sum())
    C["population_2023"] = pop.drop(columns=["LIBGEO"]).astype(float).sum(axis=1)

    # Opp4 : 4G (unités 2025) ; débit et fibre (géographie ARCEP -> 2025, effectifs de locaux additionnés ; Paris, Lyon, Marseille : valeur de la commune)
    g4 = pd.read_csv(geo.INTER / "g4_unites_2025.csv", dtype={"code": str}, encoding="utf-8-sig").set_index("code")["g4"].reindex(unites)
    deb = pd.read_csv(SRC / "arcep_2024_T4" / "commune_debit_filaire.csv", sep=";", dtype={"code_insee": str}).set_index("code_insee")
    tec = pd.read_csv(SRC / "arcep_2024_T4" / "commune_techno.csv", sep=";", dtype={"code_insee": str}).set_index("code_insee")
    deb = deb[~deb.index.str.startswith("97")]
    tec = tec[~tec.index.str.startswith("97")]
    locaux = vers_unites(deb[["nbr", "elig_thd30"]].astype(float), passage, unites, plm=None)
    locaux_f = vers_unites(tec[["nbr", "elig_ftth"]].astype(float), passage, unites, plm=None)
    debit = 100 * locaux["elig_thd30"] / locaux["nbr"]
    fibre = 100 * locaux_f["elig_ftth"] / locaux_f["nbr"]
    # parts de la commune entière copiées sur ses arrondissements ; Neussargues-en-Pinatelle (15141), rétablie en 5 communes au 1/1/2025, de même
    morceaux = {com: [x_ for x_ in unites if geo.commune_de_arm(x_) == com] for com in geo.PLM}
    morceaux["15141"] = ["15031", "15035", "15047", "15171"]
    for com, arm in morceaux.items():
        debit[arm] = 100 * deb.loc[com, "elig_thd30"] / deb.loc[com, "nbr"]
        fibre[arm] = 100 * tec.loc[com, "elig_ftth"] / tec.loc[com, "nbr"]
    I["Opp4"] = (g4 + debit + fibre) / 3
    C["Opp4_4g"], C["Opp4_debit"], C["Opp4_fibre"] = g4, debit, fibre

    # Cho1 : population municipale en QPV au 1/1/2020 (arrondissements compris) / population municipale 2020
    q = pd.read_excel(SRC / "qpv_2024" / "pop_reference_communales_QPV24.xlsx", sheet_name=0, header=None)
    q = q[q[1].astype(str).str.match(r"^(\d\d|2[AB])\d{3}$")]
    q = q[~q[1].astype(str).str.startswith(("97", "98"))]
    qpv = pd.Series(q[3].astype(float).to_numpy(), index=q[1].astype(str).to_numpy())
    qpv = vers_unites(qpv, passage, unites, plm=None).fillna(0.0)
    ph = pd.read_excel(SRC / "pop_historiques" / "base-pop-historiques-1876-2023.xlsx", sheet_name=0, header=5, dtype={"CODGEO": str}, usecols=["CODGEO", "PMUN2020"])
    ph = ph[~ph.CODGEO.str.startswith("97")].set_index("CODGEO")["PMUN2020"].astype(float)
    for dep in ("13", "69"):                                             # arrondissements de Lyon et Marseille : populations légales 2020 par département
        t = pd.read_excel(geo.SRC / "cog" / f"pop_legales_2020_dep{dep}.xlsx", sheet_name="Communes", header=None)
        t = t[t[6].astype(str).str.contains("Arrondissement")]
        for code, p in zip(t[2].astype(str).str.zfill(2) + t[5].astype(str).str.zfill(3), t[7].astype(float)):
            ph.loc[code] = p
    pop2020 = vers_unites(ph, passage, unites, plm=None)
    part = (qpv / pop2020.where(pop2020 > 0)).fillna(0.0)
    if (part > 1).any():
        sys.exit(f"Cho1 : part > 1 : {part[part > 1].to_dict()}")
    I["Cho1"] = np.exp(-part)
    C["Cho1_part_qpv"], C["Cho1_personnes_qpv"], C["population_2020"] = part, qpv, pop2020
    C["Cho1_qpv_sans_unite"] = float(qpv.sum())

    # Vec1 : IRCOM revenus 2024
    brut = pd.read_excel(SRC / "ircom_2024" / "ircom_communes_complet_revenus_2024.xlsx", sheet_name=0, header=None)
    h = next(i for i in range(15) if str(brut.iloc[i, 1]).startswith("D") and str(brut.iloc[i, 2]).startswith("Commune"))
    t = brut.iloc[h + 1:, 1:6].copy()
    t.columns = ["dep", "com", "lib", "tranche", "nb"]
    t["rfr"] = pd.to_numeric(brut.iloc[h + 1:, 6].values, errors="coerce") * 1000
    t["dep"] = t["dep"].astype(str).str.strip()
    t = t[(t["tranche"].astype(str).str.strip().str.lower() == "total") & ~t["dep"].str.startswith("97")].copy()
    t["code"] = t["dep"].str[:2] + t["com"].astype(str).str.strip().str.replace(".0", "", regex=False).str.zfill(3)
    t["nb"] = pd.to_numeric(t["nb"], errors="coerce")
    t = t.drop_duplicates("code").set_index("code")
    t = t[~t.index.isin(geo.PLM)]
    t["secret"] = ~(t["nb"].gt(0) & t["rfr"].notna())
    t["nb_ok"], t["rfr_ok"] = t["nb"].where(~t["secret"]), t["rfr"].where(~t["secret"])
    agg = vers_unites(t[["nb_ok", "rfr_ok", "secret"]].astype(float), passage, unites, plm=None)
    propre = agg["secret"].eq(0) & agg["nb_ok"].gt(0)
    moy = (agg["rfr_ok"] / agg["nb_ok"]).where(propre)
    dep_u = pd.Series([x_[:2] for x_ in unites], index=unites)
    moy_dep = agg["rfr_ok"].where(propre).groupby(dep_u).sum() / agg["nb_ok"].where(propre).groupby(dep_u).sum()
    I["Vec1"] = moy.fillna(dep_u.map(moy_dep))
    C["Vec1_departemental"] = ~propre

    # Vec4 : BPE 2025 (calcul national en géographie 2025) + arrondissements
    v4 = pd.read_csv("C:/These/Données2/medianes_france/scripts_et_resultats/vec4_france/vec4_france_communes.csv", dtype={"code": str}).set_index("code")["vec4"]
    va = pd.read_csv(geo.INTER / "vec4_arrondissements.csv", dtype={"code": str}, encoding="utf-8-sig").set_index("code")["vec4"]
    I["Vec4"] = pd.concat([v4[~v4.index.isin(geo.PLM)], va]).reindex(unites).astype(float)

    return pd.DataFrame(I)[INDICATEURS], C, bilan_gh


def scores_par_region(ind, region):
    """Normalisation min-max et agrégation de l'appli (regenerer_data_scores.recalculer), région par région."""
    morceaux = []
    for r, codes in ind.groupby(region).groups.items():
        data = {c: {k: float(ind.loc[c, k]) for k in INDICATEURS} for c in codes}
        recalculer(data)
        morceaux.append(pd.DataFrame(data).T)
    return pd.concat(morceaux)


def controle_corse(region):
    """Les indicateurs de l'appli (sources_indice_v2.json), passés dans scores_par_region, doivent redonner data_scores_0_10.json à 1e-9 près."""
    v2 = json.loads((APPLI / "Données" / "indice_v2" / "sources_indice_v2.json").read_text(encoding="utf-8"))["communes"]
    ds = json.loads((APPLI / "Code" / "WEB" / "data_scores_0_10.json").read_text(encoding="utf-8"))
    ind = pd.DataFrame({v["code"]: {k: v[k]["valeur"] for k in INDICATEURS} for v in v2.values()}).T
    s = scores_par_region(ind, pd.Series("94", index=ind.index))
    code_nom = {v["code"]: n for n, v in v2.items()}
    ecart = max(abs(s.loc[c, k] - ds[code_nom[c]][k]) for c in s.index for k in ds[code_nom[c]] if k in s.columns)
    return ecart, ind


def main():
    u = geo.unites_reference()
    ind, C, bilan_gh = indicateurs(u)
    manque = ind[ind.isna().any(axis=1)]
    ok = ind.dropna()
    s = scores_par_region(ok, u.loc[ok.index, "region"])

    ecart, ind_app = controle_corse(u["region"])
    print(f"Contrôle de la chaîne de calcul : indicateurs de l'appli -> scores de l'appli, écart max {ecart:.1e}")
    if ecart > 1e-9:
        sys.exit("la chaîne de calcul ne reproduit pas l'appli : arrêt")

    comp = pd.DataFrame({k: v for k, v in C.items() if isinstance(v, pd.Series)})
    out = u[["nom", "dep", "region"]].copy()
    out.insert(3, "nom_region", out["region"].map(geo.NOMS_REGIONS))
    out = out.join(ind).join(s[[c for c in s.columns if c not in INDICATEURS]]).join(comp)
    out.index.name = "code"
    out.to_csv(RES / "oppchovec_france_2024.csv", encoding="utf-8-sig")
    bilan_gh.to_csv(RES / "opp3_classement_jeux_de_donnees.csv", index=False, encoding="utf-8-sig")

    # écarts entre le calcul national et l'appli pour la Corse, indicateur par indicateur
    cor = ind_app.index
    lignes = [f"Unités : {len(u)} ; avec les 10 indicateurs : {len(ok)} ; écartées (donnée manquante) : {len(manque)}"]
    for c in manque.index:
        lignes.append(f"  écartée {c} {u.loc[c, 'nom']} : {', '.join(manque.columns[manque.loc[c].isna()])}")
    lignes.append(f"Cho2 : plafond à 100 utilisé {C['Cho2_plafond_utilise']} fois ; Vec1 à la moyenne du département : {int(C['Vec1_departemental'].sum())} unités")
    lignes.append(f"MOBPRO : {C['mobpro_lieux_de_travail_hors_unites']} codes de lieu de travail hors des unités (étranger, outre-mer)")
    lignes.append("Corse : indicateurs du calcul national comparés à ceux de l'appli (écart max | corrélation)")
    for k in INDICATEURS:
        a, b = ind.loc[cor, k], ind_app[k]
        lignes.append(f"  {k:<5} {float((a - b).abs().max()):.4g} | {a.corr(b):.4f}")
    so = s.join(u[["region"]])
    occ = s.loc[cor, "OppChoVec_0_10"]
    ds = json.loads((APPLI / "Code" / "WEB" / "data_scores_0_10.json").read_text(encoding="utf-8"))
    v2 = json.loads((APPLI / "Données" / "indice_v2" / "sources_indice_v2.json").read_text(encoding="utf-8"))["communes"]
    occ_app = pd.Series({v["code"]: ds[n]["OppChoVec_0_10"] for n, v in v2.items()})
    lignes.append(f"Corse OppChoVec 0-10 : corrélation avec l'appli {occ.corr(occ_app.reindex(occ.index)):.4f}, "
                  f"corrélation de rang {occ.rank().corr(occ_app.reindex(occ.index).rank()):.4f}, écart max {float((occ - occ_app.reindex(occ.index)).abs().max()):.2f}")
    lignes.append("Moyennes régionales (non pondérées) d'OppChoVec 0-10 et des scores 0-10 :")
    lignes.append(so.groupby("region")[["Score_Opp_0_10", "Score_Cho_0_10", "Score_Vec_0_10", "OppChoVec_0_10"]].mean().rename(index=geo.NOMS_REGIONS).round(2).to_string())
    txt = "\n".join(lignes)
    (RES / "resume.txt").write_text(txt, encoding="utf-8")
    print(txt)


if __name__ == "__main__":
    main()
