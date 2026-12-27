"""EU CBAM (Carbon Border Adjustment Mechanism) export tariff exposure estimator (v3.0).

NOTE: EU ETS price (EUR/tCO2) and FX rate (CNY/EUR) are explicitly labeled as
示例参考假设参数. Phase-in percentages follow the published EU CBAM Regulation
(EU) 2023/956 schedule (2026: 2.5% ... 2034: 100%).
"""

from __future__ import annotations

from typing import Dict, List

import pandas as pd

# Published EU CBAM phase-in schedule (% of embedded emissions subject to certificates)
CBAM_PHASE_IN: Dict[int, float] = {
    2026: 0.025,
    2027: 0.050,
    2028: 0.100,
    2029: 0.225,
    2030: 0.485,
    2031: 0.610,
    2032: 0.735,
    2033: 0.860,
    2034: 1.000,
}


def compute_cbam_schedule(
    bau_emissions_tco2: float,
    reduced_emissions_tco2: float,
    export_share: float = 0.25,
    eu_ets_eur_per_t: float = 75.0,
    china_ets_cny_per_t: float = 95.0,
    fx_cny_per_eur: float = 7.80,
) -> pd.DataFrame:
    """Compute annual EU CBAM net payable (万元/年) for 2026–2034."""
    if not (0.0 <= export_share <= 1.0):
        raise ValueError("export_share 必须在 [0, 1] 范围内。")

    eu_cny_per_t = eu_ets_eur_per_t * fx_cny_per_eur
    net_rate_cny_per_t = max(0.0, eu_cny_per_t - china_ets_cny_per_t)

    rows: List[Dict[str, float]] = []
    for year, ratio in CBAM_PHASE_IN.items():
        bau_cost_wan = bau_emissions_tco2 * export_share * ratio * net_rate_cny_per_t / 10000.0
        red_cost_wan = reduced_emissions_tco2 * export_share * ratio * net_rate_cny_per_t / 10000.0
        rows.append(
            {
                "年份": year,
                "CBAM征收比例_pct": round(ratio * 100.0, 1),
                "净价差_元tCO2": round(net_rate_cny_per_t, 2),
                "基准情景_CBAM成本_万元": round(bau_cost_wan, 2),
                "深度减排_CBAM成本_万元": round(red_cost_wan, 2),
                "减排节省CBAM_万元": round(bau_cost_wan - red_cost_wan, 2),
            }
        )
    return pd.DataFrame(rows)
