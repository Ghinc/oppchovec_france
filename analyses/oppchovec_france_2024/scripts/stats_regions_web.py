"""Onglet « Stats » de l'appli : équivalent Python du script R oppchovec-visu.R, pour chacune des 13 régions.

Le script R (FactoMineR, kappalab) fait, sur les scores Opp, Cho, Vec et l'indice pondéré selon Betti :
  1. hist() des scores Opp, Cho, Vec (0-10) ;
  2. lm(OppChoVec ~ Opp + Cho + Vec) (summary) et aov() (sommes de carrés séquentielles, type I) ;
  3. nuage 3D Opp × Cho × OppChoVec ;
  4. PCA() des trois scores (OppChoVec, population, log(population) en quantitatives supplémentaires) ;
     cor(OppChoVec, log(population))² ;
  5. summary() et hist() des 10 indicateurs et d'OppChoVec ; PCA() des 10 indicateurs (OppChoVec, population,
     log(population) en supplémentaires, classe d'OppChoVec en qualitative supplémentaire) ;
  6. Choquet.integral() des scores 0-1 avec la capacité c(0, .2, .2, .2, .4, .8, .8, 1) (ordre binaire de kappalab),
     ramenée à 0-10 (ordre naturel des parties de kappalab : μ = 0,2 pour chaque score seul, 0,4 pour {Opp, Cho},
     0,8 pour {Opp, Vec} et {Cho, Vec}).
`calculer(t)` refait exactement ces opérations sur un tableau quelconque ; tests/python/test_14_stats_r.py les compare
à R (FactoMineR 2.7, kappalab 0.4.10) sur des jeux variés.

Ici l'indice est celui que l'appli affiche : poids p_k de Betti et al. (2008) calculés dans la région (même calcul que
calculerPkBetti de script.js), puis min-max 0-10 dans la région. La « classe d'OppChoVec » (variable oppChovec_fact du
script R) est la classe de Jenks de la carte (5 classes). La population est la population municipale 2023 du calcul France.

Entrées : stage_ambroise/Code/WEB/data_scores_0_10.json (Corse) et regions/<code>/data_scores_0_10.json (autres régions),
          C:/These/Données2/oppchovec_france_2024/resultats/oppchovec_france_2024.csv (population, hors dépôt).
Sortie  : stage_ambroise/Code/WEB/stats/<code>.json, lu par stats.js.
"""
import json
import math
from pathlib import Path

import numpy as np
import pandas as pd
import statsmodels.formula.api as smf
from statsmodels.stats.anova import anova_lm

DEPOT = Path(__file__).resolve().parents[3]
WEB = DEPOT / "stage_ambroise" / "Code" / "WEB"
RESULTATS = Path("C:/These/Données2/oppchovec_france_2024/resultats/oppchovec_france_2024.csv")
SORTIE = WEB / "stats"

INDICATEURS = ["Opp1", "Opp2", "Opp3", "Opp4", "Cho1", "Cho2", "Vec1", "Vec2", "Vec3", "Vec4"]
DIMS = ["Score_Opp", "Score_Cho", "Score_Vec"]
# Corse : deux noms de l'appli diffèrent du code officiel géographique
NOMS_CORSE = {"Porta": "La Porta", "Île-Rousse": "L'Île-Rousse"}
# Capacité du script R : capacity(c(0, .2, .2, .2, .4, .8, .8, 1)). kappalab lit ce vecteur dans l'ordre NATUREL des parties
# (∅, {1}, {2}, {3}, {1,2}, {1,3}, {2,3}, {1,2,3} : vérifié avec print(capacite) et par tests/python/test_14_stats_r.py),
# avec 1 = Opp, 2 = Cho, 3 = Vec.
CAPACITE = [0, 0.2, 0.2, 0.2, 0.4, 0.8, 0.8, 1]
ORDRE_NATUREL = [(), (0,), (1,), (2,), (0, 1), (0, 2), (1, 2), (0, 1, 2)]
MU = {sum(1 << i for i in partie): v for partie, v in zip(ORDRE_NATUREL, CAPACITE)}     # masque binaire -> μ
DBL_EPSILON = np.finfo(float).eps


