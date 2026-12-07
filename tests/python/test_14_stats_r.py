"""14. Onglet « Stats » : le Python (stats_regions_web.calculer) donne exactement les résultats du script R oppchovec-visu.R.

Le script R est rejoué ligne à ligne par tests/r/stats_reference.R (FactoMineR, kappalab) sur :
* 16 jeux synthétiques de 5 à 3 000 communes (tirages uniformes, asymétriques, très corrélés ou presque indépendants,
  valeurs ex aequo, indicateurs discrets ou bloqués à leur maximum, populations de 1 à 2 millions) ;
* 4 régions réelles (Corse, Bretagne, Île-de-France, Grand Est), si le calcul France est disponible.
Pour chaque jeu, on compare : hist() (bornes et effectifs), summary(), lm() (coefficients, erreurs types, t, p, R², F),
aov(), PCA() des scores et des indicateurs (valeurs propres, coordonnées des variables, des individus, des
supplémentaires et des modalités, signe des axes compris), cor()², Choquet.integral() brute et 0-10.
Ignoré si Rscript, FactoMineR, kappalab ou jsonlite manquent (R_LIBS_USER de l'utilisatrice : voir tests/README.md).
"""
import importlib.util
import json
import math
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np

from common import RACINE, libs_disponibles

SCRIPT_PY = RACINE / "analyses" / "oppchovec_france_2024" / "scripts" / "stats_regions_web.py"
SCRIPT_R = RACINE / "tests" / "r" / "stats_reference.R"
REGIONS_REELLES = ["94", "53", "11", "44"]
TOL = 1e-9
NOMS_R = {"Score_Opp_0_10": "Opp", "Score_Cho_0_10": "Cho", "Score_Vec_0_10": "Vec"}


def trouver_rscript():
    r = shutil.which("Rscript")
    if r:
        return r
    for d in sorted(Path("C:/Program Files/R").glob("R-*"), reverse=True):
        if (d / "bin" / "Rscript.exe").exists():
            return str(d / "bin" / "Rscript.exe")
    return None


def paquets_r(rscript):
    code = '.libPaths(c(Sys.getenv("R_LIBS_USER"), .libPaths())); cat(all(sapply(c("FactoMineR","kappalab","jsonlite"), requireNamespace, quietly=TRUE)))'
    with tempfile.NamedTemporaryFile("w", suffix=".R", delete=False) as f:
        f.write(code)
    try:
        r = subprocess.run([rscript, f.name], capture_output=True, text=True, timeout=120)
        return r.stdout.strip().endswith("TRUE")
    finally:
        os.unlink(f.name)


RSCRIPT = trouver_rscript()
RAISON = (None if RSCRIPT and paquets_r(RSCRIPT) else "Rscript ou ses paquets (FactoMineR, kappalab, jsonlite) absents") \
    if libs_disponibles("pandas", "statsmodels") else "pandas ou statsmodels absent"


def module():
    spec = importlib.util.spec_from_file_location("stats_regions_web", SCRIPT_PY)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def jeu_synthetique(S, graine, n, forme):
    """Tableau du script R (mêmes colonnes que tableau_region) tiré au hasard."""
    import pandas as pd
    rng = np.random.default_rng(graine)
    latent = rng.normal(size=n)
    lien = {"independant": 0.05, "correle": 0.95}.get(forme, 0.5)
    def score():
        z = lien * latent + math.sqrt(1 - lien ** 2) * rng.normal(size=n)
        if forme == "asymetrique":
            z = np.exp(z)
        if forme == "uniforme":
            z = rng.uniform(size=n)
        s = (z - z.min()) / (z.max() - z.min())
        return np.round(s * 20) / 20 if forme == "ex_aequo" else s
    d = pd.DataFrame({"Score_Opp": score(), "Score_Cho": score(), "Score_Vec": score()}, index=[f"c{i:04d}" for i in range(n)])
    for c, s in zip(["Opp", "Cho", "Vec"], S.DIMS):
        d[c] = 10 * (d[s] - d[s].min()) / (d[s].max() - d[s].min())
    pk = rng.dirichlet([2, 2, 2])
    brut = S.indice_brut(d, pk)
    d["OppChoVec_brut"] = brut
    d["OppChoVec"] = 10 * (brut - brut.min()) / (brut.max() - brut.min())
    g, hh = rng.integers(0, 2, n), (rng.uniform(size=n) < 0.2).astype(int)
    d["Opp1"] = rng.normal(3.6, 0.4, n)
    d["Opp2"] = rng.beta(8, 2, n)
    d["Opp3"] = (np.clip(rng.beta(9, 1, n), 0, 1) + g + hh) / 3                 # discret : sauts de 1/3
    d["Opp4"] = np.minimum(100, rng.normal(85, 20, n))                          # beaucoup de 100 ex aequo
    d["Cho1"] = np.where(rng.uniform(size=n) < 0.9, 1.0, np.exp(-rng.uniform(0, 0.6, n)))
    d.iloc[0, d.columns.get_loc("Cho1")] = 0.7                                 # jamais constant (ACP impossible, en R comme en Python)
    d["Cho2"] = rng.normal(93, 3, n)
    d["Vec1"] = rng.lognormal(10.3, 0.25, n)
    d["Vec2"] = rng.beta(6, 2, n)
    d["Vec3"] = rng.beta(30, 4, n)
    d["Vec4"] = np.round(rng.lognormal(6, 1.2, n))
    d["population"] = np.maximum(1, np.round(rng.lognormal(6, 1.6, n))) if forme != "grandes_villes" else \
        np.round(rng.lognormal(8, 2.2, n)).clip(1, 2_000_000)
    if n >= 20:
        latent_ocv = d["OppChoVec"].to_numpy()
        d["Opp1"] += 0.05 * latent_ocv                                          # un lien avec l'indice, comme en vrai
    seuils = S.jenks(d["OppChoVec"])
    d["classe"] = np.searchsorted(seuils[1:-1], d["OppChoVec"].to_numpy(), side="left") + 1
    return d


