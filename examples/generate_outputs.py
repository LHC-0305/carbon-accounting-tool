"""Generate verified demo CSV, factor registry CSV, 6-sheet Excel, Markdown report, and 5 Chinese PNG charts."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from matplotlib import font_manager

from src.calculator import compute_carbon_accounting, create_demo_enterprise_data
from src.exporter import build_markdown_report, export_excel, export_factors_csv
from src.factors import GRID_FACTORS
from src.scenarios import compute_carbon_price_sensitivity, evaluate_scenarios

FONT_PATH = "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc"
FP = font_manager.FontProperties(fname=FONT_PATH)
plt.rcParams["axes.unicode_minus"] = False


def main() -> None:
    out_dir = ROOT / "examples" / "outputs"
    img_dir = ROOT / "docs" / "images"
    out_dir.mkdir(parents=True, exist_ok=True)
    img_dir.mkdir(parents=True, exist_ok=True)

    df = create_demo_enterprise_data()
    df.to_csv(ROOT / "examples" / "demo_enterprise_energy.csv", index=False, encoding="utf-8-sig")

    res = compute_carbon_accounting(df, grid_factor_key="national_2023", output_value_wan_yuan=45000.0)
    sc = evaluate_scenarios(df, grid_factor_key="national_2023", output_value_wan_yuan=45000.0, carbon_price_yuan_per_t=95.0)
    sens = compute_carbon_price_sensitivity(sc)

    export_excel(res, sc, sens, out_dir / "carbon_accounting_report.xlsx")
    export_factors_csv(out_dir / "emission_factors_registry.csv")
    (out_dir / "carbon_report.md").write_text(build_markdown_report(res, sc, 95.0), encoding="utf-8")

    # 1. Emissions structure by energy source
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11.5, 5.2), dpi=160)
    fig.patch.set_facecolor("#FFFFFF")
    bdf = res.breakdown_df.copy()
    colors_bar = ["#1E3A5F" if s.startswith("Scope 1") else "#2563EB" for s in bdf["排放范围"]]
    y_pos = np.arange(len(bdf))
    ax1.set_facecolor("#F8FAFC")
    bars = ax1.barh(y_pos, bdf["碳排放量_tCO2"], color=colors_bar, height=0.62)
    ax1.set_yticks(y_pos)
    ax1.set_yticklabels(bdf["能源品种"], fontproperties=FP, fontsize=9.5)
    ax1.invert_yaxis()
    ax1.set_xlabel("碳排放量 (tCO2)", fontproperties=FP, fontsize=10.5)
    ax1.set_title("分能源品种碳排放量 (Scope 1/2)", fontproperties=FP, fontsize=12.5, fontweight="bold", pad=10)
    ax1.grid(True, axis="x", linestyle="--", alpha=0.45, color="#CBD5E1")
    ax1.spines["top"].set_visible(False)
    ax1.spines["right"].set_visible(False)
    for bar, v in zip(bars, bdf["碳排放量_tCO2"]):
        ax1.text(v + max(bdf["碳排放量_tCO2"]) * 0.015, bar.get_y() + bar.get_height() / 2, f"{v:,.0f}", va="center", fontsize=8.5, fontproperties=FP)
    ax1.set_xlim(0, max(bdf["碳排放量_tCO2"]) * 1.18)

    # Pie of positive emitters
    pos = bdf.loc[bdf["碳排放量_tCO2"] > 0]
    pie_colors = ["#2563EB", "#1E3A5F", "#0EA5E9", "#F59E0B", "#10B981", "#8B5CF6"][: len(pos)]
    wedges, _ = ax2.pie(
        pos["碳排放量_tCO2"],
        startangle=140,
        colors=pie_colors,
        wedgeprops={"width": 0.45, "edgecolor": "#FFFFFF", "linewidth": 1.4},
    )
    leg_labels = [f"{n}: {pct:.1f}%" for n, pct in zip(pos["能源品种"], pos["碳排占比_pct"])]
    ax2.legend(wedges, leg_labels, prop=FP, loc="center left", bbox_to_anchor=(0.94, 0.5), frameon=False, fontsize=8.8)
    ax2.set_title(f"总排放结构占比 ({res.kpis['total_emissions_tco2']:,.1f} tCO2)", fontproperties=FP, fontsize=12.5, fontweight="bold", pad=10)
    plt.tight_layout()
    plt.savefig(img_dir / "emission_structure_breakdown.png", dpi=160, bbox_inches="tight")
    plt.close(fig)

    # 2. Scope 1 vs Scope 2 stacked scenario comparison
    fig, ax = plt.subplots(figsize=(10.5, 5.5), dpi=160)
    fig.patch.set_facecolor("#FFFFFF")
    ax.set_facecolor("#F8FAFC")
    x = np.arange(len(sc))
    s1 = sc["Scope1_tCO2"].to_numpy()
    s2 = sc["Scope2_tCO2"].to_numpy()
    ax.bar(x, s1, width=0.58, color="#1E3A5F", label="Scope 1 直接排放")
    ax.bar(x, s2, width=0.58, bottom=s1, color="#0EA5E9", label="Scope 2 外购电热排放")
    for i, (v1, v2, pct) in enumerate(zip(s1, s2, sc["减排比例_pct"])):
        tot = v1 + v2
        lbl = f"{tot:,.0f}\n(-{pct:.1f}%)" if i > 0 else f"{tot:,.0f}\n(基准)"
        ax.text(i, tot + max(s1 + s2) * 0.02, lbl, ha="center", va="bottom", fontsize=8.8, fontproperties=FP)
    ax.set_xticks(x)
    ax.set_xticklabels(sc["情景名称"], fontproperties=FP, fontsize=9.8)
    ax.set_ylabel("年碳排放量 (tCO2)", fontproperties=FP, fontsize=10.5)
    ax.set_ylim(0, max(s1 + s2) * 1.18)
    ax.set_title("5 大减排情景 Scope 1 / Scope 2 排放量对比（演示数据）", fontproperties=FP, fontsize=13.5, fontweight="bold", pad=12)
    ax.grid(True, axis="y", linestyle="--", alpha=0.45, color="#CBD5E1")
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.legend(prop=FP, frameon=True, facecolor="#FFFFFF", edgecolor="#E2E8F0", loc="upper right")
    plt.tight_layout()
    plt.savefig(img_dir / "decarbonization_scenarios.png", dpi=160, bbox_inches="tight")
    plt.close(fig)

    # 3. Carbon price sensitivity lines
    fig, ax = plt.subplots(figsize=(10, 5.5), dpi=160)
    fig.patch.set_facecolor("#FFFFFF")
    ax.set_facecolor("#F8FAFC")
    p_cols = list(sens.columns[1:])
    palette = ["#DC2626", "#F59E0B", "#2563EB", "#7C3AED", "#059669"]
    markers = ["o", "s", "^", "D", "v"]
    for col, c, m in zip(p_cols, palette, markers):
        ax.plot(sens["碳价_元tCO2"], sens[col], color=c, marker=m, linewidth=2.2, markersize=6.5, label=col)
    ax.set_xlabel("碳价 (元/tCO2)", fontproperties=FP, fontsize=10.5)
    ax.set_ylabel("年碳履约成本 (万元/年)", fontproperties=FP, fontsize=10.5)
    ax.set_title("不同碳价水平下各减排情景年履约成本敏感性（演示数据）", fontproperties=FP, fontsize=13.5, fontweight="bold", pad=12)
    ax.grid(True, linestyle="--", alpha=0.45, color="#CBD5E1")
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.legend(prop=FP, frameon=True, facecolor="#FFFFFF", edgecolor="#E2E8F0", loc="upper left", fontsize=9.2)
    plt.tight_layout()
    plt.savefig(img_dir / "carbon_price_sensitivity.png", dpi=160, bbox_inches="tight")
    plt.close(fig)

    # 4. Official regional & national grid emission factors (2022/2023)
    region_keys = [
        "region_huabei_2023", "region_xibei_2023", "region_huadong_2023",
        "region_dongbei_2023", "region_huazhong_2023", "national_2023",
        "national_2023", "region_nanfang_2023", "region_xinan_2023",
    ]
    r_names = [GRID_FACTORS[k].name_zh for k in region_keys]
    r_vals = [GRID_FACTORS[k].ef_tco2_per_mwh for k in region_keys]
    r_colors = ["#059669" if "2023" in k else ("#2563EB" if "national" in k else "#64748B") for k in region_keys]
    fig, ax = plt.subplots(figsize=(10, 5.2), dpi=160)
    fig.patch.set_facecolor("#FFFFFF")
    ax.set_facecolor("#F8FAFC")
    y_pos = np.arange(len(r_names))
    bars = ax.barh(y_pos, r_vals, color=r_colors, height=0.62)
    ax.set_yticks(y_pos)
    ax.set_yticklabels(r_names, fontproperties=FP, fontsize=9.5)
    ax.invert_yaxis()
    for bar, v in zip(bars, r_vals):
        ax.text(v + 0.012, bar.get_y() + bar.get_height() / 2, f"{v:.4f}", va="center", fontsize=9.0, fontproperties=FP)
    ax.set_xlim(0, 0.80)
    ax.set_xlabel("电力平均二氧化碳排放因子 (tCO2/MWh == kgCO2/kWh)", fontproperties=FP, fontsize=10.5)
    ax.set_title("全国及 7 大区域电网排放因子对比（来源：生态环境部公告 2025 年第 47 号（2023 年因子））", fontproperties=FP, fontsize=12.8, fontweight="bold", pad=12)
    ax.grid(True, axis="x", linestyle="--", alpha=0.45, color="#CBD5E1")
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    plt.tight_layout()
    plt.savefig(img_dir / "official_grid_factors.png", dpi=160, bbox_inches="tight")
    plt.close(fig)

    # 5. Energy share (tce) vs Emission share (tCO2) comparison
    fig, ax = plt.subplots(figsize=(10, 5.2), dpi=160)
    fig.patch.set_facecolor("#FFFFFF")
    ax.set_facecolor("#F8FAFC")
    x = np.arange(len(bdf))
    w = 0.36
    ax.bar(x - w / 2, bdf["能耗占比_pct"], width=w, color="#0EA5E9", label="能耗占比 (% tce)")
    ax.bar(x + w / 2, bdf["碳排占比_pct"], width=w, color="#DC2626", label="碳排占比 (% tCO2)")
    ax.set_xticks(x)
    ax.set_xticklabels(bdf["能源品种"], fontproperties=FP, fontsize=8.8, rotation=15, ha="right")
    ax.set_ylabel("占比 (%)", fontproperties=FP, fontsize=10.5)
    ax.set_title("各能源品种「能耗占比 vs 碳排占比」错配分析（演示数据）", fontproperties=FP, fontsize=13.0, fontweight="bold", pad=12)
    ax.grid(True, axis="y", linestyle="--", alpha=0.45, color="#CBD5E1")
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.legend(prop=FP, frameon=True, facecolor="#FFFFFF", edgecolor="#E2E8F0", loc="upper right")
    plt.tight_layout()
    plt.savefig(img_dir / "energy_vs_emission_share.png", dpi=160, bbox_inches="tight")
    plt.close(fig)

    print("=== VERIFIED OUTPUT SUMMARY ===")
    for kk, vv in res.kpis.items():
        print(f"  {kk}: {vv}")
    print("\n--- BREAKDOWN ---")
    print(res.breakdown_df[["能源品种", "排放范围", "活动数据", "单位", "排放因子", "碳排放量_tCO2", "碳排占比_pct", "折标煤_tce", "能耗占比_pct"]].to_string(index=False))
    print("\n--- SCENARIOS (carbon price = 95 元/tCO2) ---")
    print(sc[["情景名称", "Scope1_tCO2", "Scope2_tCO2", "总碳排放_tCO2", "较基准减排_tCO2", "减排比例_pct", "碳成本_万元", "节省碳成本_万元"]].to_string(index=False))
    print("\n--- CARBON PRICE SENSITIVITY (万元/年) ---")
    print(sens.to_string(index=False))


if __name__ == "__main__":
    main()