# ---------------------------------------------------------------- indice de l'appli

def pk_betti(s01):
    """Poids de Betti et al. (2008), comme calculerPkBetti (script.js) : CV × 1/moyenne des |corrélations|, somme 1."""
    x = s01[DIMS].to_numpy(float)
    moy, et = x.mean(0), x.std(0)                    # écart-type de population, comme le JS
    p1 = np.where(moy == 0, 0, et / moy)
    r = np.nan_to_num(np.corrcoef(x, rowvar=False))
    p2 = 1 / np.abs(r).mean(1)
    p = p1 * p2
    return p / p.sum()


def indice_brut(s01, pk, alpha=2.5, beta=1.5):
    """calculerIndiceBienEtre (script.js)."""
    return (1 / 3) * ((s01[DIMS].to_numpy(float) ** beta) @ pk) ** (alpha / beta)


def jenks(valeurs, k=5):
    """Seuils de Jenks (même programmation dynamique et même convention que calculerJenksBreaks de script.js)."""
    x = np.sort(np.asarray(valeurs, float))
    n = len(x)
    s1, s2 = np.concatenate([[0], np.cumsum(x)]), np.concatenate([[0], np.cumsum(x * x)])
    def ssd(i, j):                                    # éléments x[i..j] inclus (tableaux)
        c = j - i + 1
        s = s1[j + 1] - s1[i]
        return s2[j + 1] - s2[i] - s * s / c
    dp = np.full((n + 1, k + 1), np.inf)
    prev = np.zeros((n + 1, k + 1), int)
    dp[0, 0] = 0
    dp[1:, 1] = ssd(np.zeros(n, int), np.arange(n))
    for c in range(2, k + 1):
        for i in range(c, n + 1):
            m = np.arange(c - 1, i)
            cout = dp[m, c - 1] + ssd(m, np.full(len(m), i - 1))
            j = int(np.argmin(cout))                  # premier minimum, comme le « < » strict du JS
            dp[i, c], prev[i, c] = cout[j], m[j]
    seuils, i = [], n
    for c in range(k, 1, -1):
        m = prev[i, c]
        seuils.insert(0, x[m - 1])
        i = m
    return [float(x[0])] + [float(s) for s in seuils] + [float(x[-1])]


# ---------------------------------------------------------------- équivalents des fonctions de R

def pretty_r(lo, up, n, min_n=None, shrink_sml=0.75, high_u_bias=1.5, u5_bias=None):
    """pretty() de R 4.1 (R_pretty de src/appl/pretty.c, puis seq.int(l, u, length.out = n + 1))."""
    if min_n is None:
        min_n = n // 3
    h, h5 = high_u_bias, (0.5 + 1.5 * high_u_bias if u5_bias is None else u5_bias)
    dx = up - lo
    if dx == 0 and up == 0:
        cell, i_small = 1.0, True
    else:
        cell = max(abs(lo), abs(up))
        U = 1 + (1 / (1 + h) if h5 >= 1.5 * h + 0.5 else 1.5 / (1 + h5))
        U *= max(1, n) * DBL_EPSILON
        i_small = dx < cell * U * 3
    if i_small:
        if cell > 10:
            cell = 9 + cell / 10
        cell *= shrink_sml
        if min_n > 1:
            cell /= min_n
    else:
        cell = dx
        if n > 1:
            cell /= n
    base = 10.0 ** math.floor(math.log10(cell))
    unit = base
    if 2 * base - cell < h * (cell - unit):
        unit = 2 * base
        if 5 * base - cell < h5 * (cell - unit):
            unit = 5 * base
            if 10 * base - cell < h * (cell - unit):
                unit = 10 * base
    ns, nu = math.floor(lo / unit + 1e-10), math.ceil(up / unit - 1e-10)
    while ns * unit > lo + 1e-10 * unit:
        ns -= 1
    while nu * unit < up - 1e-10 * unit:
        nu += 1
    k = int(0.5 + nu - ns)
    if k < min_n:
        k = min_n - k
        if ns >= 0:
            nu += k // 2
            ns -= k // 2 + k % 2
        else:
            ns -= k // 2
            nu += k // 2 + k % 2
        ndiv = min_n
    else:
        ndiv = k
    l = ns * unit if ns * unit < lo else lo
    u = nu * unit if nu * unit > up else up
    by = (u - l) / ndiv
    s = np.array([l + i * by for i in range(ndiv)] + [u])
    delta = (u - l) / ndiv
    s[np.abs(s) < 1e-14 * delta] = 0
    return s


