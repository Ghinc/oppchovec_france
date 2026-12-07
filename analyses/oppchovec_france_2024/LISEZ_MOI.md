# OppChoVec 2024 — France métropolitaine, normalisé par région

Calcul du 7 décembre 2026. Formule de l'appli de ce dépôt (branche `oppchovec_france_h_couronne` = site evolution du 4/12/2026, fd32f0c, + h d'Opp3 couronne comprise), poids égaux (comme `data_scores_0_10.json`).

Les sources (plusieurs Go) restent hors dépôt dans `C:/These/Données2/oppchovec_france_2024/` (`sources/`, `intermediaires/`) ; les scripts et les résultats sont ici.

## Résultat

`resultats/oppchovec_france_2024.csv` : une ligne par unité (34 788). Colonnes : les 10 indicateurs bruts, `Score_Opp/Cho/Vec` et leurs versions 0-10, `OppChoVec` et `OppChoVec_0_10`, puis les composantes (Opp2 nuit/jour, Opp3 v/g/h, Opp4 4G/débit/fibre, Cho1 part QPV…).
`resultats/resume.txt` : contrôles, unités écartées, moyennes régionales. `resultats/opp3_classement_jeux_de_donnees.csv` : classement de chaque jeu de données d'arrêts (U urbain = h, G autre réseau = g, X exclu).

## Choix (décisions du 2026-12-07)

- **Unités** : communes au 1/1/2025 (géographie du recensement 2023), Paris, Lyon et Marseille découpées en 45 arrondissements. DOM hors champ.
- **Normalisation** : min-max de chaque indicateur sur les communes de la région (13 régions), puis agrégation de l'appli (`regenerer_data_scores.recalculer`), région par région.
- **Millésimes** : RP 2023 (Opp1, Opp2, v d'Opp3, Cho2, Vec2, Vec3), MOBPRO 2023, ARCEP T4 2024, IRCOM revenus 2024, BPE 2025, arrêts du 9/09/2025 ; Cho1 = QPV au 1/1/2020 (seule référence publiée).
- **Opp3 = (v + g + h)/3, une seule règle pour toute la France, Corse comprise** :
  - h = 1 si la commune a au moins un arrêt d'un réseau de bus urbain (couronne comprise : on n'écarte plus la couronne d'Ajaccio ni de Bastia) ;
  - g = 1 si elle a un arrêt d'un autre réseau local (car interurbain, train régional, TAD) ;
  - exclus : scolaire, saisonnier, maritime, aérien, longue distance, covoiturage, téléphériques.
  - Jeux de données titrés « Réseau urbain … » = urbain. Île-de-France Mobilités = urbain (l'export ne distingue pas les lignes). Agrégats régionaux décodés par le préfixe des identifiants d'arrêt (listes dans `opp3_gh.py`). Agrégat Nouvelle-Aquitaine sans préfixe : g seulement (ses réseaux urbains sont aussi publiés à part).
  - Contrôle : la Corse retrouve exactement les 133 communes à g = 1 de l'appli. h = 1 pour 39 communes corses (au lieu de 4).
- **Géographie** : sources plus anciennes ramenées à 2025 par la table de passage INSEE (effectifs additionnés). Débit et fibre ARCEP n'existent que pour Paris, Lyon, Marseille entiers et pour Neussargues-en-Pinatelle (15141, rétablie en 5 communes en 2025) : la part de la commune entière est recopiée. 4G recalculée sur les contours 2025, arrondissements compris. Vec4 des arrondissements calculé avec OSRM (contrôle : la commune entière retombe exactement sur le calcul national).

## Unités écartées (9)

6 villages « morts pour la France » de la Meuse (aucun habitant), Île-de-Sein et Île-Molène (aucun local recensé par l'ARCEP, pas d'Opp4), Caubous (31) (pas d'actif, pas de Vec3).

## Corse : différences avec l'appli

Avec le h de cette branche, OppChoVec 0-10 corse du calcul national = appli à 0,05 près (corrélation 1,0000) ; seuls Opp4 (4G par centre de carreau, écart max 1,3 point) et Vec4 (BPE 2025, corrélation 0,9999) diffèrent.

Avant ce changement (appli du 4/12, h = 4 villes) — normalisation contrôlée : les indicateurs de l'appli redonnent ses scores à l'identique (écart 0). Les indicateurs diffèrent sur trois points, choisis pour que la méthode soit la même partout :
- Opp3, à cause du nouveau h ;
- Opp4, parce que la 4G est calculée par centre de carreau et non au prorata des surfaces (écart max 1,3 point) ;
- Vec4, calculé avec la BPE 2025 au lieu de la 2024 (corrélation 0,9999).

Au total, OppChoVec 0-10 corse : corrélation 0,98 avec l'appli, écart max 0,89.

## Scripts (`scripts/`, dans l'ordre)

1. `arrets_2025.py` : rattache chaque arrêt à son unité.
2. `extraire_rp_arm.py` : extrait les feuilles « arrondissements » du recensement.
3. `couverture_4g_2025.py` : environ 1 h.
4. `vec4_arm.py` : demande Docker et les réseaux OSRM de `medianes_france/vec4/osm/blocs`.
5. `oppchovec_france_2024.py` : calcul complet.

6. `exporter_regions_web.py` : fichiers de l'appli pour les 12 autres régions (`stage_ambroise/Code/WEB/regions/<code>/` : scores, contours, seuils de Jenks ; `regions/regions.js`), lus par le menu « Région » de l'appli (`region.js`, `?region=<code>` dans l'adresse). Hors de Corse : pas d'échelle EPCI, pas d'Évolution, un seul curseur par indicateur, pas de « Voir le calcul » détaillé (ces données n'existent que pour la Corse).

7. `stats_regions_web.py` : statistiques de l'onglet « Stats » (`stage_ambroise/Code/WEB/stats/<code>.json`, 13 régions), équivalent Python du script R `oppchovec-visu.R` (histogrammes, `lm`/`aov`, nuage 3D, ACP des scores et des indicateurs, intégrale de Choquet), sur l'indice affiché par la carte (poids de Betti de la région) ; population 2023 du calcul France.

`geo.py` (unités, régions, table de passage) et `opp3_gh.py` (g et h) sont des modules utilisés par les autres. Les fonctions de l'appli sont lues dans `stage_ambroise/Code/Python` de ce dépôt.

## Sources téléchargées le 7/12/2026 (`sources/`)

- Arrêts du 9/09/2025 : transport.data.gouv.fr, ressource 81333 (historique).
- Contours des communes 2025 : etalab-datasets.geo.data.gouv.fr/contours-administratifs/2025.
- Arrondissements municipaux : geo.api.gouv.fr.
- Table de passage annuelle 2025 : insee.fr/fr/information/7671867.
- Populations légales 2020 par département, pour les arrondissements de Lyon et Marseille : insee.fr/fr/statistiques/6683031.

Les autres sources sont celles de `indice_v2_sources/` et `medianes_france/`.
