# Run the authors' group statistics (targets/R/functions.R sign_flip + permuco
# cluster tests, exactly as in targets/_targets.R) on a timeresolved.csv file,
# and write per-time-point p-values so the Python implementation can be checked.
#
# Usage: Rscript scripts/validate_stats_in_R.R <timeresolved.csv> <out_prefix> [n_perm=10000]
.libPaths(c(Sys.getenv("R_LIBS_USER"), .libPaths()))
suppressPackageStartupMessages(library(permuco))
args <- commandArgs(trailingOnly = TRUE)
infile <- args[1]; out <- args[2]; n_perm <- if (length(args) >= 3) as.integer(args[3]) else 10000
source("external/PRAWN/targets/R/functions.R")  # run from the project root
tr <- read.csv(infile)
times <- seq(-0.4, 1.0, length.out = 351)
for (sp in c("inter", "intra_human", "intra_monkey")) {
  d <- subset(tr, species == sp); d$species <- NULL
  X <- sign_flip(d, n_perm = n_perm)           # (n_perm + 1) x 351, row 1 = observed mean - 0.5
  cm <- compute_clustermass(X, threshold = 0.01, aggr_FUN = sum, alternative = "greater")
  cd <- compute_clusterdepth(X, threshold = 0.01, alternative = "greater")
  res <- data.frame(times = times, stat = X[1, ], pmass = cm$main[, "pvalue"], pdepth = cd$main[, "pvalue"])
  write.csv(res, paste0(out, "_", sp, ".csv"), row.names = FALSE)
  sig <- which(res$pmass < 0.05)
  cat(sprintf("%s: n_sub=%d  mass-significant points: %d%s; depth-significant: %d\n", sp, ncol(d), length(sig),
              if (length(sig)) sprintf(" (%.0f-%.0f ms)", times[min(sig)] * 1000, times[max(sig)] * 1000) else "",
              sum(res$pdepth < 0.05)))
}
