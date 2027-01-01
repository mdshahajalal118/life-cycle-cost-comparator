"""Command-line interface.

    python -m lcccompare.cli compare examples/options.csv
    python -m lcccompare.cli sensitivity examples/options.csv --baseline A_plain_cement_50mm
    python -m lcccompare.cli uncertain examples/options.csv --seed 1
    python -m lcccompare.cli cashflow examples/options.csv --option A_plain_cement_50mm --out cashflow.csv
"""
import argparse

import pandas as pd

from . import __version__
from .lcc import CONFIG_PATH, cashflow_table, compare, load_config, load_options, npv
from .sensitivity import break_even_table, sweep
from .uncertain import simulate

UNITS = "All money is in constant (real) currency units; the discount rate is a real rate."


def _settings(args):
    """Options table plus analysis period, discount rate (fraction) and residual method."""
    cfg = load_config(args.config)
    period = args.period if args.period is not None else int(cfg["analysis_period_years"])
    rate_pct = args.rate if getattr(args, "rate", None) is not None else float(cfg["discount_rate_pct"])
    residual = args.residual or cfg["residual_value_method"]
    if period < 1:
        raise SystemExit("The analysis period must be at least 1 year.")
    pd.set_option("display.width", 250)
    return load_options(args.options), cfg, period, rate_pct / 100.0, residual


def _header(period, rate, residual):
    print(f"Analysis period: {period} years   Real discount rate: {rate * 100:g}%   Residual value: {residual}")
    print(UNITS)


def _save(table, path):
    if path:
        table.to_csv(path, index=False)
        print(f"\nSaved to {path}")


def cmd_compare(args):
    options, _, period, rate, residual = _settings(args)
    result = compare(options, period, rate, residual)
    _header(period, rate, residual)
    print(result.drop(columns="description").round(2).to_string(index=False))
    best = result.iloc[0]
    print(f"\nLowest present-value cost: {best['option_id']} (NPV {best['npv']:.2f}, equivalent annual cost {best['euac']:.2f})")
    _save(result.round(4), args.out)


def cmd_sensitivity(args):
    options, cfg, period, rate, residual = _settings(args)
    rates = [r / 100.0 for r in (args.rates or cfg["sensitivity_discount_rates_pct"])]
    pct = args.life_pct if args.life_pct is not None else float(cfg["sensitivity_life_change_pct"])
    table = sweep(options, period, rates, pct, residual)
    base = compare(options, period, rate, residual)
    base_ranking = " < ".join(base["option_id"])
    table["same_ranking_as_base"] = table["ranking"] == base_ranking
    _header(period, rate, residual)
    print(f"Base ranking (cheapest first): {base_ranking}\n")
    print(f"Discount rates {[r * 100 for r in rates]} %, all service lives changed by -{pct:g}%, 0 and +{pct:g}%:")
    print(table[["discount_rate_pct", "life_change_pct", "cheapest", "same_ranking_as_base"]].to_string(index=False))
    changed = int((~table["same_ranking_as_base"]).sum())
    firsts = sorted(table["cheapest"].unique())
    print(f"\nRanking differs from the base ranking in {changed} of {len(table)} cases. "
          f"Cheapest option across all cases: {', '.join(firsts)}")
    baseline = args.baseline or options.sort_values("initial_cost", kind="stable")["option_id"].iloc[0]
    be = break_even_table(options, baseline, period, rate, residual)
    print(f"\nBreak-even service life against {baseline} (NPV {be['baseline_npv'].iloc[0]:.2f}) at {rate * 100:g}%:")
    print(be.drop(columns=["baseline", "baseline_npv"]).round(1).to_string(index=False, na_rep="-"))
    _save(table.round(4), args.out)


def cmd_uncertain(args):
    options, cfg, period, rate, residual = _settings(args)
    samples = args.samples or int(cfg["monte_carlo_samples"])
    seed = args.seed if args.seed is not None else int(cfg["monte_carlo_seed"])
    summary, _ = simulate(options, period, rate, residual, samples, seed)
    fixed = options.loc[options["service_life_low"].isna(), "option_id"].tolist()
    _header(period, rate, residual)
    print(f"Monte Carlo: {samples} samples, seed {seed}; service life lognormal, low/high read as 10th/90th percentiles")
    if fixed:
        print(f"No low/high given, service life held fixed: {', '.join(fixed)}")
    show = summary.round(2)
    show["prob_cheapest"] = (summary["prob_cheapest"] * 100).round(1).astype(str) + "%"
    print(show.to_string(index=False))
    _save(summary.round(4), args.out)


def cmd_cashflow(args):
    options, _, period, rate, residual = _settings(args)
    if args.option not in set(options["option_id"]):
        raise SystemExit(f"No option '{args.option}' in the options file.")
    opt = options[options["option_id"] == args.option].iloc[0]
    table = cashflow_table(opt, period, rate, residual)
    _header(period, rate, residual)
    print(f"Option {args.option}: {len(table)} rows, sum of present values {table['present_value'].sum():.2f} "
          f"(NPV from the closed formula {npv(opt, period, rate, residual=residual):.2f})")
    table.round(6).to_csv(args.out, index=False)
    print(f"\nSaved to {args.out}")


def main(argv=None):
    p = argparse.ArgumentParser(prog="lcccompare", description="Compare reinforced-concrete design options on present-value life-cycle cost.")
    p.add_argument("--version", action="version", version=__version__)
    sub = p.add_subparsers(dest="command", required=True)

    def add(name, func, help_text, rate=True):
        s = sub.add_parser(name, help=help_text)
        s.add_argument("options", help="CSV of design options (see examples/options.csv)")
        s.add_argument("--period", type=int, help="analysis period, whole years")
        if rate:
            s.add_argument("--rate", type=float, help="real discount rate, percent per year")
        s.add_argument("--residual", choices=["straight_line", "none"], help="residual value method")
        s.add_argument("--config", default=str(CONFIG_PATH))
        s.set_defaults(func=func)
        return s

    c = add("compare", cmd_compare, "net present value, equivalent annual cost and ranking")
    c.add_argument("--out", help="save the table to this CSV file")

    s = add("sensitivity", cmd_sensitivity, "ranking across discount rates and service lives, and break-even service life")
    s.add_argument("--rates", type=float, nargs="+", help="discount rates to try, percent per year")
    s.add_argument("--life-pct", type=float, help="scale all service lives down and up by this percentage")
    s.add_argument("--baseline", help="option_id of the baseline for the break-even (default: lowest initial cost)")
    s.add_argument("--out", help="save the sweep table to this CSV file")

    u = add("uncertain", cmd_uncertain, "Monte Carlo run with low/median/high service lives")
    u.add_argument("--samples", type=int)
    u.add_argument("--seed", type=int)
    u.add_argument("--out", help="save the summary to this CSV file")

    f = add("cashflow", cmd_cashflow, "write the year-by-year cash flow of one option to CSV")
    f.add_argument("--option", required=True, help="option_id")
    f.add_argument("--out", required=True, help="CSV file to write")

    args = p.parse_args(argv)
    args.func(args)


if __name__ == "__main__":
    main()
