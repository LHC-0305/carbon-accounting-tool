"""数据来源表离线核验与 README 同源渲染脚本。

本文件完全自包含，仅依赖 Python 标准库，CI 离线环境可直接运行：
    python3 scripts/verify_data_sources.py --check            # 离线校验 schema、常量对账与 README 一致性
    python3 scripts/verify_data_sources.py --update-readme     # 幂等回写 README 来源表标记块
    python3 scripts/verify_data_sources.py --online           # 可选人工联网探测来源页 HTTP 状态（不写文件）
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import urllib.request
from datetime import date as _date
from pathlib import Path
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parents[1]
DATA_PATH = ROOT / "docs" / "data_sources.json"
README_PATH = ROOT / "README.md"
BEGIN = "<!-- BEGIN:DATA_SOURCE_TABLE -->"
END = "<!-- END:DATA_SOURCE_TABLE -->"

REQUIRED_FIELDS = (
    "id",
    "name",
    "metric_or_scope",
    "value",
    "unit",
    "source_org",
    "url",
    "version_or_date",
    "license",
    "download_method",
    "verification_status",
    "used_in_model",
    "is_point_in_time",
    "evidence_note",
)
VALID_STATUS = {"已复核", "演示参数", "待核验"}
DATE_RE = re.compile(r"20\d{2}-\d{2}-\d{2}")


def load_data() -> dict:
    """读取本仓唯一来源表 JSON 文件。"""
    return json.loads(DATA_PATH.read_text(encoding="utf-8"))


def _escape_cell(text: object) -> str:
    """转义 Markdown 表格单元格中的竖线与换行，避免破列。"""
    s = str(text)
    return s.replace("|", "\\|").replace("\n", " ")


def render_full_block(data: dict) -> str:
    """根据来源 JSON 渲染 README 自动来源表标记块（保证表格数字与 JSON 唯一源一致）。"""
    lines = [
        BEGIN,
        "<!-- 本表由 scripts/verify_data_sources.py 根据 docs/data_sources.json 自动生成，请勿手改。 -->",
        f"> **数据口径与演示占比说明**：{data['demo_data_notice']}",
        (
            "> **核验状态说明**：`已复核` 表示于 "
            f"{data['verified_on']} 在线打开官方来源页核对过原文文号、数值或许可条款；"
            "`演示参数` 表示模型人为设定的演示假设（非外部实测事实）；"
            "`待核验` 表示外部线索尚未核到官方原页原文，强制不进入基准模型。"
        ),
        "",
        "| 名称 | 指标 / 口径与数值 | 版本 / 时点 | 许可与使用限制 | 核验状态 | 进基准模型 | 来源链接 | 下载方式 |",
        "| --- | --- | --- | --- | --- | --- | --- | --- |",
    ]
    for item in data["sources"]:
        if item["value"] is not None and str(item["value"]).strip():
            scope = f"{item['metric_or_scope']}｜{str(item['value']).strip()}"
        else:
            scope = item["metric_or_scope"]
        used = "是" if item["used_in_model"] else "否"
        link = f"[原页]({item['url']})"
        row = [
            item["name"],
            scope,
            item["version_or_date"],
            item["license"],
            item["verification_status"],
            used,
            link,
            item["download_method"],
        ]
        lines.append("| " + " | ".join(_escape_cell(c) for c in row) + " |")
    return "\n".join(lines) + "\n" + END


def validate_data(data: dict) -> tuple[int, int, int]:
    assert isinstance(data.get("slug"), str) and data["slug"].strip(), "slug 缺失"
    vo = str(data.get("verified_on", ""))
    assert DATE_RE.fullmatch(vo), f"verified_on 须为 YYYY-MM-DD 日期格式，实际为 {vo!r}"
    vo_date = _date.fromisoformat(vo)
    assert vo_date <= _date.today(), f"verified_on 不得晚于当前日期: {vo}"
    assert isinstance(data.get("sources"), list) and data["sources"], "sources 必须非空"
    ids = set()
    n_ver = n_demo = n_pend = 0
    for item in data["sources"]:
        assert isinstance(item, dict)
        for field in REQUIRED_FIELDS:
            assert field in item, f"来源 {item.get('id', '?')} 缺少字段 {field}"
        sid = item["id"]
        assert sid not in ids, f"重复的来源 id: {sid}"
        ids.add(sid)
        st = item["verification_status"]
        assert st in VALID_STATUS, f"非法核验状态 {st}"
        assert isinstance(item["used_in_model"], bool), f"{sid} used_in_model 必须是布尔值"
        assert isinstance(item["is_point_in_time"], bool), f"{sid} is_point_in_time 必须是布尔值"
        if st == "待核验":
            n_pend += 1
            assert item["used_in_model"] is False, f"待核验来源 {sid} 严禁进入基准模型"
        elif st == "演示参数":
            n_demo += 1
            blob = str(item["license"]) + str(item["evidence_note"])
            assert "演示" in blob, f"演示参数来源 {sid} 须明确标注演示字样"
        else:
            n_ver += 1
        if item["is_point_in_time"]:
            assert DATE_RE.search(str(item["version_or_date"])), (
                f"时点型指标 {sid} 必须在版本/时点字段精确标注 YYYY-MM-DD 日期"
            )
        url = str(item["url"])
        assert url.startswith(("https://", "http://")) and " " not in url, f"URL 格式非法: {url}"
        assert urlparse(url).path not in ("", "/"), (
            f"{sid} url 不得为裸域名首页，须指向具体页面/文件"
        )
        gh_root = f"https://github.com/LHC-0305/{data['slug']}"
        assert url.rstrip("/") != gh_root, f"{sid} 内部链接不得只指仓库根目录，须指向具体文件"
        if url.startswith(gh_root + "/blob/main/"):
            rel_target = url[len(gh_root + "/blob/main/") :].split("#")[0]
            assert rel_target and (ROOT / rel_target).is_file(), (
                f"{sid} 内部链接目标文件不存在: {rel_target}"
            )
        for field in (
            "name",
            "metric_or_scope",
            "license",
            "evidence_note",
            "version_or_date",
        ):
            assert str(item[field]).strip(), f"{sid} 的 {field} 不能为空"
        # 防外部报告提取残留的标记与分段编号（拼接写法避免脚本自匹配）
        blob = json.dumps(item, ensure_ascii=False)
        leak_tokens = [
            "<report" + " id=",
            "[span" + "_",
            "snip" + "pet=",
            "Mod" + "e 1 思考",
        ]
        for tok in leak_tokens:
            assert tok not in blob, f"{sid} 含外部提取残留标记: {tok}"
    return n_ver, n_demo, n_pend


def repo_extra_checks(data: dict) -> None:
    """Bind manifest entries to src/factors.py registries and model calls."""
    import re as _re
    import hashlib as _hashlib
    import sys as _sys

    if str(ROOT) not in _sys.path:
        _sys.path.insert(0, str(ROOT))
    from src.factors import (
        FUEL_FACTORS,
        GRID_FACTORS,
        GRID_FACTORS_2022_HISTORICAL,
        HISTORICAL_FUEL_FACTORS_2011,
    )
    from src.ppa_roi import compute_green_power_roi_matrix as _roi_matrix

    by_id = {s["id"]: s for s in data["sources"]}

    # 1. model_values.grid_keys reconciliation against GRID_FACTORS
    for item in data["sources"]:
        mv = item.get("model_values") or {}
        grid_keys = mv.get("grid_keys") if isinstance(mv, dict) else None
        if not isinstance(grid_keys, dict):
            continue
        for key, val in grid_keys.items():
            assert key in GRID_FACTORS, f"未知 GRID_FACTORS 键: {key}"
            assert GRID_FACTORS[key].ef_tco2_per_mwh == val, f"{key} 因子与来源表不一致"
            year = GRID_FACTORS[key].year
            if key.endswith("_2022"):
                assert year == 2022
            elif key.endswith("_2023"):
                assert year == 2023
            elif key.endswith("_2024"):
                assert year == 2024

    # 2. boundary completeness & no CC tag on government documents
    for item in data["sources"]:
        if True:  # all manifest items must carry non-empty boundary
            assert isinstance(item.get("boundary"), str) and len(item["boundary"]) >= 6, (
                f"{item['id']} 缺少非空 boundary 说明（全条目强制守卫）"
            )
        if item["id"] in (
            "grid_national_2023",
            "grid_2023_national_regions",
            "grid_30_provinces_2023",
            "grid_residual_2023",
            "grid_fossil_2023",
            "grid_cfp_national_2024",
            "grid_cfp_generation_2024",
            "grid_cfp_td_loss_2024",
            "fuel_default_params",
        ):
            assert ("CC BY" not in item["license"]) and (
                "Creative Commons" not in item["license"]
            ), f"{item['id']} 政府文件不得标 Creative Commons 开放许可"

    # 3. Fuel 2025 verified baseline: full 11-item reconciliation with FUEL_FACTORS
    fdp = by_id["fuel_default_params"]
    assert fdp["verification_status"] == "已复核" and fdp["used_in_model"] is True
    mv_fuels = fdp["model_values"]["fuels"]
    assert set(mv_fuels) == set(FUEL_FACTORS) and len(FUEL_FACTORS) == 11
    for fkey, fval in mv_fuels.items():
        f = FUEL_FACTORS[fkey]
        assert (
            f.ncv_gj_per_unit == fval["ncv"]
            and f.carbon_content_tc_per_gj == fval["cc"]
            and f.oxidation_rate == fval["of"]
        )
        assert f.unit == fval["unit"]
        assert abs(f.ef_tco2_per_unit - fval["ef_exact"]) < 1e-12
        assert round(f.ef_tco2_per_unit, 4) == fval["ef_rounded4"]
    expected_oilgas4 = {
        "gasoline": 2.9848,
        "diesel": 3.1591,
        "crude_oil": 3.0665,
        "fuel_oil": 3.2505,
        "lpg": 3.1646,
        "natural_gas": 21.8403,
    }
    for k, v4 in expected_oilgas4.items():
        assert (
            round(FUEL_FACTORS[k].ef_tco2_per_unit, 4) == v4
            and FUEL_FACTORS[k].oxidation_rate == 1.0
        )
    assert "raw_coal" not in FUEL_FACTORS, "演示原煤不得留在默认 FUEL_FACTORS"

    # 4. Historical 2011 fuel & 2022 grid groups isolated with used_in_model=false
    fhist = by_id["fuel_2011_historical_params"]
    assert fhist["verification_status"] == "演示参数" and fhist["used_in_model"] is False
    assert len(HISTORICAL_FUEL_FACTORS_2011) == 7 and "raw_coal" in HISTORICAL_FUEL_FACTORS_2011
    for k, v in fhist["model_values"]["historical_fuels"].items():
        f = HISTORICAL_FUEL_FACTORS_2011[k]
        assert abs(f.ef_tco2_per_unit - v["ef_exact"]) < 1e-12
    ghist = by_id["grid_2022_historical"]
    assert ghist["used_in_model"] is False
    for zh_name, val in ghist["model_values"]["provinces_zh"].items():
        matches = [
            g
            for g in GRID_FACTORS_2022_HISTORICAL.values()
            if g.level == "省级" and g.name_zh.startswith(zh_name + " ")
        ]
        assert len(matches) == 1 and matches[0].ef_tco2_per_mwh == val

    # 5. Hand-calculation formula binding
    h = by_id["bituminous_coal_ef_hand_formula"]
    assert h["verification_status"] == "已复核" and h["used_in_model"] is True
    assert (
        "NCV" in h["metric_or_scope"]
        and "CC" in h["metric_or_scope"]
        and "OF" in h["metric_or_scope"]
        and "44/12" in h["metric_or_scope"]
    )
    hm = h["model_values"]
    hkey = hm.get("key", "bituminous_coal")
    ff = FUEL_FACTORS[hkey]
    assert (
        ff.ncv_gj_per_unit == hm["ncv"]
        and ff.carbon_content_tc_per_gj == hm["cc"]
        and ff.oxidation_rate == hm["of"]
    )
    hand = ff.ncv_gj_per_unit * ff.carbon_content_tc_per_gj * ff.oxidation_rate * (44.0 / 12.0)
    assert abs(hand - ff.ef_tco2_per_unit) < 1e-12
    assert abs(hm["ef_exact"] - ff.ef_tco2_per_unit) < 1e-12
    assert h["value"] == round(ff.ef_tco2_per_unit, 4)

    # 6. 30-province 2023 table + src/factors.py SHA-256 + README/manifest text SHA anti-drift
    e30 = by_id.get("grid_30_provinces_2023")
    assert (
        e30 is not None
        and e30.get("used_in_model") is True
        and e30.get("verification_status") == "已复核"
    )
    m30 = e30.get("model_values") or {}
    provs = m30.get("provinces_zh")
    assert isinstance(provs, dict) and len(provs) == 30, "provinces_zh 必须恰含 30 省"
    for zh_name, val in provs.items():
        matches = [
            g
            for g in GRID_FACTORS.values()
            if g.level == "省级" and g.name_zh.split(" (")[0] == zh_name
        ]
        assert len(matches) == 1, f"{zh_name} 在默认 GRID_FACTORS 省级中不唯一（应仅剩2023版）"
        assert matches[0].ef_tco2_per_mwh == val, (
            f"{zh_name} 省值 {val} 与代码 {matches[0].ef_tco2_per_mwh} 不一致"
        )
    assert sum(1 for g in GRID_FACTORS.values() if g.level == "省级") == 30
    assert (
        provs["云南"] == GRID_FACTORS["prov_yunnan_2023"].ef_tco2_per_mwh
        and GRID_FACTORS["prov_yunnan_2023"].ef_tco2_per_mwh != 0.1073
    )

    assert m30.get("src_factors_path") == "src/factors.py"
    fp = ROOT / m30["src_factors_path"]
    assert fp.is_file()
    actual_sha = _hashlib.sha256(fp.read_bytes()).hexdigest()
    expected_sha = m30.get("src_factors_sha256")
    assert (
        isinstance(expected_sha, str) and len(expected_sha) == 64 and expected_sha == actual_sha
    ), f"src_factors_sha256 与实际文件不一致: manifest={expected_sha} actual={actual_sha}"
    assert expected_sha in json.dumps(data, ensure_ascii=False), (
        "model_values 文件哈希未进入 manifest 文本"
    )
    assert actual_sha in _re.findall(r"\b[0-9a-fA-F]{64}\b", e30.get("download_method", "")), (
        "download_method 文本中的 SHA-256 与实际文件不一致"
    )
    for _hex in _re.findall(r"\b[0-9a-fA-F]{64}\b", e30.get("evidence_note", "")):
        assert _hex.lower() == expected_sha, f"evidence_note 文本 SHA-256 {_hex} 与实际不一致"
    _readme_text = (ROOT / "README.md").read_text(encoding="utf-8")
    _readme_sha_checked = 0
    for _line in _readme_text.splitlines():
        if "src/factors.py" in _line and "SHA-256" in _line:
            for _hex in _re.findall(r"\b[0-9a-fA-F]{64}\b", _line):
                _readme_sha_checked += 1
                assert _hex.lower() == expected_sha, (
                    f"README 文本中 src/factors.py 的 SHA-256 {_hex} 与实算 {expected_sha} 不一致"
                )
    assert _readme_sha_checked >= 1, "README 未找到可校验的 src/factors.py SHA-256 文本"

    # 7. Negative result entry recomputed from live model
    eneg = by_id["negative_result_green_premium_yunnan_loss"]
    mv_neg = eneg["model_values"]
    assert eneg["used_in_model"] is False
    assert mv_neg["yunnan_grid_ef_tco2_per_mwh"] == GRID_FACTORS["prov_yunnan_2023"].ef_tco2_per_mwh
    roi_df = _roi_matrix(mv_neg["premium_yuan_per_mwh"], mv_neg["ets_price_yuan_per_t"])
    yn = roi_df[roi_df["省份"] == "云南"].iloc[0]
    assert yn["相对ETS碳价经济性"] == "偏贵(高于碳价)"
    assert (
        round(float(yn["隐含减排成本_元tCO2"]), 2)
        == mv_neg["implied_abatement_cost_yuan_per_t_rounded"]
    )
    assert (
        int((roi_df["相对ETS碳价经济性"] == "偏贵(高于碳价)").sum())
        == mv_neg["expensive_province_count"]
    )
    net_calc = round(
        GRID_FACTORS["prov_yunnan_2023"].ef_tco2_per_mwh * mv_neg["ets_price_yuan_per_t"]
        - mv_neg["premium_yuan_per_mwh"],
        4,
    )
    saving_calc = round(
        GRID_FACTORS["prov_yunnan_2023"].ef_tco2_per_mwh * mv_neg["ets_price_yuan_per_t"], 4
    )
    assert (
        abs(net_calc - mv_neg["net_benefit_yuan_per_mwh"]) < 1e-9
        and net_calc == eneg["value"]
        and net_calc < 0
    )
    assert abs(saving_calc - mv_neg["carbon_saving_yuan_per_mwh"]) < 1e-9
    assert (
        f"{saving_calc:.4f}" in eneg["metric_or_scope"]
        and f"{net_calc:.4f}" in eneg["metric_or_scope"]
    )

    # kerosene pending arithmetic guard (CC value change must fail)
    kp = by_id.get("kerosene_ncv_pending")
    assert kp is not None and kp["verification_status"] == "待核验" and kp["used_in_model"] is False
    k_nvcs = kp["model_values"]["ncv_candidates_gj_per_t"]
    k_efs = [round(ncv / 1000.0 * 19.6 * 1.0 * 44.0 / 12.0, 4) for ncv in k_nvcs]
    assert kp["model_values"]["cc_other_kerosene_tc_per_tj"] == 19.6 and k_efs == [3.0953, 3.216], (
        f"kerosene CC/NV/EF 对账失败: {k_efs}"
    )
    assert "3.0953 vs 3.2160" in kp["metric_or_scope"]

    check_b4_carbon_scenarios(data)


# dated-carbon dated carbon/CCER/GEC scenario anti-drift bindings (code module <-> manifest <-> verify constants)
_B4_CARBON_EXPECTED_VALUE = {
    "b4p_cea_2024_close": 97.49,
    "b4p_cea_2024_band": "69—106",
    "b4p_cea_2025_vwap": 62.36,
    "b4p_cea_2025_close": 74.63,
    "b4p_cea_2025_q1_3_band": "57—98",
    "b4p_cea_2025_07_auction": 75.17,
    "b4p_cea_2025_08_close": 69.3,
    "b4p_cea_2025_12_vwap": 65.43,
    "b4p_cea_2026_h1_qual": 80,
    "b4p_cea_2026_08_close": 97.9,
    "b4p_cea_auction_cum": 58.3,
    "b4p_cea_2024_vwap": 96.02,
    "b4p_cea_2024_listed_9806": 98.06,
    "b4p_ceq_p_cea04": 69.67,
    "b4p_ceq_p_cea09": 50.34,
    "b4p_ceq_p_cea11": 74.02,
    "b4p_ceq_p_cea13": 70.34,
    "b4p_ceq_p_cea14": 60.33,
    "b4p_ceq_p_cea15": 59.27,
    "b4p_ceq_p_cea17": None,
    "b4p_ceq_p_cea19": 88.12,
    "b4p_ceq_p_cea22": 93.34,
    "b4p_ceq_p_cea23": 68.37,
    "b4p_ceq_p_cea24": 91.33,
    "b4p_ceq_p_cea25": 89.12,
    "b4p_ceq_p_cea26": 88.19,
    "b4p_ceq_p_cea27": 90.37,
    "b4p_ceq_p_cea28": 91.29,
    "b4p_ceq_p_cea29": None,
    "b4p_ccer_2025_vwap": 70.76,
    "b4p_ccer_2025_band": "50.84—107.36",
    "b4p_ccer_solar_thermal_2025": 81.58,
    "b4p_ccer_offshore_wind_2025": 69.27,
    "b4p_ccer_20250818": 78.0,
    "b4p_ccer_2025_12_vwap": 85.0,
    "b4p_ccer_2026_h1_qual": 80,
    "b4p_ccer_20261222_listed": 87.74,
    "b4p_ccer_20261225_listed": 88.59,
    "b4p_ccer_20240122_firstday": 63.5074,
    "b4p_ccer_aug2026_8651": 86.51,
    "b4p_ccer_p_06": None,
    "b4p_ccer_p_14": 89.25,
    "b4p_ccer_p_15": None,
    "b4p_gec_2025_y2023_old": 0.72,
    "b4p_gec_2025_y2024": 2.12,
    "b4p_gec_2025_y2025": 5.57,
    "b4p_gec_2025-07_composite": 4.61,
    "b4p_gec_2025-08_composite": 5.66,
    "b4p_gec_2026_03_y2024": 2.08,
    "b4p_gec_2026_03_y2025": 5.95,
    "b4p_gec_2026_03_y2026": 7.76,
    "b4p_gec_2026_04_y2024": 1.12,
    "b4p_gec_2026_04_y2025": 4.63,
    "b4p_gec_2026_04_y2026": 5.84,
    "b4p_gec_2026_05_y2024": 1.03,
    "b4p_gec_2026_05_y2025": 4.31,
    "b4p_gec_2026_05_y2026": 5.76,
    "b4p_gec_2026_06_y2024": 1.29,
    "b4p_gec_2026_06_y2025": 4.05,
    "b4p_gec_2026_06_y2026": 5.96,
    "b4p_gec_2026_07_y2024": 0.83,
    "b4p_gec_2026_07_y2025": 3.26,
    "b4p_gec_2026_07_y2026": 6.1,
    "b4p_gec_2026_08_y2024": 0.61,
    "b4p_gec_2026_08_y2025": 3.21,
    "b4p_gec_2026_08_y2026": 6.32,
    "b4p_gec_2026_09_y2024": 0.56,
    "b4p_gec_2026_09_y2025": 1.6,
    "b4p_gec_2026_09_y2026": 6.16,
    "b4p_gec_2026_10_y2024": 0.59,
    "b4p_gec_2026_10_y2025": 2.34,
    "b4p_gec_2026_10_y2026": 5.92,
    "b4p_gec_index_2026_10": 186.2,
    "b4p_gec_index_2026_11": 226.7,
    "b4p_gec_p_15": None,
    "b4p_gec_p_16": 4.14,
    "b4p_gec_p_17": 0.33,
    "b4p_gec_p_18": 49.98,
    "b4p_gec_p_19": 1.15,
    "b4p_gec_p_21": 38.0,
    "b4p_loc_gd_20261215": 47.88,
    "b4p_loc_01_pending": 48.1,
    "b4p_loc_02_pending": 59.4,
    "b4p_loc_04_pending": 100.21,
    "b4p_loc_05_pending": 92.0,
    "b4p_loc_06_pending": 88.55,
    "b4p_loc_07_pending": 91.34,
    "b4p_loc_08_pending": 55.0,
    "b4p_loc_09_pending": 53.1,
    "b4p_loc_10_pending": 37.17,
    "b4p_loc_11_pending": 38.14,
    "b4p_loc_13_pending": 44.99,
    "b4p_loc_14_pending": 41.66,
    "b4p_loc_15_pending": 49.46,
    "b4p_loc_16_pending": 38.67,
    "b4p_loc_17_pending": 35.97,
    "b4p_loc_18_pending": 38.06,
    "b4p_loc_19_pending": 36.24,
    "b4p_loc_20_pending": 27.24,
    "b4p_loc_21_pending": 29.7,
    "b4p_loc_22_pending": 36.0,
    "b4p_loc_23_pending": 23.82,
    "b4p_loc_24_pending": 16.0,
    "b4p_loc_25_pending": 40.36,
    "b4p_fu_2025_11_cea": 51.51,
    "b4p_fu_2026_07_11_cea": 95.66,
    "b4p_fu_cea202612_track": 95.0,
    "b4p_fu_2026_12_cea": 90.62,
    "b4p_fu_2026_08_ccer": 91.67,
    "b4p_fu_2026_11_ccer": 94.97,
    "b4p_fu_p_02": 76.35,
    "b4p_fu_p_06": 79.75,
    "b4p_fu_p_09": 7.32,
    "b4p_fu_p_10": 3.01,
}

_B4_CARBON_EXPECTED_MV = {
    "b4p_cea_2024_close": {},
    "b4p_cea_2024_band": {"low": 69.0, "high": 106.0},
    "b4p_cea_2025_vwap": {"volume_100m_t": 2.35, "amount_100m_yuan": 146.3},
    "b4p_cea_2025_close": {},
    "b4p_cea_2025_q1_3_band": {"low": 57.0, "high": 98.0},
    "b4p_cea_2025_07_auction": {},
    "b4p_cea_2025_08_close": {},
    "b4p_cea_2025_12_vwap": {},
    "b4p_cea_2026_h1_qual": {},
    "b4p_cea_2026_08_close": {},
    "b4p_cea_auction_cum": {},
    "b4p_cea_2024_vwap": {},
    "b4p_cea_2024_listed_9806": {"amount_yi_yuan": 36.31, "volume_wan_t": 3702.74},
    "b4p_ceq_p_cea04": {"high": 106.02},
    "b4p_ceq_p_cea09": {"high": 97.01, "alt_daily_low": 38.11},
    "b4p_ceq_p_cea11": {"block_avg": 71.39, "low": 67.05, "high": 77.2},
    "b4p_ceq_p_cea13": {"open": 70.2, "high": 70.69, "low": 70.03},
    "b4p_ceq_p_cea14": {"open": 61.02, "high": 61.4, "low": 59.22},
    "b4p_ceq_p_cea15": {"block_amt_yi": 17.07, "auction_avg": 48.95, "low": 51.54, "high": 70.14},
    "b4p_ceq_p_cea17": {},
    "b4p_ceq_p_cea19": {"amount_yi": 15.21, "volume_wan_t": 1726.02, "high": 99.5},
    "b4p_ceq_p_cea22": {"amount_yi": 28.88, "volume_wan_t": 3093.94},
    "b4p_ceq_p_cea23": {"amount_yi": 656.99, "volume_yi_t": 9.61},
    "b4p_ceq_p_cea24": {"daily_close_avg": 91.69, "conflict_val": 92.17},
    "b4p_ceq_p_cea25": {"alt_to_1225": 89.11},
    "b4p_ceq_p_cea26": {"daily_close_avg": 89.5, "listing_avg": 89.66, "block_avg": 87.32},
    "b4p_ceq_p_cea27": {"open": 90.5, "high": 90.6, "low": 89.6},
    "b4p_ceq_p_cea28": {"change_pct": 1.02},
    "b4p_ceq_p_cea29": {},
    "b4p_ccer_2025_vwap": {},
    "b4p_ccer_2025_band": {"low": 50.84, "high": 107.36},
    "b4p_ccer_solar_thermal_2025": {},
    "b4p_ccer_offshore_wind_2025": {},
    "b4p_ccer_20250818": {},
    "b4p_ccer_2025_12_vwap": {},
    "b4p_ccer_2026_h1_qual": {},
    "b4p_ccer_20261222_listed": {"volume_t": 21508},
    "b4p_ccer_20261225_listed": {
        "block_derived": 89.19,
        "market_derived": 88.95,
        "derived_note": "derived: 成交额/成交量（大宗与全市场项）",
    },
    "b4p_ccer_20240122_firstday": {"amount_yuan": 23835280, "volume_t": 375315},
    "b4p_ccer_aug2026_8651": {},
    "b4p_ccer_p_06": {},
    "b4p_ccer_p_14": {},
    "b4p_ccer_p_15": {},
    "b4p_gec_2025_y2023_old": {},
    "b4p_gec_2025_y2024": {},
    "b4p_gec_2025_y2025": {},
    "b4p_gec_2025-07_composite": {"tier_prices": [0.54, 2.92, 6.88], "volume_wan": 3349},
    "b4p_gec_2025-08_composite": {"tier_prices": [0.23, 2.75, 8.1], "volume_wan": 3075},
    "b4p_gec_2026_03_y2024": {},
    "b4p_gec_2026_03_y2025": {},
    "b4p_gec_2026_03_y2026": {},
    "b4p_gec_2026_04_y2024": {},
    "b4p_gec_2026_04_y2025": {},
    "b4p_gec_2026_04_y2026": {},
    "b4p_gec_2026_05_y2024": {},
    "b4p_gec_2026_05_y2025": {},
    "b4p_gec_2026_05_y2026": {},
    "b4p_gec_2026_06_y2024": {},
    "b4p_gec_2026_06_y2025": {},
    "b4p_gec_2026_06_y2026": {},
    "b4p_gec_2026_07_y2024": {},
    "b4p_gec_2026_07_y2025": {},
    "b4p_gec_2026_07_y2026": {},
    "b4p_gec_2026_08_y2024": {},
    "b4p_gec_2026_08_y2025": {},
    "b4p_gec_2026_08_y2026": {},
    "b4p_gec_2026_09_y2024": {},
    "b4p_gec_2026_09_y2025": {},
    "b4p_gec_2026_09_y2026": {},
    "b4p_gec_2026_10_y2024": {},
    "b4p_gec_2026_10_y2025": {},
    "b4p_gec_2026_10_y2026": {},
    "b4p_gec_index_2026_10": {},
    "b4p_gec_index_2026_11": {},
    "b4p_gec_p_15": {},
    "b4p_gec_p_16": {},
    "b4p_gec_p_17": {},
    "b4p_gec_p_18": {},
    "b4p_gec_p_19": {},
    "b4p_gec_p_21": {},
    "b4p_loc_gd_20261215": {},
    "b4p_loc_01_pending": {},
    "b4p_loc_02_pending": {},
    "b4p_loc_04_pending": {},
    "b4p_loc_05_pending": {"low": 88.55, "high": 97.0},
    "b4p_loc_06_pending": {},
    "b4p_loc_07_pending": {},
    "b4p_loc_08_pending": {},
    "b4p_loc_09_pending": {},
    "b4p_loc_10_pending": {"low": 35.81, "high": 41.0},
    "b4p_loc_11_pending": {},
    "b4p_loc_13_pending": {"low": 42.21, "high": 46.95},
    "b4p_loc_14_pending": {},
    "b4p_loc_15_pending": {},
    "b4p_loc_16_pending": {},
    "b4p_loc_17_pending": {},
    "b4p_loc_18_pending": {},
    "b4p_loc_19_pending": {},
    "b4p_loc_20_pending": {},
    "b4p_loc_21_pending": {},
    "b4p_loc_22_pending": {},
    "b4p_loc_23_pending": {},
    "b4p_loc_24_pending": {},
    "b4p_loc_25_pending": {},
    "b4p_fu_2025_11_cea": {"low": 47.59, "mid": 51.51, "high": 55.42},
    "b4p_fu_2026_07_11_cea": {
        "m2026_07": 81.42,
        "m2026_08": 91.04,
        "m2026_09": 95.16,
        "m2026_10": 94.27,
        "m2026_11": 95.66,
    },
    "b4p_fu_cea202612_track": {
        "rep2026_07": 87.59,
        "rep2026_08": 91.59,
        "rep2026_09": 96.82,
        "rep2026_10": 95.64,
        "rep2026_11": 95.0,
    },
    "b4p_fu_2026_12_cea": {"low": 85.72, "mid": 90.62, "high": 95.53},
    "b4p_fu_2026_08_ccer": {"low": 87.33, "mid": 91.67, "high": 96.0},
    "b4p_fu_2026_11_ccer": {"low": 92.19, "mid": 94.97, "high": 97.75},
    "b4p_fu_p_02": {"low": 72.5, "mid": 76.35, "high": 80.22},
    "b4p_fu_p_06": {"low": 74.8, "mid": 79.75, "high": 84.7},
    "b4p_fu_p_09": {"centralized": 7.32, "distributed": 7.15},
    "b4p_fu_p_10": {"centralized": 3.01, "distributed": 2.4, "biomass": 1.22},
}


def check_b4_carbon_scenarios(data: dict) -> None:
    """Verify dated-carbon carbon scenarios: boundary non-empty, trace-only status, code & manifest triple lock."""
    import importlib

    b4 = [s for s in data["sources"] if s.get("audit_pack") == "carbon_price"]
    assert len(b4) == len(_B4_CARBON_EXPECTED_VALUE), (
        f"带日期情景碳包条目数不符: {len(b4)} != {len(_B4_CARBON_EXPECTED_VALUE)}"
    )
    by_id = {s["id"]: s for s in b4}
    for item in data["sources"]:
        if item.get("audit_pack") or "boundary" in item:
            assert isinstance(item.get("boundary"), str) and len(item["boundary"].strip()) >= 6, (
                f"{item['id']} boundary 为空或过短"
            )
        if (
            str(item.get("audit_grade", "")).startswith("待核验")
            or item.get("verification_status") == "待核验"
        ):
            assert item["used_in_model"] is False, (
                f"待核验条目 {item['id']} 严禁 used_in_model:true"
            )
    # All dated-carbon carbon price entries stay out of baseline model (used_in_model is False)
    for s in b4:
        assert s["used_in_model"] is False, (
            f"带日期情景碳价/CCER/绿证情景条目 {s['id']} 只作带日期情景/留痕，不得进基准模型"
        )
        assert s["version_or_date"] and any(ch.isdigit() for ch in str(s["version_or_date"])), (
            f"{s['id']} 缺少日期/期间"
        )
        assert s["price_kind"], f"{s['id']} 缺少 price_kind（收盘价与均价分字段）"
        if s["verification_status"] == "已复核" and s.get("price_kind") == "方式竞价均价":
            assert s.get("derived") == "成交额/成交量", f"{s['id']} 竞价推算均价须标 derived"
        assert s["value"] == _B4_CARBON_EXPECTED_VALUE[s["id"]], (
            f"{s['id']} manifest value 被改动: {s['value']} != {_B4_CARBON_EXPECTED_VALUE[s['id']]}"
        )
        assert s["model_values"] == _B4_CARBON_EXPECTED_MV[s["id"]], (
            f"{s['id']} manifest model_values 被改动"
        )

    # import local price_scenarios module
    for rel in ("src", "."):
        p = str(ROOT / rel)
        if p not in sys.path:
            sys.path.insert(0, p)
    ps = importlib.import_module("price_scenarios")
    # point scenarios keys must map 1:1 to manifest value (or GEC vintage values)
    manifest_vals_by_key = {}
    for s in b4:
        for k, v in (s.get("model_values") or {}).items():
            if isinstance(v, (int, float)):
                manifest_vals_by_key.setdefault(s["id"], {})[k] = v
    # verify official scenario values match corresponding manifest entries via URL + value presence or exact id map
    matched_official = 0
    manifest_by_ref_and_val = [(s["audit_ref"], s["value"], s) for s in b4]
    for key, sc in ps.OFFICIAL_PRICE_SCENARIOS.items():
        assert sc["value"] is not None and sc["date_or_period"] and sc["source_tier"], key
        # each official scenario value & date must appear in manifest among its source rows
        ok = any(
            val == sc["value"] and s["url"] == sc["url"] for _, val, s in manifest_by_ref_and_val
        )
        assert ok, (
            f"代码 OFFICIAL_PRICE_SCENARIOS[{key}]={sc['value']} 在 manifest 中无对应同值同 URL 条目"
        )
        matched_official += 1
    assert matched_official == len(ps.OFFICIAL_PRICE_SCENARIOS)
    for key, band in ps.SENSITIVITY_BANDS.items():
        assert band.get("date_or_period"), f"敏感性带 {key} 缺日期/期间"
        for mv_key in ("low", "high"):
            if mv_key in band:
                assert any(
                    s["model_values"].get(mv_key) == band[mv_key]
                    for s in b4
                    if s.get("audit_grade", "").startswith("可用")
                ), f"敏感性带 {key}.{mv_key} 与 manifest 不一致"
    # 5% cap & old-vintage guard self-tests
    assert ps.CCER_OFFSET_LIMIT_RATIO == 0.05
    cost = ps.ccer_offset_cost_yuan(10000.0, 500.0, 70.76)
    assert abs(cost["offset_cost_yuan"] - 500.0 * cost["unit_price_yuan_per_t"]) < 1e-6
    try:
        ps.ccer_offset_cost_yuan(10000.0, 500.1, 70.76)
        raise AssertionError("5% CCER offset cap not enforced")
    except ValueError:
        pass
    check_price_scenario_locks(data, "price_scenarios")
    try:
        ps.gec_price_for_new_project("2026-10", 2024)
        raise AssertionError("old-vintage GEC used for new project was not blocked")
    except ValueError:
        pass


# Dated carbon scenario anti-drift snapshots (code module <-> manifest <-> verify constants)
_EXPECTED_GEC_FLAT = {
    "gec_2025_annual_vintage_2023.is_current_vintage": False,
    "gec_2025_annual_vintage_2023.source_tier": "L1",
    "gec_2025_annual_vintage_2023.value": 0.72,
    "gec_2025_annual_vintage_2024.is_current_vintage": False,
    "gec_2025_annual_vintage_2024.source_tier": "L1",
    "gec_2025_annual_vintage_2024.value": 2.12,
    "gec_2025_annual_vintage_2025.is_current_vintage": True,
    "gec_2025_annual_vintage_2025.source_tier": "L1",
    "gec_2025_annual_vintage_2025.value": 5.57,
    "gec_2026_03_vintage_2024.is_current_vintage": False,
    "gec_2026_03_vintage_2024.source_tier": "L1",
    "gec_2026_03_vintage_2024.value": 2.08,
    "gec_2026_03_vintage_2025.is_current_vintage": False,
    "gec_2026_03_vintage_2025.source_tier": "L1",
    "gec_2026_03_vintage_2025.value": 5.95,
    "gec_2026_03_vintage_2026.is_current_vintage": True,
    "gec_2026_03_vintage_2026.source_tier": "L1",
    "gec_2026_03_vintage_2026.value": 7.76,
    "gec_2026_04_vintage_2024.is_current_vintage": False,
    "gec_2026_04_vintage_2024.source_tier": "L1",
    "gec_2026_04_vintage_2024.value": 1.12,
    "gec_2026_04_vintage_2025.is_current_vintage": False,
    "gec_2026_04_vintage_2025.source_tier": "L1",
    "gec_2026_04_vintage_2025.value": 4.63,
    "gec_2026_04_vintage_2026.is_current_vintage": True,
    "gec_2026_04_vintage_2026.source_tier": "L1",
    "gec_2026_04_vintage_2026.value": 5.84,
    "gec_2026_05_vintage_2024.is_current_vintage": False,
    "gec_2026_05_vintage_2024.source_tier": "L1",
    "gec_2026_05_vintage_2024.value": 1.03,
    "gec_2026_05_vintage_2025.is_current_vintage": False,
    "gec_2026_05_vintage_2025.source_tier": "L1",
    "gec_2026_05_vintage_2025.value": 4.31,
    "gec_2026_05_vintage_2026.is_current_vintage": True,
    "gec_2026_05_vintage_2026.source_tier": "L1",
    "gec_2026_05_vintage_2026.value": 5.76,
    "gec_2026_06_vintage_2024.is_current_vintage": False,
    "gec_2026_06_vintage_2024.source_tier": "L1",
    "gec_2026_06_vintage_2024.value": 1.29,
    "gec_2026_06_vintage_2025.is_current_vintage": False,
    "gec_2026_06_vintage_2025.source_tier": "L1",
    "gec_2026_06_vintage_2025.value": 4.05,
    "gec_2026_06_vintage_2026.is_current_vintage": True,
    "gec_2026_06_vintage_2026.source_tier": "L1",
    "gec_2026_06_vintage_2026.value": 5.96,
    "gec_2026_07_vintage_2024.is_current_vintage": False,
    "gec_2026_07_vintage_2024.source_tier": "L1",
    "gec_2026_07_vintage_2024.value": 0.83,
    "gec_2026_07_vintage_2025.is_current_vintage": False,
    "gec_2026_07_vintage_2025.source_tier": "L1",
    "gec_2026_07_vintage_2025.value": 3.26,
    "gec_2026_07_vintage_2026.is_current_vintage": True,
    "gec_2026_07_vintage_2026.source_tier": "L1",
    "gec_2026_07_vintage_2026.value": 6.1,
    "gec_2026_08_vintage_2024.is_current_vintage": False,
    "gec_2026_08_vintage_2024.source_tier": "L1",
    "gec_2026_08_vintage_2024.value": 0.61,
    "gec_2026_08_vintage_2025.is_current_vintage": False,
    "gec_2026_08_vintage_2025.source_tier": "L1",
    "gec_2026_08_vintage_2025.value": 3.21,
    "gec_2026_08_vintage_2026.is_current_vintage": True,
    "gec_2026_08_vintage_2026.source_tier": "L1",
    "gec_2026_08_vintage_2026.value": 6.32,
    "gec_2026_09_vintage_2024.is_current_vintage": False,
    "gec_2026_09_vintage_2024.source_tier": "L1",
    "gec_2026_09_vintage_2024.value": 0.56,
    "gec_2026_09_vintage_2025.is_current_vintage": False,
    "gec_2026_09_vintage_2025.source_tier": "L1",
    "gec_2026_09_vintage_2025.value": 1.6,
    "gec_2026_09_vintage_2026.is_current_vintage": True,
    "gec_2026_09_vintage_2026.source_tier": "L1",
    "gec_2026_09_vintage_2026.value": 6.16,
    "gec_2026_10_vintage_2024.is_current_vintage": False,
    "gec_2026_10_vintage_2024.source_tier": "L1",
    "gec_2026_10_vintage_2024.value": 0.59,
    "gec_2026_10_vintage_2025.is_current_vintage": False,
    "gec_2026_10_vintage_2025.source_tier": "L1",
    "gec_2026_10_vintage_2025.value": 2.34,
    "gec_2026_10_vintage_2026.is_current_vintage": True,
    "gec_2026_10_vintage_2026.source_tier": "L1",
    "gec_2026_10_vintage_2026.value": 5.92,
}
_EXPECTED_BAND_FLAT = {
    "b4p_fu_2025_11_cea.band_values.high": 55.42,
    "b4p_fu_2025_11_cea.band_values.low": 47.59,
    "b4p_fu_2025_11_cea.band_values.mid": 51.51,
    "b4p_fu_2025_11_cea.source_tier": "L2",
    "b4p_fu_2026_07_11_cea.band_values.m2026_07": 81.42,
    "b4p_fu_2026_07_11_cea.band_values.m2026_08": 91.04,
    "b4p_fu_2026_07_11_cea.band_values.m2026_09": 95.16,
    "b4p_fu_2026_07_11_cea.band_values.m2026_10": 94.27,
    "b4p_fu_2026_07_11_cea.band_values.m2026_11": 95.66,
    "b4p_fu_2026_07_11_cea.source_tier": "L2",
    "b4p_fu_2026_08_ccer.band_values.high": 96.0,
    "b4p_fu_2026_08_ccer.band_values.low": 87.33,
    "b4p_fu_2026_08_ccer.band_values.mid": 91.67,
    "b4p_fu_2026_08_ccer.source_tier": "L2",
    "b4p_fu_2026_11_ccer.band_values.high": 97.75,
    "b4p_fu_2026_11_ccer.band_values.low": 92.19,
    "b4p_fu_2026_11_ccer.band_values.mid": 94.97,
    "b4p_fu_2026_11_ccer.source_tier": "L2",
    "b4p_fu_2026_12_cea.band_values.high": 95.53,
    "b4p_fu_2026_12_cea.band_values.low": 85.72,
    "b4p_fu_2026_12_cea.band_values.mid": 90.62,
    "b4p_fu_2026_12_cea.source_tier": "L2",
    "b4p_fu_cea202612_track.band_values.rep2026_07": 87.59,
    "b4p_fu_cea202612_track.band_values.rep2026_08": 91.59,
    "b4p_fu_cea202612_track.band_values.rep2026_09": 96.82,
    "b4p_fu_cea202612_track.band_values.rep2026_10": 95.64,
    "b4p_fu_cea202612_track.band_values.rep2026_11": 95.0,
    "b4p_fu_cea202612_track.source_tier": "L2",
    "ccer_2025_daily_avg_band.high": 107.36,
    "ccer_2025_daily_avg_band.low": 50.84,
    "ccer_2025_daily_avg_band.source_tier": "L1",
    "ccer_20261225_market_derived.source_tier": "L1",
    "ccer_20261225_market_derived.value": 88.95,
    "ccer_2026_h1_qual.approx": 80.0,
    "ccer_2026_h1_qual.source_tier": "L1",
    "cea_2024_close_band.high": 106.0,
    "cea_2024_close_band.low": 69.0,
    "cea_2024_close_band.source_tier": "L1",
    "cea_2025_q1_3_close_band.high": 98.0,
    "cea_2025_q1_3_close_band.low": 57.0,
    "cea_2025_q1_3_close_band.source_tier": "L1",
    "cea_ccer_2026_h1_qual.approx": 80.0,
    "cea_ccer_2026_h1_qual.source_tier": "L1",
    "gec_price_index_2026_10.points": 186.2,
    "gec_price_index_2026_10.source_tier": "L1",
    "gec_price_index_2026_11.points": 226.7,
    "gec_price_index_2026_11.source_tier": "L1",
}
_EXPECTED_OFF_FLAT = {
    "ccer_day_2025_08_18.derived": "",
    "ccer_day_2025_08_18.value": 78.0,
    "ccer_listed_2026_12_22.derived": "",
    "ccer_listed_2026_12_22.value": 87.74,
    "ccer_listed_2026_12_25.derived": "",
    "ccer_listed_2026_12_25.value": 88.59,
    "ccer_offshore_wind_2025.derived": "",
    "ccer_offshore_wind_2025.value": 69.27,
    "ccer_solar_thermal_2025.derived": "",
    "ccer_solar_thermal_2025.value": 81.58,
    "ccer_vwap_2025.derived": "",
    "ccer_vwap_2025.value": 70.76,
    "ccer_vwap_2025_12.derived": "",
    "ccer_vwap_2025_12.value": 85.0,
    "cea_auction_2025_07_16.derived": "成交额/成交量",
    "cea_auction_2025_07_16.value": 75.17,
    "cea_auction_cum_2026_08.derived": "成交额/成交量",
    "cea_auction_cum_2026_08.value": 58.3,
    "cea_close_2024_12_31.derived": "",
    "cea_close_2024_12_31.value": 97.49,
    "cea_close_2025_08_31.derived": "",
    "cea_close_2025_08_31.value": 69.3,
    "cea_close_2025_12_31.derived": "",
    "cea_close_2025_12_31.value": 74.63,
    "cea_close_2026_08_31.derived": "",
    "cea_close_2026_08_31.value": 97.9,
    "cea_vwap_2024.derived": "成交额/成交量",
    "cea_vwap_2024.value": 96.02,
    "cea_vwap_2025.derived": "",
    "cea_vwap_2025.value": 62.36,
    "cea_vwap_2025_12.derived": "",
    "cea_vwap_2025_12.value": 65.43,
    "gdea_snapshot_2026_12_15.derived": "",
    "gdea_snapshot_2026_12_15.value": 47.88,
}


def _iter_strings(obj):
    if isinstance(obj, str):
        yield obj
    elif isinstance(obj, dict):
        for v in obj.values():
            yield from _iter_strings(v)
    elif isinstance(obj, list):
        for v in obj:
            yield from _iter_strings(v)


_EXPECTED_CARBON_UNITTEST_COUNT = 28


def check_price_scenario_locks(data: dict, module_name: str) -> None:
    """Lock GEC_BY_VINTAGE, SENSITIVITY_BANDS and OFFICIAL_PRICE_SCENARIOS against drift."""
    import datetime as _dt
    import importlib as _il
    import re as _re

    ps = _il.import_module(module_name)

    # Remove GEC keys that overlap naming-wise by comparing each registry against its own subset explicitly
    diffs = []
    for label, got, exp in (
        ("GEC_BY_VINTAGE", flat_map_g(ps.GEC_BY_VINTAGE), _EXPECTED_GEC_FLAT),
        ("SENSITIVITY_BANDS", flat_map_b(ps.SENSITIVITY_BANDS), _EXPECTED_BAND_FLAT),
        ("OFFICIAL_PRICE_SCENARIOS", flat_map_off(ps.OFFICIAL_PRICE_SCENARIOS), _EXPECTED_OFF_FLAT),
    ):
        if got != exp:
            for k in sorted(set(got) | set(exp)):
                if got.get(k) != exp.get(k):
                    diffs.append(f"{label}:{k}={got.get(k)!r} (期望 {exp.get(k)!r})")
    assert not diffs, f"price_scenarios 防漂移锁触发（代码被改动）：{diffs[:6]}"

    by_id = {s["id"]: s for s in data["sources"]}
    # Full non-empty boundary guard for every manifest entry
    for s in data["sources"]:
        assert isinstance(s.get("boundary"), str) and len(s["boundary"].strip()) >= 6, (
            f"{s['id']} 缺少非空 boundary"
        )

    # Fudan bands: code band_values == manifest model_values, tier L2, used_in_model False
    for key, band in ps.SENSITIVITY_BANDS.items():
        assert band.get("source_tier") == "L2" if key.startswith("b4p_fu_") else True, key
        if key.startswith("b4p_fu_"):
            assert band["band_values"] == by_id[key]["model_values"], (
                f"复旦 band {key} 的 band_values 与 manifest model_values 不一致"
            )
            assert by_id[key]["source_tier"] == "L2" and by_id[key]["used_in_model"] is False

    # Official 88.59 listed average is directly published, not derived
    assert ps.OFFICIAL_PRICE_SCENARIOS["ccer_listed_2026_12_25"]["derived"] == ""
    assert by_id["b4p_ccer_20261225_listed"]["derived"] == ""

    # Calendar date validity across all manifest strings and code scenario strings
    date_re = _re.compile(r"(?<!\d)(\d{4})-(\d{2})-(\d{2})(?!\d)")
    for src_label, blob in (
        ("manifest", data["sources"]),
        ("price_scenarios", [ps.OFFICIAL_PRICE_SCENARIOS, ps.SENSITIVITY_BANDS, ps.GEC_BY_VINTAGE]),
    ):
        for txt in _iter_strings(blob):
            for m in date_re.finditer(txt):
                y, mo, da = (int(x) for x in m.groups())
                try:
                    _dt.date(y, mo, da)
                except ValueError as exc:
                    raise AssertionError(f"{src_label} 含不存在的日历日期 {m.group(0)}") from exc
            span_m = _re.search(r"(\d{4}-\d{2}-\d{2})\s*至\s*(\d{4}-\d{2}-\d{2})", txt)
            if span_m:
                assert span_m.group(1) <= span_m.group(2), f"{src_label} 起止日期倒置: {txt}"
    for sub in ps.GEC_BY_VINTAGE.values():
        mo_s = str(sub.get("month", ""))
        mm = _re.fullmatch(r"(\d{4})-(\d{2})", mo_s)
        if mm:
            assert 1 <= int(mm.group(2)) <= 12, f"非法月份: {mo_s}"

    # Pending CEA four values stay in trace-only manifest rows, never in dated scenario registry
    cea25, cea26 = by_id["b4p_ceq_p_cea25"], by_id["b4p_ceq_p_cea26"]
    cea27, cea28 = by_id["b4p_ceq_p_cea27"], by_id["b4p_ceq_p_cea28"]
    assert cea25["model_values"]["alt_to_1225"] == 89.11 and cea26["value"] == 88.19
    assert cea27["value"] == 90.37 and cea28["value"] == 91.29
    for row in (cea25, cea26, cea27, cea28):
        assert row["used_in_model"] is False and row["verification_status"] == "待核验"
    off_vals = {v["value"] for v in ps.OFFICIAL_PRICE_SCENARIOS.values()}
    assert not (off_vals & {89.11, 88.19, 90.37, 91.29}), "待核验 CEA 值严禁混入带日期情景库"
    rt = (ROOT / "README.md").read_text(encoding="utf-8")
    assert (
        f"{_EXPECTED_CARBON_UNITTEST_COUNT} 项单元测试" in rt and "24 " + "项单元测试" not in rt
    ), "README unittest 计数声明不符"
    for anchor in (
        "CEA 四值降级留痕说明",
        "未入带日期情景库",
        "b4p_ceq_p_cea25",
        "89.11",
        "88.19",
        "90.37",
        "91.29",
    ):
        assert anchor in rt, f"README 缺少 CEA 降级留痕说明锚点: {anchor}"

    # Self-tests for scenario functions & parameter honouring
    c1 = ps.ccer_offset_cost_yuan(10000.0, 500.0, 71.23)
    assert (
        abs(c1["unit_price_yuan_per_t"] - 71.23) < 1e-12
        and abs(c1["offset_cost_yuan"] - 35615.0) < 1e-6
    )
    c2 = ps.ccer_offset_cost_yuan(10000.0, 500.0)
    assert abs(c2["unit_price_yuan_per_t"] - 70.76) < 1e-12
    c3 = ps.ccer_offset_cost_yuan(10000.0, 500.0, None, scenario_key="cea_vwap_2025")
    assert abs(c3["unit_price_yuan_per_t"] - 62.36) < 1e-12
    assert ps.gec_price_for_new_project("2025", 2025)["value"] == 5.57
    assert ps.gec_price_for_new_project("2026-10", 2026)["value"] == 5.92


def flat_map_g(d):
    return {
        f"{k}.{f}": sub[f]
        for k, sub in d.items()
        for f in ("value", "is_current_vintage", "source_tier")
    }


def flat_map_b(d):
    out = {}
    for k, sub in d.items():
        out[f"{k}.source_tier"] = sub.get("source_tier", "")
        for fk in ("low", "high", "mid", "approx", "points", "value"):
            if fk in sub:
                out[f"{k}.{fk}"] = sub[fk]
        for bk, bv in (sub.get("band_values") or {}).items():
            out[f"{k}.band_values.{bk}"] = bv
    return out


def flat_map_off(d):
    return {
        **{f"{k}.value": sub["value"] for k, sub in d.items()},
        **{f"{k}.derived": sub.get("derived", "") for k, sub in d.items()},
    }


def _replace_or_insert_block(readme_text: str, full_block: str, anchor_h2: str) -> str:
    """若 README 已有标记块则原地替换；否则插入指定 H2 小节末尾（幂等）。"""
    if BEGIN in readme_text and END in readme_text:
        i = readme_text.index(BEGIN)
        j = readme_text.index(END, i) + len(END)
        return readme_text[:i] + full_block + readme_text[j:]
    assert anchor_h2 in readme_text, f"README 找不到插入锚点标题: {anchor_h2}"
    h = readme_text.index(anchor_h2)
    nxt = readme_text.find("\n## ", h + len(anchor_h2))
    if nxt == -1:
        return readme_text.rstrip() + "\n\n" + full_block + "\n"
    return readme_text[:nxt].rstrip() + "\n\n" + full_block + "\n" + readme_text[nxt:]


def check_all() -> str:
    """执行离线全量校验，返回标准通过摘要字符串。"""
    data = load_data()
    n_ver, n_demo, n_pend = validate_data(data)
    repo_extra_checks(data)
    readme = README_PATH.read_text(encoding="utf-8")
    expected_block = render_full_block(data)
    assert BEGIN in readme and END in readme, "README 缺少 DATA_SOURCE_TABLE 标记块"
    i = readme.index(BEGIN)
    j = readme.index(END, i) + len(END)
    assert readme[i:j] == expected_block, (
        "README 来源表与 docs/data_sources.json 不一致，请运行 --update-readme"
    )
    # 禁止本机绝对路径泄露
    assert ("/" + "home/user/") not in json.dumps(data, ensure_ascii=False), "来源表含本机绝对路径"
    slug = data.get("slug", "repo")
    return (
        f"DATA_SOURCE_CHECK_PASS repo={slug} "
        f"sources={len(data['sources'])} verified={n_ver} demo={n_demo} pending={n_pend}"
    )


def online_probe() -> None:
    """人工可选联网探测：仅打印官方来源 URL 的 HTTP 可达状态，不修改仓库文件。"""
    data = load_data()
    for item in data["sources"]:
        if item["verification_status"] != "已复核":
            continue
        url = item["url"]
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (data-source-check)"})
        try:
            with urllib.request.urlopen(req, timeout=15) as resp:
                print(f"[{resp.status}] {item['id']} {url}")
        except Exception as exc:  # noqa: BLE001 - 人工诊断脚本打印原因即可
            print(f"[UNREACHABLE] {item['id']} {url} -> {type(exc).__name__}: {exc}")


def main() -> None:
    """命令行入口：互斥选择离线检查、README 更新或在线探测。"""
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--check", action="store_true", help="离线校验 schema、常量与 README 同源")
    group.add_argument(
        "--update-readme", action="store_true", help="根据 JSON 幂等回写 README 标记块"
    )
    group.add_argument(
        "--online", action="store_true", help="联网探测已复核官方链接可达性（不写文件）"
    )
    parser.add_argument(
        "--anchor-h2", default="", help="首次插入 README 来源表时的目标 H2 标题原文"
    )
    args = parser.parse_args()
    if args.update_readme:
        assert args.anchor_h2, "--update-readme 首次插入需指定 --anchor-h2"
        text = README_PATH.read_text(encoding="utf-8")
        new_text = _replace_or_insert_block(text, render_full_block(load_data()), args.anchor_h2)
        README_PATH.write_text(new_text, encoding="utf-8")
        print(check_all())
    elif args.online:
        online_probe()
    else:
        print(check_all())


if __name__ == "__main__":
    main()
