# 企业碳排放核算工具 v0.1 (`carbon-accounting-tool`)

[![CI](https://github.com/LHC-0305/carbon-accounting-tool/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/LHC-0305/carbon-accounting-tool/actions/workflows/ci.yml)

面向企业温室气体核算、碳履约成本测算与减排路径评估的纯 Python 开源工具包：内置**生态环境部 2023/2022 全国、7 大区域及 30 省市电力平均二氧化碳排放因子**与外购热力官方公告因子（均标注官方来源、年份且已在线核原页），以及 **7 类化石燃料燃烧参数**（逐项核对 2011 清单指南未命中原表同组数值，如实标注为**演示参数**），支持 **Scope 1 / Scope 2 精确核算（可手算复算对账）**、能耗折标煤（`tce`）与碳排错配分析、**5 大减排情景对比**、**碳价履约成本敏感性**、命令行 CLI、Streamlit + Plotly 交互看板及 **基础版 6 工作表 / 完整高管版 12 工作表两档 Excel 报告导出**。

> **数据声明**：内置企业年度能耗 `examples/demo_enterprise_energy.csv` 为参考中型制造企业特征构造的**合成演示数据**（非任何真实企业披露数据）。电力与热力排放因子来自生态环境部公开公告及填报说明（本次已在线核原页正文/表 3/PDF）；7 类化石燃料参数经逐项核对未在 2011《省级温室气体清单编制指南》原表命中同组数值，统一按**演示参数**管理（非已核官方因子，具体核查差异见来源表与 `src/factors.py`）（详见 `examples/outputs/emission_factors_registry.csv`）。

## 核心核算公式（完全可手算复算）

- **Scope 1 化石燃料燃烧**：
  $$E_{\text{fuel}} = AD \times NCV \times CC \times OF \times \frac{44}{12}$$
  其中 $AD$ 为活动数据（`t` 或 `万m³`），$NCV$ 为平均低位发热量（`GJ/单位`），$CC$ 为单位热值含碳量（`tC/GJ`），$OF$ 为碳氧化率。
- **Scope 2 外购电力（市场法）**：
  $$E_{\text{elec}} = AD_{\text{grid}} \times EF_{\text{grid}} + AD_{\text{green}} \times 0$$
- **Scope 2 外购热力**：
  $$E_{\text{heat}} = AD_{\text{heat}} \times EF_{\text{heat}} \quad (\text{默认 } 0.1100\ \text{tCO}_2/\text{GJ})$$

## 权威排放因子来源摘要

| 类别 | 因子值（摘录） | 发布年份 | 权威来源 |
| --- | --- | :---: | --- |
| 全国电力平均排放因子 | **`0.5306 tCO₂/MWh`**（2022年为 `0.5366`） | 2023 / 2022 | 生态环境部、国家统计局《关于发布2023年/2022年电力二氧化碳排放因子的公告》 |
| 7 大区域电网（2022） | 华北 `0.6776` / 西北 `0.5857` / 华东 `0.5617` / 东北 `0.5564` / 华中 `0.5395` / 南方 `0.3869` / 西南 `0.2268` | 2022 | 生态环境部、国家统计局（2024-12-26） |
| 30 省市电力因子（2022） | 如河北 `0.7252`、江苏 `0.5978`、广东 `0.4403`、四川 `0.1404`、云南 `0.1073` 等（内置全部 30 省市） | 2022 | 生态环境部、国家统计局（2024-12-26） |
| 外购热力默认因子 | `0.1100 tCO₂/GJ` | 2015 | 国家发改委/生态环境部《工业其他行业企业温室气体排放核算方法与报告指南（试行）》 |
| 化石燃料（7 类，**演示参数**） | 原煤 `1.9003 tCO₂/t`、焦炭 `2.8604`、天然气 `21.6219 tCO₂/万m³`、柴油 `3.0959`、汽油 `2.9251`、燃料油 `3.1705`、LPG `3.1013` | 演示缺省值（原标参考年份 2011，非原表逐项年份） | 演示缺省值进默认演示核算、非已核基准（参考企业核算指南/IPCC 方法混配，未逐项命中 2011 原表） |

<!-- BEGIN:DATA_SOURCE_TABLE -->
<!-- 本表由 scripts/verify_data_sources.py 根据 docs/data_sources.json 自动生成，请勿手改。 -->
> **数据口径与演示占比说明**：内置电力与热力排放因子来自公开政策/公告；7 类化石燃料参数为演示缺省值（未逐项命中 2011 清单指南原表同组值），统一口径：演示缺省值进默认演示核算、非已核基准（在默认演示 Scope 1 计算中作为内置演示参数调用）；基准企业能耗 examples/demo_enterprise_energy.csv 为 100% 合成演示数据（非真实企业披露），基准碳价 95 元/tCO₂ 为演示参数（非市场时点报价）。
> **核验状态说明**：`已复核` 表示于 2026-12-29 在线打开官方来源页核对过原文文号、数值或许可条款；`演示参数` 表示模型人为设定的演示假设（非外部实测事实）；`待核验` 表示外部线索尚未核到官方原页原文，强制不进入基准模型。

| 名称 | 指标 / 口径与数值 | 版本 / 时点 | 许可与使用限制 | 核验状态 | 进基准模型 | 来源链接 | 下载方式 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 2023 年全国电力平均二氧化碳排放因子 | Scope 2 默认全国电力因子（1 kgCO₂/kWh = 1 tCO₂/MWh）（0.5306 tCO₂/MWh（= kgCO₂/kWh）） | 2023 年因子（2025-12-31 公告附件 PDF） | 政府公开排放因子公告 | 已复核 | 是 | [原页](http://www.mee.gov.cn/xxgk2018/xxgk/xxgk01/202512/W020251231726284332528.pdf) | 下载官方公告附件 PDF 核对表1，界面选 national_2023 |
| 2022 年全国及七大区域电力平均二氧化碳排放因子 | 代码内置全国(2022)与华北/东北/华东/华中/西北/南方/西南(2022)因子（0.5366；华北0.6776 等7区 tCO₂/MWh） | 2022 年因子（2024-12-26 公告发布） | 政府公开排放因子公告 | 已复核 | 是 | [原页](https://www.mee.gov.cn/xxgk2018/xxgk/xxgk01/202412/t20241226_1099413.html) | 打开公告 HTML 内嵌表核对或选 national_2022 / region_*_2022 |
| 外购热力默认排放因子 | Scope 2 外购蒸汽/热水默认因子（0.11 tCO₂/GJ） | 2023-10 公开填报说明（延续指南缺省口径；代码注册年份2015） | 政府公开核算填报规范 | 已复核 | 是 | [原页](https://www.mee.gov.cn/xxgk2018/xxgk/xxgk06/202310/W020231018422353335935.pdf) | 查阅官方 PDF 7.4.2.3 节或界面自定义热力因子 |
| IPCC 2006 国家温室气体清单指南 第二卷 能源方法论 | 化石燃料燃烧碳排放核算方法论（NCV × 单位热值含碳量 × 氧化率 × 44/12） | 2006 IPCC Guidelines Vol.2 Energy（含 Ch.2 Stationary Combustion） | IPCC 官方公开出版物（引用须署名） | 已复核 | 否 | [原页](https://www.ipcc-nggip.iges.or.jp/public/2006gl/vol2.html) | 从官方目录页下载第2章固定源燃烧 PDF |
| 7 类化石燃料默认缺省参数表（原煤 NCV/含碳量/氧化率等） | 7 类化石燃料燃烧默认参数（低位热值 / 单位热值含碳量 / 碳氧化率）——演示缺省值进默认演示核算、非已核基准（未逐项命中 2011 原表）（1.9003 tCO₂/t（原煤折算示例）） | 当前版本默认演示参数（原标年份 2011 仅作参考年份，非逐项核原表年份） | MIT License 代码；参数为演示参数（演示缺省值进默认演示核算、非已核基准，未逐项命中 2011 清单指南原表同组数值，不作已核官方因子宣传） | 演示参数 | 是 | [原页](https://github.com/LHC-0305/carbon-accounting-tool/blob/main/src/factors.py) | 随代码仓库获取 src/factors.py 中的 FUEL_FACTORS（无独立外部数据包下载）；参数参考核对文件：国家发改委行业企业核算指南 PDF https://www.ndrc.gov.cn/xxgk/zcfb/tz/201311/W020190905508187346415.pdf |
| 模型基准碳价演示参数 | 碳履约成本与减排收益测算的基准碳价（非市场实时行情）（95 元/tCO₂） | v0.1 默认参数 | MIT License（演示假设，非市场报价） | 演示参数 | 是 | [原页](https://github.com/LHC-0305/carbon-accounting-tool/blob/main/src/native_carbon.py) | 界面滑块或 --carbon-price 参数调整 |
| 全国碳市场 CEA 综合价格时点行情（外部参考） | 上海环交所全国碳排放权交易综合价格收盘价（仅外部参考，不进基准模型）（91.29 元/吨（收盘）） | 2026-12-28 15:00 时点收盘（开盘90.00、最高91.70、最低89.99、涨跌+0.92） | 交易所公开行情展示（转载引用须注明来源与时点，禁止冒称实时行情） | 已复核 | 否 | [原页](https://www.cneeex.com/zhhq/quotshown.html) | 打开上海环交所官方行情页查看最新时点 |
| 蒙特卡洛不确定性模拟默认随机种子 | run_carbon_monte_carlo 默认随机种子与碳价均值参数，保证同输入可复现（20261225 整数随机种子） | v0.1 默认参数 | MIT License | 演示参数 | 是 | [原页](https://github.com/LHC-0305/carbon-accounting-tool/blob/main/src/native_carbon.py) | 调用 run_carbon_monte_carlo(..., seed=20261225) 复算 |
| 原煤燃烧排放因子手算公式对账（NCV×CC×OF×44/12） | 原煤缺省参数 NCV=20.908 GJ/t、碳含量 CC=0.02637 tC/GJ、氧化率 OF=0.94，手算排放因子 = 20.908×0.02637×0.94×44/12 = 1.9002988488 tCO₂/t（1.9003 tCO₂/t（精确 1.9002988488，README/代码四舍五入展示 1.9003）） | v0.1（参数版本年标注 2011 行业指南/IPCC 缺省口径） | MIT License（模型默认演示因子参数） | 演示参数 | 是 | [原页](https://github.com/LHC-0305/carbon-accounting-tool/blob/main/src/factors.py) | 直接读取 FUEL_FACTORS['raw_coal'].ef_tco2_per_unit 并对乘积复算 |
| 2022 年 30 省省级电力平均二氧化碳排放因子（合并组条目） | 30 省省级电力平均排放因子全量入 manifest；区间 0.1073（云南）–0.7252（河北）kgCO2/kWh，示例：河北 0.7252、江苏 0.5978、广东 0.4403、四川 0.1404、云南 0.1073（区间 0.1073–0.7252（30 省逐省值见 model_values.provinces_zh 与 src/factors.py） kgCO2/kWh（数值同 tCO2/MWh）） | 2022 年电力因子（公告落款 2024-12-20，官网发布 2024-12-26）；适用年份 2022 | 政府公开排放因子公告（公开引用并注明来源与适用年份） | 已复核 | 否 | [原页](https://www.mee.gov.cn/xxgk2018/xxgk/xxgk01/202412/t20241226_1099413.html) | 公告页正文表 3 直接查看 30 省因子（该公告无独立 PDF 附件）；本地入库文件 src/factors.py（SHA-256: 4c409ea6c9af9f2fda06ca2f6abc1e74632689381a7a79c588a34d73449ff0ad），代码键名 prov_<省拼音>_2022 |
| 负结果记录：云南低电网因子下采购 40 元/MWh 溢价绿电替代碳配额不经济（净亏损） | 非定义性业务负结果：在云南 2022 电网因子 0.1073 tCO2/MWh 下，购买溢价 40 元/MWh 的绿电抵扣碳排放，单 MWh 碳成本仅节省 10.1935 元、远低于 40 元溢价，每替代 1 MWh 净经济损失 29.8065 元；30 省中 6 省在 40 元/MWh 溢价、95 元/t 碳价下隐含减排成本高于碳价（-29.8065 元/MWh（单位电量净经济性收益 = 碳成本节省 − 绿电溢价）） | 当前版本模型实跑（参数情景：绿电溢价 40 元/MWh、ETS 碳价 95 元/tCO2） | MIT License（模型演示参数情景负结果记录，非市场投资建议） | 演示参数 | 否 | [原页](https://github.com/LHC-0305/carbon-accounting-tool/blob/main/src/ppa_roi.py) | 代码内置模型；复算命令：python3 -c "from src.ppa_roi import compute_green_power_roi_matrix as f; print(f(40.0, 95.0).to_string())" |
<!-- END:DATA_SOURCE_TABLE -->

## 示例核算实测结果（演示数据，全国 2023 电网因子 `0.5306`）

- **总碳排放量**：**`15,282.75 tCO₂`**（Scope 1：**`6,269.05 tCO₂` / 41.02%**；Scope 2：**`9,013.70 tCO₂` / 58.98%**）
- **综合能耗**：**`5,378.78 tce`**（单位能耗碳排 `2.8413 tCO₂/tce`；按年产值 4.5 亿元计，万元产值碳排强度 **`0.3396 tCO₂/万元`**）
- **恒等式对账误差**（`Scope 1 + Scope 2 - Total`）：**`1.82e-12 tCO₂`**

| 能源品种 | 范围 | 活动数据 | 排放因子 | 碳排放量 (tCO₂) | 碳排占比 | 折标煤 (tce) | 能耗占比 |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 外购电网电力 | Scope 2 | 14,500 MWh | 0.5306 | **7,693.70** | **50.34%** | 1,782.05 | 33.13% |
| 原煤 | Scope 1 | 1,800 t | 1.9003 | 3,420.54 | 22.38% | 1,285.74 | 23.90% |
| 天然气 | Scope 1 | 120 万m³ | 21.6219 | 2,594.63 | 16.98% | 1,596.00 | 29.67% |
| 外购热力(蒸汽/热水) | Scope 2 | 12,000 GJ | 0.1100 | 1,320.00 | 8.64% | 409.44 | 7.61% |
| 柴油 | Scope 1 | 65 t | 3.0959 | 201.23 | 1.32% | 94.71 | 1.76% |
| 汽油 | Scope 1 | 18 t | 2.9251 | 52.65 | 0.34% | 26.49 | 0.49% |
| 绿电直购/绿证(市场法) | Scope 2 | 1,500 MWh | 0.0000 | 0.00 | 0.00% | 184.35 | 3.43% |

### 减排情景对比与碳价敏感性（基准碳价 `95 元/tCO₂`）

| 情景名称 | Scope 1 (tCO₂) | Scope 2 (tCO₂) | 总碳排放 (tCO₂) | 较基准减排 (tCO₂) | 减排比例 | 碳成本 (万元/年) | 节省 (万元/年) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 基准情景 (BAU) | 6,269.05 | 9,013.70 | 15,282.75 | 0.00 | 0.00% | 145.19 | 0.00 |
| 节能技改 (-10%) | 5,642.14 | 8,112.33 | 13,754.47 | 1,528.27 | 10.00% | 130.67 | 14.52 |
| 绿电替代 (+30%) | 6,269.05 | 6,705.59 | 12,974.64 | 2,308.11 | 15.10% | 123.26 | 21.93 |
| 煤改气 (100%) | 4,938.69 | 9,013.70 | 13,952.39 | 1,330.36 | 8.70% | 132.55 | 12.64 |
| **综合深度减排** | **4,346.05** | **4,546.83** | **8,892.87** | **6,389.88** | **41.81%** | **84.48** | **60.70** |

## 示例结果图表（基础 5 张 + 进阶专题 12 张，共 17 张中文图）

### 基础核算图（5 张）

![分能源品种排放结构与占比](docs/images/emission_structure_breakdown.png)
![5大减排情景对比](docs/images/decarbonization_scenarios.png)
![碳价履约成本敏感性](docs/images/carbon_price_sensitivity.png)
![全国及7大区域电网排放因子](docs/images/official_grid_factors.png)
![能耗占比与碳排占比错配分析](docs/images/energy_vs_emission_share.png)

### 进阶专题图（12 张）

![企业边际减排成本曲线MACC](docs/images/macc_abatement_curve.png)
![100万次蒙特卡洛碳风险分布](docs/images/monte_carlo_carbon_risk.png)
![欧盟CBAM碳关税敞口](docs/images/cbam_tariff_exposure.png)
![企业全口径碳足迹Scope123](docs/images/scope123_footprint.png)
![全国30省市电力排放因子排序](docs/images/provincial_30_grid_ranking.png)
![2025-2035企业脱碳路径与SBTi目标](docs/images/sbti_decarbonization_pathway.png)
![IPCC Tier 2总排放不确定性方差贡献Pareto](docs/images/uncertainty_variance_pareto.png)
![集团4大跨省基地合并排放对比](docs/images/multi_site_consolidation.png)
![CAPEX预算约束减排投资前沿](docs/images/capex_abatement_frontier.png)
![绿电溢价跨省隐含减排成本对比](docs/images/green_power_roi_by_province.png)
![8760h逐时电网动态碳排放因子](docs/images/hourly_247_grid_intensity.png)
![内部碳定价ICP对EBITDA利润率压力测试](docs/images/icp_ebitda_stress_test.png)

## 快速运行

```bash
pip install -r requirements.txt
python3 -m unittest discover -s tests -v              # 24 项单元测试全部通过（含手算对账、C/Python 核一致性与情景约束）
python3 cli.py --grid national_2023 --carbon-price 95 --excel out.xlsx
python3 examples/generate_outputs.py                  # 生成演示 CSV、因子来源 CSV、基础 6 表 Excel、报告与基础 5 张中文图
streamlit run app.py                                  # 启动交互式看板（支持上传自定义 CSV 与参数调优）
```

## 项目结构

```text
carbon-accounting-tool/
├── src/
│   ├── factors.py       # 权威排放因子库（全国/7区域/30省电力 + 热力 + 7类化石燃料）
│   ├── calculator.py    # Scope 1/2 核算引擎、折标煤与手算对账明细
│   ├── scenarios.py     # 5 大减排情景对比与碳价敏感性矩阵
│   └── exporter.py      # 基础版 6 工作表 + 完整高管版 12 工作表两档 Excel、因子表 CSV 与简报导出
├── tests/              # 24 项单元测试（8 个语义命名测试文件：核算手算对账、MACC/MC、CBAM/Scope3、30省/PCF/SBTi、解析法与Excel、简报、CAPEX/PPA/DQR、小时Scope2/ICP）
├── examples/
│   ├── demo_enterprise_energy.csv
│   ├── generate_outputs.py
│   └── outputs/         # 示例 Excel、Markdown 报告、排放因子来源表 CSV
├── docs/images/         # 17 张高清中文图表
├── cli.py               # 命令行一键核算入口
├── app.py               # Streamlit + Plotly 交互看板
├── .github/workflows/ci.yml
├── requirements.txt
└── README.md
```

## 方法边界与假设说明

- Scope 2 电力默认采用生态环境部已发布的 **2023 年全国电力平均排放因子（`0.5306 tCO₂/MWh`）**，绿电直购/绿证按市场法取 `0`；若用于强制履约或出口 CBAM 核算，需同步核对对应地区与年度最新公告口径。
- **Scope 3 边界**：提供 `Scope3供应链筛查` 估算模块（纳入完整高管版 12 工作表导出），属品类筛查估算而非供应商实测活动数据全核算；工业过程排放（如水泥熟料分解、钢铁焦化工艺碳平衡）未纳入核心燃料燃烧 Scope 1 模型，需按对应行业指南另行补充。
- **年份与适用口径**：工具默认全国因子为 2023 年（`0.5306`），区域与 30 省默认因子明确标注为 **2022 年** 公告值；生态环境部 2023 年公告附件已发布对应区域/省级新值，本工具为保持默认基准稳定未静默替换，用户可按需选用或自定义因子，核算报告须注明所用因子年份。

## 功能

- **Scope 1 / Scope 2 精确核算与手算对账**：7 类化石燃料燃烧（低位发热量 × 单位热值含碳量 × 碳氧化率 × 44/12）与外购电力/热力间接排放，自动输出能耗折标煤（`tce`）与碳排明细对账。
- **官方电力因子库与来源追踪**：内置 2023 全国因子（0.5306）、2022 全国及 7 大区域因子与 30 省因子（均标注公告年份），支持绿电直购/绿证按市场法扣减与自定义排放因子。
- **两档 Excel 报告导出（实跑核验工作表数）**：基础导出 `build_excel_bytes()` 生成 **6 个工作表**（`核算总览KPI`、`Scope汇总`、`分项核算明细`、`减排情景对比`、`碳价成本敏感性`、`排放因子来源库`）；完整高管版导出 `build_full_v5_excel_bytes()` 生成 **12 个工作表**（上述前 5 表 + `MACC边际减排成本`、`CBAM碳关税2026-2034`、`Scope3供应链筛查`、`30省电网因子排名`、`SBTi脱碳路径2025-2035`、`不确定性方差贡献` + `排放因子来源库`）。
- **减排情景与敏感性分析**：5 大减排情景对比、碳价成本敏感性矩阵、绿电替代与煤改气经济性测算。
- **进阶风险与战略模块**：解析法与 C99 内核蒙特卡洛不确定性交叉验证（默认固定种子 `20261225` 可复现）、方差贡献归因、边际减排成本曲线（MACC）、EU CBAM 碳关税时间表、Scope 3 供应链筛查、30 省绿电隐含成本、SBTi 脱碳路径与内部碳定价压力测试。
- **质量与工程**：命令行 CLI、Streamlit + Plotly 交互看板、C 共享库加速（无编译环境自动回退纯 Python）与 **24 项** `unittest` 单元测试。
