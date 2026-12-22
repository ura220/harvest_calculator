// SPDX-License-Identifier: GPL-3.0-or-later
// Test adapter only. Link against the unmodified Rquefts 1.2-8 src/quefts.cpp.
#include <iostream>
#include <iomanip>
#include <vector>
#include <string>
#include "quefts.h"

int main() {
    std::cout << std::setprecision(17);
    QueftsModel m;
    auto& p = m.crop;
    auto& s = m.soil;
    s.UptakeAdjust = {0, 40, 80, 120, 240, 360, 1000, 0, .4, .7, 1, 1.6, 2, 2};
    while (std::cin >> p.NminStore >> p.NminVeg >> p.NmaxStore >> p.NmaxVeg
                    >> p.PminStore >> p.PminVeg >> p.PmaxStore >> p.PmaxVeg
                    >> p.KminStore >> p.KminVeg >> p.KmaxStore >> p.KmaxVeg
                    >> p.Yzero >> p.Nfix >> m.leaf_att >> m.stem_att >> m.store_att
                    >> m.SeasonLength >> s.N_base_supply >> s.P_base_supply >> s.K_base_supply
                    >> m.N_fertilizer >> m.P_fertilizer >> m.K_fertilizer
                    >> s.N_recovery >> s.P_recovery >> s.K_recovery) {
        m.run();
        std::cout << m.N_supply << ' ' << m.P_supply << ' ' << m.K_supply << ' '
                  << m.UN << ' ' << m.UP << ' ' << m.UK << ' '
                  << m.N_gap << ' ' << m.P_gap << ' ' << m.K_gap << ' '
                  << m.leaf_lim << ' ' << m.stem_lim << ' ' << m.store_lim << '\n';
    }
    return std::cin.eof() ? 0 : 1;
}
