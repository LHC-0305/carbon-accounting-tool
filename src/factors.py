"""Authoritative Chinese & IPCC carbon emission factor library with explicit source and year."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, List

import pandas as pd

CO2_TO_C_RATIO = 44.0 / 12.0


@dataclass(frozen=True)
class FuelFactor:
    """Fossil fuel combustion factor (Scope 1) with exact hand-checkable components."""

    key: str
    name_zh: str
    unit: str
    ncv_gj_per_unit: float  # 低位发热量 (GJ/活动单位)
    carbon_content_tc_per_gj: float  # 单位热值含碳量 (tC/GJ)
    oxidation_rate: float  # 碳氧化率 (0~1)
    tce_per_unit: float  # 折标准煤系数 (tce/活动单位)
    source: str
    year: int

    @property
    def ef_tco2_per_unit(self) -> float:
        """Emission factor in tCO2 per activity unit: NCV * CC * OF * (44/12)."""
        return (
            self.ncv_gj_per_unit
            * self.carbon_content_tc_per_gj
            * self.oxidation_rate
            * CO2_TO_C_RATIO
        )


@dataclass(frozen=True)
class GridFactor:
    """Electricity grid average CO2 emission factor (Scope 2)."""

    key: str
    name_zh: str
    level: str  # 全国 / 区域 / 省级 / 特殊口径
    ef_tco2_per_mwh: float  # tCO2/MWh (== kgCO2/kWh)
    tce_per_mwh: float  # 当量值折标煤系数 0.1229 tce/MWh (GB/T 2589)
    source: str
    year: int


_SRC_FUEL = "演示参数（参考行业企业温室气体核算指南推荐区间与折算习惯混配，未逐项命中2011《省级温室气体清单编制指南》原表同组行，核验状态：演示参数）"
_SRC_GRID_2023 = "生态环境部、国家统计局《关于发布2023年电力二氧化碳排放因子的公告》"
_SRC_GRID_2022 = (
    "生态环境部、国家统计局《关于发布2022年电力二氧化碳排放因子的公告》(2024-12-26)"
)
_SRC_HEAT = (
    "国家发改委/生态环境部《工业其他行业企业温室气体排放核算方法与报告指南（试行）》"
)

FUEL_FACTORS: Dict[str, FuelFactor] = {
    "raw_coal": FuelFactor(
        key="raw_coal",
        name_zh="原煤",
        unit="t",
        ncv_gj_per_unit=20.908,
        carbon_content_tc_per_gj=0.02637,
        oxidation_rate=0.94,
        tce_per_unit=0.7143,
        source=_SRC_FUEL,
        year=2011,
    ),
    "coke": FuelFactor(
        key="coke",
        name_zh="焦炭",
        unit="t",
        ncv_gj_per_unit=28.435,
        carbon_content_tc_per_gj=0.02950,
        oxidation_rate=0.93,
        tce_per_unit=0.9714,
        source=_SRC_FUEL,
        year=2011,
    ),
    "natural_gas": FuelFactor(
        key="natural_gas",
        name_zh="天然气",
        unit="万m³",
        ncv_gj_per_unit=389.31,
        carbon_content_tc_per_gj=0.01530,
        oxidation_rate=0.99,
        tce_per_unit=13.300,
        source=_SRC_FUEL,
        year=2011,
    ),
    "diesel": FuelFactor(
        key="diesel",
        name_zh="柴油",
        unit="t",
        ncv_gj_per_unit=42.652,
        carbon_content_tc_per_gj=0.02020,
        oxidation_rate=0.98,
        tce_per_unit=1.4571,
        source=_SRC_FUEL,
        year=2011,
    ),
    "gasoline": FuelFactor(
        key="gasoline",
        name_zh="汽油",
        unit="t",
        ncv_gj_per_unit=43.070,
        carbon_content_tc_per_gj=0.01890,
        oxidation_rate=0.98,
        tce_per_unit=1.4714,
        source=_SRC_FUEL,
        year=2011,
    ),
    "fuel_oil": FuelFactor(
        key="fuel_oil",
        name_zh="燃料油",
        unit="t",
        ncv_gj_per_unit=41.816,
        carbon_content_tc_per_gj=0.02110,
        oxidation_rate=0.98,
        tce_per_unit=1.4286,
        source=_SRC_FUEL,
        year=2011,
    ),
    "lpg": FuelFactor(
        key="lpg",
        name_zh="液化石油气(LPG)",
        unit="t",
        ncv_gj_per_unit=50.179,
        carbon_content_tc_per_gj=0.01720,
        oxidation_rate=0.98,
        tce_per_unit=1.7143,
        source=_SRC_FUEL,
        year=2011,
    ),
}

HEAT_FACTOR_DEFAULT = {
    "key": "purchased_heat",
    "name_zh": "外购热力(蒸汽/热水)",
    "unit": "GJ",
    "ef_tco2_per_unit": 0.1100,
    "tce_per_unit": 0.03412,  # GB/T 2589: 0.03412 tce/GJ
    "source": _SRC_HEAT,
    "year": 2015,
}

DEFAULT_GRID_FACTOR_KEY = "national_2023"

_GRID_ITEMS: List[GridFactor] = [
    GridFactor(
        "national_2023", "全国平均 (2023)", "全国", 0.5306, 0.1229, _SRC_GRID_2023, 2023
    ),
    GridFactor(
        "national_2022", "全国平均 (2022)", "全国", 0.5366, 0.1229, _SRC_GRID_2022, 2022
    ),
    GridFactor(
        "national_fossil_2022",
        "全国化石能源电力 (2022)",
        "特殊口径",
        0.8325,
        0.1229,
        _SRC_GRID_2022,
        2022,
    ),
    GridFactor(
        "national_no_market_re_2022",
        "全国平均-不含市场化非化石 (2022)",
        "特殊口径",
        0.5856,
        0.1229,
        _SRC_GRID_2022,
        2022,
    ),
    GridFactor(
        "region_huabei_2022",
        "华北区域电网 (2022)",
        "区域",
        0.6776,
        0.1229,
        _SRC_GRID_2022,
        2022,
    ),
    GridFactor(
        "region_dongbei_2022",
        "东北区域电网 (2022)",
        "区域",
        0.5564,
        0.1229,
        _SRC_GRID_2022,
        2022,
    ),
    GridFactor(
        "region_huadong_2022",
        "华东区域电网 (2022)",
        "区域",
        0.5617,
        0.1229,
        _SRC_GRID_2022,
        2022,
    ),
    GridFactor(
        "region_huazhong_2022",
        "华中区域电网 (2022)",
        "区域",
        0.5395,
        0.1229,
        _SRC_GRID_2022,
        2022,
    ),
    GridFactor(
        "region_xibei_2022",
        "西北区域电网 (2022)",
        "区域",
        0.5857,
        0.1229,
        _SRC_GRID_2022,
        2022,
    ),
    GridFactor(
        "region_nanfang_2022",
        "南方区域电网 (2022)",
        "区域",
        0.3869,
        0.1229,
        _SRC_GRID_2022,
        2022,
    ),
    GridFactor(
        "region_xinan_2022",
        "西南区域电网 (2022)",
        "区域",
        0.2268,
        0.1229,
        _SRC_GRID_2022,
        2022,
    ),
    GridFactor(
        "prov_beijing_2022", "北京 (2022)", "省级", 0.5580, 0.1229, _SRC_GRID_2022, 2022
    ),
    GridFactor(
        "prov_tianjin_2022", "天津 (2022)", "省级", 0.7041, 0.1229, _SRC_GRID_2022, 2022
    ),
    GridFactor(
        "prov_hebei_2022", "河北 (2022)", "省级", 0.7252, 0.1229, _SRC_GRID_2022, 2022
    ),
    GridFactor(
        "prov_shanxi_2022", "山西 (2022)", "省级", 0.7096, 0.1229, _SRC_GRID_2022, 2022
    ),
    GridFactor(
        "prov_neimenggu_2022",
        "内蒙古 (2022)",
        "省级",
        0.6849,
        0.1229,
        _SRC_GRID_2022,
        2022,
    ),
    GridFactor(
        "prov_liaoning_2022",
        "辽宁 (2022)",
        "省级",
        0.5626,
        0.1229,
        _SRC_GRID_2022,
        2022,
    ),
    GridFactor(
        "prov_jilin_2022", "吉林 (2022)", "省级", 0.4932, 0.1229, _SRC_GRID_2022, 2022
    ),
    GridFactor(
        "prov_heilongjiang_2022",
        "黑龙江 (2022)",
        "省级",
        0.5368,
        0.1229,
        _SRC_GRID_2022,
        2022,
    ),
    GridFactor(
        "prov_shanghai_2022",
        "上海 (2022)",
        "省级",
        0.5849,
        0.1229,
        _SRC_GRID_2022,
        2022,
    ),
    GridFactor(
        "prov_jiangsu_2022", "江苏 (2022)", "省级", 0.5978, 0.1229, _SRC_GRID_2022, 2022
    ),
    GridFactor(
        "prov_zhejiang_2022",
        "浙江 (2022)",
        "省级",
        0.5153,
        0.1229,
        _SRC_GRID_2022,
        2022,
    ),
    GridFactor(
        "prov_anhui_2022", "安徽 (2022)", "省级", 0.6782, 0.1229, _SRC_GRID_2022, 2022
    ),
    GridFactor(
        "prov_fujian_2022", "福建 (2022)", "省级", 0.4092, 0.1229, _SRC_GRID_2022, 2022
    ),
    GridFactor(
        "prov_jiangxi_2022", "江西 (2022)", "省级", 0.5752, 0.1229, _SRC_GRID_2022, 2022
    ),
    GridFactor(
        "prov_shandong_2022",
        "山东 (2022)",
        "省级",
        0.6410,
        0.1229,
        _SRC_GRID_2022,
        2022,
    ),
    GridFactor(
        "prov_henan_2022", "河南 (2022)", "省级", 0.6058, 0.1229, _SRC_GRID_2022, 2022
    ),
    GridFactor(
        "prov_hubei_2022", "湖北 (2022)", "省级", 0.4364, 0.1229, _SRC_GRID_2022, 2022
    ),
    GridFactor(
        "prov_hunan_2022", "湖南 (2022)", "省级", 0.4900, 0.1229, _SRC_GRID_2022, 2022
    ),
    GridFactor(
        "prov_guangdong_2022",
        "广东 (2022)",
        "省级",
        0.4403,
        0.1229,
        _SRC_GRID_2022,
        2022,
    ),
    GridFactor(
        "prov_guangxi_2022", "广西 (2022)", "省级", 0.4044, 0.1229, _SRC_GRID_2022, 2022
    ),
    GridFactor(
        "prov_hainan_2022", "海南 (2022)", "省级", 0.4184, 0.1229, _SRC_GRID_2022, 2022
    ),
    GridFactor(
        "prov_chongqing_2022",
        "重庆 (2022)",
        "省级",
        0.5227,
        0.1229,
        _SRC_GRID_2022,
        2022,
    ),
    GridFactor(
        "prov_sichuan_2022", "四川 (2022)", "省级", 0.1404, 0.1229, _SRC_GRID_2022, 2022
    ),
    GridFactor(
        "prov_guizhou_2022", "贵州 (2022)", "省级", 0.4989, 0.1229, _SRC_GRID_2022, 2022
    ),
    GridFactor(
        "prov_yunnan_2022", "云南 (2022)", "省级", 0.1073, 0.1229, _SRC_GRID_2022, 2022
    ),
    GridFactor(
        "prov_shaanxi_2022", "陕西 (2022)", "省级", 0.6558, 0.1229, _SRC_GRID_2022, 2022
    ),
    GridFactor(
        "prov_gansu_2022", "甘肃 (2022)", "省级", 0.4772, 0.1229, _SRC_GRID_2022, 2022
    ),
    GridFactor(
        "prov_qinghai_2022", "青海 (2022)", "省级", 0.1567, 0.1229, _SRC_GRID_2022, 2022
    ),
    GridFactor(
        "prov_ningxia_2022", "宁夏 (2022)", "省级", 0.6423, 0.1229, _SRC_GRID_2022, 2022
    ),
    GridFactor(
        "prov_xinjiang_2022",
        "新疆 (2022)",
        "省级",
        0.6231,
        0.1229,
        _SRC_GRID_2022,
        2022,
    ),
    GridFactor(
        "green_power",
        "绿电直购/绿证扣减 (市场法)",
        "特殊口径",
        0.0000,
        0.1229,
        "市场法 Scope 2 核算惯例",
        2024,
    ),
]

GRID_FACTORS: Dict[str, GridFactor] = {item.key: item for item in _GRID_ITEMS}


def factors_to_dataframe() -> pd.DataFrame:
    """Export the full emission factor registry with explicit source and year."""
    rows: List[Dict[str, object]] = []
    for f in FUEL_FACTORS.values():
        rows.append(
            {
                "范围": "Scope 1",
                "类别": "化石燃料燃烧",
                "名称": f.name_zh,
                "活动单位": f.unit,
                "排放因子": round(f.ef_tco2_per_unit, 4),
                "因子单位": f"tCO₂/{f.unit}",
                "折标煤系数": f.tce_per_unit,
                "年份": f.year,
                "来源": f.source,
            }
        )
    rows.append(
        {
            "范围": "Scope 2",
            "类别": "外购热力",
            "名称": HEAT_FACTOR_DEFAULT["name_zh"],
            "活动单位": HEAT_FACTOR_DEFAULT["unit"],
            "排放因子": HEAT_FACTOR_DEFAULT["ef_tco2_per_unit"],
            "因子单位": "tCO₂/GJ",
            "折标煤系数": HEAT_FACTOR_DEFAULT["tce_per_unit"],
            "年份": HEAT_FACTOR_DEFAULT["year"],
            "来源": HEAT_FACTOR_DEFAULT["source"],
        }
    )
    for g in _GRID_ITEMS:
        rows.append(
            {
                "范围": "Scope 2",
                "类别": f"外购电力({g.level})",
                "名称": g.name_zh,
                "活动单位": "MWh",
                "排放因子": round(g.ef_tco2_per_mwh, 4),
                "因子单位": "tCO₂/MWh",
                "折标煤系数": g.tce_per_mwh,
                "年份": g.year,
                "来源": g.source,
            }
        )
    return pd.DataFrame(rows)
