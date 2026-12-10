"""15. Fichiers à télécharger du site France (exporter_telechargements.py) et fichiers que le site lit.

* downloads/regions/<code>.xlsx : une ligne par commune de la région, mêmes valeurs que stats/<code>.json (indice, Choquet,
  classe, dimensions, indicateurs), codes commune uniques et présents dans les contours, rang 1 = indice le plus haut.
* downloads/oppchovec_2024_toutes_regions.xlsx : un onglet par région identique au fichier de la région, onglet France = leur réunion.
* Aucun fichier que le site charge n'est écarté par le .gitignore (les contours des régions l'étaient : 404 sur Pages).
"""
import json
import subprocess
import unittest

from common import RACINE

WEB = RACINE / "stage_ambroise" / "Code" / "WEB"
DL = RACINE / "downloads"
JS = (WEB / "regions" / "regions.js").read_text(encoding="utf-8")
REGIONS = json.loads(JS[JS.index("["):JS.rindex("]") + 1])
COLS = {"OppChoVec": "OppChoVec (0-10)", "Choquet": "Intégrale de Choquet (0-10)", "classe": "Classe de Jenks (1-5)",
        "Opp": "Opp (0-10)", "Cho": "Cho (0-10)", "Vec": "Vec (0-10)", "population": "Population municipale 2023",
        **{k: None for k in ["Opp1", "Opp2", "Opp3", "Opp4", "Cho1", "Cho2", "Vec1", "Vec2", "Vec3", "Vec4"]}}

try:
    import pandas as pd
except ImportError:                     # pragma: no cover
    pd = None


@unittest.skipIf(pd is None, "pandas manquant")
class TestTelechargements(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.stats = {r["code"]: json.loads((WEB / "stats" / f"{r['code']}.json").read_text(encoding="utf-8")) for r in REGIONS}
        cls.fichiers = {c: pd.read_excel(DL / "regions" / f"{c}.xlsx", sheet_name=None, dtype={"Code commune": str}) for c in cls.stats}

    def test_un_fichier_par_region_egal_aux_stats(self):
        self.assertEqual(len(self.fichiers), 13)
        for code, st in self.stats.items():
            with self.subTest(region=st["region"]):
                x = self.fichiers[code]
                self.assertEqual(list(x), ["Communes", "Lisez-moi"])
                t = x["Communes"]
                ref = pd.DataFrame(st["communes"], columns=st["colonnes"]).set_index("nom")
                self.assertEqual(len(t), st["n"])
                self.assertEqual(sorted(t["Commune"]), sorted(ref.index))
                self.assertTrue(t["Code commune"].notna().all() and t["Code commune"].is_unique)
                t = t.set_index("Commune")
                for col, entete in COLS.items():
                    entete = entete or next(c for c in t.columns if c.startswith(col + " "))
                    diff = (t[entete] - ref.loc[t.index, col]).abs().max()
                    self.assertLess(diff, 1e-9, f"{col} ({entete})")
                self.assertEqual(t["Rang OppChoVec"].min(), 1)
                self.assertEqual(t.loc[t["Rang OppChoVec"] == 1, "OppChoVec (0-10)"].iloc[0], ref["OppChoVec"].max())
                self.assertTrue(t["OppChoVec (0-10)"].is_monotonic_decreasing)

    def test_codes_des_contours(self):
        for code in ["53", "94"]:
            geo = RACINE / "stage_ambroise" / "Données" / "Commune_Corse.geojson" if code == "94" else WEB / "regions" / code / "communes.geojson"
            codes = {f["properties"]["nom"]: str(f["properties"]["code"]) for f in json.loads(geo.read_text(encoding="utf-8"))["features"]}
            t = self.fichiers[code]["Communes"]
            self.assertEqual([codes[n] for n in t["Commune"]], list(t["Code commune"].astype(str)))
        rennes = self.fichiers["53"]["Communes"].set_index("Commune").loc["Rennes", "Code commune"]
        self.assertEqual(str(rennes), "35238")

    def test_fichier_toutes_regions(self):
        x = pd.read_excel(DL / "oppchovec_2024_toutes_regions.xlsx", sheet_name=None, dtype={"Code commune": str})
        self.assertEqual(list(x)[:3], ["Lisez-moi", "Poids par région", "France"])
        self.assertEqual(len(x), 3 + 13)
        self.assertEqual(len(x["France"]), sum(st["n"] for st in self.stats.values()))
        for code, st in self.stats.items():
            with self.subTest(region=st["region"]):
                pd.testing.assert_frame_equal(x[st["region"][:31]], self.fichiers[code]["Communes"], check_dtype=False)
                f = x["France"][x["France"]["Région"] == st["region"]].drop(columns="Région").reset_index(drop=True)
                pd.testing.assert_frame_equal(f, self.fichiers[code]["Communes"], check_dtype=False)
                p = x["Poids par région"].set_index("Région").loc[st["region"]]
                self.assertAlmostEqual(p["Poids Opp"], st["pk"]["Opp"], places=9)

    def test_aucun_fichier_du_site_ecarte_par_gitignore(self):
        chemins = [DL / "oppchovec_2024_toutes_regions.xlsx", RACINE / "stage_ambroise" / "Données" / "Commune_Corse.geojson"]
        for r in REGIONS:
            chemins += [WEB / "stats" / f"{r['code']}.json", DL / "regions" / f"{r['code']}.xlsx"]
            if r["code"] != "94":
                chemins += [WEB / "regions" / r["code"] / n for n in ["communes.geojson", "data_scores_0_10.json", "seuils_jenks_optimal_gvf.json"]]
        for c in chemins:
            self.assertTrue(c.exists(), c)
        rel = [str(c.relative_to(RACINE)).replace("\\", "/") for c in chemins]
        res = subprocess.run(["git", "check-ignore", "--no-index", *rel], cwd=RACINE, capture_output=True, text=True)
        self.assertEqual(res.stdout.split(), [], "fichiers du site écartés par le .gitignore (absents de Pages)")


if __name__ == "__main__":
    unittest.main()
