"""Styled 6-sheet Excel report, factor-table CSV, and Markdown export for carbon accounting."""

from __future__ import annotations

import io
from pathlib import Path

import pandas as pd
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

from .calculator import AccountingResult
from .factors import factors_to_dataframe


def _style_sheet(ws) -> None:
    header_fill = PatternFill("solid", fgColor="1E3A5F")
    header_font = Font(color="FFFFFF", bold=True, size=10)
    for col_idx in range(1, ws.max_column + 1):
        cell = ws.cell(row=1, column=col_idx)
        cell.fill = header_fill
        cell.font = header_font
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
    ws.row_dimensions[1].height = 24

    for col_idx in range(1, ws.max_column + 1):
        max_len = 10
        for row_idx in range(1, min(ws.max_row + 1, 100)):
            val = ws.cell(row=row_idx, column=col_idx).value
            if val is not None:
                length = sum(2 if ord(ch) > 127 else 1 for ch in str(val))
                max_len = max(max_len, min(length + 3, 42))
        ws.column_dimensions[get_column_letter(col_idx)].width = max_len
    ws.freeze_panes = "A2"


def build_excel_bytes(
    result: AccountingResult,
    scenario_df: pd.DataFrame,
    price_sens_df: pd.DataFrame,
) -> bytes:
    """Build a styled 6-sheet Excel workbook in memory."""
    kpi_rows = [
        {"指标": "总碳排放量 (tCO₂)", "数值": result.kpis["total_emissions_tco2"]},
        {"指标": "Scope 1 直接排放 (tCO₂)", "数值": result.kpis["scope1_tco2"]},
        {"指标": "Scope 2 外购电热排放 (tCO₂)", "数值": result.kpis["scope2_tco2"]},
        {"指标": "Scope 1 占比 (%)", "数值": result.kpis["scope1_share_pct"]},
        {"指标": "Scope 2 占比 (%)", "数值": result.kpis["scope2_share_pct"]},
        {"指标": "综合能耗 (tce)", "数值": result.kpis["total_energy_tce"]},
        {"指标": "单位能耗碳排放 (tCO₂/tce)", "数值": result.kpis["emission_per_tce"]},
        {"指标": "万元产值碳排强度 (tCO₂/万元)", "数值": result.kpis["carbon_intensity_tco2_per_wan"]},
        {"指标": "万元产值能耗强度 (tce/万元)", "数值": result.kpis["energy_intensity_tce_per_wan"]},
        {"指标": "所选电网排放因子", "数值": f"{result.grid_factor_name} ({result.grid_factor_value:.4f} tCO₂/MWh)"},
        {"指标": "Scope1+2对账误差 (tCO₂)", "数值": result.kpis["reconcile_err_tco2"]},
    ]
    kpi_df = pd.DataFrame(kpi_rows)
    factors_df = factors_to_dataframe()

    buf = io.BytesIO()
    with pd.ExcelWriter(buf, engine="openpyxl") as writer:
        kpi_df.to_excel(writer, sheet_name="核算总览KPI", index=False)
        result.scope_summary_df.to_excel(writer, sheet_name="Scope汇总", index=False)
        result.breakdown_df.to_excel(writer, sheet_name="分项核算明细", index=False)
        scenario_df.to_excel(writer, sheet_name="减排情景对比", index=False)
        price_sens_df.to_excel(writer, sheet_name="碳价成本敏感性", index=False)
        factors_df.to_excel(writer, sheet_name="排放因子来源库", index=False)
        for ws in writer.sheets.values():
            _style_sheet(ws)
    return buf.getvalue()