def ecrire_csv(t, dossier, nom):
    """Les deux fichiers lus par le script R (read.csv2 : « ; » et virgule décimale, noms en première colonne)."""
    betti = t[["OppChoVec_brut", "OppChoVec", "Score_Opp", "Opp", "Score_Cho", "Cho", "Score_Vec", "Vec", "population"]].copy()
    betti.columns = ["OppChoVec", "OppChoVec_0_10", "Score_Opp", "Score_Opp_0_10", "Score_Cho", "Score_Cho_0_10", "Score_Vec", "Score_Vec_0_10", "PMUN"]
    tous = t[["Opp1", "Opp2", "Opp3", "Opp4", "Cho1", "Cho2", "Vec1", "Vec2", "Vec3", "Vec4", "OppChoVec", "classe", "population"]].copy()
    tous.columns = list(tous.columns[:11]) + ["oppChovec_fact", "PMUN"]
    for df, suffixe in ((betti, "betti"), (tous, "tous")):
        df.to_csv(dossier / f"{nom}_{suffixe}.csv", sep=";", decimal=",", float_format="%.17g", encoding="utf-8")


@unittest.skipIf(RAISON, RAISON)
class PythonEgalR(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        S = module()
        jeux = {}
        for i, (n, forme) in enumerate([(5, "uniforme"), (12, "normal"), (30, "ex_aequo"), (57, "asymetrique"), (100, "correle"),
                                        (100, "independant"), (250, "uniforme"), (360, "normal"), (500, "ex_aequo"), (777, "asymetrique"),
                                        (1000, "grandes_villes"), (1500, "correle"), (2000, "normal"), (3000, "independant"),
                                        (64, "grandes_villes"), (199, "uniforme")]):
            jeux[f"synth{i:02d}_{forme}_{n}"] = jeu_synthetique(S, 1000 + i, n, forme)
        if S.RESULTATS.exists():
            for code, nom, data, pop in S.donnees_regions():
                if code in REGIONS_REELLES:
                    jeux[f"region_{code}"] = S.tableau_region(data, pop)[0]
        cls.dossier = Path(tempfile.mkdtemp(prefix="stats_r_"))
        for nom, t in jeux.items():
            ecrire_csv(t, cls.dossier, nom)
        r = subprocess.run([RSCRIPT, str(SCRIPT_R), str(cls.dossier)], capture_output=True, text=True, timeout=1800)
        if r.returncode:
            raise RuntimeError(r.stderr[-3000:])
        cls.jeux = {nom: (S.calculer(t), json.loads((cls.dossier / f"{nom}_R.json").read_text(encoding="utf-8")), len(t)) for nom, t in jeux.items()}
        cls.S = S

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.dossier, ignore_errors=True)

    def proche(self, py, r, msg, tol=TOL):
        py, r = np.asarray(py, float), np.asarray(r, float)
        if r.ndim == py.ndim + 1 and r.shape[-1] == 1:
            r = r[..., 0]                                       # jsonlite écrit un scalaire R comme [x]
        self.assertEqual(py.shape, r.shape, msg)
        ecart = np.abs(py - r) / np.maximum(1, np.abs(r))
        self.assertTrue(np.all(ecart <= tol), f"{msg} : écart relatif max {ecart.max():.2e}")

    def test_00_jeux(self):
        self.assertGreaterEqual(len(self.jeux), 16)
        print(f"\n      R : {next(iter(self.jeux.values()))[1]['versions']} ; {len(self.jeux)} jeux : {', '.join(self.jeux)}", file=sys.stderr)

    def test_01_histogrammes(self):
        for nom, (py, r, n) in self.jeux.items():
            for v, hr in r["histogrammes"].items():
                cle = "OppChoVec" if v == "OppChoVec" else v
                with self.subTest(jeu=nom, variable=v):
                    hp = py["histogrammes"][cle]
                    self.proche(hp["breaks"], hr["breaks"], f"{nom} {v} bornes", 1e-12)
                    self.assertEqual(hp["counts"], hr["counts"], f"{nom} {v} effectifs")
                    self.assertEqual(sum(hp["counts"]), n)

    def test_02_resume(self):
        for nom, (py, r, n) in self.jeux.items():
            for v, rr in r["resume"].items():
                cle = {"PMUN": "population"}.get(v, v)
                if cle not in py["resume"]:
                    continue                                    # logPMUN : pas affiché
                with self.subTest(jeu=nom, variable=v):
                    p = py["resume"][cle]
                    self.proche([p["min"], p["q1"], p["mediane"], p["moyenne"], p["q3"], p["max"]], rr, f"{nom} summary({v})")

    def test_03_modele_lineaire(self):
        for nom, (py, r, n) in self.jeux.items():
            with self.subTest(jeu=nom):
                g, lm = py["regression"], r["lm"]
                coef = np.array(lm["coef"])
                self.proche([c["estimation"] for c in g["coefficients"]], coef[:, 0], f"{nom} estimations")
                self.proche([c["erreur_type"] for c in g["coefficients"]], coef[:, 1], f"{nom} erreurs types", 1e-8)
                self.proche([c["t"] for c in g["coefficients"]], coef[:, 2], f"{nom} t", 1e-8)
                self.proche([c["p"] for c in g["coefficients"]], coef[:, 3], f"{nom} p", 1e-6)
                self.proche([g["r2"], g["r2_ajuste"], g["erreur_residuelle"]], [lm["r2"], lm["r2_ajuste"], lm["sigma"]], f"{nom} R², σ")
                self.proche([g["f"]] + g["ddl"], lm["f"], f"{nom} F", 1e-8)
                self.proche([g["p_f"]], [lm["p_f"]], f"{nom} p(F)", 1e-6)
                self.proche(list(g["residus"].values()), lm["residus"], f"{nom} résidus")

    def test_04_anova(self):
        for nom, (py, r, n) in self.jeux.items():
            with self.subTest(jeu=nom):
                a, av = py["anova"], r["aov"]
                self.assertEqual([x["ddl"] for x in a], av["ddl"])
                self.proche([x["somme_carres"] for x in a], av["sc"], f"{nom} sommes des carrés")
                self.proche([x["carre_moyen"] for x in a], av["cm"], f"{nom} carrés moyens")
                self.proche([x["f"] for x in a[:-1]], av["f"][:-1], f"{nom} F", 1e-8)
                self.proche([x["p"] for x in a[:-1]], av["p"][:-1], f"{nom} p", 1e-6)

    def comparer_acp(self, nom, a, r, supp):
        k = np.array(r["ind"]).shape[1]
        self.proche(a["valeurs_propres"], r["eig"], f"{nom} valeurs propres")
        self.proche([a["variables"][NOMS_R.get(v, v)][:k] for v in r["var_noms"]], r["var"], f"{nom} coordonnées des variables (signe compris)")
        self.proche([p[:k] for p in a["individus"]], r["ind"], f"{nom} coordonnées des individus (signe compris)", 1e-8)
        self.proche([a["supplementaires"][supp[v]][:k] for v in r["sup_noms"]], r["sup"], f"{nom} supplémentaires")
        if "quali" in r:
            self.proche([a["modalites"][m.rsplit("_", 1)[-1]]["coord"][:k] for m in r["quali_noms"]], r["quali"], f"{nom} modalités", 1e-8)

    def test_05_acp_des_scores(self):
        supp = {"OppChoVec": "OppChoVec", "PMUN": "population", "logPMU": "log_population"}
        for nom, (py, r, n) in self.jeux.items():
            with self.subTest(jeu=nom):
                self.comparer_acp(nom, py["acp_scores"], r["acp_scores"], supp)
                self.proche([py["r2_log_population"]], [r["r2_log_population"]], f"{nom} cor(OppChoVec, log(PMUN))²")

    def test_06_acp_des_indicateurs(self):
        supp = {"OppChoVec": "OppChoVec", "PMUN": "population", "logPMUN": "log_population"}
        for nom, (py, r, n) in self.jeux.items():
            if n <= 10:
                continue                                    # moins de communes que d'indicateurs : ACP dégénérée (jamais le cas d'une région)
            with self.subTest(jeu=nom):
                self.comparer_acp(nom, py["acp_indicateurs"], r["acp_indicateurs"], supp)

    def test_07_choquet(self):
        for nom, (py, r, n) in self.jeux.items():
            with self.subTest(jeu=nom):
                self.proche(py["choquet"], r["choquet"], f"{nom} Choquet")
                self.proche(py["choquet_0_10"], r["choquet_0_10"], f"{nom} Choquet 0-10")


if __name__ == "__main__":
    unittest.main()
