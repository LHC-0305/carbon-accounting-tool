"""Streamlit interactive dashboard for enterprise carbon accounting (v6.0 — all 8 tabs wired)."""

from __future__ import annotations

import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from src.analytical import compute_analytical_uncertainty
from src.calculator import (
    compute_carbon_accounting,
    create_demo_enterprise_data,
    load_activity_csv,
)
from src.cbam import compute_cbam_schedule
from src.executive_brief import build_executive_brief
from src.exporter import build_full_v5_excel_bytes
from src.factors import DEFAULT_GRID_FACTOR_KEY, GRID_FACTORS, factors_to_dataframe
from src.macc import build_macc_table
from src.pcf import build_sbti_pathway, compute_product_carbon_footprint
from src.portfolio import compare_30_provinces_grid
from src.scenarios import (
    ScenarioSpec,
    build_default_scenarios,
    compute_carbon_price_sensitivity,
    evaluate_scenarios,
)
from src.scope3 import compute_scope3_screening

st.set_page_config(page_title="企业碳排放核算工具 v6.0", page_icon="🌿", layout="wide")
st.title("🌿 企业碳排放核算与脱碳战略平台 v6.0")
st.caption("数据声明：内置企业能耗、MACC/CBAM/Scope 3 参数为**演示数据/示例估算**；电力/热力/燃料排放因子均为公开权威值（来源与年份见因子库）。")

with st.sidebar:
    st.header("1. 活动数据与核算口径")
    uploaded = st.file_uploader("上传企业能耗 CSV（留空使用演示数据）", type=["csv"])
    grid_options = list(GRID_FACTORS.keys())
    grid_key = st.selectbox(
        "选择电网排放因子 (Scope 2)",
        options=grid_options,
        index=grid_options.index(DEFAULT_GRID_FACTOR_KEY),
        format_func=lambda k: f"{GRID_FACTORS[k].name_zh} ({GRID_FACTORS[k].ef_tco2_per_mwh:.4f})",
    )
    output_val = st.number_input("年产值（万元）", min_value=100.0, value=45000.0, step=1000.0)
    output_tons = st.number_input("年产品产量（吨，用于PCF）", min_value=1.0, value=12000.0, step=500.0)
    carbon_price = st.slider("基准碳价（元/tCO₂）", min_value=20, max_value=300, value=95, step=5)
    export_share = st.slider("对欧出口占比（CBAM）%", 0, 100, 25, 5) / 100.0

    st.header("2. 自定义减排情景参数")
    custom_eff = st.slider("节能技改降幅 (%)", 0, 40, 10, 1) / 100.0
    custom_gp = st.slider("额外绿电替代比例 (%)", 0, 100, 30, 5) / 100.0
    custom_c2g = st.slider("原煤改气比例 (%)", 0, 100, 50, 10) / 100.0

activity_df = load_activity_csv(uploaded) if uploaded is not None else create_demo_enterprise_data()
res = compute_carbon_accounting(activity_df, grid_factor_key=grid_key, output_value_wan_yuan=output_val)
scenarios = build_default_scenarios() + [
    ScenarioSpec("自定义组合情景", f"节能{custom_eff*100:.0f}% + 绿电{custom_gp*100:.0f}% + 煤改气{custom_c2g*100:.0f}%", custom_gp, custom_eff, custom_c2g)
]
sc_df = evaluate_scenarios(activity_df, scenarios=scenarios, grid_factor_key=grid_key, output_value_wan_yuan=output_val, carbon_price_yuan_per_t=carbon_price)
sens_df = compute_carbon_price_sensitivity(sc_df)
macc_df = build_macc_table(res, carbon_price_yuan_per_t=carbon_price)
deep_em = float(sc_df.loc[sc_df["情景名称"] == "综合深度减排", "总碳排放_tCO2"].iloc[0])
cbam_df = compute_cbam_schedule(float(sc_df.loc[0, "总碳排放_tCO2"]), deep_em, export_share=export_share, china_ets_cny_per_t=carbon_price)
s3_df, s3_sum = compute_scope3_screening(res.kpis["scope1_tco2"], res.kpis["scope2_tco2"])
pcf = compute_product_carbon_footprint(s3_sum["scope1_tco2"], s3_sum["scope2_tco2"], s3_sum["scope3_tco2"], output_tons, carbon_price)
elec_mwh = float(res.breakdown_df.loc[res.breakdown_df["能源代码"] == "electricity", "活动数据"].sum()) or 14500.0
prov_df = compare_30_provinces_grid(elec_mwh, carbon_price)
pw_df = build_sbti_pathway(res.kpis["total_emissions_tco2"])
an_sum, contrib_df = compute_analytical_uncertainty(res.breakdown_df)

