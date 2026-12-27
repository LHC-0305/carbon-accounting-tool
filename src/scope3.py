"""Scope 3 value-chain screening module (GHG Protocol screening, v3.0).

NOTE: All activity amounts and screening emission factors below are explicitly
labeled as 示例估算参数 (for corporate footprint demonstration; replace with
verified supplier-specific EPDs or logistics invoices for formal disclosure).
"""

from __future__ import annotations

import pandas as pd


def compute_scope3_screening(
    scope1_tco2: float,
    scope2_tco2: float,
) -> tuple[pd.DataFrame, dict[str, float]]:
    """Return a demo Scope 3 screening table and Scope 1+2+3 totals."""
    rows = [
        {"类别编号": "Cat 1", "排放类别": "外购原材料与零部件", "活动数据": 4200.0, "单位": "t", "示例因子": 1.65, "碳排放量_tCO2": 4200.0 * 1.65, "说明": "示例估算：钢材/塑胶等上游隐含碳"},
        {"类别编号": "Cat 4", "排放类别": "上游及干线公路货运", "活动数据": 850000.0, "单位": "t·km", "示例因子": 0.00012, "碳排放量_tCO2": 850000.0 * 0.00012, "说明": "示例估算：重卡公路运输"},
        {"类别编号": "Cat 5", "排放类别": "工业固废与废水处理", "活动数据": 680.0, "单位": "t", "示例因子": 0.45, "碳排放量_tCO2": 680.0 * 0.45, "说明": "示例估算：委外处置与填埋/焚烧"},
        {"类别编号": "Cat 6", "排放类别": "商务差旅(航空+高铁)", "活动数据": 180000.0, "单位": "p·km", "示例因子": 0.00014, "碳排放量_tCO2": 180000.0 * 0.00014, "说明": "示例估算：员工年度差旅"},
        {"类别编号": "Cat 7", "排放类别": "员工上下班通勤", "活动数据": 240.0, "单位": "人·年", "示例因子": 0.58, "碳排放量_tCO2": 240.0 * 0.58, "说明": "示例估算：私家车与公共交通混合"},
    ]
    df = pd.DataFrame(rows)
    scope3_tot = float(df["碳排放量_tCO2"].sum())
    grand_tot = scope1_tco2 + scope2_tco2 + scope3_tot
    df["占Scope3比例_pct"] = (df["碳排放量_tCO2"] / scope3_tot * 100.0).round(2) if scope3_tot > 0 else 0.0
    df["占全口径比例_pct"] = (df["碳排放量_tCO2"] / grand_tot * 100.0).round(2) if grand_tot > 0 else 0.0
    df["碳排放量_tCO2"] = df["碳排放量_tCO2"].round(2)

    summary = {
        "scope1_tco2": round(scope1_tco2, 2),
        "scope2_tco2": round(scope2_tco2, 2),
        "scope3_tco2": round(scope3_tot, 2),
        "total_scope123_tco2": round(grand_tot, 2),
        "scope3_share_pct": round(scope3_tot / grand_tot * 100.0, 2) if grand_tot > 0 else 0.0,
    }
    return df, summary
