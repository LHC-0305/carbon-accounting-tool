"""Scope 1 & Scope 2 carbon accounting engine with hand-checkable audit trail."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Dict

import numpy as np
import pandas as pd

from .factors import DEFAULT_GRID_FACTOR_KEY, FUEL_FACTORS, GRID_FACTORS, HEAT_FACTOR_DEFAULT

DEMO_ACTIVITY_COLS = [
    "energy_key",
    "amount",
    "notes",
]


@dataclass
class AccountingResult:
    """Structured carbon accounting output suitable for audit, charts, and Excel export."""

    breakdown_df: pd.DataFrame
    scope_summary_df: pd.DataFrame
    kpis: Dict[str, float]
    grid_factor_key: str
    grid_factor_name: str
    grid_factor_value: float


def create_demo_enterprise_data() -> pd.DataFrame:
    """Return a realistic synthetic annual energy inventory for a mid-sized manufacturer.

    NOTE: Explicitly labeled as 演示数据 (not any real enterprise disclosure).
    """
    return pd.DataFrame(
        [
            {"energy_key": "bituminous_coal", "amount": 1800.0, "notes": "演示数据：燃煤锅炉年耗一般烟煤(吨，电力热力部门口径)"},
            {"energy_key": "natural_gas", "amount": 120.0, "notes": "演示数据：工艺加热年耗天然气(万m³)"},
            {"energy_key": "diesel", "amount": 65.0, "notes": "演示数据：场内叉车及备用发电柴油(吨)"},
            {"energy_key": "gasoline", "amount": 18.0, "notes": "演示数据：公务及运输汽油(吨)"},
            {"energy_key": "electricity", "amount": 14500.0, "notes": "演示数据：年外购电网电量(MWh)"},
            {"energy_key": "green_electricity", "amount": 1500.0, "notes": "演示数据：年绿电直购/绿证电量(MWh)"},
            {"energy_key": "purchased_heat", "amount": 12000.0, "notes": "演示数据：年外购工业蒸汽热力(GJ)"},
        ]
    )


def load_activity_csv(path: str | Path) -> pd.DataFrame:
    """Load and validate an activity-data CSV file."""
    df = pd.read_csv(path)
    col_map = {
        "能源代码": "energy_key",
        "消耗量": "amount",
        "数量": "amount",
        "备注": "notes",
    }
    df = df.rename(columns={k: v for k, v in col_map.items() if k in df.columns})
    for req in ("energy_key", "amount"):
        if req not in df.columns:
            raise ValueError(f"CSV 缺少必需列: {req}（支持中文列名：能源代码、消耗量）。")
    if "notes" not in df.columns:
        df["notes"] = ""
    df["amount"] = pd.to_numeric(df["amount"], errors="coerce").fillna(0.0)
    if (df["amount"] < 0).any():
        raise ValueError("能耗活动数据 amount 不能为负数。")
    return df[["energy_key", "amount", "notes"]].copy()


def compute_carbon_accounting(
    activity_df: pd.DataFrame,
    grid_factor_key: str = DEFAULT_GRID_FACTOR_KEY,
    output_value_wan_yuan: float = 45000.0,
    custom_heat_ef: float | None = None,
) -> AccountingResult:
    """Calculate Scope 1/2 CO2 emissions (tCO2), energy (tce), shares, and intensities.

    Formula:
    - Fossil fuel (Scope 1): ``E = AD * NCV * CC * OF * (44 / 12)``
    - Electricity (Scope 2): ``E = MWh * EF_grid`` (green electricity = 0 under market-based method)
    - Heat (Scope 2): ``E = GJ * EF_heat`` (default 0.11 tCO2/GJ)
    """
    if grid_factor_key not in GRID_FACTORS:
        raise ValueError(f"未知电网排放因子代码: {grid_factor_key}")
    if output_value_wan_yuan <= 0:
        raise ValueError("年产值 output_value_wan_yuan 必须为正数。")

    gf = GRID_FACTORS[grid_factor_key]
    heat_ef = float(custom_heat_ef) if custom_heat_ef is not None else float(HEAT_FACTOR_DEFAULT["ef_tco2_per_unit"])

    rows = []
    for _, r in activity_df.iterrows():
        key = str(r["energy_key"]).strip()
        amount = float(r["amount"])
        notes = str(r.get("notes", ""))
        if amount == 0.0:
            continue

        if key in FUEL_FACTORS:
            f = FUEL_FACTORS[key]
            ef = f.ef_tco2_per_unit
            em = amount * ef
            tce = amount * f.tce_per_unit
            rows.append(
                {
                    "能源代码": key,
                    "能源品种": f.name_zh,
                    "排放范围": "Scope 1 (直接排放)",
                    "活动数据": round(amount, 4),
                    "单位": f.unit,
                    "排放因子": round(ef, 4),
                    "因子单位": f"tCO₂/{f.unit}",
                    "碳排放量_tCO2": em,
                    "折标煤_tce": tce,
                    "因子年份": f.year,
                    "因子来源": f.source,
                    "备注": notes,
                }
            )
        elif key == "electricity":
            em = amount * gf.ef_tco2_per_mwh
            tce = amount * gf.tce_per_mwh
            rows.append(
                {
                    "能源代码": key,
                    "能源品种": "外购电网电力",
                    "排放范围": "Scope 2 (外购电热)",
                    "活动数据": round(amount, 4),
                    "单位": "MWh",
                    "排放因子": round(gf.ef_tco2_per_mwh, 4),
                    "因子单位": "tCO₂/MWh",
                    "碳排放量_tCO2": em,
                    "折标煤_tce": tce,
                    "因子年份": gf.year,
                    "因子来源": gf.source,
                    "备注": notes,
                }
            )
        elif key == "green_electricity":
            tce = amount * gf.tce_per_mwh
            rows.append(
                {
                    "能源代码": key,
                    "能源品种": "绿电直购/绿证(市场法)",
                    "排放范围": "Scope 2 (外购电热)",
                    "活动数据": round(amount, 4),
                    "单位": "MWh",
                    "排放因子": 0.0,
                    "因子单位": "tCO₂/MWh",
                    "碳排放量_tCO2": 0.0,
                    "折标煤_tce": tce,
                    "因子年份": 2024,
                    "因子来源": "市场法 Scope 2 核算惯例(绿电零排放)",
                    "备注": notes,
                }
            )
        elif key == "purchased_heat":
            em = amount * heat_ef
            tce = amount * float(HEAT_FACTOR_DEFAULT["tce_per_unit"])
            rows.append(
                {
                    "能源代码": key,
                    "能源品种": HEAT_FACTOR_DEFAULT["name_zh"],
                    "排放范围": "Scope 2 (外购电热)",
                    "活动数据": round(amount, 4),
                    "单位": "GJ",
                    "排放因子": round(heat_ef, 4),
                    "因子单位": "tCO₂/GJ",
                    "碳排放量_tCO2": em,
                    "折标煤_tce": tce,
                    "因子年份": HEAT_FACTOR_DEFAULT["year"],
                    "因子来源": HEAT_FACTOR_DEFAULT["source"],
                    "备注": notes,
                }
            )
        else:
            raise ValueError(f"不支持的能源代码: {key}")

    bdf = pd.DataFrame(rows)
    if bdf.empty:
        raise ValueError("活动数据为空或全为零，无法执行核算。")

    total_em = float(bdf["碳排放量_tCO2"].sum())
    total_tce = float(bdf["折标煤_tce"].sum())
    bdf["碳排占比_pct"] = (bdf["碳排放量_tCO2"] / total_em * 100.0) if total_em > 0 else 0.0
    bdf["能耗占比_pct"] = (bdf["折标煤_tce"] / total_tce * 100.0) if total_tce > 0 else 0.0

    # Scope summary
    scope_df = (
        bdf.groupby("排放范围", as_index=False)
        .agg(碳排放量_tCO2=("碳排放量_tCO2", "sum"), 折标煤_tce=("折标煤_tce", "sum"))
    )
    scope_df["碳排占比_pct"] = scope_df["碳排放量_tCO2"] / total_em * 100.0 if total_em > 0 else 0.0
    scope_df["碳排放量_tCO2"] = scope_df["碳排放量_tCO2"].round(4)
    scope_df["折标煤_tce"] = scope_df["折标煤_tce"].round(2)
    scope_df["碳排占比_pct"] = scope_df["碳排占比_pct"].round(2)

    scope1_em = float(bdf.loc[bdf["排放范围"].str.startswith("Scope 1"), "碳排放量_tCO2"].sum())
    scope2_em = float(bdf.loc[bdf["排放范围"].str.startswith("Scope 2"), "碳排放量_tCO2"].sum())

    # Round display columns after exact aggregation
    bdf["碳排放量_tCO2"] = bdf["碳排放量_tCO2"].round(4)
    bdf["折标煤_tce"] = bdf["折标煤_tce"].round(2)
    bdf["碳排占比_pct"] = bdf["碳排占比_pct"].round(2)
    bdf["能耗占比_pct"] = bdf["能耗占比_pct"].round(2)

    reconcile_err = abs((scope1_em + scope2_em) - total_em)

    kpis = {
        "total_emissions_tco2": round(total_em, 4),
        "scope1_tco2": round(scope1_em, 4),
        "scope2_tco2": round(scope2_em, 4),
        "scope1_share_pct": round(scope1_em / total_em * 100.0, 2) if total_em > 0 else 0.0,
        "scope2_share_pct": round(scope2_em / total_em * 100.0, 2) if total_em > 0 else 0.0,
        "total_energy_tce": round(total_tce, 2),
        "emission_per_tce": round(total_em / total_tce, 4) if total_tce > 0 else 0.0,
        "carbon_intensity_tco2_per_wan": round(total_em / output_value_wan_yuan, 4),
        "energy_intensity_tce_per_wan": round(total_tce / output_value_wan_yuan, 4),
        "reconcile_err_tco2": float(reconcile_err),
    }

    return AccountingResult(
        breakdown_df=bdf.sort_values("碳排放量_tCO2", ascending=False).reset_index(drop=True),
        scope_summary_df=scope_df,
        kpis=kpis,
        grid_factor_key=grid_factor_key,
        grid_factor_name=gf.name_zh,
        grid_factor_value=gf.ef_tco2_per_mwh,
    )
