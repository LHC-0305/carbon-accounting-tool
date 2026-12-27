"""Provincial green-power / GEC procurement implied abatement cost matrix (v7.0)."""

from __future__ import annotations

import pandas as pd

from .factors import GRID_FACTORS


def compute_green_power_roi_matrix(
    premium_yuan_per_mwh: float = 40.0,
    ets_price_yuan_per_t: float = 95.0,
) -> pd.DataFrame:
    """Compute implied abatement cost (元/tCO2 = premium / EF) across all 30 provinces."""
    rows = []
    for _, gf in GRID_FACTORS.items():
        if gf.level != "省级":
            continue
        implied_cost = premium_yuan_per_mwh / gf.ef_tco2_per_mwh
        rows.append(
            {
                "省份": gf.name_zh.replace(" (2022)", ""),
                "电网因子_tCO2_MWh": gf.ef_tco2_per_mwh,
                "绿电溢价_元MWh": premium_yuan_per_mwh,
                "隐含减排成本_元tCO2": round(implied_cost, 2),
                "相对ETS碳价经济性": "划算(低于碳价)" if implied_cost <= ets_price_yuan_per_t else "偏贵(高于碳价)",
            }
        )
    return pd.DataFrame(rows).sort_values("隐含减排成本_元tCO2", ascending=True).reset_index(drop=True)
