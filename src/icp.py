"""Internal Carbon Pricing (ICP) EBITDA & gross-margin stress tester (v8.0)."""

from __future__ import annotations

from typing import List

import pandas as pd


def run_icp_ebitda_stress(
    scenario_df: pd.DataFrame,
    revenue_wan: float = 45000.0,
    base_ebitda_wan: float = 6500.0,
    icp_prices: List[float] | None = None,
) -> pd.DataFrame:
    """Compute post-ICP EBITDA (万元) and margin (%) across internal carbon prices."""
    prices = icp_prices or [60.0, 100.0, 150.0, 250.0, 400.0]
    rows = []
    for p in prices:
        for _, r in scenario_df.iterrows():
            em = float(r["总碳排放_tCO2"])
            carbon_charge_wan = em * float(p) / 10000.0
            adj_ebitda = base_ebitda_wan - carbon_charge_wan
            rows.append(
                {
                    "内部碳价_元tCO2": float(p),
                    "情景名称": str(r["情景名称"]),
                    "总碳排放_tCO2": round(em, 2),
                    "内部碳费_万元": round(carbon_charge_wan, 2),
                    "税息折旧前利润_万元": round(adj_ebitda, 2),
                    "EBITDA利润率_pct": round(adj_ebitda / revenue_wan * 100.0, 2),
                }
            )
    return pd.DataFrame(rows)
