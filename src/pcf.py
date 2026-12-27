"""Product Carbon Footprint (PCF) & 2025–2035 SBTi-style decarbonization pathway (v4.0)."""

from __future__ import annotations

from typing import Dict

import pandas as pd


def compute_product_carbon_footprint(
    scope1_tco2: float,
    scope2_tco2: float,
    scope3_tco2: float,
    annual_output_tons: float = 12000.0,
    carbon_price_yuan_per_t: float = 95.0,
) -> Dict[str, float]:
    """Allocate Scope 1+2+3 emissions to unit product intensity (tCO2/t)."""
    if annual_output_tons <= 0:
        raise ValueError("annual_output_tons 必须为正数。")
    total = scope1_tco2 + scope2_tco2 + scope3_tco2
    return {
        "annual_output_tons": round(annual_output_tons, 1),
        "pcf_scope1_tco2_per_t": round(scope1_tco2 / annual_output_tons, 4),
        "pcf_scope2_tco2_per_t": round(scope2_tco2 / annual_output_tons, 4),
        "pcf_scope3_tco2_per_t": round(scope3_tco2 / annual_output_tons, 4),
        "pcf_total_tco2_per_t": round(total / annual_output_tons, 4),
        "implied_carbon_cost_yuan_per_t": round(total / annual_output_tons * carbon_price_yuan_per_t, 2),
    }


def build_sbti_pathway(
    base_scope12_tco2: float,
    start_year: int = 2025,
    end_year: int = 2035,
    annual_linear_cut_pct: float = 0.042,
    bau_growth_pct: float = 0.02,
) -> pd.DataFrame:
    """Build a 2025–2035 SBTi 1.5°C-aligned (-4.2%/yr linear) vs BAU pathway."""
    rows = []
    for y in range(start_year, end_year + 1):
        dt = y - start_year
        bau = base_scope12_tco2 * ((1.0 + bau_growth_pct) ** dt)
        target = max(0.0, base_scope12_tco2 * (1.0 - annual_linear_cut_pct * dt))
        rows.append(
            {
                "年份": y,
                "基准增长情景_tCO2": round(bau, 2),
                "SBTi1.5度目标_tCO2": round(target, 2),
                "需减排缺口_tCO2": round(bau - target, 2),
                "较基准年降幅_pct": round((1.0 - target / base_scope12_tco2) * 100.0, 2),
            }
        )
    return pd.DataFrame(rows)
