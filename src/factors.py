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
    """Electricity grid emission factor (Scope 2 CO2 or explicit carbon-footprint boundary)."""

    key: str
    name_zh: str
    level: str  # 全国 / 区域 / 省级 / 特殊口径 / 碳足迹口径 / 碳足迹输配电
    ef_tco2_per_mwh: float  # tCO2/MWh (== kgCO2/kWh)；碳足迹口径为 kgCO2e/kWh
    tce_per_mwh: float  # 当量值折标煤系数 0.1229 tce/MWh (GB/T 2589)
    source: str
    year: int
    boundary: str = ''  # 核算口径与不可叠加边界说明


_SRC_GRID_2023_47 = "生态环境部、国家统计局《关于发布2023年电力二氧化碳排放因子的公告》（公告2025年第47号）"
_SRC_GRID_2022 = "生态环境部、国家统计局《关于发布2022年电力二氧化碳排放因子的公告》(2024-12-26)"
_SRC_CFP_19 = "生态环境部等《关于发布2024年电力碳足迹因子数据的公告》（公告2025年第19号）"
_SRC_HEAT = "国家发改委/生态环境部《工业其他行业企业温室气体排放核算方法与报告指南（试行）》"
_BND_AVG = "Scope 2 位置法电力平均 CO2 因子（kgCO2/kWh = tCO2/MWh），不可与碳足迹 CO2e 因子混用"
_BND_CFP = "电力全生命周期碳足迹 CO2e 因子（kgCO2e/kWh），与 Scope 2 平均 CO2 因子(0.5306)口径不同不可互替"

