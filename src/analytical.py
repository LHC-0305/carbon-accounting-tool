"""Exact IPCC Tier 2 analytical error propagation & variance-contribution analysis (v5.0).

For E = sum_i (AD_i * EF_i) with independent relative standard uncertainties
sigma_ad_i and sigma_ef_i:
    Var(E_i) = (AD_i * EF_i)^2 * (sigma_ad_i^2 + sigma_ef_i^2 + sigma_ad_i^2 * sigma_ef_i^2)
    Var(E)   = sum_i Var(E_i)

Provides O(K) exact mean, standard deviation, P5/P50/P95 (Gaussian approx),
and exact % variance contribution per emission source.
"""

from __future__ import annotations

from typing import Dict, Tuple

import numpy as np
import pandas as pd

from .native_carbon import _default_uncertainties

Z_95 = 1.6448536269514722


def compute_analytical_uncertainty(
    breakdown_df: pd.DataFrame,
) -> Tuple[Dict[str, float], pd.DataFrame]:
    """Compute exact closed-form emission variance & per-source uncertainty contribution."""
    ad = breakdown_df["活动数据"].to_numpy(dtype=np.float64)
    ef = breakdown_df["排放因子"].to_numpy(dtype=np.float64)
    s_ad, s_ef = _default_uncertainties(breakdown_df)

    means = ad * ef
    rel_var = s_ad ** 2 + s_ef ** 2 + (s_ad ** 2) * (s_ef ** 2)
    item_var = (means ** 2) * rel_var
    item_std = np.sqrt(item_var)

    total_mean = float(np.sum(means))
    total_var = float(np.sum(item_var))
    total_std = float(np.sqrt(total_var))

    contrib_df = pd.DataFrame(
        {
            "能源品种": breakdown_df["能源品种"].values,
            "期望排放_tCO2": np.round(means, 2),
            "活动数据相对不确定度_pct": np.round(s_ad * 100.0, 2),
            "排放因子相对不确定度_pct": np.round(s_ef * 100.0, 2),
            "单项标准差_tCO2": np.round(item_std, 2),
            "方差贡献占比_pct": np.round(item_var / total_var * 100.0, 2) if total_var > 0 else 0.0,
        }
    ).sort_values("方差贡献占比_pct", ascending=False).reset_index(drop=True)

    summary = {
        "mean_tco2": round(total_mean, 2),
        "std_tco2": round(total_std, 2),
        "rel_std_pct": round(total_std / total_mean * 100.0, 2) if total_mean > 0 else 0.0,
        "p05_tco2": round(total_mean - Z_95 * total_std, 2),
        "p50_tco2": round(total_mean, 2),
        "p95_tco2": round(total_mean + Z_95 * total_std, 2),
    }
    return summary, contrib_df
