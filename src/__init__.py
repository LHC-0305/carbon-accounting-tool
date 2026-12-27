"""Core package for enterprise carbon accounting tool (项目7 碳排放核算工具)."""

from .calculator import (
    AccountingResult,
    compute_carbon_accounting,
    create_demo_enterprise_data,
    load_activity_csv,
)
from .exporter import build_excel_bytes, build_markdown_report, export_excel, export_factors_csv
from .factors import (
    DEFAULT_GRID_FACTOR_KEY,
    FUEL_FACTORS,
    GRID_FACTORS,
    HEAT_FACTOR_DEFAULT,
    factors_to_dataframe,
)
from .scenarios import (
    ScenarioSpec,
    build_default_scenarios,
    compute_carbon_price_sensitivity,
    evaluate_scenarios,
)

__all__ = [
    "DEFAULT_GRID_FACTOR_KEY",
    "FUEL_FACTORS",
    "GRID_FACTORS",
    "HEAT_FACTOR_DEFAULT",
    "factors_to_dataframe",
    "AccountingResult",
    "compute_carbon_accounting",
    "create_demo_enterprise_data",
    "load_activity_csv",
    "ScenarioSpec",
    "build_default_scenarios",
    "evaluate_scenarios",
    "compute_carbon_price_sensitivity",
    "build_excel_bytes",
    "export_excel",
    "export_factors_csv",
    "build_markdown_report",
]
