"""Termes g et h d'Opp3 = (v + g + h) / 3 pour toutes les unités (communes 2025 de France métropolitaine, arrondissements de Paris, Lyon, Marseille), Corse comprise,
à partir de l'export « Arrêts de transport en France » du 9 septembre 2025 (Point d'accès national), avec UNE règle pour toute la France.

  h = 1 si la commune a au moins un arrêt d'un réseau de bus urbain (décision du 2026-12-07 : « 1 si les données existent », couronne comprise) ;
  g = 1 si la commune a au moins un arrêt d'un autre réseau local de transport en commun (car interurbain, train régional, TAD), 0 sinon.
Un même arrêt ne compte que pour la commune qui le contient.

Classement des jeux de données :
  - exclus (ni g ni h) : scolaires, saisonniers (estivaux, hivernaux, stations de ski), maritimes, bacs, aériens, navettes d'aéroport, longue distance
    (BlaBlaCar, FlixBus, Eurostar, Trenitalia, AVE), covoiturage, téléphériques ; mêmes exclusions que diagnostic_arrets.py, complétées ;
  - urbain (h) : titre « Réseau(x) urbain(s) … » (dont « urbain et scolaire », « urbain et interurbain ») ; Île-de-France Mobilités (une seule AOM, réseau
    régulier de bus sur toute la région ; l'export ne distingue pas les lignes) ; Métropole Aix-Marseille-Provence sauf Cartreize et CPA (cars), référentiel
    complet ignoré (doublon) ; dans les agrégats régionaux, réseaux identifiés par le préfixe de l'identifiant d'arrêt (listes ci-dessous) ;
  - autre réseau local (g) : tout le reste (réseaux interurbains, TER, Transilien, TAD…). Agrégat Nouvelle-Aquitaine : pas de préfixe de réseau, compté en g
    seulement (les réseaux urbains de la région sont aussi publiés à part).
"""
import re
import sys

import pandas as pd

import geo

RE_EXCLU = re.compile(r"^Réseau scolaire|Navettes? saisonni|estiva|hivernal|Navettes? (hivernales? |station |de la station )?(Tignes|Val d'Isère|Skibus|Méribus)|Skibus|Méribus|La Mongie"
                      r"|Réseau maritime|maritimes?|Navettes maritimes|Ferries|Bateaux|Bacs? de|vols|Aéroport|BlaBlaCar|FlixBus|Brittany|Eurostar|Trenitalia|AVE Renfe"
                      r"|covoiturage|Téléphérique|Lignes estivales", re.I)
RE_URBAIN = re.compile(r"^Réseaux? urbains?\b|Île-de-France Mobilités", re.I)
AMP = "Réseaux urbains de la Métropole Aix-Marseille-Provence"
AMP_CARS = {"GTFS CG13 Cartreize", "GTFS CPA"}
AMP_DOUBLON = {"Référentiel complet (tous les réseaux)"}

