"""Unit tests for v2.0 carbon accounting modules: C99 Monte Carlo & MACC curve."""

from __future__ import annotations

import unittest

from src.calculator import compute_carbon_accounting, create_demo_enterprise_data
from src.macc import build_macc_table
from src.native_carbon import is_native_carbon_available, run_carbon_monte_carlo


class TestCarbonV2(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.df = create_demo_enterprise_data()
        cls.res = compute_carbon_accounting(cls.df, grid_factor_key="national_2023")

    def test_macc_sorted_and_positive(self) -> None:
        macc = build_macc_table(self.res, carbon_price_yuan_per_t=95.0)
        self.assertGreaterEqual(len(macc), 5)
        costs = macc["边际减排成本_元tCO2"].tolist()
        self.assertEqual(costs, sorted(costs))
        self.assertTrue((macc["减排潜力_tCO2"] > 0).all())
        self.assertAlmostEqual(
            float(macc["累计减排量_tCO2"].iloc[-1]),
            float(macc["减排潜力_tCO2"].sum()),
            delta=0.1,
        )

    def test_monte_carlo_statistical_sanity(self) -> None:
        mc = run_carbon_monte_carlo(self.res.breakdown_df, free_quota_ratio=0.90, price_mean=95.0, price_std=20.0, n_sims=50000)
        self.assertAlmostEqual(mc["em_mean_tco2"], self.res.kpis["total_emissions_tco2"], delta=self.res.kpis["total_emissions_tco2"] * 0.01)
        self.assertLess(mc["em_p05_tco2"], mc["em_p50_tco2"])
        self.assertLess(mc["em_p50_tco2"], mc["em_p95_tco2"])
        self.assertGreaterEqual(mc["cost_cvar95_wan"], mc["cost_p95_wan"] - 0.01)
        if is_native_carbon_available():
            self.assertIn("C99", mc["engine"])


if __name__ == "__main__":
    unittest.main()
