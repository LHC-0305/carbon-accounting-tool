"""Unit tests for enterprise carbon accounting tool (项目7)."""

from __future__ import annotations

import unittest

import pandas as pd

from src.calculator import compute_carbon_accounting, create_demo_enterprise_data
from src.exporter import build_excel_bytes, build_markdown_report
from src.factors import FUEL_FACTORS, GRID_FACTORS, factors_to_dataframe
from src.scenarios import (
    compute_carbon_price_sensitivity,
    evaluate_scenarios,
)


class TestCarbonAccounting(unittest.TestCase):
    def test_hand_checkable_fuel_factors(self) -> None:
        # 原煤: 20.908 * 0.02637 * 0.94 * 44 / 12 ≈ 1.9003 tCO2/t
        self.assertAlmostEqual(FUEL_FACTORS["raw_coal"].ef_tco2_per_unit, 1.9003, places=3)
        # 天然气: 389.31 * 0.01530 * 0.99 * 44 / 12 ≈ 21.622 tCO2/万m³
        self.assertAlmostEqual(FUEL_FACTORS["natural_gas"].ef_tco2_per_unit, 21.622, places=2)
        # 柴油: 42.652 * 0.02020 * 0.98 * 44 / 12 ≈ 3.0959 tCO2/t
        self.assertAlmostEqual(FUEL_FACTORS["diesel"].ef_tco2_per_unit, 3.0959, places=3)

    def test_grid_factor_registry_sources_and_count(self) -> None:
        self.assertEqual(GRID_FACTORS["national_2023"].ef_tco2_per_mwh, 0.5306)
        self.assertEqual(GRID_FACTORS["national_2022"].ef_tco2_per_mwh, 0.5366)
        self.assertEqual(GRID_FACTORS["region_huabei_2022"].ef_tco2_per_mwh, 0.6776)
        fdf = factors_to_dataframe()
        self.assertGreaterEqual(len(fdf), 45)
        self.assertTrue((fdf["来源"].astype(str).str.len() > 3).all())
        self.assertTrue((fdf["年份"] >= 2011).all())

    def test_scope_reconciliation_exact(self) -> None:
        df = create_demo_enterprise_data()
        res = compute_carbon_accounting(df, grid_factor_key="national_2023", output_value_wan_yuan=45000.0)
        self.assertLess(res.kpis["reconcile_err_tco2"], 1e-9)
        self.assertAlmostEqual(res.kpis["scope1_share_pct"] + res.kpis["scope2_share_pct"], 100.0, places=1)
        self.assertAlmostEqual(float(res.breakdown_df["碳排占比_pct"].sum()), 100.0, delta=0.1)

    def test_green_electricity_zero_market_emissions(self) -> None:
        df = pd.DataFrame([
            {"energy_key": "electricity", "amount": 1000.0, "notes": ""},
            {"energy_key": "green_electricity", "amount": 1000.0, "notes": ""},
        ])
        res = compute_carbon_accounting(df, grid_factor_key="national_2023")
        # Only regular grid power emits: 1000 * 0.5306 = 530.6 tCO2
        self.assertAlmostEqual(res.kpis["total_emissions_tco2"], 530.6, places=4)
        self.assertAlmostEqual(res.kpis["total_energy_tce"], 2000.0 * 0.1229, places=2)

    def test_scenarios_and_carbon_price_sensitivity(self) -> None:
        df = create_demo_enterprise_data()
        sc = evaluate_scenarios(df, grid_factor_key="national_2023", carbon_price_yuan_per_t=95.0)
        self.assertEqual(len(sc), 5)
        bau = float(sc.loc[0, "总碳排放_tCO2"])
        deep = float(sc.loc[sc["情景名称"] == "综合深度减排", "总碳排放_tCO2"].iloc[0])
        self.assertLess(deep, bau)
        # Coal to gas must emit strictly less than coal on equal GJ basis
        c2g = float(sc.loc[sc["情景名称"] == "煤改气 (100%)", "总碳排放_tCO2"].iloc[0])
        self.assertLess(c2g, bau)

        sens = compute_carbon_price_sensitivity(sc, [60.0, 120.0, 240.0])
        # Linear scaling with carbon price
        self.assertAlmostEqual(
            float(sens.loc[1, "基准情景 (BAU)"]),
            2.0 * float(sens.loc[0, "基准情景 (BAU)"]),
            delta=0.05,
        )

    def test_excel_and_markdown_export(self) -> None:
        df = create_demo_enterprise_data()
        res = compute_carbon_accounting(df, grid_factor_key="national_2023")
        sc = evaluate_scenarios(df, grid_factor_key="national_2023")
        sens = compute_carbon_price_sensitivity(sc)
        xls = build_excel_bytes(res, sc, sens)
        self.assertGreater(len(xls), 5000)
        md = build_markdown_report(res, sc)
        self.assertIn("Scope 1", md)
        self.assertIn("减排情景对比", md)


if __name__ == "__main__":
    unittest.main()
