"""
Regime Navigator  -  Equal-Weight Reference Solution
===================================================
A complete, working solution that implements equal weighting across live
(non-delisted) assets. Scores ~13/100 averaged across the hidden test
windows  -  your job is to beat this.

Use this as:
  - A reference for the expected input/output format
  - A sanity check that your local environment is set up correctly
  - A baseline to beat

Run locally (CSV folder mode):
    python solution_equalweight.py --window-dir ../sample_test_cases/SAMPLE_A

Run locally (stdin mode  -  same flow as HackerRank):
    cat ../sample_test_cases/SAMPLE_A/input.txt | python solution_equalweight.py
"""
# HackerRank Python 3.7 has RLIMIT_NPROC=4. Pin OpenBLAS / MKL thread
# counts BEFORE importing numpy / pandas so the submission boots cleanly.
import os
os.environ["OMP_NUM_THREADS"] = "1"
os.environ["OPENBLAS_NUM_THREADS"] = "1"
os.environ["MKL_NUM_THREADS"] = "1"
os.environ["NUMEXPR_NUM_THREADS"] = "1"
os.environ["VECLIB_MAXIMUM_THREADS"] = "1"

import argparse
import io
import json
import re
import sys
import numpy as np
import pandas as pd


class PortfolioArchitect:

    def __init__(self,
                 prices: pd.DataFrame,
                 fundamentals: pd.DataFrame,
                 indicators: pd.DataFrame):
        self.n_assets = 100
        self.all_assets = sorted(prices['asset_id'].unique())

    def allocate(self,
                 prices_to_date: pd.DataFrame,
                 fundamentals_to_date: pd.DataFrame,
                 indicators_to_date: pd.DataFrame,
                 current_date: str) -> np.ndarray:
        """Equal weight across all live (non-delisted) assets."""
        latest = prices_to_date[prices_to_date['date'] == current_date]
        live   = set(latest['asset_id'].values)

        w = np.zeros(self.n_assets)
        for i, asset in enumerate(self.all_assets):
            if asset in live:
                w[i] = 1.0

        total = w.sum()
        return w / total if total > 0 else w


# ======================================================================
# Runner  -  identical to solution_template.py                     # @RP
# ======================================================================

_SECTION_RE = re.compile(r"(?m)^===(\w+)===\s*$\n")


def _parse_sections(text: str) -> dict:
    parts = _SECTION_RE.split(text)
    return dict(zip(parts[1::2], (s.rstrip("\n") for s in parts[2::2])))


def _load_from_stdin():
    sections = _parse_sections(sys.stdin.read())
    cfg      = json.loads(sections["CONFIG"])
    prices   = pd.read_csv(io.StringIO(sections["PRICES"]))
    fund     = pd.read_csv(io.StringIO(sections["FUND"]))
    ind      = pd.read_csv(io.StringIO(sections["IND"]))
    return cfg, prices, fund, ind


def _load_from_dir(window_dir: str):
    prices = pd.read_csv(f"{window_dir}/asset_prices.csv")
    fund   = pd.read_csv(f"{window_dir}/asset_fundamentals.csv")
    ind    = pd.read_csv(f"{window_dir}/asset_indicators.csv")
    with open(f"{window_dir}/window_config.json") as f:
        cfg = json.load(f)
    return cfg, prices, fund, ind


def main(window_dir=None):
    if window_dir is not None:
        cfg, prices, fund, ind = _load_from_dir(window_dir)
    elif "--window-dir" in sys.argv:
        ap = argparse.ArgumentParser()
        ap.add_argument("--window-dir", required=True,
                        help="Path to a sample_test_cases/<WINDOW> directory.")
        args = ap.parse_args()
        cfg, prices, fund, ind = _load_from_dir(args.window_dir)
    else:
        cfg, prices, fund, ind = _load_from_stdin()

    train_end   = cfg["train_end_date"]
    rebal_dates = cfg["rebalance_dates"]
    all_assets  = cfg.get("asset_columns") or sorted(prices["asset_id"].unique())

    architect = PortfolioArchitect(
        prices[prices['date']        <= train_end].copy(),
        fund  [fund  ['report_date'] <= train_end].copy(),
        ind   [ind   ['date']        <= train_end].copy(),
    )

    print("date," + ",".join(all_assets))

    for date in rebal_dates:
        p = prices[prices['date']        <= date]
        f = fund  [fund  ['report_date'] <= date]
        i = ind   [ind   ['date']        <= date]

        try:
            w = architect.allocate(p, f, i, date)
            w = np.asarray(w, dtype=float)
            if w.ndim != 1 or len(w) != 100:
                w = np.ones(100) / 100
            w = np.where(np.isfinite(w), w, 0.0)
        except Exception as exc:
            print(f"# allocate() error at {date}: {exc!r}", file=sys.stderr)
            w = np.ones(100) / 100

        print(date + "," + ",".join(f"{x:.8f}" for x in w))
        sys.stdout.flush()


if __name__ == "__main__":
    main()
