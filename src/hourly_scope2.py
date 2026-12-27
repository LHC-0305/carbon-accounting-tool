"""8760-hour dynamic grid carbon intensity & 24/7 CFE load-shifting estimator (v8.0).

NOTE: The diurnal/seasonal shape is synthetic (演示数据), calibrated EXACTLY so the
annual mean equals the official MEE 2023 national electricity emission factor
(0.5306 tCO2/MWh).
"""

from __future__ import annotations

from typing import Dict, Tuple

import numpy as np
import pandas as pd


def generate_hourly_grid_intensity(
    annual_mean_ef: float = 0.5306,
    year: int = 2025,
) -> pd.DataFrame:
    """Generate an 8,760-hour grid CO2 intensity series calibrated to annual_mean_ef."""
    idx = pd.date_range(f"{year}-01-01 00:00", periods=8760, freq="h")
    hour = idx.hour.to_numpy(dtype=float)
    doy = idx.day_of_year.to_numpy(dtype=float)

    # Lower carbon intensity at midday due to solar PV; higher in evening peak & winter
    solar_dip = -0.14 * np.exp(-0.5 * ((hour - 12.5) / 2.6) ** 2)
    evening_peak = 0.11 * np.exp(-0.5 * ((hour - 19.5) / 2.2) ** 2)
    winter_bump = 0.06 * np.cos(2.0 * np.pi * (doy - 15.0) / 365.0)
    raw = 0.53 + solar_dip + evening_peak + winter_bump
    raw = np.clip(raw, 0.25, 0.90)

    # Exact multiplicative calibration to match official annual mean
    calibrated = raw * (annual_mean_ef / float(np.mean(raw)))

    season = np.where(
        idx.month.isin([3, 4, 5]), "春季",
        np.where(idx.month.isin([6, 7, 8]), "夏季",
                 np.where(idx.month.isin([9, 10, 11]), "秋季", "冬季"))
    )
    return pd.DataFrame(
        {
            "timestamp": idx,
            "month": idx.month,
            "hour": idx.hour,
            "season": season,
            "ef_tco2_mwh": calibrated,
        }
    )


def compare_load_shift_247(
    hourly_df: pd.DataFrame,
    annual_mwh: float = 14500.0,
) -> Tuple[pd.DataFrame, Dict[str, float]]:
    """Compare annual-average vs hourly 24/7 Scope 2 for flat, midday-solar, and evening-peak profiles."""
    ef = hourly_df["ef_tco2_mwh"].to_numpy(dtype=float)
    hr = hourly_df["hour"].to_numpy(dtype=int)
    ann_mean_ef = float(np.mean(ef))

    # 3 normalized hourly load shapes summing to annual_mwh
    w_flat = np.ones_like(ef)
    w_solar = np.where((hr >= 9) & (hr <= 16), 2.2, 0.4)
    w_peak = np.where((hr >= 17) & (hr <= 22), 2.5, 0.5)

    def _calc(weights: np.ndarray, label: str) -> Dict[str, object]:
        mwh_h = annual_mwh * (weights / np.sum(weights))
        em_247 = float(np.sum(mwh_h * ef))
        em_avg = annual_mwh * ann_mean_ef
        return {
            "负荷模式": label,
            "年用电量_MWh": round(annual_mwh, 1),
            "年均法排放_tCO2": round(em_avg, 2),
            "24/7逐时排放_tCO2": round(em_247, 2),
            "逐时法差异_tCO2": round(em_247 - em_avg, 2),
            "等效电网因子_tCO2_MWh": round(em_247 / annual_mwh, 4),
        }

    rows = [
        _calc(w_flat, "24h均匀负荷(基线)"),
        _calc(w_solar, "日间光伏匹配型(9:00-16:00)"),
        _calc(w_peak, "晚峰用电集中型(17:00-22:00)"),
    ]
    res_df = pd.DataFrame(rows)
    shift_saving = float(rows[2]["24/7逐时排放_tCO2"] - rows[1]["24/7逐时排放_tCO2"])
    return res_df, {
        "annual_mean_ef": round(ann_mean_ef, 4),
        "load_shift_saving_tco2": round(shift_saving, 2),
        "load_shift_saving_pct": round(shift_saving / float(rows[2]["24/7逐时排放_tCO2"]) * 100.0, 2),
    }
