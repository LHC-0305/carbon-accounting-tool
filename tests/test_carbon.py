"""Unit tests for enterprise carbon accounting tool."""

from __future__ import annotations

import io
import subprocess
import sys
import unittest
from pathlib import Path

import openpyxl
import pandas as pd

from src.calculator import compute_carbon_accounting, create_demo_enterprise_data
from src.exporter import build_excel_bytes, build_markdown_report
from src.factors import (
    FUEL_FACTORS,
    GRID_FACTORS,
    GRID_FACTORS_2022_HISTORICAL,
    combine_cfp_with_transmission,
    factors_to_dataframe,
)
from src.scenarios import (
    compute_carbon_price_sensitivity,
    evaluate_scenarios,
)


class TestCarbonAccounting(unittest.TestCase):
    def test_hand_checkable_fuel_factors(self) -> None:
        # 2025版指南燃料基准：一般烟煤(电力热力) 19.570*0.0267*0.99*44/12 ≈ 1.8967；天然气氧化率100%
        self.assertAlmostEqual(FUEL_FACTORS["bituminous_coal"].ef_tco2_per_unit, 1.8967, places=3)
        self.assertNotIn("raw_coal", FUEL_FACTORS)  # 无统一原煤已核值，原演示raw_coal已移入历史对照
        self.assertAlmostEqual(FUEL_FACTORS["natural_gas"].ef_tco2_per_unit, 21.8403, places=4)
        # 柴油: 42.652 * 0.02020 * 0.98 * 44 / 12 ≈ 3.0959 tCO2/t
        self.assertAlmostEqual(FUEL_FACTORS["diesel"].ef_tco2_per_unit, 3.1591, places=4)
        self.assertAlmostEqual(FUEL_FACTORS["fuel_oil"].ef_tco2_per_unit, 3.2505, places=4)
        self.assertAlmostEqual(FUEL_FACTORS["crude_oil"].ef_tco2_per_unit, 3.0665, places=4)
        self.assertAlmostEqual(FUEL_FACTORS["lpg"].ef_tco2_per_unit, 3.1646, places=4)


    def test_data_sources_offline_verify(self) -> None:
        root = Path(__file__).resolve().parents[1]
        proc = subprocess.run(
            [sys.executable, str(root / "scripts" / "verify_data_sources.py"), "--check"],
            cwd=root, capture_output=True, text=True, check=False,
        )
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)

    def test_monte_carlo_seed_reproducibility(self) -> None:
        from src.native_carbon import run_carbon_monte_carlo

        df = create_demo_enterprise_data()
        res = compute_carbon_accounting(df, grid_factor_key="national_2023")
        mc_a = run_carbon_monte_carlo(res.breakdown_df, n_sims=2000, seed=20261225)
        mc_b = run_carbon_monte_carlo(res.breakdown_df, n_sims=2000, seed=20261225)
        mc_c = run_carbon_monte_carlo(res.breakdown_df, n_sims=2000, seed=42)
        self.assertEqual(mc_a["em_mean_tco2"], mc_b["em_mean_tco2"])
        self.assertNotEqual(mc_a["em_mean_tco2"], mc_c["em_mean_tco2"])

    def test_excel_sheet_counts_reconcile(self) -> None:
        from src.analytical import compute_analytical_uncertainty
        from src.cbam import compute_cbam_schedule
        from src.exporter import build_full_excel_bytes
        from src.macc import build_macc_table
        from src.pcf import build_sbti_pathway
        from src.portfolio import compare_30_provinces_grid
        from src.scope3 import compute_scope3_screening

        df = create_demo_enterprise_data()
        res = compute_carbon_accounting(df, grid_factor_key="national_2023")
        sc = evaluate_scenarios(df, grid_factor_key="national_2023")
        sens = compute_carbon_price_sensitivity(sc)
        wb_basic = openpyxl.load_workbook(io.BytesIO(build_excel_bytes(res, sc, sens)))
        self.assertEqual(len(wb_basic.sheetnames), 6)

        macc = build_macc_table(res, 95.0)
        cbam = compute_cbam_schedule(
            float(sc.loc[0, "总碳排放_tCO2"]),
            float(sc.loc[sc["情景名称"] == "综合深度减排", "总碳排放_tCO2"].iloc[0]),
        )
        s3_df, _ = compute_scope3_screening(res.kpis["scope1_tco2"], res.kpis["scope2_tco2"])
        prov = compare_30_provinces_grid(14500.0, 95.0)
        pw = build_sbti_pathway(res.kpis["total_emissions_tco2"])
        _, contrib = compute_analytical_uncertainty(res.breakdown_df)
        wb_full = openpyxl.load_workbook(
            io.BytesIO(build_full_excel_bytes(res, sc, sens, macc, cbam, s3_df, prov, pw, contrib))
        )
        self.assertEqual(len(wb_full.sheetnames), 12)

    def test_grid_factor_registry_sources_and_count(self) -> None:
        self.assertEqual(GRID_FACTORS["national_2023"].ef_tco2_per_mwh, 0.5306)
        self.assertNotIn("national_2022", GRID_FACTORS)
        self.assertEqual(GRID_FACTORS_2022_HISTORICAL["national_2022"].ef_tco2_per_mwh, 0.5366)
        self.assertEqual(GRID_FACTORS["region_huabei_2023"].ef_tco2_per_mwh, 0.6361)
        self.assertEqual(GRID_FACTORS["prov_yunnan_2023"].ef_tco2_per_mwh, 0.1333)
        self.assertNotIn("prov_yunnan_2022", GRID_FACTORS)  # 2022省级表仅入历史字典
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

    def test_tnd_cfp_anti_double_count_guards(self) -> None:
        self.assertAlmostEqual(combine_cfp_with_transmission("cfp_solar_pv_2024", "incl_loss"), 0.0847, places=8)
        self.assertAlmostEqual(combine_cfp_with_transmission("cfp_coal_2024", "excl_loss"), 0.9286, places=8)
        self.assertAlmostEqual(combine_cfp_with_transmission("cfp_solar_pv_2024", "none"), 0.052, places=8)
        for mode in ("incl_loss", "excl_loss"):
            with self.assertRaises(ValueError):
                combine_cfp_with_transmission("cfp_national_2024", mode)
        with self.assertRaises(ValueError):
            combine_cfp_with_transmission("national_2023", "incl_loss")
        with self.assertRaises(ValueError):
            combine_cfp_with_transmission("cfp_solar_pv_2024", "double")


