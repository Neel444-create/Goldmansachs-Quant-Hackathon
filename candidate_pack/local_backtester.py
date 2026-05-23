"""
Local Backtester  -  Regime Navigator Hackathon
=============================================
Lightweight backtester for testing your solution against the bundled sample
window (SAMPLE_A) before you submit to HackerRank.

WHAT THIS DOES
  - Calls your solution and captures the weight output
  - Simulates portfolio returns on the bundled window price data
  - Reports Sharpe, MaxDD, annualised return, avg positions, turnover

WHAT THIS DOES NOT DO
  - No hidden test data (test windows are HackerRank-side only)
  - No anti-cheat detection
  - No official composite scoring formula

Usage examples:
  python local_backtester.py
  python local_backtester.py --solution python/solution_equalweight.py
  python local_backtester.py --java-solution java/SolutionEqualWeight.java
  python local_backtester.py --java-solution java/Solution.java
"""
import os
os.environ["OMP_NUM_THREADS"] = "1"
os.environ["OPENBLAS_NUM_THREADS"] = "1"
os.environ["MKL_NUM_THREADS"] = "1"
os.environ["NUMEXPR_NUM_THREADS"] = "1"
os.environ["VECLIB_MAXIMUM_THREADS"] = "1"

import argparse
import importlib.util
import json
import math
import os
import subprocess
import sys
import time

import numpy as np
import pandas as pd


BASE_DIR   = os.path.dirname(os.path.abspath(__file__))
TC_DIR     = os.path.join(BASE_DIR, "sample_test_cases")
ALL_WINDOWS = ["SAMPLE_A"]


# -- Constraint enforcement (mirrors the HackerRank scoring system) -- # @RP

_SECTOR_CACHE = {}

def _asset_sector(fund_df):
    global _SECTOR_CACHE
    if not _SECTOR_CACHE:
        latest = (fund_df
                  .sort_values("report_date")
                  .drop_duplicates("asset_id", keep="last"))
        _SECTOR_CACHE = dict(zip(latest["asset_id"], latest["sector"]))
    return _SECTOR_CACHE


def enforce_constraints(w, live_mask, all_assets, fund_df):
    """Apply constraints and return (adjusted_weights, penalty_bps)."""
    w = w.copy()
    n = len(w)
    pen = 0.0

    # C7 Delisted assets -> 0
    for i in range(n):
        if not live_mask[i] and abs(w[i]) > 1e-8:
            pen += 100
            w[i] = 0.0

    # C1 Max 50 positions
    nonz = np.where(np.abs(w) > 1e-8)[0]
    if len(nonz) > 50:
        keep = nonz[np.argsort(-np.abs(w[nonz]))][:50]
        mask = np.zeros(n, dtype=bool)
        mask[keep] = True
        w[~mask] = 0.0
        pen += 25

    # C2 Max 10% per asset
    for i in range(n):
        if abs(w[i]) > 0.10:
            w[i] = math.copysign(0.10, w[i])
            pen += 50

    # C3 Max 30% per sector
    sector_map = _asset_sector(fund_df)
    sectors = {}
    for i, a in enumerate(all_assets):
        s = sector_map.get(a, "UNK")
        sectors.setdefault(s, []).append(i)
    for s, idxs in sectors.items():
        exposure = sum(abs(w[i]) for i in idxs)
        if exposure > 0.30:
            scale = 0.30 / exposure
            for i in idxs:
                w[i] *= scale
            pen += 40

    # C4 Max -30% short
    short_sum = sum(w[i] for i in range(n) if w[i] < 0)
    if short_sum < -0.30:
        short_idxs = [i for i in range(n) if w[i] < 0]
        scale = -0.30 / short_sum
        for i in short_idxs:
            w[i] *= scale
        pen += 50

    # C5 Gross <= 1.50
    gross = np.sum(np.abs(w))
    if gross > 1.50:
        w *= 1.50 / gross
        pen += 25

    # C6 Net exposure band: 0.85-1.10
    wsum = w.sum()
    if abs(wsum) < 0.01:
        w[:] = 0.0
        return w, pen
    if wsum < 0.85 or wsum > 1.10:
        w /= wsum
        pen += 25

    # Total penalty per rebalance capped at 300 bps
    return w, min(pen, 300.0)


# -- Return simulation -------------------------------------------------