FUEL_FACTORS: Dict[str, FuelFactor] = {
    'gasoline': FuelFactor(key='gasoline', name_zh='汽油', unit='t', ncv_gj_per_unit=43.07, carbon_content_tc_per_gj=0.0189, oxidation_rate=1.0, tce_per_unit=1.4714, source='2025年版《省级温室气体清单编制指南》（环办气候〔2026〕1号）表2.2单位热值含碳量与碳氧化率建议 + 中国能源统计年鉴/NDRC推荐低位热值（已核官方原表）', year=2025),
    'diesel': FuelFactor(key='diesel', name_zh='柴油', unit='t', ncv_gj_per_unit=42.652, carbon_content_tc_per_gj=0.0202, oxidation_rate=1.0, tce_per_unit=1.4571, source='2025年版《省级温室气体清单编制指南》（环办气候〔2026〕1号）表2.2单位热值含碳量与碳氧化率建议 + 中国能源统计年鉴/NDRC推荐低位热值（已核官方原表）', year=2025),
    'crude_oil': FuelFactor(key='crude_oil', name_zh='原油', unit='t', ncv_gj_per_unit=41.816, carbon_content_tc_per_gj=0.02, oxidation_rate=1.0, tce_per_unit=1.4286, source='2025年版《省级温室气体清单编制指南》（环办气候〔2026〕1号）表2.2单位热值含碳量与碳氧化率建议 + 中国能源统计年鉴/NDRC推荐低位热值（已核官方原表）', year=2025),
    'fuel_oil': FuelFactor(key='fuel_oil', name_zh='燃料油', unit='t', ncv_gj_per_unit=41.816, carbon_content_tc_per_gj=0.0212, oxidation_rate=1.0, tce_per_unit=1.4286, source='2025年版《省级温室气体清单编制指南》（环办气候〔2026〕1号）表2.2单位热值含碳量与碳氧化率建议 + 中国能源统计年鉴/NDRC推荐低位热值（已核官方原表）', year=2025),
    'lpg': FuelFactor(key='lpg', name_zh='液化石油气(LPG)', unit='t', ncv_gj_per_unit=50.179, carbon_content_tc_per_gj=0.0172, oxidation_rate=1.0, tce_per_unit=1.7143, source='2025年版《省级温室气体清单编制指南》（环办气候〔2026〕1号）表2.2单位热值含碳量与碳氧化率建议 + 中国能源统计年鉴/NDRC推荐低位热值（已核官方原表）', year=2025),
    'natural_gas': FuelFactor(key='natural_gas', name_zh='天然气', unit='万m³', ncv_gj_per_unit=389.31, carbon_content_tc_per_gj=0.0153, oxidation_rate=1.0, tce_per_unit=13.3, source='2025年版《省级温室气体清单编制指南》（环办气候〔2026〕1号）表2.2单位热值含碳量与碳氧化率建议 + 中国能源统计年鉴/NDRC推荐低位热值（已核官方原表）', year=2025),
    'bituminous_coal': FuelFactor(key='bituminous_coal', name_zh='一般烟煤(电力热力部门)', unit='t', ncv_gj_per_unit=19.57, carbon_content_tc_per_gj=0.0267, oxidation_rate=0.99, tce_per_unit=0.6678, source='2025年版《省级温室气体清单编制指南》（环办气候〔2026〕1号）表2.2单位热值含碳量与碳氧化率建议 + 中国能源统计年鉴/NDRC推荐低位热值（已核官方原表）；表2.2一般烟煤26.1-26.7取注明的电力热力部门值26.7 tC/TJ，NCV取烟煤年鉴值19.570 GJ/t，无统一原煤行不冒充原煤', year=2025),
    'lignite': FuelFactor(key='lignite', name_zh='褐煤(电站锅炉)', unit='t', ncv_gj_per_unit=14.08, carbon_content_tc_per_gj=0.0272, oxidation_rate=0.99, tce_per_unit=0.4804, source='2025年版《省级温室气体清单编制指南》（环办气候〔2026〕1号）表2.2单位热值含碳量与碳氧化率建议 + 中国能源统计年鉴/NDRC推荐低位热值（已核官方原表）；表2.2褐煤27.2 tC/TJ单值，NCV取褐煤年鉴值14.080 GJ/t，电站锅炉氧化率99%', year=2025),
    'coke': FuelFactor(key='coke', name_zh='焦炭(工业窑炉)', unit='t', ncv_gj_per_unit=28.447, carbon_content_tc_per_gj=0.0292, oxidation_rate=1.0, tce_per_unit=0.9714, source='2025年版《省级温室气体清单编制指南》（环办气候〔2026〕1号）表2.2单位热值含碳量与碳氧化率建议 + 中国能源统计年鉴/NDRC推荐低位热值（已核官方原表）；表2.2焦炭29.2 tC/TJ，NCV取年鉴28.447 GJ/t，非电站锅炉其他设备氧化率缺省100%', year=2025),
    'coke_oven_gas': FuelFactor(key='coke_oven_gas', name_zh='焦炉煤气', unit='万m³', ncv_gj_per_unit=173.54, carbon_content_tc_per_gj=0.0121, oxidation_rate=1.0, tce_per_unit=5.9215, source='2025年版《省级温室气体清单编制指南》（环办气候〔2026〕1号）表2.2单位热值含碳量与碳氧化率建议 + 中国能源统计年鉴/NDRC推荐低位热值（已核官方原表）；表2.2焦炉煤气12.1 tC/TJ，NCV取年鉴173.54 GJ/万Nm³，tce按当量热值29.307 GJ/tce折算', year=2025),
    'other_gas': FuelFactor(key='other_gas', name_zh='其他煤气', unit='万m³', ncv_gj_per_unit=52.27, carbon_content_tc_per_gj=0.0121, oxidation_rate=1.0, tce_per_unit=1.7835, source='2025年版《省级温室气体清单编制指南》（环办气候〔2026〕1号）表2.2单位热值含碳量与碳氧化率建议 + 中国能源统计年鉴/NDRC推荐低位热值（已核官方原表）；表2.2其他煤气12.1 tC/TJ，NCV取年鉴52.270 GJ/万Nm³，tce按当量热值29.307 GJ/tce折算', year=2025),
}

