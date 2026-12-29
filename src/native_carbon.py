"""Optional ctypes wrapper for the native C99 Monte Carlo carbon uncertainty kernel."""

from __future__ import annotations

import ctypes
from pathlib import Path
from typing import Dict, Optional

import numpy as np
import pandas as pd

_LIB_PATH = Path(__file__).resolve().parent / "libcarbon_kernel.so"
_LIB: Optional[ctypes.CDLL] = None
_TRIED = False


def _get_lib() -> Optional[ctypes.CDLL]:
    global _LIB, _TRIED
    if _TRIED:
        return _LIB
    _TRIED = True
    if not _LIB_PATH.exists():
        return None
    try:
        lib = ctypes.CDLL(str(_LIB_PATH))
        dbl_ptr = ctypes.POINTER(ctypes.c_double)
        lib.carbon_mc_kernel.argtypes = [
            ctypes.c_int,
            dbl_ptr,
            dbl_ptr,
            dbl_ptr,
            dbl_ptr,
            ctypes.c_double,
            ctypes.c_double,
            ctypes.c_double,
            ctypes.c_int,
            ctypes.c_uint64,
            dbl_ptr,
        ]
        lib.carbon_mc_kernel.restype = None
        _LIB = lib
    except OSError:
        _LIB = None
    return _LIB


def is_native_carbon_available() -> bool:
    return _get_lib() is not None


def _default_uncertainties(breakdown_df: pd.DataFrame) -> tuple[np.ndarray, np.ndarray]:
    """IPCC/GHG Protocol typical Tier-2 relative standard uncertainties (演示默认范围)."""
    s_ad = np.zeros(len(breakdown_df), dtype=np.float64)
    s_ef = np.zeros(len(breakdown_df), dtype=np.float64)
    for i, (_, r) in enumerate(breakdown_df.iterrows()):
        key = str(r["能源代码"])
        if key in ("electricity", "green_electricity"):
            s_ad[i] = 0.015  # 计量表误差 ~1.5%
            s_ef[i] = 0.040 if key == "electricity" else 0.0
        elif key in ("bituminous_coal", "raw_coal"):
            s_ad[i] = 0.030
            s_ef[i] = 0.060
        elif key == "natural_gas":
            s_ad[i] = 0.020
            s_ef[i] = 0.035
        elif key == "purchased_heat":
            s_ad[i] = 0.025
            s_ef[i] = 0.050
        else:
            s_ad[i] = 0.025
            s_ef[i] = 0.040
    return s_ad, s_ef


def run_carbon_monte_carlo(
    breakdown_df: pd.DataFrame,
    free_quota_ratio: float = 0.90,
    price_mean: float = 95.0,
    price_std: float = 20.0,
    n_sims: int = 100_000,
    seed: int = 20261225,
) -> Dict[str, object]:
    """Run Monte Carlo carbon emission & ETS compliance cost uncertainty analysis."""
    ad = np.ascontiguousarray(breakdown_df["活动数据"].to_numpy(dtype=np.float64))
    ef = np.ascontiguousarray(breakdown_df["排放因子"].to_numpy(dtype=np.float64))
    s_ad, s_ef = _default_uncertainties(breakdown_df)
    base_total = float(np.sum(ad * ef))
    free_quota = base_total * float(free_quota_ratio)

    lib = _get_lib()
    if lib is not None:
        out = np.zeros(12, dtype=np.float64)
        dbl_ptr = ctypes.POINTER(ctypes.c_double)
        lib.carbon_mc_kernel(
            len(ad),
            ad.ctypes.data_as(dbl_ptr),
            ef.ctypes.data_as(dbl_ptr),
            s_ad.ctypes.data_as(dbl_ptr),
            s_ef.ctypes.data_as(dbl_ptr),
            float(free_quota),
            float(price_mean),
            float(price_std),
            int(n_sims),
            int(seed),
            out.ctypes.data_as(dbl_ptr),
        )
        engine = "C99 原生内核"
        vals = [float(x) for x in out]
    else:
        rng = np.random.default_rng(seed)
        z_ad = rng.normal(0.0, 1.0, size=(n_sims, len(ad)))
        z_ef = rng.normal(0.0, 1.0, size=(n_sims, len(ad)))
        ad_s = np.maximum(0.0, ad * (1.0 + s_ad * z_ad))
        ef_s = np.maximum(0.0, ef * (1.0 + s_ef * z_ef))
        ems = np.sum(ad_s * ef_s, axis=1)
        prices = np.maximum(10.0, rng.normal(price_mean, price_std, size=n_sims))
        costs = np.maximum(0.0, ems - free_quota) * prices / 10000.0
        p95_c = float(np.quantile(costs, 0.95))
        engine = "NumPy 回退引擎"
        vals = [
            float(np.mean(ems)),
            float(np.std(ems)),
            float(np.quantile(ems, 0.05)),
            float(np.quantile(ems, 0.50)),
            float(np.quantile(ems, 0.95)),
            float(np.mean(ems > free_quota)),
            float(np.mean(costs)),
            float(np.std(costs)),
            float(np.quantile(costs, 0.05)),
            float(np.quantile(costs, 0.50)),
            p95_c,
            float(np.mean(costs[costs >= p95_c])),
        ]

    return {
        "engine": engine,
        "n_sims": int(n_sims),
        "base_total_tco2": round(base_total, 2),
        "free_quota_tco2": round(free_quota, 2),
        "free_quota_ratio_pct": round(free_quota_ratio * 100.0, 1),
        "em_mean_tco2": round(vals[0], 2),
        "em_std_tco2": round(vals[1], 2),
        "em_p05_tco2": round(vals[2], 2),
        "em_p50_tco2": round(vals[3], 2),
        "em_p95_tco2": round(vals[4], 2),
        "breach_prob_pct": round(vals[5] * 100.0, 2),
        "cost_mean_wan": round(vals[6], 2),
        "cost_std_wan": round(vals[7], 2),
        "cost_p05_wan": round(vals[8], 2),
        "cost_p50_wan": round(vals[9], 2),
        "cost_p95_wan": round(vals[10], 2),
        "cost_cvar95_wan": round(vals[11], 2),
    }
