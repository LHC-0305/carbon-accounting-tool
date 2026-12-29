"""Unit tests for 30-province grid ranking, product carbon footprint, and SBTi pathway."""

from __future__ import annotations

import unittest

from src.pcf import build_sbti_pathway, compute_product_carbon_footprint
from src.portfolio import compare_30_provinces_grid


class TestProvinceRankingPCFAndSBTi(unittest.TestCase):
    def test_30_provinces_ranking_complete(self) -> None:
        df = compare_30_provinces_grid(14500.0, carbon_price_yuan_per_t=95.0)
        self.assertEqual(len(df), 30)
        self.assertEqual(df.iloc[0]["省份"], "云南")
        self.assertEqual(df.iloc[-1]["省份"], "河北")
        self.assertGreater(float(df.iloc[0]["较最高省份降幅_pct"]), 80.0)

    def test_pcf_reconciliation_and_sbti_pathway(self) -> None:
        pcf = compute_product_carbon_footprint(6269.05, 9013.70, 7502.40, annual_output_tons=12000.0)
        self.assertAlmostEqual(
            pcf["pcf_scope1_tco2_per_t"] + pcf["pcf_scope2_tco2_per_t"] + pcf["pcf_scope3_tco2_per_t"],
            pcf["pcf_total_tco2_per_t"],
            places=3,
        )
        pw = build_sbti_pathway(15282.75, 2025, 2035, annual_linear_cut_pct=0.042, bau_growth_pct=0.02)
        self.assertEqual(len(pw), 11)
        self.assertAlmostEqual(float(pw.iloc[-1]["较基准年降幅_pct"]), 42.0, places=1)


if __name__ == "__main__":
    unittest.main()