def simulate_window(weights_by_date, all_assets, prices_df, fund_df,
                    window_dates, rebal_dates):
    """
    Simulate portfolio returns for one window given the submitted weight matrix.

    Returns:
        daily_returns: list of float (one per window date)
        turnover_list: list of float (one per rebalance)
        penalty_list:  list of float (bps, one per rebalance)
        avg_positions: float
    """
    n = len(all_assets)
    asset_idx = {a: i for i, a in enumerate(all_assets)}

    # Build returns pivot
    piv = prices_df.pivot(index="date", columns="asset_id", values="close")
    piv = piv.reindex(columns=all_assets).sort_index()
    rets_mat = piv.pct_change()

    daily_returns = []
    turnover_list = []
    penalty_list  = []
    positions_list = []

    current_w = np.ones(n) / n  # start equal-weight

    rebal_set = set(rebal_dates)

    for date in window_dates:
        # Live mask
        live_mask = np.array([
            not np.isnan(piv.loc[date, a]) if date in piv.index else False
            for a in all_assets
        ])

        if date in rebal_set:
            submitted = weights_by_date.get(date)
            if submitted is not None:
                new_w, pen = enforce_constraints(
                    np.array(submitted, dtype=float),
                    live_mask, all_assets, fund_df
                )
            else:
                new_w, pen = current_w.copy(), 0.0

            turnover = np.sum(np.abs(new_w - current_w))
            # Simple transaction cost: 20 bps per unit turnover
            cost_bps = turnover * 20.0

            current_w = new_w
            turnover_list.append(turnover)
            penalty_list.append(pen + cost_bps)
        else:
            penalty_list.append(0.0)
            turnover_list.append(0.0)

        positions_list.append(int(np.sum(np.abs(current_w) > 0.005)))

        # Daily return
        if date in rets_mat.index:
            day_r = rets_mat.loc[date].reindex(all_assets).fillna(0).values
            port_r = float(np.dot(current_w, day_r))
            # Spread latest cost over 5-day window
            cost_drag = penalty_list[-1] / 10000.0 / 5.0
            port_r -= cost_drag
        else:
            port_r = 0.0
        daily_returns.append(port_r)

        # Drift
        if date in rets_mat.index:
            day_r = rets_mat.loc[date].reindex(all_assets).fillna(0).values
            current_w = current_w * (1.0 + day_r)
            s = current_w.sum()
            if abs(s) > 0.01:
                current_w /= s
            else:
                current_w[:] = 0.0

    return (daily_returns, turnover_list, penalty_list,
            float(np.mean(positions_list)))


# -- Metrics -----------------------------------------------------------

def compute_metrics(daily_returns):
    r = np.array(daily_returns)
    r = np.where(np.isfinite(r), r, 0.0)
    if len(r) == 0 or np.std(r) < 1e-8:
        return {"sharpe": 0.0, "sortino": 0.0, "max_drawdown": 0.0,
                "ann_return": 0.0, "ann_vol": 0.0}

    ann_factor = 252 / len(r)
    cum = np.prod(1 + r)
    ann_ret = cum ** ann_factor - 1
    ann_vol = np.std(r) * math.sqrt(252)
    sharpe  = (np.mean(r) / np.std(r)) * math.sqrt(252)

    down = r[r < 0]
    if len(down) > 0:
        down_std = math.sqrt(np.mean(down ** 2))
        sortino  = (np.mean(r) / down_std) * math.sqrt(252) if down_std > 0 else 0.0
    else:
        sortino = sharpe

    cum_r = np.cumprod(1 + r)
    peak  = np.maximum.accumulate(cum_r)
    dd    = (cum_r - peak) / peak
    max_dd = float(abs(np.min(dd)))

    return {
        "sharpe":      round(sharpe, 3),
        "sortino":     round(sortino, 3),
        "max_drawdown": round(max_dd * 100, 2),
        "ann_return":  round(ann_ret * 100, 2),
        "ann_vol":     round(ann_vol * 100, 2),
    }


# -- Solution runners --------------------------------------------------

def run_python_solution(solution_path, window_dir):
    """Import Python solution and call main(), capturing stdout."""
    spec = importlib.util.spec_from_file_location("solution", solution_path)
    mod  = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)

    import io
    from contextlib import redirect_stdout

    buf = io.StringIO()
    orig_argv = sys.argv[:]
    sys.argv = [solution_path, "--window-dir", window_dir]
    try:
        with redirect_stdout(buf):
            mod.main(window_dir)
    finally:
        sys.argv = orig_argv

    return buf.getvalue()


def run_java_solution(java_file, window_dir):
    """Compile (if needed) and run Java solution, returning stdout."""
    class_dir = os.path.dirname(java_file)
    class_name = os.path.splitext(os.path.basename(java_file))[0]

    # Compile
    cp = subprocess.run(
        ["javac", java_file],
        capture_output=True, text=True
    )
    if cp.returncode != 0:
        print(f"  Java compile error:\n{cp.stderr}", file=sys.stderr)
        return ""

    result = subprocess.run(
        ["java", "-cp", class_dir, class_name,
         "--window-dir", window_dir],
        capture_output=True, text=True, timeout=120
    )
    if result.returncode != 0:
        print(f"  Java run error:\n{result.stderr}", file=sys.stderr)
    return result.stdout


