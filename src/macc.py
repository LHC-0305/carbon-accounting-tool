"""Marginal Abatement Cost Curve (MACC) analyzer for industrial decarbonization (v2.0).

NOTE: Abatement unit costs (元/tCO₂) are explicitly labeled as 示例工程估算参数
based on typical Chinese industrial retrofit benchmarks; replace with site-specific
quotes for investment decisions.
"""

from __future__ import annotations

from typing import List

import pandas as pd

from .calculator import AccountingResult


def build_macc_table(
    result: AccountingResult,
    carbon_price_yuan_per_t: float = 95.0,
) -> pd.DataFrame:
    """Build a sorted Marginal Abatement Cost Curve (MACC) from accounting breakdown."""
    bdf = result.breakdown_df
    elec_em = float(bdf.loc[bdf["能源代码"] == "electricity", "碳排放量_tCO2"].sum())
    coal_em = float(bdf.loc[bdf["能源代码"] == "raw_coal", "碳排放量_tCO2"].sum())
    heat_em = float(bdf.loc[bdf["能源代码"] == "purchased_heat", "碳排放量_tCO2"].sum())
    total_em = float(result.kpis["total_emissions_tco2"])

    # (措施名称, 年减排潜力 tCO2, 边际减排成本 元/tCO2, 说明)
    levers: List[tuple[str, float, float, str]] = [
        ("照明与空压机节能改造", elec_em * 0.06, -120.0, "示例估算：省电收益覆盖改造成本"),
        ("余热回收与变频改造", (elec_em + heat_em) * 0.08, -45.0, "示例估算：工业余热梯级利用"),
        ("屋顶分布式光伏自发自用", elec_em * 0.14, -20.0, "示例估算：替代高峰网电降费"),
        ("绿电直购/绿证替代", elec_em * 0.25, 35.0, "示例估算：绿电/绿证市场溢价"),
        ("工业锅炉煤改气", coal_em * 0.39, 260.0, "示例估算：气煤燃料价差与改造折旧"),
        ("末端碳捕集(CCUS示范)", total_em * 0.12, 520.0, "示例估算：工业点源捕集封存成本"),
    ]

    df = pd.DataFrame(levers, columns=["减排措施", "减排潜力_tCO2", "边际减排成本_元tCO2", "参数说明"])
    df = df.loc[df["减排潜力_tCO2"] > 0].sort_values("边际减排成本_元tCO2", ascending=True).reset_index(drop=True)
    df["累计减排量_tCO2"] = df["减排潜力_tCO2"].cumsum()
    df["减排占总量_pct"] = (df["减排潜力_tCO2"] / total_em * 100.0) if total_em > 0 else 0.0
    df["年净成本_万元"] = df["减排潜力_tCO2"] * df["边际减排成本_元tCO2"] / 10000.0
    df["相对碳价经济性"] = df["边际减排成本_元tCO2"].apply(
        lambda c: "优于碳价(优先实施)" if c <= carbon_price_yuan_per_t else "高于碳价(暂缓/等待补贴)"
    )

    for col in ("减排潜力_tCO2", "累计减排量_tCO2", "减排占总量_pct", "年净成本_万元"):
        df[col] = df[col].round(2)
    return df
