"""GHG Protocol / PCAF-inspired 5-tier Data Quality Rating (DQR) auditor."""

from __future__ import annotations

from typing import Dict, Tuple

import pandas as pd


def audit_inventory_data_quality(breakdown_df: pd.DataFrame) -> Tuple[pd.DataFrame, Dict[str, float]]:
    """Assign explainable DQR scores (1=best verified meter, 5=rough spend estimate)."""
    dqr_map = {
        "electricity": (1, "一级：电网结算电表+生态环境部官方公告因子"),
        "green_electricity": (1, "一级：绿证/绿电交易交割凭证"),
        "natural_gas": (2, "二级：管道燃气表计量+国家缺省热值"),
        "purchased_heat": (2, "二级：蒸汽流量计+官方默认热力因子"),
        "bituminous_coal": (3, "三级：磅单统计未做批次实测低位发热量"),
        "diesel": (2, "二级：采购发票台账+国家缺省因子"),
        "gasoline": (2, "二级：采购发票台账+国家缺省因子"),
    }
    rows = []
    tot_em = float(breakdown_df["碳排放量_tCO2"].sum())
    w_sum = 0.0
    for _, r in breakdown_df.iterrows():
        key = str(r["能源代码"])
        score, basis = dqr_map.get(key, (3, "三级：行业缺省参数"))
        em = float(r["碳排放量_tCO2"])
        w_sum += score * em
        rows.append(
            {
                "能源品种": r["能源品种"],
                "碳排放量_tCO2": round(em, 2),
                "DQR评分(1-5)": score,
                "评定依据": basis,
                "整改建议": "保持现有计量" if score <= 2 else "建议增加入炉煤批次热值化验",
            }
        )
    df = pd.DataFrame(rows).sort_values(["DQR评分(1-5)", "碳排放量_tCO2"], ascending=[False, False]).reset_index(drop=True)
    weighted_dqr = (w_sum / tot_em) if tot_em > 0 else 0.0
    return df, {
        "weighted_dqr_score": round(weighted_dqr, 2),
        "grade": "A (审计级)" if weighted_dqr < 1.8 else ("B (良好)" if weighted_dqr < 2.6 else "C (需提升)"),
    }