def hist_r(x):
    """hist() de R : classes de Sturges, bornes de pretty(), intervalles ]a, b] (le premier fermé), tolérance 1e-7."""
    x = np.asarray(x, float)
    nclass = math.ceil(math.log2(len(x)) + 1)
    b = pretty_r(float(x.min()), float(x.max()), nclass, min_n=1)
    fuzz = 1e-7 * float(np.median(np.diff(b)))
    fb = b + np.concatenate([[-fuzz], np.full(len(b) - 1, fuzz)])
    classe = np.searchsorted(fb, x, side="left") - 1
    return {"breaks": b.tolist(), "counts": np.bincount(classe, minlength=len(b) - 1).tolist()}


def choquet(x, mu=MU):
    """Choquet.integral() de kappalab : intégrale de Choquet de chaque ligne de x (n × 3) ; mu : masque binaire -> μ."""
    out = np.empty(len(x))
    for i, v in enumerate(x):
        ordre = np.argsort(v, kind="stable")          # croissant
        total, prec = 0.0, 0.0
        for j, k in enumerate(ordre):
            masque = sum(1 << int(m) for m in ordre[j:])  # critères dont la valeur est ≥ v[k]
            total += (v[k] - prec) * mu[masque]
            prec = v[k]
        out[i] = total
    return out


def acp(actives, sup_quanti=None, sup_quali=None, ncp=5):
    """PCA() de FactoMineR (scale.unit = TRUE, poids 1/n, ncp = 5) : valeurs propres, coordonnées des variables
    (corrélations), des individus, des quantitatives supplémentaires et des modalités supplémentaires (barycentres).
    Signe des axes : celui de svd.triplet de FactoMineR (somme des coordonnées des vecteurs propres positive)."""
    X = actives.to_numpy(float)
    Z = (X - X.mean(0)) / X.std(0)
    vp, vec = np.linalg.eigh(Z.T @ Z / len(Z))
    ordre = np.argsort(vp)[::-1]
    vp, vec = vp[ordre], vec[:, ordre]
    vec = vec * np.where(vec.sum(0) < 0, -1, 1)
    ncp = min(ncp, X.shape[1])
    ind = (Z @ vec)[:, :ncp]
    res = {
        "valeurs_propres": vp.tolist(),
        "inertie_pct": (100 * vp / vp.sum()).tolist(),
        "variables": {c: (vec[i, :ncp] * np.sqrt(vp[:ncp])).tolist() for i, c in enumerate(actives.columns)},
        "individus": ind.tolist(),
    }
    if sup_quanti is not None:
        res["supplementaires"] = {c: [float(np.corrcoef(sup_quanti[c], ind[:, d])[0, 1]) for d in range(ncp)] for c in sup_quanti.columns}
    if sup_quali is not None:
        q = np.asarray(sup_quali)
        res["modalites"] = {str(m): {"coord": ind[q == m].mean(0).tolist(), "effectif": int((q == m).sum())} for m in sorted(set(q.tolist()))}
    return res


def resume(serie):
    """summary() de R (quantiles de type 7)."""
    q = serie.quantile([0, .25, .5, .75, 1]).to_numpy()
    return {"min": q[0], "q1": q[1], "mediane": q[2], "moyenne": float(serie.mean()), "q3": q[3], "max": q[4]}


# ---------------------------------------------------------------- le script R, sur un tableau