# agrégats régionaux : préfixe -> classe (U = urbain, G = autre réseau local, X = exclu)
AGREGATS = {
    "Bretagne": {"U": "CTRL STAR KICEO TUB BIBUS QUB TBK TILT CORALIE MAT LINEOTIM LINEOTIMPERI LINEOTIML30 AXEOBUS SURF ARBUS TUDBUS DISTRIBUS PONDIBUS AURAYBUS",
                 "G": "PENNARBED ILLENOO2 TIM TIBUS SNCF LRRNS LRRON BELLEILE", "X": "PABMAR ILE56 ARZ FINISTAIR BREHAT"},
    "Pays de la Loire": {"U": "NANTES ANGERS LE_MANS SAINT_NAZAIRE LAVAL SAUMUR_VAL_DE_LOIRE LA_ROCHE_SUR_YON PRESQU_ILE_DE_GUERANDE CHOLET LES_SABLES_D_OLONNE SABLE_SUR_SARTHE CLISSON",
                         "G": "ALEOP SNCF", "X": "AEROPORT_NANTES BACS_DE_LOIRE"},
    "Centre-Val-de-Loire": {"U": "TOURS ORLEANS DREUX CHARTRES BOURGES BLOIS MONTARGIS CHATEAUROUX VIERZON VENDOME NOGENT ISSOUDUN AMBOISE",
                            "G": "REMI28 REMI36 REMI37 REMI41 REMI45 REMI_18", "X": ""},
    "Auvergne-Rhône-Alpes": {"U": "VIENNE GRANDxCHAMBERY AIXxLESxBAINS AURILLAC BOURGOINxJALLIEU STAR THONON MONTLUCON RUBIS BONNEVILLE RIOM PUYxENxVELAY MONTELIMAR THIERS EVIAN "
                                  "PRIVAS MOULINS ANNEMASSE CHAMONIX AUBENAS SAONIBUS ANNONAY OYONNAX MOBIVALS COLIBRI TAM MONTLUEL PEAGExROUSSILLON TAINxTOURNON",
                             "G": "ISERE DROME HAUTExSAVOIE CARSxREGIONxLOIRE ARDECHE CARSxREGIONxAIN HAUTExLOIRE SAVOIE ALLIER CARxREGIONxCANTAL CARSxREGIONxEXPRESS",
                             "X": "PANODESDOMES"},
    # Normandie : réseaux repérés par leurs communes (Rouen = 001, Caen = 029, Le Havre = 003…) ; 002 Nomad Train, 040 et 011 Nomad Car, 115 bacs de Seine,
    # 103 navette du Mont-Saint-Michel, 118 navette de Giverny
    "Normandie": {"U": " ".join(f"ATOUMOD{n:03d}" for n in (1, 3, 4, 5, 6, 7, 8, 12, 13, 14, 18, 19, 21, 27, 29, 35, 36, 37, 39, 41, 51, 101, 102, 104, 105)),
                  "G": "ATOUMOD002 ATOUMOD040 ATOUMOD011", "X": "ATOUMOD115 ATOUMOD103 ATOUMOD118"},
}


def classe(titre, ressource, reseau):
    t = str(titre)
    if t == AMP:
        if ressource in AMP_DOUBLON:
            return "X"
        return "G" if ressource in AMP_CARS else "U"
    if t.startswith("Agrégat"):
        for cle, cl in AGREGATS.items():
            if cle in t:
                for k, lst in cl.items():
                    if reseau in lst.split():
                        return k
                return "?"
        return "G"                                             # Nouvelle-Aquitaine (pas de préfixe)
    if RE_EXCLU.search(t):
        return "X"
    if RE_URBAIN.search(t):
        return "U"
    return "G"


def termes_gh(unites=None):
    """DataFrame (index = unités) : g, h (0/1), nombre d'arrêts urbains et autres ; et le bilan des jeux de données."""
    a = pd.read_parquet(geo.INTER / "arrets_20250909_unites.parquet", columns=["dataset_custom_title", "resource_title", "reseau", "code", "stop_id"])
    a = a[a["code"].notna()].copy()
    cles = a[["dataset_custom_title", "resource_title", "reseau"]].drop_duplicates()
    cles["classe"] = [classe(t, r, p) for t, r, p in cles.itertuples(index=False)]
    a = a.merge(cles, on=["dataset_custom_title", "resource_title", "reseau"], how="left")
    inconnus = a[a["classe"] == "?"]
    if len(inconnus):
        print("ATTENTION préfixes d'agrégat non classés (comptés en g) :", inconnus.groupby(["dataset_custom_title", "reseau"]).size().to_dict(), file=sys.stderr)
        a.loc[a["classe"] == "?", "classe"] = "G"
    if unites is None:
        unites = geo.unites_reference().index
    n = a[a["classe"].isin(["U", "G"])].groupby(["code", "classe"]).size().unstack(fill_value=0).reindex(unites).fillna(0)
    out = pd.DataFrame({"arrets_urbains": n.get("U", 0), "arrets_autres": n.get("G", 0)}, index=unites).astype(int)
    out["h"] = (out["arrets_urbains"] > 0).astype(int)
    out["g"] = (out["arrets_autres"] > 0).astype(int)
    bilan = a.groupby(["classe", "dataset_custom_title"])["code"].nunique().rename("communes").reset_index()
    return out, bilan
