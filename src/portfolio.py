"""30-province Scope 2 electricity emission comparison using official MEE 2022 factors (v4.0)."""

from __future__ import annotations

import pandas as pd

from .factors import GRID_FACTORS


def compare_30_provinces_grid(
    electricity_mwh: float,
    carbon_price_yuan_per_t: float = 95.0,
) -> pd.DataFrame:
    """Rank all 30 official MEE 2022 provincial grid factors for the same electricity demand."""
    rows = []
    for key, gf in GRID_FACTORS.items():
        if gf.level != "省级":
            continue
        em = electricity_mwh * gf.ef_tco2_per_mwh
        cost_wan = em * carbon_price_yuan_per_t / 10000.0
        rows.append(
            {
                "省份代码": key,
                "省份": gf.name_zh.replace(" (2022)", ""),
                "电网因子_tCO2_MWh": gf.ef_tco2_per_mwh,
                "电力碳排_tCO2": round(em, 2),
                "碳成本_万元": round(cost_wan, 2),
                "来源年份": gf.year,
            }
        )
    df = pd.DataFrame(rows).sort_values("电网因子_tCO2_MWh", ascending=True).reset_index(drop=True)
    max_ef = float(df["电网因子_tCO2_MWh"].max())
    df["较最高省份降幅_pct"] = ((1.0 - df["电网因子_tCO2_MWh"] / max_ef) * 100.0).round(2)
    return df