# 2011 旧口径/旧混配燃料参数：仅作历史对照保留，不进入默认 FUEL_FACTORS 与默认核算（manifest used_in_model=false）
HISTORICAL_FUEL_FACTORS_2011: Dict[str, FuelFactor] = {
    "raw_coal": FuelFactor("raw_coal", "原煤(旧演示对照)", "t", 20.908, 0.02637, 0.94, 0.7143, "历史对照：旧演示混配参数（无统一原煤行，非已核基准，不进默认核算）", 2011),
    "coke": FuelFactor("coke", "焦炭(2011旧口径对照)", "t", 28.435, 0.02950, 0.93, 0.9714, "历史对照：2011口径旧组合（新版已改为29.2 tC/TJ与100%氧化率），不进默认核算", 2011),
    "natural_gas": FuelFactor("natural_gas", "天然气(2011旧口径对照)", "万m³", 389.31, 0.01530, 0.99, 13.300, "历史对照：2011指南/旧企业指南99%氧化率（2025版指南已改100%），不进默认核算", 2011),
    "diesel": FuelFactor("diesel", "柴油(2011旧口径对照)", "t", 42.652, 0.02020, 0.98, 1.4571, "历史对照：旧98%氧化率（2025版已改100%），不进默认核算", 2011),
    "gasoline": FuelFactor("gasoline", "汽油(2011旧口径对照)", "t", 43.070, 0.01890, 0.98, 1.4714, "历史对照：旧98%氧化率（2025版已改100%），不进默认核算", 2011),
    "fuel_oil": FuelFactor("fuel_oil", "燃料油(2011旧口径对照)", "t", 41.816, 0.02110, 0.98, 1.4286, "历史对照：旧CC 21.1与98%氧化率（2025版为21.2与100%），不进默认核算", 2011),
    "lpg": FuelFactor("lpg", "液化石油气(2011旧口径对照)", "t", 50.179, 0.01720, 0.98, 1.7143, "历史对照：旧98%氧化率（2025版已改100%），不进默认核算", 2011),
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
    GridFactor("national_2023", "全国平均 (2023)", "全国", 0.5306, 0.1229, _SRC_GRID_2023_47, 2023, _BND_AVG + "；公告表1全国平均，默认Scope 2因子"),
    GridFactor("national_no_market_re_2023", "全国平均-不含市场化非化石 (2023，残余口径)", "特殊口径", 0.6096, 0.1229, _SRC_GRID_2023_47, 2023, "公告2025年第47号表4残余口径：仅用于核算不含市场化交易非化石电量的消费端，勿与表1全国平均0.5306混用"),
    GridFactor("national_fossil_2023", "全国化石能源电力 (2023，化石口径)", "特殊口径", 0.8273, 0.1229, _SRC_GRID_2023_47, 2023, "公告2025年第47号表5化石能源电力口径，仅对应化石电力部分，不可当全国平均因子"),
    GridFactor("region_huabei_2023", "华北区域电网 (2023)", "区域", 0.6361, 0.1229, _SRC_GRID_2023_47, 2023, _BND_AVG + "；公告2025年第47号表2"),
    GridFactor("region_dongbei_2023", "东北区域电网 (2023)", "区域", 0.5122, 0.1229, _SRC_GRID_2023_47, 2023, _BND_AVG + "；公告2025年第47号表2"),
    GridFactor("region_huadong_2023", "华东区域电网 (2023)", "区域", 0.55, 0.1229, _SRC_GRID_2023_47, 2023, _BND_AVG + "；公告2025年第47号表2"),
    GridFactor("region_huazhong_2023", "华中区域电网 (2023)", "区域", 0.5271, 0.1229, _SRC_GRID_2023_47, 2023, _BND_AVG + "；公告2025年第47号表2"),
    GridFactor("region_xibei_2023", "西北区域电网 (2023)", "区域", 0.5543, 0.1229, _SRC_GRID_2023_47, 2023, _BND_AVG + "；公告2025年第47号表2"),
    GridFactor("region_nanfang_2023", "南方区域电网 (2023)", "区域", 0.4042, 0.1229, _SRC_GRID_2023_47, 2023, _BND_AVG + "；公告2025年第47号表2"),
    GridFactor("region_xinan_2023", "西南区域电网 (2023)", "区域", 0.2472, 0.1229, _SRC_GRID_2023_47, 2023, _BND_AVG + "；公告2025年第47号表2"),
    GridFactor("prov_beijing_2023", "北京 (2023)", "省级", 0.5554, 0.1229, _SRC_GRID_2023_47, 2023, _BND_AVG + "；公告2025年第47号表3"),
    GridFactor("prov_tianjin_2023", "天津 (2023)", "省级", 0.6796, 0.1229, _SRC_GRID_2023_47, 2023, _BND_AVG + "；公告2025年第47号表3"),
    GridFactor("prov_hebei_2023", "河北 (2023)", "省级", 0.6516, 0.1229, _SRC_GRID_2023_47, 2023, _BND_AVG + "；公告2025年第47号表3"),
    GridFactor("prov_shanxi_2023", "山西 (2023)", "省级", 0.6634, 0.1229, _SRC_GRID_2023_47, 2023, _BND_AVG + "；公告2025年第47号表3"),
    GridFactor("prov_neimenggu_2023", "内蒙古 (2023)", "省级", 0.6479, 0.1229, _SRC_GRID_2023_47, 2023, _BND_AVG + "；公告2025年第47号表3"),
    GridFactor("prov_liaoning_2023", "辽宁 (2023)", "省级", 0.4878, 0.1229, _SRC_GRID_2023_47, 2023, _BND_AVG + "；公告2025年第47号表3"),
    GridFactor("prov_jilin_2023", "吉林 (2023)", "省级", 0.4671, 0.1229, _SRC_GRID_2023_47, 2023, _BND_AVG + "；公告2025年第47号表3"),
    GridFactor("prov_heilongjiang_2023", "黑龙江 (2023)", "省级", 0.5229, 0.1229, _SRC_GRID_2023_47, 2023, _BND_AVG + "；公告2025年第47号表3"),
    GridFactor("prov_shanghai_2023", "上海 (2023)", "省级", 0.5737, 0.1229, _SRC_GRID_2023_47, 2023, _BND_AVG + "；公告2025年第47号表3"),
    GridFactor("prov_jiangsu_2023", "江苏 (2023)", "省级", 0.5827, 0.1229, _SRC_GRID_2023_47, 2023, _BND_AVG + "；公告2025年第47号表3"),
    GridFactor("prov_zhejiang_2023", "浙江 (2023)", "省级", 0.4974, 0.1229, _SRC_GRID_2023_47, 2023, _BND_AVG + "；公告2025年第47号表3"),
    GridFactor("prov_anhui_2023", "安徽 (2023)", "省级", 0.6553, 0.1229, _SRC_GRID_2023_47, 2023, _BND_AVG + "；公告2025年第47号表3"),
    GridFactor("prov_fujian_2023", "福建 (2023)", "省级", 0.4211, 0.1229, _SRC_GRID_2023_47, 2023, _BND_AVG + "；公告2025年第47号表3"),
    GridFactor("prov_jiangxi_2023", "江西 (2023)", "省级", 0.5836, 0.1229, _SRC_GRID_2023_47, 2023, _BND_AVG + "；公告2025年第47号表3"),
    GridFactor("prov_shandong_2023", "山东 (2023)", "省级", 0.6191, 0.1229, _SRC_GRID_2023_47, 2023, _BND_AVG + "；公告2025年第47号表3"),
    GridFactor("prov_henan_2023", "河南 (2023)", "省级", 0.5897, 0.1229, _SRC_GRID_2023_47, 2023, _BND_AVG + "；公告2025年第47号表3"),
    GridFactor("prov_hubei_2023", "湖北 (2023)", "省级", 0.4044, 0.1229, _SRC_GRID_2023_47, 2023, _BND_AVG + "；公告2025年第47号表3"),
    GridFactor("prov_hunan_2023", "湖南 (2023)", "省级", 0.4976, 0.1229, _SRC_GRID_2023_47, 2023, _BND_AVG + "；公告2025年第47号表3"),
    GridFactor("prov_guangdong_2023", "广东 (2023)", "省级", 0.4419, 0.1229, _SRC_GRID_2023_47, 2023, _BND_AVG + "；公告2025年第47号表3"),
    GridFactor("prov_guangxi_2023", "广西 (2023)", "省级", 0.4476, 0.1229, _SRC_GRID_2023_47, 2023, _BND_AVG + "；公告2025年第47号表3"),
    GridFactor("prov_hainan_2023", "海南 (2023)", "省级", 0.3648, 0.1229, _SRC_GRID_2023_47, 2023, _BND_AVG + "；公告2025年第47号表3"),
    GridFactor("prov_chongqing_2023", "重庆 (2023)", "省级", 0.5581, 0.1229, _SRC_GRID_2023_47, 2023, _BND_AVG + "；公告2025年第47号表3"),
    GridFactor("prov_sichuan_2023", "四川 (2023)", "省级", 0.1564, 0.1229, _SRC_GRID_2023_47, 2023, _BND_AVG + "；公告2025年第47号表3"),
    GridFactor("prov_guizhou_2023", "贵州 (2023)", "省级", 0.5683, 0.1229, _SRC_GRID_2023_47, 2023, _BND_AVG + "；公告2025年第47号表3"),
    GridFactor("prov_yunnan_2023", "云南 (2023)", "省级", 0.1333, 0.1229, _SRC_GRID_2023_47, 2023, _BND_AVG + "；公告2025年第47号表3"),
    GridFactor("prov_shaanxi_2023", "陕西 (2023)", "省级", 0.6335, 0.1229, _SRC_GRID_2023_47, 2023, _BND_AVG + "；公告2025年第47号表3"),
    GridFactor("prov_gansu_2023", "甘肃 (2023)", "省级", 0.4471, 0.1229, _SRC_GRID_2023_47, 2023, _BND_AVG + "；公告2025年第47号表3"),
    GridFactor("prov_qinghai_2023", "青海 (2023)", "省级", 0.1796, 0.1229, _SRC_GRID_2023_47, 2023, _BND_AVG + "；公告2025年第47号表3"),
    GridFactor("prov_ningxia_2023", "宁夏 (2023)", "省级", 0.6187, 0.1229, _SRC_GRID_2023_47, 2023, _BND_AVG + "；公告2025年第47号表3"),
    GridFactor("prov_xinjiang_2023", "新疆 (2023)", "省级", 0.6021, 0.1229, _SRC_GRID_2023_47, 2023, _BND_AVG + "；公告2025年第47号表3"),
    GridFactor("cfp_national_2024", "全国电力平均碳足迹 (2024)", "碳足迹口径", 0.5777, 0.1229, _SRC_CFP_19, 2024, _BND_CFP + "；19号公告表1"),
    GridFactor("cfp_coal_2024", "燃煤发电碳足迹 (2024)", "碳足迹口径", 0.924, 0.1229, _SRC_CFP_19, 2024, _BND_CFP + "；19号公告表2分发电类型口径"),
    GridFactor("cfp_gas_2024", "燃气发电碳足迹 (2024)", "碳足迹口径", 0.4503, 0.1229, _SRC_CFP_19, 2024, _BND_CFP + "；19号公告表2分发电类型口径"),
    GridFactor("cfp_hydro_2024", "水力发电碳足迹 (2024)", "碳足迹口径", 0.0141, 0.1229, _SRC_CFP_19, 2024, _BND_CFP + "；19号公告表2分发电类型口径"),
    GridFactor("cfp_nuclear_2024", "核能发电碳足迹 (2024)", "碳足迹口径", 0.0065, 0.1229, _SRC_CFP_19, 2024, _BND_CFP + "；19号公告表2分发电类型口径"),
    GridFactor("cfp_wind_2024", "风力发电碳足迹 (2024)", "碳足迹口径", 0.0324, 0.1229, _SRC_CFP_19, 2024, _BND_CFP + "；19号公告表2分发电类型口径"),
    GridFactor("cfp_solar_pv_2024", "光伏发电碳足迹 (2024)", "碳足迹口径", 0.052, 0.1229, _SRC_CFP_19, 2024, _BND_CFP + "；19号公告表2分发电类型口径"),
    GridFactor("cfp_csp_2024", "光热发电碳足迹 (2024)", "碳足迹口径", 0.0312, 0.1229, _SRC_CFP_19, 2024, _BND_CFP + "；19号公告表2分发电类型口径"),
    GridFactor("cfp_biomass_2024", "生物质发电碳足迹 (2024)", "碳足迹口径", 0.0404, 0.1229, _SRC_CFP_19, 2024, _BND_CFP + "；19号公告表2分发电类型口径"),
    GridFactor("td_cfp_excl_loss_2024", "输配电碳足迹-不含线损 (2024)", "碳足迹输配电", 0.0046, 0.1229, _SRC_CFP_19, 2024, "19号公告表3输配电环节碳足迹（不含线损）；若上游电源因子未含输配可单独叠加输配环节，不得重复计算"),
    GridFactor("td_cfp_incl_loss_2024", "输配电碳足迹-含线损 (2024)", "碳足迹输配电", 0.0327, 0.1229, _SRC_CFP_19, 2024, "19号公告表3输配电环节碳足迹（含线损，2024新增口径）；全国平均碳足迹0.5777已含线损影响时严禁再叠加本项，避免重复计算"),
    GridFactor("green_power", "绿电直购/绿证扣减 (市场法)", "特殊口径", 0.0000, 0.1229, "市场法 Scope 2 核算惯例", 2024, "市场法绿电环境属性扣减为0，须有绿证/合同凭证"),
]

