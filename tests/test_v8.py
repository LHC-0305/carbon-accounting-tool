"""Unit tests for v8.0 modules: 8760h dynamic Scope 2 calibration & ICP EBITDA stress test."""

from __future__ import annotations

import unittest

from src.calculator import create_demo_enterprise_data
from src.hourly_scope2 import compare_load_shift_247, generate_hourly_grid_intensity
from src.icp import run_icp_ebitda_stress
from src.scenarios import evaluate_scenarios


class TestCarbonV8(unittest.TestCase):
    def test_hourly_grid_exact_calibration_and_shift(self) -> None:
        hdf = generate_hourly_grid_intensity(annual_mean_ef=0.5306, year=2025)
        self.assertEqual(len(hdf), 8760)
        self.assertAlmostEqual(float(hdf["ef_tco2_mwh"].mean()), 0.5306, places=6)
        cmp_df, summary = compare_load_shift_247(hdf, annual_mwh=14500.0)
        self.assertEqual(len(cmp_df), 3)
        self.assertGreater(summary["load_shift_saving_tco2"], 0.0)

    def test_icp_ebitda_stress_monotonic(self) -> None:
        sc = evaluate_scenarios(create_demo_enterprise_data(), grid_factor_key="national_2023")
        icp = run_icp_ebitda_stress(sc, revenue_wan=45000.0, base_ebitda_wan=6500.0, icp_prices=[60.0, 200.0, 400.0])
        bau = icp.loc[icp["情景名称"] == "基准情景 (BAU)"]
        eb = bau["税息折旧前利润_万元"].tolist()
        self.assertGreater(eb[0], eb[1])
        self.assertGreater(eb[1], eb[2])


if __name__ == "__main__":
    unittest.main()
