# Bermudan Swaption Pricing

Goldman Sachs India Hackathon 2026 - Quant

## Objective

Build a single Python solution that reads one JSON object from stdin and prints one JSON object to stdout. The solution must:

1. Construct discount factors and forward rates from a continuously compounded zero curve.
2. Calibrate a one-factor Hull-White short-rate model.
3. Price a co-terminal Bermudan payer swaption.
4. Compute bucketed delta and vega by bump-and-reprice.

## Model

The Hull-White model is:

```text
dr(t) = [theta(t) - a r(t)] dt + sigma(t) dW(t)
```

The mean reversion `a` is constant. The volatility `sigma(t)` is piecewise constant over breakpoints aligned with exercise dates and the swap end:

```text
[0, T1, T2, ..., Tk, swap_end]
```

The number of sigma parameters must be determined dynamically from the input.

## Input

```json
{
  "zero_curve": [
    {"maturity": 0.5, "rate": 0.0420}
  ],
  "swaption_vols": [
    {"expiry": 1, "tenor": 1, "vol_bps": 86}
  ],
  "bermudan_spec": {
    "notional": 100000000,
    "type": "payer",
    "strike": 0.04,
    "exercise_dates": [1, 2, 3, 4],
    "swap_end": 5,
    "payment_frequency": "annual",
    "compounding": "continuous"
  }
}
```

## Output

```json
{
  "curve": [
    {"maturity": 0.5, "discount_factor": 0.9792, "forward_rate": 0.041}
  ],
  "calibration": {
    "model": "Hull-White",
    "parameters": {
      "mean_reversion": 0.030128,
      "sigma_1": 0.00851
    }
  },
  "price_dollars": 1255899.04,
  "vega": [
    {"expiry": 1, "tenor": 1, "vega_dollars_per_bp": 1531.1509}
  ],
  "delta": [
    {"maturity": 0.5, "delta_dollars_per_bp": -6.7104}
  ]
}
```

## Scoring

The score uses MAPE with linear decay:

- Curve construction: discount factors and forward rates.
- Calibration: mean reversion and piecewise volatilities.
- Pricing: Bermudan swaption price in dollars.
- Greeks: average of vega and delta MAPE.

Allowed packages: `numpy`, `scipy`, `pandas`, `json`, `math`, `os`, `sys`, `time`.

