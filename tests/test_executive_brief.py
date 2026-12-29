"""Unit tests for executive brief generator."""

from __future__ import annotations

import unittest

from src.analytical import compute_analytical_uncertainty
from src.calculator import compute_carbon_accounting, create_demo_enterprise_data
from src.cbam import compute_cbam_schedule
from src.executive_brief import build_executive_brief
from src.macc import build_macc_table
from src.pcf import build_sbti_pathway, compute_product_carbon_footprint
from src.portfolio import compare_30_provinces_grid
from src.scenarios import evaluate_scenarios
from src.scope3 import compute_scope3_screening


class TestExecutiveBrief(unittest.TestCase):
    def test_executive_brief_contains_all_sections(self) -> None:
        df = create_demo_enterprise_data()
        res = compute_carbon_accounting(df, grid_factor_key="national_2023")
        sc = evaluate_scenarios(df, grid_factor_key="national_2023")
        an_sum, contrib = compute_analytical_uncertainty(res.breakdown_df)
        macc = build_macc_table(res, 95.0)
        cbam = compute_cbam_schedule(
            float(sc.loc[0, "总碳排放_tCO2"]),
            float(sc.loc[sc["情景名称"] == "综合深度减排", "总碳排放_tCO2"].iloc[0]),
        )
        _, s3_sum = compute_scope3_screening(res.kpis["scope1_tco2"], res.kpis["scope2_tco2"])
        pcf = compute_product_carbon_footprint(s3_sum["scope1_tco2"], s3_sum["scope2_tco2"], s3_sum["scope3_tco2"])
        prov = compare_30_provinces_grid(14500.0, 95.0)
        pw = build_sbti_pathway(res.kpis["total_emissions_tco2"])

        md = build_executive_brief(res, an_sum, contrib, macc, cbam, s3_sum, pcf, prov, pw)
        for token in ("Scope 1+2", "Scope 1+2+3", "PCF", "IPCC Tier 2", "MACC", "EU CBAM 2034", "SBTi 1.5℃"):
            self.assertIn(token, md)


if __name__ == "__main__":
    unittest.main()