GRID_FACTORS: Dict[str, GridFactor] = {item.key: item for item in _GRID_ITEMS}

# 2022 年区域与省级电力因子历史对照库（不放入默认 GRID_FACTORS，不进默认对比与绿电ROI模型）
GRID_FACTORS_2022_HISTORICAL: Dict[str, GridFactor] = {
    "national_2022": GridFactor("national_2022", "全国平均 (2022)", "全国", 0.5366, 0.1229, _SRC_GRID_2022, 2022, "2022年全国平均因子历史对照值，仅用于跨年追溯对比，不进默认 GRID_FACTORS"),
    "region_huabei_2022": GridFactor("region_huabei_2022", "华北区域电网 (2022)", "区域", 0.6776, 0.1229, _SRC_GRID_2022, 2022, "2022年历史对照因子，不进默认基准"),
    "region_dongbei_2022": GridFactor("region_dongbei_2022", "东北区域电网 (2022)", "区域", 0.5564, 0.1229, _SRC_GRID_2022, 2022, "2022年历史对照因子，不进默认基准"),
    "region_huadong_2022": GridFactor("region_huadong_2022", "华东区域电网 (2022)", "区域", 0.5617, 0.1229, _SRC_GRID_2022, 2022, "2022年历史对照因子，不进默认基准"),
    "region_huazhong_2022": GridFactor("region_huazhong_2022", "华中区域电网 (2022)", "区域", 0.5395, 0.1229, _SRC_GRID_2022, 2022, "2022年历史对照因子，不进默认基准"),
    "region_xibei_2022": GridFactor("region_xibei_2022", "西北区域电网 (2022)", "区域", 0.5857, 0.1229, _SRC_GRID_2022, 2022, "2022年历史对照因子，不进默认基准"),
    "region_nanfang_2022": GridFactor("region_nanfang_2022", "南方区域电网 (2022)", "区域", 0.3869, 0.1229, _SRC_GRID_2022, 2022, "2022年历史对照因子，不进默认基准"),
    "region_xinan_2022": GridFactor("region_xinan_2022", "西南区域电网 (2022)", "区域", 0.2268, 0.1229, _SRC_GRID_2022, 2022, "2022年历史对照因子，不进默认基准"),
    "prov_beijing_2022": GridFactor("prov_beijing_2022", "北京 (2022)", "省级", 0.558, 0.1229, _SRC_GRID_2022, 2022, "2022年历史对照因子，不进默认基准"),
    "prov_tianjin_2022": GridFactor("prov_tianjin_2022", "天津 (2022)", "省级", 0.7041, 0.1229, _SRC_GRID_2022, 2022, "2022年历史对照因子，不进默认基准"),
    "prov_hebei_2022": GridFactor("prov_hebei_2022", "河北 (2022)", "省级", 0.7252, 0.1229, _SRC_GRID_2022, 2022, "2022年历史对照因子，不进默认基准"),
    "prov_shanxi_2022": GridFactor("prov_shanxi_2022", "山西 (2022)", "省级", 0.7096, 0.1229, _SRC_GRID_2022, 2022, "2022年历史对照因子，不进默认基准"),
    "prov_neimenggu_2022": GridFactor("prov_neimenggu_2022", "内蒙古 (2022)", "省级", 0.6849, 0.1229, _SRC_GRID_2022, 2022, "2022年历史对照因子，不进默认基准"),
    "prov_liaoning_2022": GridFactor("prov_liaoning_2022", "辽宁 (2022)", "省级", 0.5626, 0.1229, _SRC_GRID_2022, 2022, "2022年历史对照因子，不进默认基准"),
    "prov_jilin_2022": GridFactor("prov_jilin_2022", "吉林 (2022)", "省级", 0.4932, 0.1229, _SRC_GRID_2022, 2022, "2022年历史对照因子，不进默认基准"),
    "prov_heilongjiang_2022": GridFactor("prov_heilongjiang_2022", "黑龙江 (2022)", "省级", 0.5368, 0.1229, _SRC_GRID_2022, 2022, "2022年历史对照因子，不进默认基准"),
    "prov_shanghai_2022": GridFactor("prov_shanghai_2022", "上海 (2022)", "省级", 0.5849, 0.1229, _SRC_GRID_2022, 2022, "2022年历史对照因子，不进默认基准"),
    "prov_jiangsu_2022": GridFactor("prov_jiangsu_2022", "江苏 (2022)", "省级", 0.5978, 0.1229, _SRC_GRID_2022, 2022, "2022年历史对照因子，不进默认基准"),
    "prov_zhejiang_2022": GridFactor("prov_zhejiang_2022", "浙江 (2022)", "省级", 0.5153, 0.1229, _SRC_GRID_2022, 2022, "2022年历史对照因子，不进默认基准"),
    "prov_anhui_2022": GridFactor("prov_anhui_2022", "安徽 (2022)", "省级", 0.6782, 0.1229, _SRC_GRID_2022, 2022, "2022年历史对照因子，不进默认基准"),
    "prov_fujian_2022": GridFactor("prov_fujian_2022", "福建 (2022)", "省级", 0.4092, 0.1229, _SRC_GRID_2022, 2022, "2022年历史对照因子，不进默认基准"),
    "prov_jiangxi_2022": GridFactor("prov_jiangxi_2022", "江西 (2022)", "省级", 0.5752, 0.1229, _SRC_GRID_2022, 2022, "2022年历史对照因子，不进默认基准"),
    "prov_shandong_2022": GridFactor("prov_shandong_2022", "山东 (2022)", "省级", 0.641, 0.1229, _SRC_GRID_2022, 2022, "2022年历史对照因子，不进默认基准"),
    "prov_henan_2022": GridFactor("prov_henan_2022", "河南 (2022)", "省级", 0.6058, 0.1229, _SRC_GRID_2022, 2022, "2022年历史对照因子，不进默认基准"),
    "prov_hubei_2022": GridFactor("prov_hubei_2022", "湖北 (2022)", "省级", 0.4364, 0.1229, _SRC_GRID_2022, 2022, "2022年历史对照因子，不进默认基准"),
    "prov_hunan_2022": GridFactor("prov_hunan_2022", "湖南 (2022)", "省级", 0.49, 0.1229, _SRC_GRID_2022, 2022, "2022年历史对照因子，不进默认基准"),
    "prov_guangdong_2022": GridFactor("prov_guangdong_2022", "广东 (2022)", "省级", 0.4403, 0.1229, _SRC_GRID_2022, 2022, "2022年历史对照因子，不进默认基准"),
    "prov_guangxi_2022": GridFactor("prov_guangxi_2022", "广西 (2022)", "省级", 0.4044, 0.1229, _SRC_GRID_2022, 2022, "2022年历史对照因子，不进默认基准"),
    "prov_hainan_2022": GridFactor("prov_hainan_2022", "海南 (2022)", "省级", 0.4184, 0.1229, _SRC_GRID_2022, 2022, "2022年历史对照因子，不进默认基准"),
    "prov_chongqing_2022": GridFactor("prov_chongqing_2022", "重庆 (2022)", "省级", 0.5227, 0.1229, _SRC_GRID_2022, 2022, "2022年历史对照因子，不进默认基准"),
    "prov_sichuan_2022": GridFactor("prov_sichuan_2022", "四川 (2022)", "省级", 0.1404, 0.1229, _SRC_GRID_2022, 2022, "2022年历史对照因子，不进默认基准"),
    "prov_guizhou_2022": GridFactor("prov_guizhou_2022", "贵州 (2022)", "省级", 0.4989, 0.1229, _SRC_GRID_2022, 2022, "2022年历史对照因子，不进默认基准"),
    "prov_yunnan_2022": GridFactor("prov_yunnan_2022", "云南 (2022)", "省级", 0.1073, 0.1229, _SRC_GRID_2022, 2022, "2022年历史对照因子，不进默认基准"),
    "prov_shaanxi_2022": GridFactor("prov_shaanxi_2022", "陕西 (2022)", "省级", 0.6558, 0.1229, _SRC_GRID_2022, 2022, "2022年历史对照因子，不进默认基准"),
    "prov_gansu_2022": GridFactor("prov_gansu_2022", "甘肃 (2022)", "省级", 0.4772, 0.1229, _SRC_GRID_2022, 2022, "2022年历史对照因子，不进默认基准"),
    "prov_qinghai_2022": GridFactor("prov_qinghai_2022", "青海 (2022)", "省级", 0.1567, 0.1229, _SRC_GRID_2022, 2022, "2022年历史对照因子，不进默认基准"),
    "prov_ningxia_2022": GridFactor("prov_ningxia_2022", "宁夏 (2022)", "省级", 0.6423, 0.1229, _SRC_GRID_2022, 2022, "2022年历史对照因子，不进默认基准"),
    "prov_xinjiang_2022": GridFactor("prov_xinjiang_2022", "新疆 (2022)", "省级", 0.6231, 0.1229, _SRC_GRID_2022, 2022, "2022年历史对照因子，不进默认基准"),
}


