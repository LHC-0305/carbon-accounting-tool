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
            val_unit = str(item["value"])
            if item["unit"] and str(item["unit"]) not in val_unit:
                val_unit = f"{val_unit} {item['unit']}".strip()
            scope = f"{item['metric_or_scope']}（{val_unit}）"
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
        assert isinstance(item["used_in_model"], bool), (
            f"{sid} used_in_model 必须是布尔值"
        )
        assert isinstance(item["is_point_in_time"], bool), (
            f"{sid} is_point_in_time 必须是布尔值"
        )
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
        assert url.startswith(("https://", "http://")) and " " not in url, (
            f"URL 格式非法: {url}"
        )
        assert urlparse(url).path not in ("", "/"), (
            f"{sid} url 不得为裸域名首页，须指向具体页面/文件"
        )
        gh_root = f"https://github.com/LHC-0305/{data['slug']}"
        assert url.rstrip("/") != gh_root, (
            f"{sid} 内部链接不得只指仓库根目录，须指向具体文件"
        )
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
        if item["id"].startswith(("grid_", "fuel_", "bituminous_")):
            assert isinstance(item.get("boundary"), str) and len(item["boundary"]) >= 6, f"{item['id']} 缺少 boundary 说明"
        if item["id"] in ("grid_national_2023", "grid_2023_national_regions", "grid_30_provinces_2023", "grid_residual_2023", "grid_fossil_2023", "grid_cfp_national_2024", "grid_cfp_generation_2024", "grid_cfp_td_loss_2024", "fuel_default_params"):
            assert ("CC BY" not in item["license"]) and ("Creative Commons" not in item["license"]), f"{item['id']} 政府文件不得标 Creative Commons 开放许可"

    # 3. Fuel 2025 verified baseline: full 11-item reconciliation with FUEL_FACTORS
    fdp = by_id["fuel_default_params"]
    assert fdp["verification_status"] == "已复核" and fdp["used_in_model"] is True
    mv_fuels = fdp["model_values"]["fuels"]
    assert set(mv_fuels) == set(FUEL_FACTORS) and len(FUEL_FACTORS) == 11
    for fkey, fval in mv_fuels.items():
        f = FUEL_FACTORS[fkey]
        assert f.ncv_gj_per_unit == fval["ncv"] and f.carbon_content_tc_per_gj == fval["cc"] and f.oxidation_rate == fval["of"]
        assert f.unit == fval["unit"]
        assert abs(f.ef_tco2_per_unit - fval["ef_exact"]) < 1e-12
        assert round(f.ef_tco2_per_unit, 4) == fval["ef_rounded4"]
    expected_oilgas4 = {"gasoline": 2.9848, "diesel": 3.1591, "crude_oil": 3.0665, "fuel_oil": 3.2505, "lpg": 3.1646, "natural_gas": 21.8403}
    for k, v4 in expected_oilgas4.items():
        assert round(FUEL_FACTORS[k].ef_tco2_per_unit, 4) == v4 and FUEL_FACTORS[k].oxidation_rate == 1.0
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
        matches = [g for g in GRID_FACTORS_2022_HISTORICAL.values() if g.level == "省级" and g.name_zh.startswith(zh_name + " ")]
        assert len(matches) == 1 and matches[0].ef_tco2_per_mwh == val

    # 5. Hand-calculation formula binding
    h = by_id["bituminous_coal_ef_hand_formula"]
    assert h["verification_status"] == "已复核" and h["used_in_model"] is True
    assert "NCV" in h["metric_or_scope"] and "CC" in h["metric_or_scope"] and "OF" in h["metric_or_scope"] and "44/12" in h["metric_or_scope"]
    hm = h["model_values"]
    hkey = hm.get("key", "bituminous_coal")
    ff = FUEL_FACTORS[hkey]
    assert ff.ncv_gj_per_unit == hm["ncv"] and ff.carbon_content_tc_per_gj == hm["cc"] and ff.oxidation_rate == hm["of"]
    hand = ff.ncv_gj_per_unit * ff.carbon_content_tc_per_gj * ff.oxidation_rate * (44.0 / 12.0)
    assert abs(hand - ff.ef_tco2_per_unit) < 1e-12
    assert abs(hm["ef_exact"] - ff.ef_tco2_per_unit) < 1e-12
    assert h["value"] == round(ff.ef_tco2_per_unit, 4)

    # 6. 30-province 2023 table + src/factors.py SHA-256 + README/manifest text SHA anti-drift
    e30 = by_id.get("grid_30_provinces_2023")
    assert e30 is not None and e30.get("used_in_model") is True and e30.get("verification_status") == "已复核"
    m30 = e30.get("model_values") or {}
    provs = m30.get("provinces_zh")
    assert isinstance(provs, dict) and len(provs) == 30, "provinces_zh 必须恰含 30 省"
    for zh_name, val in provs.items():
        matches = [g for g in GRID_FACTORS.values() if g.level == "省级" and g.name_zh.split(" (")[0] == zh_name]
        assert len(matches) == 1, f"{zh_name} 在默认 GRID_FACTORS 省级中不唯一（应仅剩2023版）"
        assert matches[0].ef_tco2_per_mwh == val, f"{zh_name} 省值 {val} 与代码 {matches[0].ef_tco2_per_mwh} 不一致"
    assert sum(1 for g in GRID_FACTORS.values() if g.level == "省级") == 30
    assert provs["云南"] == GRID_FACTORS["prov_yunnan_2023"].ef_tco2_per_mwh and GRID_FACTORS["prov_yunnan_2023"].ef_tco2_per_mwh != 0.1073

    assert m30.get("src_factors_path") == "src/factors.py"
    fp = ROOT / m30["src_factors_path"]
    assert fp.is_file()
    actual_sha = _hashlib.sha256(fp.read_bytes()).hexdigest()
    expected_sha = m30.get("src_factors_sha256")
    assert isinstance(expected_sha, str) and len(expected_sha) == 64 and expected_sha == actual_sha, f"src_factors_sha256 与实际文件不一致: manifest={expected_sha} actual={actual_sha}"
    assert expected_sha in json.dumps(data, ensure_ascii=False), "model_values 文件哈希未进入 manifest 文本"
    assert actual_sha in _re.findall(r"\b[0-9a-fA-F]{64}\b", e30.get("download_method", "")), "download_method 文本中的 SHA-256 与实际文件不一致"
    for _hex in _re.findall(r"\b[0-9a-fA-F]{64}\b", e30.get("evidence_note", "")):
        assert _hex.lower() == expected_sha, f"evidence_note 文本 SHA-256 {_hex} 与实际不一致"
    _readme_text = (ROOT / "README.md").read_text(encoding="utf-8")
    _readme_sha_checked = 0
    for _line in _readme_text.splitlines():
        if "src/factors.py" in _line and "SHA-256" in _line:
            for _hex in _re.findall(r"\b[0-9a-fA-F]{64}\b", _line):
                _readme_sha_checked += 1
                assert _hex.lower() == expected_sha, f"README 文本中 src/factors.py 的 SHA-256 {_hex} 与实算 {expected_sha} 不一致"
    assert _readme_sha_checked >= 1, "README 未找到可校验的 src/factors.py SHA-256 文本"

    # 7. Negative result entry recomputed from live model
    eneg = by_id["negative_result_green_premium_yunnan_loss"]
    mv_neg = eneg["model_values"]
    assert eneg["used_in_model"] is False
    assert mv_neg["yunnan_grid_ef_tco2_per_mwh"] == GRID_FACTORS["prov_yunnan_2023"].ef_tco2_per_mwh
    roi_df = _roi_matrix(mv_neg["premium_yuan_per_mwh"], mv_neg["ets_price_yuan_per_t"])
    yn = roi_df[roi_df["省份"] == "云南"].iloc[0]
    assert yn["相对ETS碳价经济性"] == "偏贵(高于碳价)"
    assert round(float(yn["隐含减排成本_元tCO2"]), 2) == mv_neg["implied_abatement_cost_yuan_per_t_rounded"]
    assert int((roi_df["相对ETS碳价经济性"] == "偏贵(高于碳价)").sum()) == mv_neg["expensive_province_count"]
    net_calc = round(GRID_FACTORS["prov_yunnan_2023"].ef_tco2_per_mwh * mv_neg["ets_price_yuan_per_t"] - mv_neg["premium_yuan_per_mwh"], 4)
    saving_calc = round(GRID_FACTORS["prov_yunnan_2023"].ef_tco2_per_mwh * mv_neg["ets_price_yuan_per_t"], 4)
    assert abs(net_calc - mv_neg["net_benefit_yuan_per_mwh"]) < 1e-9 and net_calc == eneg["value"] and net_calc < 0
    assert abs(saving_calc - mv_neg["carbon_saving_yuan_per_mwh"]) < 1e-9
    assert f"{saving_calc:.4f}" in eneg["metric_or_scope"] and f"{net_calc:.4f}" in eneg["metric_or_scope"]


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
    assert ("/" + "home/user/") not in json.dumps(data, ensure_ascii=False), (
        "来源表含本机绝对路径"
    )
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
        req = urllib.request.Request(
            url, headers={"User-Agent": "Mozilla/5.0 (data-source-check)"}
        )
        try:
            with urllib.request.urlopen(req, timeout=15) as resp:
                print(f"[{resp.status}] {item['id']} {url}")
        except Exception as exc:  # noqa: BLE001 - 人工诊断脚本打印原因即可
            print(f"[UNREACHABLE] {item['id']} {url} -> {type(exc).__name__}: {exc}")


def main() -> None:
    """命令行入口：互斥选择离线检查、README 更新或在线探测。"""
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument(
        "--check", action="store_true", help="离线校验 schema、常量与 README 同源"
    )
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
        new_text = _replace_or_insert_block(
            text, render_full_block(load_data()), args.anchor_h2
        )
        README_PATH.write_text(new_text, encoding="utf-8")
        print(check_all())
    elif args.online:
        online_probe()
    else:
        print(check_all())


if __name__ == "__main__":
    main()
