"""Sensitivity of the ranking to the discount rate and to service life, and break-even service life."""
import numpy as np
import pandas as pd
from scipy.optimize import brentq

from .lcc import compare, npv


def sweep(options, period, rates, life_change_pct, residual="straight_line"):
    """Re-run the comparison for every discount rate and for all service lives scaled down, unchanged and up."""
    rows = []
    for rate in rates:
        for change in (-life_change_pct, 0.0, life_change_pct):
            scaled = options.copy()
            scaled["service_life_years"] = options["service_life_years"] * (1.0 + change / 100.0)
            result = compare(scaled, period, rate, residual)
            row = {"discount_rate_pct": rate * 100.0, "life_change_pct": change,
                   "cheapest": result["option_id"].iloc[0], "ranking": " < ".join(result["option_id"])}
            row.update({f"npv_{oid}": value for oid, value in zip(result["option_id"], result["npv"])})
            rows.append(row)
    return pd.DataFrame(rows)


def break_even_life(opt, target_npv, period, rate, residual="straight_line", max_life=None):
    """Service life at which the NPV of `opt` equals `target_npv`.

    Returns (years, note). Searches from 1 year to `max_life` (default 5 analysis periods) for the
    first life at which the option becomes no dearer than the target, then refines it with Brent's method.
    """
    max_life = max_life or 5.0 * period
    gap = lambda life: npv(opt, period, rate, life=float(life), residual=residual) - target_npv
    grid = np.linspace(1.0, max_life, 2000)
    gaps = npv(opt, period, rate, life=grid, residual=residual) - target_npv
    if gaps[0] <= 0:
        return None, "cheaper than the baseline at any service life of 1 year or more"
    below = np.flatnonzero(gaps <= 0)
    if below.size == 0:
        return None, f"dearer than the baseline at any service life up to {max_life:.0f} years"
    i = below[0]
    return float(brentq(gap, grid[i - 1], grid[i], xtol=1e-8)), "ok"


def break_even_table(options, baseline_id, period, rate, residual="straight_line"):
    """Break-even service life of every other option against the baseline at its stated service life."""
    if baseline_id not in set(options["option_id"]):
        raise SystemExit(f"No option '{baseline_id}' in the options file.")
    base = options[options["option_id"] == baseline_id].iloc[0]
    target = npv(base, period, rate, residual=residual)
    rows = []
    for _, opt in options[options["option_id"] != baseline_id].iterrows():
        years, note = break_even_life(opt, target, period, rate, residual)
        rows.append({"option_id": opt["option_id"], "baseline": baseline_id, "baseline_npv": target,
                     "stated_life_years": opt["service_life_years"], "break_even_life_years": years, "note": note})
    return pd.DataFrame(rows)