def factors_to_dataframe() -> pd.DataFrame:
    """Export the full active emission factor registry with explicit source and year."""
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
        unit_label = 'tCO₂/MWh' if g.level not in ('碳足迹口径', '碳足迹输配电') else 'kgCO₂e/kWh'
        rows.append(
            {
                "范围": "Scope 2" if g.level not in ("碳足迹口径", "碳足迹输配电") else "碳足迹边界",
                "类别": f"外购电力({g.level})",
                "名称": g.name_zh,
                "活动单位": "MWh" if unit_label == "tCO₂/MWh" else "kWh",
                "排放因子": round(g.ef_tco2_per_mwh, 4),
                "因子单位": unit_label,
                "折标煤系数": g.tce_per_mwh,
                "年份": g.year,
                "来源": f"{g.source}｜边界：{g.boundary}",
            }
        )
    return pd.DataFrame(rows)


def combine_cfp_with_transmission(base_key: str, td_mode: str = "none") -> float:
    """Combine a 2024 power carbon footprint factor with transmission & distribution CFP (19号公告表3) with anti-double-count guards.

    td_mode: "none" (no T&D term), "excl_loss" (add 0.0046 kgCO2e/kWh, without line loss), "incl_loss" (add 0.0327 kgCO2e/kWh, with line loss).
    Guards:
    - Rejects non-CFP Scope 2 CO2 factors (cross-boundary mixing).
    - Rejects any T&D addition to ``cfp_national_2024`` (0.5777 national average CFP already embodies power delivery boundary).
    - Rejects unknown td_mode values.
    """
    if td_mode not in {"none", "excl_loss", "incl_loss"}:
        raise ValueError(f"非法输配电碳足迹叠加模式: {td_mode!r}（仅允许 none / excl_loss / incl_loss）")
    if base_key not in GRID_FACTORS:
        raise ValueError(f"未知电力因子键: {base_key!r}")
    base = GRID_FACTORS[base_key]
    if base.level != "碳足迹口径":
        raise ValueError(f"{base_key} 属于 Scope 2 CO2/其他口径而非 2024 碳足迹口径，禁止跨边界叠加输配电碳足迹")
    if base_key == "cfp_national_2024" and td_mode != "none":
        raise ValueError("全国平均电力碳足迹 0.5777 已含输配环节边界，禁止再叠加含/不含线损输配电因子（重复计算）")
    extra = 0.0 if td_mode == "none" else (0.0046 if td_mode == "excl_loss" else 0.0327)
    return round(base.ef_tco2_per_mwh + extra, 10)
