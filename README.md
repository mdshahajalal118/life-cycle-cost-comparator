# Life-Cycle Cost Comparator

A free, open-source tool that compares design options for a reinforced-concrete element (for example different mixes and cover depths for a bridge deck or a seawall) on what they cost over an analysis period, not only on what they cost to build. It uses the standard discounted-cash-flow method of life-cycle cost analysis: every future replacement and maintenance cost is converted to its present value and added to the initial cost. It has four commands:

1. **compare** – net present value, equivalent uniform annual cost, number of replacements and ranking of each option.
2. **sensitivity** – repeats the comparison across a list of discount rates and with service lives scaled down and up, says whether the ranking changes, and finds the break-even service life of each option against a baseline.
3. **uncertain** – a Monte Carlo run in which each service life is a low / median / high estimate; reports the spread of net present value and the probability that each option is the cheapest.
4. **cashflow** – writes the year-by-year cash flow of one option to a CSV file so that a reviewer can check it by hand.

All money is in constant (real) currency units, and the discount rate is a real rate.

> **Status: prototype, version 0.1.** This is research software. It does not replace an agency's life-cycle cost procedure or the engineer's judgment, and it must not be used as the basis for a procurement or funding decision. See [Limitations](#limitations).

It is a companion to the author's [Coastal Service-Life Estimator](https://github.com/mdshahajalal118/coastal-service-life-estimator). That tool estimates years of service; this one turns the years into cost.

## Example

The example file `examples/options.csv` holds four options for a bridge deck. **The example costs and service lives are made up for demonstration.** They do not come from a real project or from a run of the service-life tool.

```
python -m lcccompare.cli compare examples/options.csv --out results/example_compare.csv
```

```
Analysis period: 75 years   Real discount rate: 4%   Residual value: straight_line
All money is in constant (real) currency units; the discount rate is a real rate.
              option_id  initial_cost  service_life_years  replacements    npv  euac  rank
G_slag_and_fly_ash_65mm         470.0                70.0             1 584.33 24.68     1
      C_30pct_slag_50mm         415.0                40.0             1 621.26 26.24     2
    B_plain_cement_75mm         430.0                35.0             2 676.37 28.56     3
    A_plain_cement_50mm         400.0                25.0             2 753.42 31.82     4

Lowest present-value cost: G_slag_and_fly_ash_65mm (NPV 584.33, equivalent annual cost 24.68)
```

With these made-up inputs the option that is dearest to build has the lowest present-value cost, because it is replaced once in 75 years and the cheapest option twice.

```
python -m lcccompare.cli sensitivity examples/options.csv --baseline A_plain_cement_50mm --out results/example_sensitivity.csv
```

```
Base ranking (cheapest first): G_slag_and_fly_ash_65mm < C_30pct_slag_50mm < B_plain_cement_75mm < A_plain_cement_50mm

Discount rates [0.0, 2.0, 4.0, 6.0, 8.0] %, all service lives changed by -20%, 0 and +20%:
 discount_rate_pct  life_change_pct                cheapest  same_ranking_as_base
               0.0            -20.0 G_slag_and_fly_ash_65mm                  True
               0.0              0.0 G_slag_and_fly_ash_65mm                  True
               0.0             20.0 G_slag_and_fly_ash_65mm                  True
               2.0            -20.0 G_slag_and_fly_ash_65mm                  True
               2.0              0.0 G_slag_and_fly_ash_65mm                  True
               2.0             20.0 G_slag_and_fly_ash_65mm                  True
               4.0            -20.0 G_slag_and_fly_ash_65mm                  True
               4.0              0.0 G_slag_and_fly_ash_65mm                  True
               4.0             20.0 G_slag_and_fly_ash_65mm                  True
               6.0            -20.0 G_slag_and_fly_ash_65mm                  True
               6.0              0.0       C_30pct_slag_50mm                 False
               6.0             20.0       C_30pct_slag_50mm                 False
               8.0            -20.0       C_30pct_slag_50mm                 False
               8.0              0.0       C_30pct_slag_50mm                 False
               8.0             20.0       C_30pct_slag_50mm                 False

Ranking differs from the base ranking in 5 of 15 cases. Cheapest option across all cases: C_30pct_slag_50mm, G_slag_and_fly_ash_65mm

Break-even service life against A_plain_cement_50mm (NPV 753.42) at 4%:
              option_id  stated_life_years  break_even_life_years note
    B_plain_cement_75mm               35.0                   28.2   ok
      C_30pct_slag_50mm               40.0                   26.6   ok
G_slag_and_fly_ash_65mm               70.0                   32.7   ok
```

(The first two lines of output, which repeat the analysis period, rate and currency note, are left out here and below.) The ranking holds up to a 4% discount rate and changes at 6% and 8%, where future replacements count for less. The break-even table says, for example, that option G needs to last 32.7 years to cost the same as the baseline lasting its stated 25 years.

```
python -m lcccompare.cli uncertain examples/options.csv --seed 1 --out results/example_uncertain.csv
```

```
Monte Carlo: 10000 samples, seed 1; service life lognormal, low/high read as 10th/90th percentiles
              option_id  npv_mean  npv_p10  npv_median  npv_p90 prob_cheapest
G_slag_and_fly_ash_65mm    611.27   566.40      585.19   687.08         46.6%
      C_30pct_slag_50mm    645.90   540.34      622.65   777.30         33.6%
    B_plain_cement_75mm    704.41   579.11      677.31   865.68         12.8%
    A_plain_cement_50mm    795.00   600.82      755.07  1034.72          7.0%
```

```
python -m lcccompare.cli cashflow examples/options.csv --option A_plain_cement_50mm --out results/example_cashflow_A.csv
```

```
Option A_plain_cement_50mm: 76 rows, sum of present values 753.42 (NPV from the closed formula 753.42)
```

The four output files are in `results/`.

## Installation

Python 3.10 or later.

```
pip install -r requirements.txt
python -m pytest -q
```

The tests need `pytest`, which is not in `requirements.txt`. They check the formulas against hand calculations (for example, a cost of 100 at year 10 at 4% has a present value of 67.556).

## How it works

For an analysis period of `N` years, a real discount rate `r` and an option with service life `L`:

- **Cash flow.** Initial cost at year 0. A replacement at years `L, 2L, 3L, ...` that fall before year `N`. Annual maintenance at the end of each year 1 to `N`. Periodic maintenance at every multiple of its interval before year `N`.
- **Present value.** A cost `C` at year `t` is worth `C / (1 + r)^t` today.
- **Residual value.** At year `N` the last installation (the last replacement, or the original construction if it was never replaced) has part of its life left. With the straight-line method the credit is `cost of that installation x (years of life left / L)`, taken at year `N`. With `none` there is no credit.
- **Net present value (NPV).** `initial cost + PV of replacements + PV of maintenance - PV of residual value`. Lower is better. It is a cost, so it is positive.
- **Equivalent uniform annual cost (EUAC).** `NPV x r (1 + r)^N / ((1 + r)^N - 1)`; at `r = 0` it is `NPV / N`.
- **Break-even service life.** The service life at which an option's NPV equals the NPV of the baseline at its stated service life, found numerically (grid search, then Brent's method).
- **Uncertain service life.** Lognormal with median `service_life_years`; `service_life_low` and `service_life_high` are taken as the 10th and 90th percentiles, so the standard deviation of the logarithm is `ln(high / low) / (2 x 1.2816)`. Options are sampled independently.