def export_excel(
    result: AccountingResult,
    scenario_df: pd.DataFrame,
    price_sens_df: pd.DataFrame,
    output_path: str | Path,
) -> Path:
    out = Path(output_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_bytes(build_excel_bytes(result, scenario_df, price_sens_df))
    return out


def export_factors_csv(output_path: str | Path) -> Path:
    out = Path(output_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    factors_to_dataframe().to_csv(out, index=False, encoding="utf-8-sig")
    return out


def build_markdown_report(
    result: AccountingResult,
    scenario_df: pd.DataFrame,
    carbon_price_yuan_per_t: float = 95.0,
) -> str:
    """Generate a concise Markdown carbon accounting audit brief."""
    k = result.kpis
    lines = [
        "# 企业碳排放核算报告（演示数据）",
        "",
        f"- **核算总量**：**{k['total_emissions_tco2']:,.2f} tCO₂**（Scope 1: `{k['scope1_tco2']:,.2f}` / {k['scope1_share_pct']:.2f}%；Scope 2: `{k['scope2_tco2']:,.2f}` / {k['scope2_share_pct']:.2f}%）",
        f"- **综合能耗**：`{k['total_energy_tce']:,.2f} tce`（单位能耗碳排 `{k['emission_per_tce']:.4f} tCO₂/tce`）",
        f"- **万元产值碳排强度**：`{k['carbon_intensity_tco2_per_wan']:.4f} tCO₂/万元`",
        f"- **所选电网排放因子**：{result.grid_factor_name}（`{result.grid_factor_value:.4f} tCO₂/MWh`）",
        f"- **基准碳价成本估算（{carbon_price_yuan_per_t:.0f} 元/tCO₂）**：`{k['total_emissions_tco2'] * carbon_price_yuan_per_t / 10000.0:.2f} 万元/年`",
        "",
        "## 减排情景对比",
        "",
        "| 情景名称 | 总碳排放 (tCO₂) | 较基准减排 (tCO₂) | 减排比例 (%) | 碳成本 (万元) |",
        "| --- | ---: | ---: | ---: | ---: |",
    ]
    for _, r in scenario_df.iterrows():
        lines.append(
            f"| {r['情景名称']} | {r['总碳排放_tCO2']:,.2f} | {r['较基准减排_tCO2']:,.2f} | {r['减排比例_pct']:.2f}% | {r['碳成本_万元']:.2f} |"
        )
    return "\n".join(lines) + "\n"


def build_full_v5_excel_bytes(
    result: AccountingResult,
    scenario_df: pd.DataFrame,
    price_sens_df: pd.DataFrame,
    macc_df: pd.DataFrame,
    cbam_df: pd.DataFrame,
    scope3_df: pd.DataFrame,
    provinces_df: pd.DataFrame,
    pathway_df: pd.DataFrame,
    uncertainty_df: pd.DataFrame,
) -> bytes:
    """Build the complete styled 12-sheet executive Excel workbook (v5.0)."""
    kpi_rows = [
        {"指标": "总碳排放量 (tCO₂)", "数值": result.kpis["total_emissions_tco2"]},
        {"指标": "Scope 1 直接排放 (tCO₂)", "数值": result.kpis["scope1_tco2"]},
        {"指标": "Scope 2 外购电热排放 (tCO₂)", "数值": result.kpis["scope2_tco2"]},
        {"指标": "Scope 1 占比 (%)", "数值": result.kpis["scope1_share_pct"]},
        {"指标": "Scope 2 占比 (%)", "数值": result.kpis["scope2_share_pct"]},
        {"指标": "综合能耗 (tce)", "数值": result.kpis["total_energy_tce"]},
        {"指标": "单位能耗碳排放 (tCO₂/tce)", "数值": result.kpis["emission_per_tce"]},
        {"指标": "万元产值碳排强度 (tCO₂/万元)", "数值": result.kpis["carbon_intensity_tco2_per_wan"]},
        {"指标": "万元产值能耗强度 (tce/万元)", "数值": result.kpis["energy_intensity_tce_per_wan"]},
        {"指标": "所选电网排放因子", "数值": f"{result.grid_factor_name} ({result.grid_factor_value:.4f} tCO₂/MWh)"},
        {"指标": "Scope1+2对账误差 (tCO₂)", "数值": result.kpis["reconcile_err_tco2"]},
    ]
    kpi_df = pd.DataFrame(kpi_rows)
    factors_df = factors_to_dataframe()

    buf = io.BytesIO()
    with pd.ExcelWriter(buf, engine="openpyxl") as writer:
        kpi_df.to_excel(writer, sheet_name="核算总览KPI", index=False)
        result.scope_summary_df.to_excel(writer, sheet_name="Scope汇总", index=False)
        result.breakdown_df.to_excel(writer, sheet_name="分项核算明细", index=False)
        scenario_df.to_excel(writer, sheet_name="减排情景对比", index=False)
        price_sens_df.to_excel(writer, sheet_name="碳价成本敏感性", index=False)
        macc_df.to_excel(writer, sheet_name="MACC边际减排成本", index=False)
        cbam_df.to_excel(writer, sheet_name="CBAM碳关税2026-2034", index=False)
        scope3_df.to_excel(writer, sheet_name="Scope3供应链筛查", index=False)
        provinces_df.to_excel(writer, sheet_name="30省电网因子排名", index=False)
        pathway_df.to_excel(writer, sheet_name="SBTi脱碳路径2025-2035", index=False)
        uncertainty_df.to_excel(writer, sheet_name="不确定性方差贡献", index=False)
        factors_df.to_excel(writer, sheet_name="排放因子来源库", index=False)
        for ws in writer.sheets.values():
            _style_sheet(ws)
    return buf.getvalue()
