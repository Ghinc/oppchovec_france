"""Extrait les feuilles « arrondissements municipaux » (ARM) des 7 fichiers nationaux du recensement 2023 (mêmes en-têtes et mêmes renommages que les CSV
nationaux déjà extraits par extraire_national.py dans medianes_france/rp2023/).

Usage : python extraire_rp_arm.py
"""
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, "C:/These/Données2/medianes_france/scripts_et_resultats/medianes_france")
from extraire_national import extraire  # noqa: E402

import geo  # noqa: E402

ZIP = Path("C:/These/Données2/medianes_france/rp2023_zip")
OUT = geo.INTER / "rp2023_arm"
OUT.mkdir(exist_ok=True)
FICHIERS = {
    "base_cc_caract_emp_2023_xlsx.zip": ("base_cc_caract_emp_2023.csv", "ARM_2023"),
    "base_cc_diplomes_formation_2023_xlsx.zip": ("base_cc_diplomes_formation_2023.csv", "ARM_2023"),
    "base_cc_emploi_pop_active_2023_xlsx.zip": ("base_cc_emploi_pop_active_2023.csv", "ARM_2023"),
    "base_cc_evol_struct_pop_2023_xlsx.zip": ("base_cc_evol_struct_pop_2023.csv", "ARM_2023"),
    "base_cc_logement_2023_xlsx.zip": ("base_cc_logement_2023.csv", "ARM_2023"),
    "TD_NAT_AGESEX_PRINC_2023_xlsx.zip": ("TD_NAT1_2023.csv", "ARM"),
    "TD_POPULATION_AGESEX_PRINC_2023_xlsx.zip": ("TD_POP1_2023.csv", "ARM"),
}

for z, (sortie, feuille) in FICHIERS.items():
    if (OUT / sortie).exists():
        print("déjà fait :", sortie)
        continue
    extraire(ZIP / z, OUT / sortie, feuille)