More detail, including a worked example, is in [docs/METHOD.md](docs/METHOD.md).

## Inputs

The options file is a CSV with one row per option. Lines starting with `#` are ignored.

| Column | Meaning |
|---|---|
| `option_id` | short unique name (required) |
| `description` | free text (optional) |
| `initial_cost` | cost at year 0 (required) |
| `service_life_years` | estimated years until major repair or replacement; the median for `uncertain` (required) |
| `service_life_low`, `service_life_high` | 10th and 90th percentile estimates, used only by `uncertain`; leave both blank to hold the life fixed |
| `replacement_cost` | cost of each repair or replacement, as an amount |
| `replacement_fraction` | or as a fraction of the initial cost; used when `replacement_cost` is blank. If both are blank the replacement costs the same as the initial construction |
| `annual_maintenance` | cost paid every year (optional) |
| `periodic_maintenance_cost`, `periodic_maintenance_interval` | a cost paid every so many years (optional) |

Use any one currency and any one unit of quantity (per square metre, per element, whole project) for all options.

Command-line settings: `--period` (analysis period, whole years), `--rate` (real discount rate, percent per year), `--residual` (`straight_line` or `none`); for `sensitivity` also `--rates`, `--life-pct` and `--baseline`; for `uncertain` also `--samples` and `--seed`. Anything not given is read from `config/parameters.yaml`.