def calculer(t):
    """Opérations du script R sur t : colonnes OppChoVec, OppChoVec_brut, Opp, Cho, Vec (0-10), Score_Opp, Score_Cho,
    Score_Vec (0-1), les 10 indicateurs, population, classe. Pleine précision (comparée à R par les tests)."""
    t = t.copy()
    t["log_population"] = np.log(t["population"])
    m = smf.ols("OppChoVec ~ Opp + Cho + Vec", data=t).fit()
    av = anova_lm(m, typ=1)
    regression = {
        "coefficients": [{"terme": "Constante" if k == "Intercept" else k, "estimation": float(m.params[k]), "erreur_type": float(m.bse[k]),
                          "t": float(m.tvalues[k]), "p": float(m.pvalues[k])} for k in m.params.index],
        "r2": float(m.rsquared), "r2_ajuste": float(m.rsquared_adj), "f": float(m.fvalue), "p_f": float(m.f_pvalue),
        "ddl": [int(m.df_model), int(m.df_resid)], "erreur_residuelle": float(np.sqrt(m.scale)),
        "residus": {k: float(v) for k, v in zip(["min", "q1", "mediane", "q3", "max"], np.quantile(m.resid, [0, .25, .5, .75, 1]))},
    }
    anova = [{"terme": "Résidus" if k == "Residual" else k, "ddl": int(av.loc[k, "df"]), "somme_carres": float(av.loc[k, "sum_sq"]),
              "carre_moyen": float(av.loc[k, "mean_sq"]), "f": None if np.isnan(av.loc[k, "F"]) else float(av.loc[k, "F"]),
              "p": None if np.isnan(av.loc[k, "PR(>F)"]) else float(av.loc[k, "PR(>F)"])} for k in av.index]
    sup = t[["OppChoVec", "population", "log_population"]]
    ch = choquet(t[DIMS].to_numpy(float))
    return {
        "histogrammes": {v: hist_r(t[v]) for v in ["Opp", "Cho", "Vec", "OppChoVec"] + INDICATEURS},
        "resume": {v: resume(t[v]) for v in ["OppChoVec", "Opp", "Cho", "Vec"] + INDICATEURS + ["population"]},
        "regression": regression, "anova": anova,
        "acp_scores": acp(t[["Opp", "Cho", "Vec"]], sup_quanti=sup),
        "r2_log_population": float(np.corrcoef(t["OppChoVec_brut"], t["log_population"])[0, 1] ** 2),
        "acp_indicateurs": acp(t[INDICATEURS], sup_quanti=sup, sup_quali=t["classe"]),
        "choquet": ch.tolist(),
        "choquet_0_10": (10 * (ch - ch.min()) / (ch.max() - ch.min())).tolist(),
    }


def tableau_region(data, pop):
    """Tableau du script R pour une région : indice de la carte (Betti de la région), classes de Jenks, population."""
    d = pd.DataFrame.from_dict(data, orient="index")
    d["population"] = pop.reindex(d.index).to_numpy()
    assert d["population"].notna().all() and (d["population"] > 0).all(), d.index[d["population"].isna()].tolist()[:5]
    pk = pk_betti(d)
    brut = indice_brut(d, pk)
    t = pd.DataFrame({"OppChoVec_brut": brut, "OppChoVec": 10 * (brut - brut.min()) / (brut.max() - brut.min()),
                      "Opp": d["Score_Opp_0_10"], "Cho": d["Score_Cho_0_10"], "Vec": d["Score_Vec_0_10"]}, index=d.index)
    for c in DIMS + INDICATEURS + ["population"]:
        t[c] = d[c]
    seuils = jenks(t["OppChoVec"])
    # convention de l'appli : valeur <= seuil => classe inférieure
    t["classe"] = np.searchsorted(seuils[1:-1], t["OppChoVec"].to_numpy(), side="left") + 1
    return t, pk, seuils


