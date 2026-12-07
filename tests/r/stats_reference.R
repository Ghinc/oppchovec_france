# Référence R pour tests/python/test_14_stats_r.py : les opérations de oppchovec-visu.R, ligne à ligne,
# sur chaque jeu <nom>_betti.csv / <nom>_tous.csv du dossier donné, résultats écrits dans <nom>_R.json.
# Seules différences avec le script d'origine : pas de graphique (graph = FALSE, hist(plot = FALSE)) et les résultats
# sont écrits au lieu d'être affichés. Colonnes prises par leur position, comme dans le script d'origine.
# Usage : Rscript stats_reference.R <dossier>
args <- commandArgs(trailingOnly = TRUE)
.libPaths(c(Sys.getenv("R_LIBS_USER"), .libPaths()))
suppressPackageStartupMessages({ library(FactoMineR); library(kappalab); library(jsonlite) })

h <- function(x) { r <- hist(x, plot = FALSE); list(breaks = r$breaks, counts = r$counts) }
pca <- function(A) {
  r <- list(eig = unname(A$eig[, 1]), var = unname(A$var$coord), var_noms = rownames(A$var$coord), ind = unname(A$ind$coord))
  if (!is.null(A$quanti.sup)) { r$sup <- unname(A$quanti.sup$coord); r$sup_noms <- rownames(A$quanti.sup$coord) }
  if (!is.null(A$quali.sup)) { r$quali <- unname(A$quali.sup$coord); r$quali_noms <- rownames(A$quali.sup$coord) }
  r
}

for (fichier in list.files(args[1], pattern = "_betti\\.csv$", full.names = TRUE)) {
  base <- sub("_betti\\.csv$", "", fichier)

  # avec les scores Opp, Cho, Vec synthétiques
  df <- read.csv2(fichier, fileEncoding = "UTF-8", row.names = 1)
  histos <- list(Opp = h(df$Score_Opp_0_10), Cho = h(df$Score_Cho_0_10), Vec = h(df$Score_Vec_0_10))
  modele_lineaire <- lm(df$OppChoVec_0_10 ~ df$Score_Opp_0_10 + df$Score_Cho_0_10 + df$Score_Vec_0_10)
  sl <- summary(modele_lineaire)
  modele_anova <- aov(df$OppChoVec_0_10 ~ df$Score_Opp_0_10 + df$Score_Cho_0_10 + df$Score_Vec_0_10)
  sa <- summary(modele_anova)[[1]]

  df_acp <- df[, c(1, 4, 6, 8, 9)]
  df_acp$logPMU <- log(df_acp$PMUN)
  ACP <- PCA(df_acp, quanti.sup = c(1, 5, 6), graph = FALSE)
  r2 <- cor(df$OppChoVec, log(df$PMUN))^2

  # avec tous les facteurs Opp, Cho, Vec
  df2 <- read.csv2(sub("_betti\\.csv$", "_tous.csv", fichier), fileEncoding = "UTF-8", row.names = 1)
  df2$oppChovec_fact <- as.factor(df2$oppChovec_fact)
  df2$logPMUN <- log(df2$PMUN)
  resume <- lapply(df2[, sapply(df2, is.numeric)], function(v) unname(unclass(summary(v))))
  histos2 <- lapply(as.data.frame(df2[, -c(12, 13, 14)]), h)
  ACP2 <- PCA(df2, quanti.sup = c(11, 13, 14), quali.sup = 12, graph = FALSE)

  # Intégrale de Choquet
  capacite <- capacity(c(0, 0.2, 0.2, 0.2, 0.4, 0.8, 0.8, 1))
  mu <- Mobius(capacite)
  OppChoVec_matrix <- df[, c(3, 5, 7)]
  OppChoVec_Choquet <- apply(OppChoVec_matrix, 1, function(x) Choquet.integral(mu, x))
  OppChoVec_Choquet_0_10 <- 10 * (OppChoVec_Choquet - min(OppChoVec_Choquet)) / (max(OppChoVec_Choquet) - min(OppChoVec_Choquet))

  write_json(list(
    histogrammes = c(histos, histos2),
    resume = resume,
    lm = list(coef = unname(coef(sl)), r2 = sl$r.squared, r2_ajuste = sl$adj.r.squared, f = unname(sl$fstatistic),
              p_f = unname(pf(sl$fstatistic[1], sl$fstatistic[2], sl$fstatistic[3], lower.tail = FALSE)),
              sigma = sl$sigma, residus = unname(quantile(residuals(modele_lineaire)))),
    aov = list(ddl = sa$Df, sc = sa$`Sum Sq`, cm = sa$`Mean Sq`, f = sa$`F value`, p = sa$`Pr(>F)`),
    acp_scores = pca(ACP), r2_log_population = r2, acp_indicateurs = pca(ACP2),
    choquet = unname(OppChoVec_Choquet), choquet_0_10 = unname(OppChoVec_Choquet_0_10),
    versions = list(R = R.version.string, FactoMineR = as.character(packageVersion("FactoMineR")), kappalab = as.character(packageVersion("kappalab")))
  ), paste0(base, "_R.json"), digits = NA, na = "null")
}
