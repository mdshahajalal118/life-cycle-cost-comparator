"""Tests of the sensitivity sweep, the break-even solver, the Monte Carlo run and the command line."""
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from lcccompare.cli import main
from lcccompare.lcc import load_options, npv
from lcccompare.sensitivity import break_even_life, sweep
from lcccompare.uncertain import lognormal_params, sample_lives, simulate
from test_lcc import option

EXAMPLE = str(Path(__file__).resolve().parent.parent / "examples" / "options.csv")


def test_break_even_returns_the_baseline_life_for_an_identical_option():
    target = npv(option(service_life_years=25.0), 75, 0.04)
    years, note = break_even_life(option(), target, 75, 0.04)
    assert note == "ok" and years == pytest.approx(25.0, abs=1e-4)


def test_break_even_life_gives_equal_npv():
    target = npv(option(service_life_years=25.0), 75, 0.04)
    dearer = option(initial_cost=1300.0, replacement_cost=1300.0)
    years, _ = break_even_life(dearer, target, 75, 0.04)
    assert years > 25
    assert npv(dearer, 75, 0.04, life=years) == pytest.approx(target, abs=1e-4)


def test_break_even_by_hand_at_zero_discount_rate():
    # At 0% with no replacement, NPV = C - C * (L - 75) / L = 75 C / L. Baseline: 75 * 1000 / 100 = 750.
    # An option costing 1200 breaks even where 75 * 1200 / L = 750, so L = 120 years.
    years, _ = break_even_life(option(initial_cost=1200.0), 750.0, 75, 0.0)
    assert years == pytest.approx(120.0, abs=1e-4)


def test_break_even_not_reached():
    years, note = break_even_life(option(initial_cost=5000.0), 1000.0, 75, 0.04)
    assert years is None and "dearer" in note


def test_sweep_shape_and_rank_reversal():
    options = load_options(EXAMPLE)
    table = sweep(options, 75, [0.0, 0.08], 20.0)
    assert len(table) == 6
    assert set(table["life_change_pct"]) == {-20.0, 0.0, 20.0}
    # A high discount rate favours the option with the lower initial cost.
    assert table["cheapest"].iloc[1] != table["cheapest"].iloc[4]


def test_lognormal_percentiles():
    mu, sigma = lognormal_params(20.0, 40.0, 80.0)
    assert mu == pytest.approx(np.log(40)) and sigma == pytest.approx(np.log(2) / 1.2815516, abs=1e-6)
    lives = sample_lives(option(service_life_years=40.0, service_life_low=20.0, service_life_high=80.0),
                         200000, np.random.default_rng(0))
    assert np.percentile(lives, [10, 50, 90]) == pytest.approx([20, 40, 80], rel=0.02)


def test_monte_carlo_is_reproducible_with_a_fixed_seed():
    options = load_options(EXAMPLE)
    first, values = simulate(options, 75, 0.04, samples=2000, seed=7)
    again, _ = simulate(options, 75, 0.04, samples=2000, seed=7)
    other, _ = simulate(options, 75, 0.04, samples=2000, seed=8)
    pd.testing.assert_frame_equal(first, again)
    assert not first["npv_mean"].equals(other["npv_mean"])
    assert first["prob_cheapest"].sum() == pytest.approx(1.0)
    assert values.shape == (2000, 4)


def test_monte_carlo_without_a_range_equals_the_fixed_result():
    options = load_options(EXAMPLE).assign(service_life_low=np.nan, service_life_high=np.nan)
    summary, _ = simulate(options, 75, 0.04, samples=50, seed=1)
    best = summary.iloc[0]
    assert best["prob_cheapest"] == 1.0
    assert best["npv_p10"] == pytest.approx(best["npv_p90"])


def test_command_line_end_to_end(tmp_path, capsys):
    main(["compare", EXAMPLE, "--period", "75", "--rate", "4", "--out", str(tmp_path / "compare.csv")])
    out = capsys.readouterr().out
    assert "constant (real) currency units" in out and "Lowest present-value cost" in out
    saved = pd.read_csv(tmp_path / "compare.csv")
    assert list(saved["rank"]) == [1, 2, 3, 4] and saved["npv"].is_monotonic_increasing

    main(["sensitivity", EXAMPLE, "--rates", "2", "6", "--life-pct", "25", "--baseline", "A_plain_cement_50mm"])
    assert "Break-even service life against A_plain_cement_50mm" in capsys.readouterr().out

    main(["uncertain", EXAMPLE, "--samples", "500", "--seed", "3", "--out", str(tmp_path / "mc.csv")])
    assert "seed 3" in capsys.readouterr().out
    assert pd.read_csv(tmp_path / "mc.csv")["prob_cheapest"].sum() == pytest.approx(1.0, abs=1e-3)

    main(["cashflow", EXAMPLE, "--option", "A_plain_cement_50mm", "--out", str(tmp_path / "cf.csv")])
    capsys.readouterr()
    table = pd.read_csv(tmp_path / "cf.csv")
    assert len(table) == 76 and table["year"].iloc[-1] == 75
    assert table["present_value"].sum() == pytest.approx(saved.set_index("option_id").loc["A_plain_cement_50mm", "npv"], abs=0.01)

    with pytest.raises(SystemExit):
        main(["cashflow", EXAMPLE, "--option", "no_such_option", "--out", str(tmp_path / "x.csv")])