k = res.kpis
c1, c2, c3, c4 = st.columns(4)
c1.metric("Scope 1+2 总排放", f"{k['total_emissions_tco2']:,.1f} tCO₂")
c2.metric("全口径 Scope 1+2+3", f"{s3_sum['total_scope123_tco2']:,.1f} tCO₂")
c3.metric("产品碳足迹 (PCF)", f"{pcf['pcf_total_tco2_per_t']:.3f} tCO₂/t", f"{pcf['implied_carbon_cost_yuan_per_t']:.1f} 元/t")
c4.metric("IPCC Tier 2 不确定性", f"±{an_sum['std_tco2']:,.1f} tCO₂", f"±{an_sum['rel_std_pct']:.2f}%")

t1, t2, t3, t4, t5, t6, t7, t8 = st.tabs([
    "排放结构", "减排情景", "碳价敏感性", "MACC 曲线", "CBAM 碳关税", "30省对比 & SBTi", "不确定性方差", "简报与导出"
])

with t1:
    cl, cr = st.columns(2)
    cl.plotly_chart(px.bar(res.breakdown_df, x="能源品种", y="碳排放量_tCO2", color="排放范围", title="分能源品种碳排放 (tCO₂)", text_auto=".0f"), use_container_width=True)
    cr.plotly_chart(px.pie(res.breakdown_df, names="能源品种", values="碳排放量_tCO2", hole=0.42, title="碳排放占比"), use_container_width=True)
    st.dataframe(res.breakdown_df, use_container_width=True, hide_index=True)

with t2:
    st.plotly_chart(px.bar(sc_df, x="情景名称", y=["Scope1_tCO2", "Scope2_tCO2"], barmode="stack", title="减排情景 Scope 1/2 对比"), use_container_width=True)
    st.dataframe(sc_df, use_container_width=True, hide_index=True)

with t3:
    fig_s = go.Figure()
    for col in sens_df.columns[1:]:
        fig_s.add_trace(go.Scatter(x=sens_df["碳价_元tCO2"], y=sens_df[col], mode="lines+markers", name=col))
    fig_s.update_layout(title="不同碳价下各情景年履约成本 (万元/年)", xaxis_title="碳价 (元/tCO₂)", yaxis_title="年碳成本 (万元/年)")
    st.plotly_chart(fig_s, use_container_width=True)
    st.dataframe(sens_df, use_container_width=True, hide_index=True)

with t4:
    st.plotly_chart(px.bar(macc_df, x="减排措施", y="边际减排成本_元tCO2", color="相对碳价经济性", title="边际减排成本曲线 MACC（示例工程估算）"), use_container_width=True)
    st.dataframe(macc_df, use_container_width=True, hide_index=True)

with t5:
    st.plotly_chart(px.bar(cbam_df, x="年份", y=["基准情景_CBAM成本_万元", "深度减排_CBAM成本_万元"], barmode="group", title="EU CBAM 2026–2034 碳关税敞口"), use_container_width=True)
    st.dataframe(cbam_df, use_container_width=True, hide_index=True)

with t6:
    st.plotly_chart(px.bar(prov_df, x="省份", y="电网因子_tCO2_MWh", title="全国 30 省电力排放因子排名 (生态环境部 2023)"), use_container_width=True)
    st.plotly_chart(px.line(pw_df, x="年份", y=["基准增长情景_tCO2", "SBTi1.5度目标_tCO2"], markers=True, title="2025–2035 SBTi 1.5℃ 脱碳路径"), use_container_width=True)

with t7:
    st.plotly_chart(px.bar(contrib_df, x="能源品种", y="方差贡献占比_pct", title="IPCC Tier 2 总排放不确定性方差贡献 (%)"), use_container_width=True)
    st.dataframe(contrib_df, use_container_width=True, hide_index=True)

with t8:
    brief_md = build_executive_brief(res, an_sum, contrib_df, macc_df, cbam_df, s3_sum, pcf, prov_df, pw_df)
    xls_bytes = build_full_v5_excel_bytes(res, sc_df, sens_df, macc_df, cbam_df, s3_df, prov_df, pw_df, contrib_df)
    d1, d2, d3 = st.columns(3)
    d1.download_button("下载 12 工作表高管版 Excel", data=xls_bytes, file_name="carbon_accounting_v6_full.xlsx", mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
    d2.download_button("下载一页高管简报 (Markdown)", data=brief_md.encode("utf-8"), file_name="executive_brief.md", mime="text/markdown")
    d3.download_button("下载排放因子来源库 (CSV)", data=factors_to_dataframe().to_csv(index=False).encode("utf-8-sig"), file_name="emission_factors_registry.csv", mime="text/csv")
    st.markdown(brief_md)
