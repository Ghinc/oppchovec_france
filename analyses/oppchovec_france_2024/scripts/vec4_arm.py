"""Vec4 (équipements de la BPE 2025 accessibles en 20 minutes ou moins en voiture depuis le centre) pour les 45 arrondissements de Paris, Lyon et Marseille,
avec le même moteur (vec4_lib.compter), les mêmes équipements et les mêmes réseaux OSRM régionaux que le calcul national (medianes_france/.../vec4_france.py).
Centres des arrondissements : geo.api.gouv.fr (comme les centres des communes). Contrôle : la commune entière (75056, 69123, 13055) est recalculée et doit
retomber sur la valeur du calcul national.

Usage : python vec4_arm.py
"""
import json
import subprocess
import sys
import time

import pandas as pd
import requests

sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, "C:/These/Données2/medianes_france/scripts_et_resultats/vec4_france")
import vec4_lib as v  # noqa: E402
from vec4_france import BLOCS, IMG_OSRM, RACINE, sh  # noqa: E402

import geo  # noqa: E402

REGIONS = {"ile-de-france": ("75", "75056"), "rhone-alpes": ("69", "69123"), "provence-alpes-cote-d-azur": ("13", "13055")}


def main():
    arm = json.loads((geo.SRC / "contours_2025" / "arrondissements_municipaux_centres.json").read_text(encoding="utf-8"))
    arm = pd.DataFrame({"code": [a["code"] for a in arm], "longitude": [a["centre"]["coordinates"][0] for a in arm],
                        "latitude": [a["centre"]["coordinates"][1] for a in arm]})
    communes = pd.read_csv(RACINE / "communes_centres_metropole.csv", dtype={"code": str, "dep": str})
    equip = pd.read_parquet(RACINE / "bpe25_min.parquet")
    equip = equip[~equip.DEP.astype(str).str.startswith("97") & ~equip.DEP.isin(["2A", "2B"])]
    equip = equip.rename(columns={"LONGITUDE": "longitude", "LATITUDE": "latitude"})
    equip[["longitude", "latitude"]] = equip[["longitude", "latitude"]].apply(pd.to_numeric, errors="coerce")
    national = pd.read_csv("C:/These/Données2/medianes_france/scripts_et_resultats/vec4_france/vec4_france_communes.csv", dtype={"code": str}).set_index("code")["vec4"]
    sorties = []
    for region, (dep, com) in REGIONS.items():
        c = pd.concat([arm[arm.code.str.startswith(dep)], communes.loc[communes.code == com, ["code", "longitude", "latitude"]]], ignore_index=True)
        nom = f"osrm_{region}"
        subprocess.run(["docker", "rm", "-f", nom], capture_output=True)
        sh("docker", "run", "-d", "--rm", "--name", nom, "-p", "5000:5000", "-v", f"{BLOCS.as_posix()}:/data", IMG_OSRM,
           "osrm-routed", "--algorithm", "ch", "--max-table-size", "10000", f"/data/{region}.osrm")
        try:
            for _ in range(180):
                try:
                    if requests.get("http://localhost:5000/table/v1/driving/2.35,48.85;2.36,48.86", timeout=3).status_code in (200, 400):
                        break
                except Exception:
                    time.sleep(2)
            r = v.compter(c, equip, journal=lambda m: print(m, flush=True))
        finally:
            subprocess.run(["docker", "stop", nom], capture_output=True)
        ctrl = int(r.loc[r.code == com, "vec4"].iloc[0])
        print(f"[{region}] contrôle {com} : {ctrl} (calcul national {int(national[com])})", flush=True)
        if ctrl != int(national[com]):
            sys.exit("le contrôle ne retombe pas sur le calcul national : arrêt")
        sorties.append(r[r.code != com])
    out = pd.concat(sorties, ignore_index=True)
    out.to_csv(geo.INTER / "vec4_arrondissements.csv", index=False, encoding="utf-8-sig")
    print(out[["code", "vec4"]].to_string())


if __name__ == "__main__":
    main()
