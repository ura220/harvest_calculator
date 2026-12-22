# SPDX-License-Identifier: GPL-3.0-or-later
# Run after sourcing the unmodified Rquefts 1.2-8 R/nutSupply.R.
soil_cases <- function() {
    ph <- c(4, 4.5, 4.7, 4.85, 5, 5.25, 5.5, 6, 6.35, 6.7, 6.8, 7, 7.3, 7.5, 7.9, 8, 9)
    carbon <- seq_along(ph) + 10
    k <- seq_along(ph) / 3
    p <- seq_along(ph) / 2
    total <- carbon * 10
    temp <- seq_along(ph) + 8
    inputs <- data.frame(ph, carbon, k, p)
    rbind(cbind(inputs, total=NA, temp=NA, nutSupply1(ph, carbon, k, p)),
          cbind(inputs, total, temp=NA, nutSupply1(ph, carbon, k, p, total)),
          cbind(inputs, total, temp, nutSupply2(temp, ph, carbon, k, p, total)))
}
write.csv(soil_cases(), "reference_soil.csv", row.names=FALSE, na="", quote=FALSE)
