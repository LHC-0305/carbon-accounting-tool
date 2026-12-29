"""Multi-facility corporate GHG consolidation using official provincial grid factors."""

from __future__ import annotations

from typing import Dict, List, Tuple

import pandas as pd

from .calculator import compute_carbon_accounting


def create_demo_group_facilities() -> List[Dict[str, object]]:
    """Return 4 realistic demo subsidiaries across distinct Chinese regional grids."""
    return [
        {
            "site_name": "华东基地-江苏精密制造",
            "grid_factor_key": "prov_jiangsu_2023",
            "equity_share": 1.00,
            "output_value_wan": 42000.0,
            "activities": [
                {"energy_key": "electricity", "amount": 12000.0, "notes": "演示数据"},
                {"energy_key": "green_electricity", "amount": 1500.0, "notes": "演示数据"},
                {"energy_key": "natural_gas", "amount": 95.0, "notes": "演示数据"},
                {"energy_key": "purchased_heat", "amount": 8500.0, "notes": "演示数据"},
                {"energy_key": "diesel", "amount": 35.0, "notes": "演示数据"},
            ],
        },
        {
            "site_name": "华北基地-河北重工锻造",
            "grid_factor_key": "prov_hebei_2023",
            "equity_share": 0.80,
            "output_value_wan": 38000.0,
            "activities": [
                {"energy_key": "electricity", "amount": 16500.0, "notes": "演示数据"},
                {"energy_key": "bituminous_coal", "amount": 2800.0, "notes": "演示数据"},
                {"energy_key": "natural_gas", "amount": 60.0, "notes": "演示数据"},
                {"energy_key": "purchased_heat", "amount": 14000.0, "notes": "演示数据"},
                {"energy_key": "diesel", "amount": 80.0, "notes": "演示数据"},
            ],
        },
        {
            "site_name": "西南基地-四川水电新材料",
            "grid_factor_key": "prov_sichuan_2023",
            "equity_share": 1.00,
            "output_value_wan": 26000.0,
            "activities": [
                {"energy_key": "electricity", "amount": 14000.0, "notes": "演示数据"},
                {"energy_key": "natural_gas", "amount": 40.0, "notes": "演示数据"},
                {"energy_key": "diesel", "amount": 20.0, "notes": "演示数据"},
            ],
        },
        {
            "site_name": "华南基地-广东电子装配",
            "grid_factor_key": "prov_guangdong_2023",
            "equity_share": 1.00,
            "output_value_wan": 52000.0,
            "activities": [
                {"energy_key": "electricity", "amount": 11000.0, "notes": "演示数据"},
                {"energy_key": "green_electricity", "amount": 2500.0, "notes": "演示数据"},
                {"energy_key": "natural_gas", "amount": 35.0, "notes": "演示数据"},
                {"energy_key": "gasoline", "amount": 22.0, "notes": "演示数据"},
            ],
        },
    ]


def consolidate_multi_site(
    facilities: List[Dict[str, object]],
    method: str = "operational_control",
) -> Tuple[pd.DataFrame, Dict[str, float]]:
    """Consolidate Scope 1/2 across multiple provincial sites."""
    if method not in ("operational_control", "equity_share"):
        raise ValueError("method 必须是 operational_control 或 equity_share。")

    rows = []
    tot_s1 = 0.0
    tot_s2 = 0.0
    tot_tce = 0.0
    tot_val = 0.0

    for fac in facilities:
        act_df = pd.DataFrame(fac["activities"])
        eq = float(fac.get("equity_share", 1.0)) if method == "equity_share" else 1.0
        res = compute_carbon_accounting(
            act_df,
            grid_factor_key=str(fac["grid_factor_key"]),
            output_value_wan_yuan=float(fac["output_value_wan"]),
        )
        s1 = res.kpis["scope1_tco2"] * eq
        s2 = res.kpis["scope2_tco2"] * eq
        tot = s1 + s2
        tce = res.kpis["total_energy_tce"] * eq
        val = float(fac["output_value_wan"]) * eq

        tot_s1 += s1
        tot_s2 += s2
        tot_tce += tce
        tot_val += val

        rows.append(
            {
                "基地名称": fac["site_name"],
                "电网因子": res.grid_factor_name,
                "因子值_tCO2_MWh": res.grid_factor_value,
                "股权比例_pct": round(float(fac.get("equity_share", 1.0)) * 100.0, 1),
                "Scope1_tCO2": round(s1, 2),
                "Scope2_tCO2": round(s2, 2),
                "合计排放_tCO2": round(tot, 2),
                "综合能耗_tce": round(tce, 2),
                "万元产值碳排": round(tot / val, 4) if val > 0 else 0.0,
            }
        )

    df = pd.DataFrame(rows).sort_values("合计排放_tCO2", ascending=False).reset_index(drop=True)
    grand = tot_s1 + tot_s2
    df["占集团比例_pct"] = (df["合计排放_tCO2"] / grand * 100.0).round(2) if grand > 0 else 0.0

    summary = {
        "method": method,
        "num_sites": len(facilities),
        "total_scope1_tco2": round(tot_s1, 2),
        "total_scope2_tco2": round(tot_s2, 2),
        "total_emissions_tco2": round(grand, 2),
        "total_energy_tce": round(tot_tce, 2),
        "group_intensity_tco2_per_wan": round(grand / tot_val, 4) if tot_val > 0 else 0.0,
        "reconcile_err_tco2": float(abs(df["合计排放_tCO2"].sum() - grand)),
    }
    return df, summary
