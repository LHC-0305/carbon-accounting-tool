"""Unit tests for multi-site consolidation, CAPEX knapsack optimizer, PPA ROI, and data quality audit."""

from __future__ import annotations

import unittest

from src.calculator import compute_carbon_accounting, create_demo_enterprise_data
from src.data_quality import audit_inventory_data_quality
from src.multi_site import consolidate_multi_site, create_demo_group_facilities
from src.optimizer import compute_capex_frontier, solve_capex_knapsack
from src.ppa_roi import compute_green_power_roi_matrix


class TestMultiSiteCapexPPAAndDQR(unittest.TestCase):
    def test_multi_site_reconciles_and_equity_less(self) -> None:
        facs = create_demo_group_facilities()
        df_op, s_op = consolidate_multi_site(facs, method="operational_control")
        df_eq, s_eq = consolidate_multi_site(facs, method="equity_share")
        self.assertEqual(len(df_op), 4)
        self.assertLess(s_op["reconcile_err_tco2"], 0.05)
        self.assertLess(s_eq["total_emissions_tco2"], s_op["total_emissions_tco2"])

    def test_capex_knapsack_respects_budget_and_monotonic(self) -> None:
        sol = solve_capex_knapsack(350.0)
        self.assertLessEqual(sol["used_capex_wan"], 350.0 + 1e-6)
        self.assertGreater(sol["total_cut_tco2"], 0.0)
        fr = compute_capex_frontier([100.0, 350.0, 1000.0, 2000.0])
        cuts = fr["最大年减排_tCO2"].tolist()
        self.assertEqual(cuts, sorted(cuts))

    def test_green_power_roi_hebei_beats_yunnan(self) -> None:
        df = compute_green_power_roi_matrix(premium_yuan_per_mwh=40.0, ets_price_yuan_per_t=95.0)
        self.assertEqual(len(df), 30)
        self.assertEqual(df.iloc[0]["省份"], "天津")
        self.assertEqual(df.iloc[-1]["省份"], "云南")
        self.assertAlmostEqual(float(df.iloc[0]["隐含减排成本_元tCO2"]), 40.0 / 0.6796, places=2)

    def test_data_quality_rating_bounds(self) -> None:
        res = compute_carbon_accounting(create_demo_enterprise_data(), grid_factor_key="national_2023")
        dq_df, summary = audit_inventory_data_quality(res.breakdown_df)
        self.assertEqual(len(dq_df), len(res.breakdown_df))
        self.assertGreaterEqual(summary["weighted_dqr_score"], 1.0)
        self.assertLessEqual(summary["weighted_dqr_score"], 5.0)


if __name__ == "__main__":
    unittest.main()
