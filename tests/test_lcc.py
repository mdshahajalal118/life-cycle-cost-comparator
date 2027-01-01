"""Tests of the discounting formulas against hand calculations.

Run with:  python -m pytest -q
"""
import numpy as np
import pytest

from lcccompare.lcc import (capital_recovery_factor, cashflow_table, compare, euac, load_options,
                            n_replacements, npv, present_value, residual_value)


def option(**changes):
    opt = {"option_id": "X", "initial_cost": 1000.0, "service_life_years": 30.0, "replacement_cost": 1000.0,
           "annual_maintenance": 0.0, "periodic_maintenance_cost": 0.0, "periodic_maintenance_interval": np.nan,
           "service_life_low": np.nan, "service_life_high": np.nan}
    opt.update(changes)
    return opt


def test_present_value_of_a_single_cost():
    assert present_value(100, 0.04, 10) == pytest.approx(67.556, abs=0.001)   # 100 / 1.04^10
    assert present_value(100, 0.0, 10) == 100


def test_capital_recovery_factor():
    assert capital_recovery_factor(0.04, 20) == pytest.approx(0.073582, abs=1e-6)   # 0.04 * 1.04^20 / (1.04^20 - 1)
    assert capital_recovery_factor(0.0, 20) == pytest.approx(0.05)                  # 1 / 20
    assert euac(1000, 20, 0.04) == pytest.approx(73.58, abs=0.01)


def test_number_of_replacements():
    assert n_replacements(30, 75) == 2    # at years 30 and 60
    assert n_replacements(25, 75) == 2    # at 25 and 50; none at the end of the period
    assert n_replacements(100, 75) == 0


def test_npv_with_replacements_and_residual_value():
    # Replacements at 30 and 60. The one at 60 has 15 of its 30 years left at year 75: residual 500.
    # 1000 + 1000/1.04^30 + 1000/1.04^60 - 500/1.04^75 = 1000 + 308.319 + 95.060 - 26.392
    assert residual_value(option(), 75, 30) == pytest.approx(500)
    assert npv(option(), 75, 0.04) == pytest.approx(1376.987, abs=0.001)
    # Without the residual credit.
    assert npv(option(), 75, 0.04, residual="none") == pytest.approx(1403.379, abs=0.001)


def test_zero_discount_rate_is_the_plain_sum():
    assert npv(option(), 75, 0.0) == pytest.approx(1000 + 1000 + 1000 - 500)
    assert euac(2500, 75, 0.0) == pytest.approx(2500 / 75)


def test_service_life_longer_than_the_analysis_period():
    # No replacement; a quarter of the original 100-year life is left at year 75.
    opt = option(service_life_years=100.0)
    assert npv(opt, 75, 0.0) == pytest.approx(1000 - 250)
    assert npv(opt, 75, 0.04) == pytest.approx(1000 - 250 / 1.04 ** 75)


def test_maintenance():
    # Annual 10 for 20 years at 4%: 10 * (1 - 1.04^-20) / 0.04 = 135.903.
    # Periodic 50 at years 5, 10 and 15 (not at year 20, the end of the period): 41.096 + 33.778 + 27.763.
    opt = option(initial_cost=0.0, replacement_cost=0.0, service_life_years=1000.0, annual_maintenance=10.0,
                 periodic_maintenance_cost=50.0, periodic_maintenance_interval=5.0)
    assert npv(opt, 20, 0.04) == pytest.approx(135.903 + 102.637, abs=0.002)


def test_cashflow_table_adds_up_to_the_npv():
    opt = option(service_life_years=22.5, replacement_cost=800.0, annual_maintenance=3.0,
                 periodic_maintenance_cost=40.0, periodic_maintenance_interval=8.0)
    table = cashflow_table(opt, 75, 0.03)
    assert table["present_value"].sum() == pytest.approx(npv(opt, 75, 0.03))
    assert list(table.loc[table["replacement"] > 0, "year"]) == [22.5, 45.0, 67.5]
    assert table["residual_value"].iloc[-1] == pytest.approx(-800 * 15 / 22.5)   # 15 of 22.5 years unused


def test_npv_is_continuous_where_the_number_of_replacements_changes():
    opt = option(replacement_cost=700.0)
    assert npv(opt, 75, 0.04, life=74.999) == pytest.approx(npv(opt, 75, 0.04, life=75.001), abs=0.1)


def test_options_file_and_ranking(tmp_path):
    path = tmp_path / "options.csv"
    path.write_text("# comment\noption_id,initial_cost,service_life_years,replacement_cost,replacement_fraction\n"
                    "short,1000,30,,\nlong,1100,100,,0.5\namount,1000,30,600,\n")
    options = load_options(path)
    assert list(options["replacement_cost"]) == [1000, 550, 600]   # blank -> same as initial; fraction; amount
    result = compare(options, 75, 0.04)
    assert list(result["option_id"]) == ["long", "amount", "short"]
    assert list(result["rank"]) == [1, 2, 3]
    assert result["npv"].iloc[2] == pytest.approx(1376.987, abs=0.001)
    assert result["euac"].iloc[2] == pytest.approx(1376.987 * 0.04 * 1.04 ** 75 / (1.04 ** 75 - 1), abs=0.001)