**The defaults in `config/parameters.yaml` are starting values, not recommendations.** The owner agency's own guidance on the discount rate and the analysis period governs. Because all costs are in constant currency, use a real discount rate.

## Using service lives from the Coastal Service-Life Estimator

The `simulate` command of that tool prints a line of this form:

```
With uncertainty (2000 samples): 10th percentile 41.4 years, median 70.9, 90th percentile 119.8
```

Paste the three numbers into the options file:

| Coastal Service-Life Estimator | This tool |
|---|---|
| 10th percentile | `service_life_low` |
| median | `service_life_years` |
| 90th percentile | `service_life_high` |
| `option_id` in its options file | `option_id` (the example file here uses the same style of names) |
| `simulated_years` from its `screen` output (one number per option) | `service_life_years`, with low and high left blank |

Two points to decide before pasting. First, those years are the time to the start of corrosion; that tool adds a fixed propagation period (6 years by default) to reach the first repair. If the cost in this tool is paid at the first repair, add the same period to all three numbers. Second, this tool assumes the same cost recurs every `service_life_years`, so `replacement_cost` must be the cost of whatever is done at that time (a major repair or a replacement) and that work must restore the full service life.

## Limitations

- **Agency costs only.** User costs such as traffic delay during repairs, and environmental or social costs, are not included.
- **No inflation differential.** All costs are in constant currency and every kind of cost is assumed to rise at the general rate of inflation. Construction costs that rise faster or slower are not modelled.
- **Service life is an input with large uncertainty.** The tool does not estimate it. The result can be no better than the service lives and costs entered, and the `uncertain` command only reflects the range the user supplies.
- **The residual value method is a choice.** Straight-line credit is one common convention; others give different numbers, most of all for long-lived options and short analysis periods. Run with `--residual none` to see how much it matters.
- **Like-for-like replacement.** Every replacement costs the same, restores the same service life and happens exactly on schedule. Repair strategies that change over time are not modelled.
- **The discount rate is not supplied.** The defaults are placeholders; the ranking can depend on the rate, as the example shows.
- **Independent sampling.** The Monte Carlo run samples each option's service life independently, although in practice options at the same site share an exposure.
- **The example data is made up.** The tool has not been run on real project costs.

## About

Written by Mohammad Shahjalal, Ph.D. student in Industrial Engineering, Lamar University. The first version was written with AI coding assistance.

## Licence

MIT Licence (see [LICENSE](LICENSE)).

## References

- Federal Highway Administration. *Life-Cycle Cost Analysis Primer*.
- ASTM International. *ASTM E917, Standard Practice for Measuring Life-Cycle Costs of Buildings and Building Systems*.
- Office of Management and Budget. *Circular A-94, Guidelines and Discount Rates for Benefit-Cost Analysis of Federal Programs*.
