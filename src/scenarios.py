"""Decarbonization scenario comparison & carbon-price cost sensitivity (项目7)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, List

import numpy as np
import pandas as pd

from .calculator import compute_carbon_accounting
from .factors import DEFAULT_GRID_FACTOR_KEY, FUEL_FACTORS


@dataclass(frozen=True)
class ScenarioSpec:
    """Declarative decarbonization lever configuration."""

    name: str
    description: str
    green_power_share_add: float = 0.0  # 将常规电网电量额外替换为绿电的比例 (0~1)
    energy_efficiency_pct: float = 0.0  # 全厂电/热/化石燃料节能技改降幅 (0~1)
    coal_to_gas_pct: float = 0.0        # 原煤按等热值替换为天然气的比例 (0~1)


def build_default_scenarios() -> List[ScenarioSpec]:
    """Return 5 practical industrial decarbonization scenarios."""
    return [
        ScenarioSpec("基准情景 (BAU)", "维持当前能耗结构与电网/燃料排放因子"),
        ScenarioSpec("节能技改 (-10%)", "余热回收+变频改造，综合能耗下降10%", energy_efficiency_pct=0.10),
        ScenarioSpec("绿电替代 (+30%)", "30%常规网电切换为绿电直购/绿证(市场法)", green_power_share_add=0.30),
        ScenarioSpec("煤改气 (100%)", "燃煤锅炉按等热值全部替换为天然气", coal_to_gas_pct=1.0),
        ScenarioSpec(
            "综合深度减排",
            "节能12% + 绿电替代50% + 煤改气100%",
            green_power_share_add=0.50,
            energy_efficiency_pct=0.12,
            coal_to_gas_pct=1.0,
        ),
    ]


def _apply_scenario(base_df: pd.DataFrame, spec: ScenarioSpec) -> pd.DataFrame:
    df = base_df.copy()
    eff_mult = 1.0 - float(spec.energy_efficiency_pct)
    df["amount"] = df["amount"].astype(float) * eff_mult

    # Coal to gas on equal-heat (GJ) basis
    if spec.coal_to_gas_pct > 0 and (df["energy_key"] == "bituminous_coal").any():
        coal_idx = df.index[df["energy_key"] == "bituminous_coal"]
        coal_amt = float(df.loc[coal_idx, "amount"].sum())
        moved_coal = coal_amt * float(spec.coal_to_gas_pct)
        df.loc[coal_idx, "amount"] = df.loc[coal_idx, "amount"] * (1.0 - float(spec.coal_to_gas_pct))
        heat_gj = moved_coal * FUEL_FACTORS["bituminous_coal"].ncv_gj_per_unit
        added_gas = heat_gj / FUEL_FACTORS["natural_gas"].ncv_gj_per_unit
        if (df["energy_key"] == "natural_gas").any():
            df.loc[df["energy_key"] == "natural_gas", "amount"] += added_gas
        else:
            df = pd.concat(
                [df, pd.DataFrame([{"energy_key": "natural_gas", "amount": added_gas, "notes": "情景煤改气新增"}])],
                ignore_index=True,
            )

    # Shift portion of grid electricity to green electricity
    if spec.green_power_share_add > 0 and (df["energy_key"] == "electricity").any():
        el_idx = df.index[df["energy_key"] == "electricity"]
        el_amt = float(df.loc[el_idx, "amount"].sum())
        moved_el = el_amt * float(spec.green_power_share_add)
        df.loc[el_idx, "amount"] = df.loc[el_idx, "amount"] * (1.0 - float(spec.green_power_share_add))
        if (df["energy_key"] == "green_electricity").any():
            df.loc[df["energy_key"] == "green_electricity", "amount"] += moved_el
        else:
            df = pd.concat(
                [df, pd.DataFrame([{"energy_key": "green_electricity", "amount": moved_el, "notes": "情景绿电替代新增"}])],
                ignore_index=True,
            )
    return df


def evaluate_scenarios(
    base_df: pd.DataFrame,
    scenarios: List[ScenarioSpec] | None = None,
    grid_factor_key: str = DEFAULT_GRID_FACTOR_KEY,
    output_value_wan_yuan: float = 45000.0,
    carbon_price_yuan_per_t: float = 95.0,
) -> pd.DataFrame:
    """Evaluate all scenarios against baseline (BAU)."""
    specs = scenarios if scenarios is not None else build_default_scenarios()
    bau_res = compute_carbon_accounting(base_df, grid_factor_key=grid_factor_key, output_value_wan_yuan=output_value_wan_yuan)
    bau_em = bau_res.kpis["total_emissions_tco2"]

    rows: List[Dict[str, object]] = []
    for sp in specs:
        mod_df = _apply_scenario(base_df, sp)
        res = compute_carbon_accounting(mod_df, grid_factor_key=grid_factor_key, output_value_wan_yuan=output_value_wan_yuan)
        em = res.kpis["total_emissions_tco2"]
        saved = bau_em - em
        rows.append(
            {
                "情景名称": sp.name,
                "措施说明": sp.description,
                "Scope1_tCO2": round(res.kpis["scope1_tco2"], 2),
                "Scope2_tCO2": round(res.kpis["scope2_tco2"], 2),
                "总碳排放_tCO2": round(em, 2),
                "较基准减排_tCO2": round(saved, 2),
                "减排比例_pct": round(saved / bau_em * 100.0, 2) if bau_em > 0 else 0.0,
                "碳成本_万元": round(em * carbon_price_yuan_per_t / 10000.0, 2),
                "节省碳成本_万元": round(saved * carbon_price_yuan_per_t / 10000.0, 2),
            }
        )
    return pd.DataFrame(rows)


def compute_carbon_price_sensitivity(
    scenario_df: pd.DataFrame,
    prices_yuan_per_t: List[float] | None = None,
) -> pd.DataFrame:
    """Compute carbon compliance cost (万元) matrix across carbon prices (元/tCO2)."""
    prices = prices_yuan_per_t if prices_yuan_per_t is not None else [60.0, 80.0, 100.0, 120.0, 150.0, 200.0, 300.0]
    rows = []
    for p in prices:
        row: Dict[str, float] = {"碳价_元tCO2": float(p)}
        for _, r in scenario_df.iterrows():
            row[str(r["情景名称"])] = round(float(r["总碳排放_tCO2"]) * float(p) / 10000.0, 2)
        rows.append(row)
    return pd.DataFrame(rows)