if __name__ == "__main__":
    unittest.main()

class TestPriceScenarios(unittest.TestCase):
    def test_official_scenarios_and_88_59_derivation_flag(self):
        from src.price_scenarios import OFFICIAL_PRICE_SCENARIOS, get_price_scenario, list_official_scenarios
        self.assertTrue(len(list_official_scenarios()) >= 17)
        self.assertEqual(get_price_scenario("cea_vwap_2025")["value"], 62.36)
        self.assertEqual(OFFICIAL_PRICE_SCENARIOS["ccer_listed_2026_12_25"]["derived"], "")
        with self.assertRaises(KeyError):
            get_price_scenario("nonexistent_key")

    def test_ccer_cap_and_price_source_priority(self):
        from src.price_scenarios import ccer_offset_cost_yuan
        c_explicit = ccer_offset_cost_yuan(10000.0, 500.0, 71.25)
        self.assertAlmostEqual(c_explicit["offset_cost_yuan"], 500.0 * 71.25)
        self.assertEqual(c_explicit["price_source"], "explicit_argument")
        c_scen = ccer_offset_cost_yuan(10000.0, 500.0, None, scenario_key="cea_vwap_2025")
        self.assertAlmostEqual(c_scen["unit_price_yuan_per_t"], 62.36)
        with self.assertRaises(ValueError):
            ccer_offset_cost_yuan(10000.0, 500.01, 70.76)

    def test_gec_new_project_vintage_and_annual_lookup(self):
        from src.price_scenarios import gec_price_for_new_project
        self.assertEqual(gec_price_for_new_project("2025", 2025)["value"], 5.57)
        self.assertEqual(gec_price_for_new_project("2026-10", 2026)["value"], 5.92)
        with self.assertRaises(ValueError):
            gec_price_for_new_project("2026-10", 2024)
