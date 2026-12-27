"""Command-line interface for enterprise carbon accounting tool (v6.0)."""

from __future__ import annotations

import argparse
from pathlib import Path

from src.analytical import compute_analytical_uncertainty
from src.calculator import (
    compute_carbon_accounting,
    create_demo_enterprise_data,
    load_activity_csv,
)
from src.cbam import compute_cbam_schedule
from src.executive_brief import build_executive_brief
from src.exporter import build_full_v5_excel_bytes, export_excel, export_factors_csv
from src.factors import DEFAULT_GRID_FACTOR_KEY
from src.macc import build_macc_table
from src.pcf import build_sbti_pathway, compute_product_carbon_footprint
from src.portfolio import compare_30_provinces_grid
from src.scenarios import compute_carbon_price_sensitivity, evaluate_scenarios
from src.scope3 import compute_scope3_screening


def main() -> None:
    parser = argparse.ArgumentParser(description="企业碳排放核算工具 CLI v6.0（支持全模块一键运行与 12 表 Excel 导出）")
    parser.add_argument("--csv", type=str, default=None, help="输入能耗活动数据CSV；留空使用演示数据。")
    parser.add_argument("--grid", type=str, default=DEFAULT_GRID_FACTOR_KEY, help="电网排放因子代码（默认 national_2023）。")
    parser.add_argument("--output-value", type=float, default=45000.0, help="企业年产值（万元）。")
    parser.add_argument("--output-tons", type=float, default=12000.0, help="年产品产量（吨，用于PCF）。")
    parser.add_argument("--carbon-price", type=float, default=95.0, help="基准碳价（元/tCO₂）。")
    parser.add_argument("--excel", type=str, default=None, help="导出 Excel 报告路径（配合 --all 导出 12 工作表）。")
    parser.add_argument("--factors-csv", type=str, default=None, help="可选：导出完整排放因子来源表 CSV 路径。")
    parser.add_argument("--all", action="store_true", help="运行 v6.0 全模块并输出一页高管简报。")
    args = parser.parse_args()

    df = load_activity_csv(args.csv) if args.csv else create_demo_enterprise_data()
    res = compute_carbon_accounting(df, grid_factor_key=args.grid, output_value_wan_yuan=args.output_value)
    sc = evaluate_scenarios(df, grid_factor_key=args.grid, output_value_wan_yuan=args.output_value, carbon_price_yuan_per_t=args.carbon_price)
    sens = compute_carbon_price_sensitivity(sc)

    if args.all:
        an_sum, contrib = compute_analytical_uncertainty(res.breakdown_df)
        macc = build_macc_table(res, args.carbon_price)
        deep_em = float(sc.loc[sc["情景名称"] == "综合深度减排", "总碳排放_tCO2"].iloc[0])
        cbam = compute_cbam_schedule(float(sc.loc[0, "总碳排放_tCO2"]), deep_em, china_ets_cny_per_t=args.carbon_price)
        s3_df, s3_sum = compute_scope3_screening(res.kpis["scope1_tco2"], res.kpis["scope2_tco2"])
        pcf = compute_product_carbon_footprint(s3_sum["scope1_tco2"], s3_sum["scope2_tco2"], s3_sum["scope3_tco2"], args.output_tons, args.carbon_price)
        elec_mwh = float(res.breakdown_df.loc[res.breakdown_df["能源代码"] == "electricity", "活动数据"].sum()) or 14500.0
        prov = compare_30_provinces_grid(elec_mwh, args.carbon_price)
        pw = build_sbti_pathway(res.kpis["total_emissions_tco2"])
        print(build_executive_brief(res, an_sum, contrib, macc, cbam, s3_sum, pcf, prov, pw))
        if args.excel:
            out_p = Path(args.excel)
            out_p.parent.mkdir(parents=True, exist_ok=True)
            out_p.write_bytes(build_full_v5_excel_bytes(res, sc, sens, macc, cbam, s3_df, prov, pw, contrib))
            print(f"已导出 12 工作表高管版 Excel: {out_p}")
    else:
        k = res.kpis
        print(f"总碳排放量: {k['total_emissions_tco2']:,.4f} tCO₂ | Scope 1: {k['scope1_tco2']:,.4f} | Scope 2: {k['scope2_tco2']:,.4f}")
        print(f"对账误差: {k['reconcile_err_tco2']:.2e} tCO₂")
        if args.excel:
            export_excel(res, sc, sens, args.excel)
            print(f"已导出 6 工作表 Excel: {args.excel}")

    if args.factors_csv:
        export_factors_csv(args.factors_csv)
        print(f"已导出排放因子来源表: {args.factors_csv}")


if __name__ == "__main__":
    main()
