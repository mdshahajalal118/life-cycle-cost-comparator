"""Discounted cash flow of a design option: cash-flow table, net present value, equivalent annual cost.

All money is in constant (real) currency units and the discount rate is a real rate,
given as a fraction (0.04 for 4 percent). Time is in years from construction (year 0).
"""
from pathlib import Path

import numpy as np
import pandas as pd
import yaml

CONFIG_PATH = Path(__file__).resolve().parent.parent / "config" / "parameters.yaml"
EPS = 1e-9
REQUIRED = ["option_id", "initial_cost", "service_life_years"]
OPTIONAL = ["service_life_low", "service_life_high", "replacement_cost", "replacement_fraction",
            "annual_maintenance", "periodic_maintenance_cost", "periodic_maintenance_interval"]
ITEMS = ["initial", "replacement", "annual_maintenance", "periodic_maintenance", "residual_value"]
RESIDUAL_METHODS = ("straight_line", "none")


def load_config(path=CONFIG_PATH):
    with open(path, encoding="utf-8") as f:
        return yaml.safe_load(f)


def load_options(path):
    """Read and check the options CSV. Fills `replacement_cost` for every row."""
    df = pd.read_csv(path, comment="#", dtype={"option_id": str, "description": str})
    for col in REQUIRED:
        if col not in df.columns:
            raise SystemExit(f"Options file needs a '{col}' column.")
    if "description" not in df.columns:
        df["description"] = ""
    df["description"] = df["description"].fillna("")
    for col in REQUIRED[1:] + OPTIONAL:
        df[col] = pd.to_numeric(df[col], errors="raise").astype(float) if col in df.columns else np.nan
    if df["option_id"].isna().any() or df["option_id"].duplicated().any():
        raise SystemExit("Every option needs a unique option_id.")
    if df[["initial_cost", "service_life_years"]].isna().any().any() or (df["service_life_years"] <= 0).any():
        raise SystemExit("Every option needs an initial_cost and a service_life_years above zero.")
    # Replacement cost: the amount if given, otherwise a fraction of the initial cost (1.0 if blank).
    df["replacement_cost"] = df["replacement_cost"].fillna(df["replacement_fraction"].fillna(1.0) * df["initial_cost"])
    for col in ("annual_maintenance", "periodic_maintenance_cost"):
        df[col] = df[col].fillna(0.0)
    if ((df["periodic_maintenance_cost"] != 0) & ~(df["periodic_maintenance_interval"] > 0)).any():
        raise SystemExit("A periodic_maintenance_cost needs a periodic_maintenance_interval above zero.")
    lo, hi, med = df["service_life_low"], df["service_life_high"], df["service_life_years"]
    if (lo.isna() != hi.isna()).any() or (lo > med).any() or (hi < med).any() or (lo <= 0).any():
        raise SystemExit("Give service_life_low and service_life_high together, with 0 < low <= service_life_years <= high.")
    return df.reset_index(drop=True)


def discount_factor(rate, t):
    """Present value of one unit paid at time t: 1 / (1 + rate)^t."""
    return (1.0 + rate) ** (-np.asarray(t, dtype=float))


def present_value(amount, rate, t):
    return amount * discount_factor(rate, t)


def capital_recovery_factor(rate, period):
    """Converts a present value into an equal yearly amount over `period` years."""
    if abs(rate) < 1e-12:
        return 1.0 / period
    growth = (1.0 + rate) ** period
    return rate * growth / (growth - 1.0)


def n_replacements(life, period):
    """Replacements at life, 2*life, ... strictly before the end of the analysis period."""
    return np.maximum(np.ceil((period - EPS) / np.asarray(life, dtype=float)) - 1.0, 0.0)


def residual_value(opt, period, life, method="straight_line"):
    """Unused share of the last installation (original or replacement) at the end of the period."""
    if method not in RESIDUAL_METHODS:
        raise SystemExit(f"Unknown residual value method '{method}'. Use one of {RESIDUAL_METHODS}.")
    life = np.asarray(life, dtype=float)
    if method == "none":
        return np.zeros_like(life)
    n = n_replacements(life, period)
    last_cost = np.where(n == 0, opt["initial_cost"], opt["replacement_cost"])
    return last_cost * ((n + 1.0) * life - period) / life


def maintenance_schedule(opt, period):
    """(years, amounts) for annual maintenance (end of years 1..period) and periodic maintenance."""
    annual = np.arange(1, int(period) + 1, dtype=float)
    interval = opt["periodic_maintenance_interval"]
    periodic = np.arange(interval, period - EPS, interval) if opt["periodic_maintenance_cost"] else np.array([])
    return annual, periodic


def npv(opt, period, rate, life=None, residual="straight_line"):
    """Net present value of all costs of one option. `life` may be an array (one NPV per value)."""
    lives = np.atleast_1d(np.asarray(opt["service_life_years"] if life is None else life, dtype=float))
    n = n_replacements(lives, period)
    k = np.arange(1, int(n.max()) + 1, dtype=float)[:, None]
    replacements = (opt["replacement_cost"] * discount_factor(rate, k * lives) * (k <= n)).sum(axis=0)
    annual, periodic = maintenance_schedule(opt, period)
    maintenance = (present_value(opt["annual_maintenance"], rate, annual).sum()
                   + present_value(opt["periodic_maintenance_cost"], rate, periodic).sum())
    credit = present_value(residual_value(opt, period, lives, residual), rate, period)
    total = opt["initial_cost"] + replacements + maintenance - credit
    return float(total[0]) if np.ndim(life) == 0 else total


def euac(npv_value, period, rate):
    """Equivalent uniform annual cost."""
    return npv_value * capital_recovery_factor(rate, period)


def cashflow_table(opt, period, rate, residual="straight_line"):
    """Year-by-year cash flow of one option, with discount factors and present values."""
    life = float(opt["service_life_years"])
    annual, periodic = maintenance_schedule(opt, period)
    rows = [(0.0, "initial", opt["initial_cost"])]
    rows += [(k * life, "replacement", opt["replacement_cost"]) for k in range(1, int(n_replacements(life, period)) + 1)]
    rows += [(t, "annual_maintenance", opt["annual_maintenance"]) for t in annual]
    rows += [(t, "periodic_maintenance", opt["periodic_maintenance_cost"]) for t in periodic]
    rows.append((float(period), "residual_value", -float(residual_value(opt, period, life, residual))))
    flows = pd.DataFrame(rows, columns=["year", "item", "amount"])
    flows["year"] = flows["year"].round(6)
    table = flows.pivot_table(index="year", columns="item", values="amount", aggfunc="sum", fill_value=0.0)
    table = table.reindex(columns=ITEMS, fill_value=0.0).reset_index()
    table.columns.name = None
    table["total"] = table[ITEMS].sum(axis=1)
    table["discount_factor"] = discount_factor(rate, table["year"])
    table["present_value"] = table["total"] * table["discount_factor"]
    return table


def compare(options, period, rate, residual="straight_line"):
    """NPV, equivalent annual cost, number of replacements and rank of every option (cheapest first)."""
    out = options[["option_id", "description", "initial_cost", "service_life_years"]].copy()
    out["replacements"] = n_replacements(options["service_life_years"], period).astype(int)
    out["npv"] = [npv(opt, period, rate, residual=residual) for _, opt in options.iterrows()]
    out["euac"] = euac(out["npv"], period, rate)
    out["rank"] = out["npv"].rank(method="min").astype(int)
    return out.sort_values("npv", kind="stable").reset_index(drop=True)