def signif(o, n=6):
    """Arrondi à n chiffres significatifs, récursif (taille du JSON)."""
    if isinstance(o, float):
        return o if not math.isfinite(o) or o == 0 else float(f"{o:.{n}g}")
    if isinstance(o, dict):
        return {k: signif(v, n) for k, v in o.items()}
    if isinstance(o, list):
        return [signif(v, n) for v in o]
    return o


def stats_region(code, nom_region, data, pop):
    t, pk, seuils = tableau_region(data, pop)
    r = calculer(t)
    for a in ("acp_scores", "acp_indicateurs"):                  # le JSON ne garde que le premier plan pour les communes
        r[a]["individus"] = [[round(p[0], 3), round(p[1], 3)] for p in r[a]["individus"]]
    ocv = t["OppChoVec"].to_numpy()
    ch10 = np.array(r.pop("choquet_0_10"))
    r.pop("choquet")
    return signif({
        "code": code, "region": nom_region, "n": len(t),
        "pk": {"Opp": float(pk[0]), "Cho": float(pk[1]), "Vec": float(pk[2])},
        "jenks": seuils,
        **r,
        "choquet": {"capacite": CAPACITE, "coalitions": {"Opp": MU[1], "Cho": MU[2], "Vec": MU[4], "Opp+Cho": MU[3], "Opp+Vec": MU[5], "Cho+Vec": MU[6], "Opp+Cho+Vec": MU[7]}, "pearson": float(np.corrcoef(ocv, ch10)[0, 1]),
                    "spearman": float(pd.Series(ch10).corr(pd.Series(ocv), method="spearman"))},
        # une ligne par commune : nom, Opp, Cho, Vec, OppChoVec (0-10), population, Choquet (0-10), classe, 10 indicateurs
        "colonnes": ["nom", "Opp", "Cho", "Vec", "OppChoVec", "population", "Choquet", "classe"] + INDICATEURS,
        "communes": [[n, round(float(l.Opp), 3), round(float(l.Cho), 3), round(float(l.Vec), 3), round(float(l.OppChoVec), 3),
                      int(round(l.population)), round(float(c), 3), int(l.classe)] + [float(f"{l[i]:.5g}") for i in INDICATEURS]
                     for (n, l), c in zip(t.iterrows(), ch10)],
    })


def donnees_regions():
    """(code, nom, data, population) pour les 13 régions, avec les noms de l'appli."""
    nat = pd.read_csv(RESULTATS, dtype={"code": str, "dep": str, "region": str}, encoding="utf-8-sig", low_memory=False)
    nat = nat.dropna(subset=INDICATEURS + ["OppChoVec"])
    regions = json.loads((WEB / "regions" / "regions.js").read_text(encoding="utf-8").split("=", 1)[1].strip().rstrip(";"))
    for reg in regions:
        code = reg["code"]
        r = nat[nat["region"] == code].copy()
        doublon = r["nom"].duplicated(keep=False)
        r["cle"] = r["nom"].where(~doublon, r["nom"] + " (" + r["dep"] + ")")   # mêmes noms que exporter_regions_web.py
        pop = r.set_index("cle")["population_2023"]
        if code == "94":
            data = json.loads((WEB / "data_scores_0_10.json").read_text(encoding="utf-8"))
            pop = pop.rename(index={v: k for k, v in NOMS_CORSE.items()})
        else:
            data = json.loads((WEB / "regions" / code / "data_scores_0_10.json").read_text(encoding="utf-8"))
        yield code, reg["nom"], data, pop


def main():
    SORTIE.mkdir(exist_ok=True)
    for code, nom, data, pop in donnees_regions():
        s = stats_region(code, nom, data, pop)
        (SORTIE / f"{code}.json").write_text(json.dumps(s, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
        print(f"{code} {nom:28s} n={s['n']:5d}  pk={s['pk']}  R2={s['regression']['r2']:.4f}  "
              f"R2 log pop={s['r2_log_population']:.3f}  Choquet rho={s['choquet']['spearman']:.3f}  "
              f"{(SORTIE / f'{code}.json').stat().st_size / 1e6:.1f} Mo")


if __name__ == "__main__":
    main()