def parse_weight_output(output, all_assets):
    """Parse CSV weight output -> dict(date -> ndarray(100))."""
    weights_by_date = {}
    lines = output.strip().split("\n")
    if not lines:
        return weights_by_date

    # Skip header
    header_done = False
    for line in lines:
        if line.startswith("date,") or line.startswith("#"):
            header_done = True
            continue
        if not header_done:
            header_done = True
            continue
        parts = line.split(",")
        if len(parts) < 2:
            continue
        date = parts[0].strip()
        try:
            w = np.array([float(x) for x in parts[1:]], dtype=float)
            if len(w) == 100:
                weights_by_date[date] = w
        except ValueError:
            pass

    return weights_by_date


# -- Main --------------------------------------------------------------

def run_window(solution_path, java_file, window_name):
    window_dir = os.path.join(TC_DIR, window_name)
    if not os.path.isdir(window_dir):
        print(f"  Test case not found: {window_dir}", file=sys.stderr)
        return None

    prices = pd.read_csv(os.path.join(window_dir, "asset_prices.csv"))
    fund   = pd.read_csv(os.path.join(window_dir, "asset_fundamentals.csv"))
    with open(os.path.join(window_dir, "window_config.json")) as f:
        cfg = json.load(f)

    all_assets  = cfg["asset_columns"]
    rebal_dates = cfg["rebalance_dates"]
    w_start     = cfg["window_start_date"]
    w_end       = cfg["window_end_date"]
    window_dates = sorted(d for d in prices["date"].unique() if w_start <= d <= w_end)

    t0 = time.perf_counter()
    if java_file:
        raw = run_java_solution(java_file, window_dir)
    else:
        raw = run_python_solution(solution_path, window_dir)
    elapsed = time.perf_counter() - t0

    if not raw.strip():
        print(f"  No output from solution for {window_name}.", file=sys.stderr)
        return None

    weights_by_date = parse_weight_output(raw, all_assets)
    if not weights_by_date:
        print(f"  Could not parse weight output for {window_name}.", file=sys.stderr)
        return None

    daily_rets, turnover_list, penalty_list, avg_pos = simulate_window(
        weights_by_date, all_assets, prices, fund, window_dates, rebal_dates
    )

    metrics = compute_metrics(daily_rets)
    metrics["avg_positions"] = round(avg_pos, 1)
    metrics["total_turnover"] = round(sum(turnover_list), 3)
    metrics["elapsed_sec"]   = round(elapsed, 2)

    return metrics


def main():
    ap = argparse.ArgumentParser(
        description="Local backtester for the Regime Navigator challenge."
    )
    ap.add_argument("--solution", default="python/solution_equalweight.py",
                    help="Path to Python solution file (default: python/solution_equalweight.py)")
    ap.add_argument("--java-solution", default=None,
                    help="Path to Java solution file. If set, runs Java instead of Python.")
    ap.add_argument("--window", default=None,
                    help="Run a specific window directory under sample_test_cases/. "
                         "Default: SAMPLE_A.")
    args = ap.parse_args()

    windows = [args.window] if args.window else ALL_WINDOWS

    sol_label = args.java_solution or args.solution
    print(f"\nLocal Backtester  -  {sol_label}")
    print("=" * 72)
    print(f"{'Window':<12} {'Return':>9} {'Vol':>8} {'Sharpe':>8} "
          f"{'MaxDD':>8} {'Pos':>6} {'Turn':>8} {'Time':>8}")
    print("-" * 72)

    for wname in windows:
        print(f"  {wname}... ", end="", flush=True)
        m = run_window(
            solution_path=os.path.join(BASE_DIR, args.solution),
            java_file=(os.path.join(BASE_DIR, args.java_solution)
                       if args.java_solution else None),
            window_name=wname,
        )
        if m is None:
            print("FAILED")
            continue
        print(
            f"\r{wname:<12} "
            f"{m['ann_return']:+8.1f}% "
            f"{m['ann_vol']:7.1f}% "
            f"{m['sharpe']:+7.3f} "
            f"{m['max_drawdown']:7.1f}% "
            f"{m['avg_positions']:5.1f} "
            f"{m['total_turnover']:7.3f} "
            f"{m['elapsed_sec']:6.1f}s"
        )

    print("=" * 72)
    print("Note: this is local-only metrics on the bundled sample window and")
    print("      does not include the official scoring formula or hidden tests.")


if __name__ == "__main__":
    main()
