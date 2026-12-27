"""Unit tests for v3.0 modules: EU CBAM tariff schedule, Scope 3 screening, and fast C99 histogram MC."""

from __future__ import annotations

import unittest

from src.calculator import compute_carbon_accounting, create_demo_enterprise_data
from src.cbam import compute_cbam_schedule
from src.scope3 import compute_scope3_screening


class TestCarbonV3(unittest.TestCase):
    def test_cbam_phase_in_monotonic_and_savings(self) -> None:
        df = compute_cbam_schedule(
            bau_emissions_tco2=15282.75,
            reduced_emissions_tco2=8892.87,
            export_share=0.25,
            eu_ets_eur_per_t=75.0,
            china_ets_cny_per_t=95.0,
            fx_cny_per_eur=7.80,
        )
        self.assertEqual(len(df), 9)  # 2026..2034
        bau_costs = df["基准情景_CBAM成本_万元"].tolist()
        self.assertEqual(bau_costs, sorted(bau_costs))
        self.assertTrue((df["减排节省CBAM_万元"] > 0).all())
        self.assertAlmostEqual(float(df.iloc[-1]["CBAM征收比例_pct"]), 100.0)

    def test_scope3_totals_reconcile(self) -> None:
        res = compute_carbon_accounting(create_demo_enterprise_data(), grid_factor_key="national_2023")
        s3_df, summary = compute_scope3_screening(res.kpis["scope1_tco2"], res.kpis["scope2_tco2"])
        self.assertEqual(len(s3_df), 5)
        self.assertAlmostEqual(
            summary["scope1_tco2"] + summary["scope2_tco2"] + summary["scope3_tco2"],
            summary["total_scope123_tco2"],
            delta=0.05,
        )
        self.assertGreater(summary["scope3_tco2"], 0.0)


if __name__ == "__main__":
    unittest.main()
