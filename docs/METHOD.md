# Method

The defaults are in `config/parameters.yaml`; see the warning at its top. All money is in constant (real) currency units and the discount rate `r` is a real rate. `N` is the analysis period in whole years and `L` the service life of an option in years (it need not be a whole number).

## 1. Cash flow

| Item | When | Amount |
|---|---|---|
| Initial cost | year 0 | `initial_cost` |
| Replacement | years `L, 2L, 3L, ...` before year `N` | `replacement_cost`, or `replacement_fraction x initial_cost` |
| Annual maintenance | end of each year `1 ... N` | `annual_maintenance` |
| Periodic maintenance | every multiple of the interval before year `N` | `periodic_maintenance_cost` |
| Residual value | year `N` | a credit, see section 3 |

The number of replacements is `n = ceil(N / L) - 1`. A replacement that would fall exactly at year `N` is not made. Maintenance is counted from year 0 and is not reset or skipped when the element is replaced.

## 2. Present value

```
PV  = C / (1 + r)^t                           cost C at year t
NPV = sum of the present values of all costs, less the present value of the residual value
```

## 3. Residual value

With `straight_line`, the last installation is the `n`-th replacement, made at year `nL` (or the original construction if `n = 0`). At year `N` it has `(n + 1) L - N` of its `L` years left:

```
residual = cost of last installation x ((n + 1) L - N) / L
```

It is credited at year `N`. With this method the NPV changes smoothly as `L` passes a value at which the number of replacements changes, which the break-even search relies on. With `none`, no credit is given and the NPV jumps at those values; a break-even life reported with `none` may sit on such a jump.

The residual value is a convention for comparing options whose lives do not divide evenly into the analysis period. It is not a resale value.

## 4. Equivalent uniform annual cost

```
EUAC = NPV x r (1 + r)^N / ((1 + r)^N - 1)        capital-recovery factor
EUAC = NPV / N                                    when r = 0
```

## 5. Worked example

Initial cost 1000, replacement cost 1000, `L = 30`, `N = 75`, `r = 4 %`, no maintenance. Replacements at years 30 and 60. The second has 15 of its 30 years left at year 75, so the residual value is 500.

```
NPV = 1000 + 1000 / 1.04^30 + 1000 / 1.04^60 - 500 / 1.04^75
    = 1000 + 308.319 + 95.060 - 26.392 = 1376.987
```

At `r = 0` the NPV is `1000 + 1000 + 1000 - 500 = 2500`. Both cases are in `tests/test_lcc.py`.

## 6. Sensitivity and break-even

The sweep repeats the comparison for every discount rate in the list, with all service lives multiplied by `1 - p`, `1` and `1 + p`. Each case is marked as having the same ranking as the base case (default rate, stated lives) or not.

The break-even service life of an option is the `L` at which `NPV(option, L)` equals the NPV of the baseline at its stated life. The tool evaluates the NPV on a grid from 1 year to `5 N`, takes the first interval in which the option stops being dearer than the baseline, and refines the answer with Brent's method (`scipy.optimize.brentq`). If the option is never dearer, or always dearer, it says so and gives no number.

## 7. Uncertain service life

Each service life is lognormal:

```
mu    = ln(service_life_years)                                     the median
sigma = ln(service_life_high / service_life_low) / (2 x 1.2816)    low, high = 10th, 90th percentiles
```

1.2816 is the 90th percentile of the standard normal distribution. If the low and high estimates are not at the same ratio from the median, the fitted distribution keeps the median and the ratio high / low, and its 10th and 90th percentiles will differ somewhat from the values entered. Sampled lives below 1 year are set to 1 year. Options without a low and high estimate keep a fixed life. Each option is sampled independently. Costs and the discount rate are not varied.

For each sample the NPV of every option is calculated. The output is the mean, 10th, 50th and 90th percentiles of each option's NPV and the share of samples in which it has the lowest NPV. The same seed gives the same result.
