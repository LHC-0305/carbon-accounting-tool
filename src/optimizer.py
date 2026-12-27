"""Exact 0-1 Knapsack CAPEX-constrained decarbonization portfolio optimizer (v7.0)."""

from __future__ import annotations

from typing import Dict, List, Tuple

import pandas as pd


def default_retrofit_projects() -> List[Dict[str, object]]:
    """Return 8 demo industrial decarbonization CAPEX projects (示例工程参数)."""
    return [
        {"name": "全厂LED与智能照明", "capex_wan": 45.0, "annual_cut_tco2": 320.0, "annual_opex_saving_wan": 18.0},
        {"name": "空压机变频与漏气治理", "capex_wan": 80.0, "annual_cut_tco2": 580.0, "annual_opex_saving_wan": 28.0},
        {"name": "工艺余热梯级回收", "capex_wan": 180.0, "annual_cut_tco2": 1150.0, "annual_opex_saving_wan": 42.0},
        {"name": "屋顶分布式光伏(2MW)", "capex_wan": 680.0, "annual_cut_tco2": 1350.0, "annual_opex_saving_wan": 95.0},
        {"name": "工业电热泵替代蒸汽", "capex_wan": 420.0, "annual_cut_tco2": 980.0, "annual_opex_saving_wan": 12.0},
        {"name": "燃煤锅炉改燃气", "capex_wan": 520.0, "annual_cut_tco2": 1330.0, "annual_opex_saving_wan": -35.0},
        {"name": "工商业储能削峰(2MWh)", "capex_wan": 320.0, "annual_cut_tco2": 420.0, "annual_opex_saving_wan": 48.0},
        {"name": "点源CCUS示范预留", "capex_wan": 1200.0, "annual_cut_tco2": 1850.0, "annual_opex_saving_wan": -95.0},
    ]


def solve_capex_knapsack(
    budget_wan: float,
    projects: List[Dict[str, object]] | None = None,
) -> Dict[str, object]:
    """Solve exact 0-1 knapsack to maximize annual CO2 abated within CAPEX budget (万元)."""
    items = projects if projects is not None else default_retrofit_projects()
    # Scale budget to integer 5-万元 buckets for exact DP
    scale = 5.0
    cap = int(budget_wan // scale)
    n = len(items)
    dp = [[0.0] * (cap + 1) for _ in range(n + 1)]

    costs = [max(1, int(round(float(p["capex_wan"]) / scale))) for p in items]
    cuts = [float(p["annual_cut_tco2"]) for p in items]

    for i in range(1, n + 1):
        c_i = costs[i - 1]
        v_i = cuts[i - 1]
        for b in range(cap + 1):
            dp[i][b] = dp[i - 1][b]
            if c_i <= b and dp[i - 1][b - c_i] + v_i > dp[i][b]:
                dp[i][b] = dp[i - 1][b - c_i] + v_i

    # Backtrack selected projects
    selected = []
    b = cap
    used_capex = 0.0
    opex_net = 0.0
    for i in range(n, 0, -1):
        if abs(dp[i][b] - dp[i - 1][b]) > 1e-9:
            p = items[i - 1]
            selected.append(p["name"])
            used_capex += float(p["capex_wan"])
            opex_net += float(p["annual_opex_saving_wan"])
            b -= costs[i - 1]

    selected.reverse()
    max_cut = dp[n][cap]
    return {
        "budget_wan": round(budget_wan, 1),
        "used_capex_wan": round(used_capex, 1),
        "total_cut_tco2": round(max_cut, 1),
        "capex_efficiency_t_per_wan": round(max_cut / used_capex, 2) if used_capex > 0 else 0.0,
        "annual_opex_net_saving_wan": round(opex_net, 1),
        "n_selected": len(selected),
        "selected_projects": selected,
    }


def compute_capex_frontier(
    budgets_wan: List[float] | None = None,
) -> pd.DataFrame:
    """Evaluate optimal decarbonization portfolio across a ladder of CAPEX budgets."""
    b_list = budgets_wan or [100.0, 200.0, 350.0, 500.0, 750.0, 1000.0, 1500.0, 2000.0, 2500.0]
    rows = []
    for bw in b_list:
        sol = solve_capex_knapsack(bw)
        rows.append(
            {
                "预算上限_万元": sol["budget_wan"],
                "实际投资_万元": sol["used_capex_wan"],
                "最大年减排_tCO2": sol["total_cut_tco2"],
                "每万元减排_tCO2": sol["capex_efficiency_t_per_wan"],
                "年运维净节省_万元": sol["annual_opex_net_saving_wan"],
                "入选项目数": sol["n_selected"],
                "入选组合": " + ".join(sol["selected_projects"]),
            }
        )
    return pd.DataFrame(rows)
