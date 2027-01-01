"""Monte Carlo comparison with uncertain service lives.

Each service life is lognormal. The median is `service_life_years`; `service_life_low` and
`service_life_high` are read as the 10th and 90th percentiles. Options are sampled independently.
"""
import numpy as np
import pandas as pd

from .lcc import npv

Z90 = 1.2815515655446004   # 90th percentile of the standard normal distribution
MIN_LIFE_YEARS = 1.0       # sampled lives are not allowed below this


def lognormal_params(low, median, high):
    """mu and sigma of ln(life): mu = ln(median), sigma = ln(high / low) / (2 * z90)."""
    return np.log(median), (np.log(high) - np.log(low)) / (2.0 * Z90)


def sample_lives(opt, samples, rng):
    if np.isnan(opt["service_life_low"]):
        return np.full(samples, float(opt["service_life_years"]))   # no range given: fixed
    mu, sigma = lognormal_params(opt["service_life_low"], opt["service_life_years"], opt["service_life_high"])
    return np.maximum(rng.lognormal(mu, sigma, samples), MIN_LIFE_YEARS)


def simulate(options, period, rate, residual="straight_line", samples=10000, seed=1):
    """Returns (summary table, matrix of sampled NPVs with one column per option)."""
    rng = np.random.default_rng(seed)
    values = pd.DataFrame({opt["option_id"]: npv(opt, period, rate, life=sample_lives(opt, samples, rng), residual=residual)
                           for _, opt in options.iterrows()})
    cheapest = values.to_numpy().argmin(axis=1)
    summary = pd.DataFrame({
        "option_id": values.columns,
        "npv_mean": values.mean().to_numpy(),
        "npv_p10": values.quantile(0.10).to_numpy(),
        "npv_median": values.quantile(0.50).to_numpy(),
        "npv_p90": values.quantile(0.90).to_numpy(),
        "prob_cheapest": np.bincount(cheapest, minlength=values.shape[1]) / samples,
    })
    return summary.sort_values("npv_mean", kind="stable").reset_index(drop=True), values
