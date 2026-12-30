"""1-page executive decarbonization briefing generator integrating all analytical modules."""

from __future__ import annotations

from typing import Dict

import pandas as pd

from .calculator import AccountingResult


def build_executive_brief(
    result: AccountingResult,
    an_summary: Dict[str, float],
    contrib_df: pd.DataFrame,
    macc_df: pd.DataFrame,
    cbam_df: pd.DataFrame,
    s3_summary: Dict[str, float],
    pcf: Dict[str, float],
    prov_df: pd.DataFrame,
    pathway_df: pd.DataFrame,
) -> str:
    """Return a concise, audit-ready Markdown executive brief reconciling every module."""
    k = result.kpis
    top2_var = float(contrib_df["方差贡献占比_pct"].iloc[:2].sum())
    c_best = prov_df.iloc[0]
    c_worst = prov_df.iloc[-1]
    cbam_2034 = cbam_df.iloc[-1]
    pw_2035 = pathway_df.iloc[-1]
    viable = macc_df.loc[macc_df["相对碳价经济性"].str.startswith("优于碳价")]
    viable_cut = float(viable["减排潜力_tCO2"].sum())
    viable_net = float(viable["年净成本_万元"].sum())

    return (
        "# 企业双碳核算与脱碳战略一页简报（演示数据）\n\n"
        f"- **Scope 1+2 排放总量**：**{k['total_emissions_tco2']:,.2f} tCO₂**"
        f"（Scope 1: {k['scope1_tco2']:,.2f} / {k['scope1_share_pct']:.2f}%；"
        f"Scope 2: {k['scope2_tco2']:,.2f} / {k['scope2_share_pct']:.2f}%；对账误差 `{k['reconcile_err_tco2']:.2e}`）\n"
        f"- **全口径 Scope 1+2+3**：**{s3_summary['total_scope123_tco2']:,.2f} tCO₂**"
        f"（Scope 3 示例筛查占比 {s3_summary['scope3_share_pct']:.2f}%）\n"
        f"- **产品碳足迹 (PCF)**：**{pcf['pcf_total_tco2_per_t']:.4f} tCO₂/t产品**"
        f"（隐含单位碳成本 **{pcf['implied_carbon_cost_yuan_per_t']:.2f} 元/t**）\n"
        f"- **IPCC Tier 2 不确定性**：均值 {an_summary['mean_tco2']:,.2f} ± **{an_summary['std_tco2']:,.2f} tCO₂**"
        f"（±{an_summary['rel_std_pct']:.2f}%），前两项（{contrib_df.iloc[0]['能源品种']} + {contrib_df.iloc[1]['能源品种']}）"
        f"贡献 **{top2_var:.2f}%** 方差\n"
        f"- **MACC 优先措施**（低于基准碳价）：{len(viable)} 项措施累计减排 **{viable_cut:,.2f} tCO₂/年**，"
        f"年净成本 **{viable_net:+.2f} 万元**\n"
        f"- **EU CBAM 2034 敞口**：基准 {cbam_2034['基准情景_CBAM成本_万元']:.2f} → "
        f"深度减排 **{cbam_2034['深度减排_CBAM成本_万元']:.2f} 万元/年**"
        f"（节省 **{cbam_2034['减排节省CBAM_万元']:.2f} 万元/年**）\n"
        f"- **全国 30 省电力因子区间**：最清洁 {c_best['省份']}（{c_best['电网因子_tCO2_MWh']:.4f}） vs "
        f"最高 {c_worst['省份']}（{c_worst['电网因子_tCO2_MWh']:.4f}），跨省降幅 **{c_best['较最高省份降幅_pct']:.2f}%**\n"
        f"- **SBTi 1.5℃ 2035 目标**：**{pw_2035['SBTi1.5度目标_tCO2']:,.2f} tCO₂**"
        f"（较基准年降幅 **{pw_2035['较基准年降幅_pct']:.1f}%**，相对增长情景缺口 {pw_2035['需减排缺口_tCO2']:,.2f} tCO₂）\n"
    )
