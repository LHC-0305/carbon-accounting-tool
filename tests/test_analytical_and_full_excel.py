"""Unit tests for analytical vs Monte Carlo uncertainty parity and full 12-sheet Excel workbook."""

from __future__ import annotations

import io
import unittest

import openpyxl

from src.analytical import compute_analytical_uncertainty
from src.calculator import compute_carbon_accounting, create_demo_enterprise_data
from src.cbam import compute_cbam_schedule
from src.exporter import build_full_v5_excel_bytes
from src.macc import build_macc_table
from src.native_carbon import run_carbon_monte_carlo
from src.pcf import build_sbti_pathway
from src.portfolio import compare_30_provinces_grid
from src.scenarios import compute_carbon_price_sensitivity, evaluate_scenarios
from src.scope3 import compute_scope3_screening


class TestAnalyticalAndFullExcel(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.df = create_demo_enterprise_data()
        cls.res = compute_carbon_accounting(cls.df, grid_factor_key="national_2023")

    def test_analytical_matches_monte_carlo(self) -> None:
        an_sum, contrib = compute_analytical_uncertainty(self.res.breakdown_df)
        mc = run_carbon_monte_carlo(self.res.breakdown_df, n_sims=200_000)
        self.assertAlmostEqual(float(contrib["方差贡献占比_pct"].sum()), 100.0, delta=0.1)
        self.assertAlmostEqual(an_sum["mean_tco2"], mc["em_mean_tco2"], delta=an_sum["mean_tco2"] * 0.005)
        self.assertAlmostEqual(an_sum["std_tco2"], mc["em_std_tco2"], delta=an_sum["std_tco2"] * 0.03)

    def test_full_excel_has_all_12_sheets(self) -> None:
        sc = evaluate_scenarios(self.df, grid_factor_key="national_2023")
        sens = compute_carbon_price_sensitivity(sc)
        macc = build_macc_table(self.res, 95.0)
        cbam = compute_cbam_schedule(
            float(sc.loc[0, "总碳排放_tCO2"]),
            float(sc.loc[sc["情景名称"] == "综合深度减排", "总碳排放_tCO2"].iloc[0]),
        )
        s3_df, _ = compute_scope3_screening(self.res.kpis["scope1_tco2"], self.res.kpis["scope2_tco2"])
        prov = compare_30_provinces_grid(14500.0, 95.0)
        pw = build_sbti_pathway(self.res.kpis["total_emissions_tco2"])
        _, contrib = compute_analytical_uncertainty(self.res.breakdown_df)

        xls = build_full_v5_excel_bytes(self.res, sc, sens, macc, cbam, s3_df, prov, pw, contrib)
        wb = openpyxl.load_workbook(io.BytesIO(xls))
        self.assertEqual(len(wb.sheetnames), 12)
        for name in ("核算总览KPI", "MACC边际减排成本", "CBAM碳关税2026-2034", "30省电网因子排名", "SBTi脱碳路径2025-2035", "不确定性方差贡献"):
            self.assertIn(name, wb.sheetnames)


if __name__ == "__main__":
    unittest.main()
