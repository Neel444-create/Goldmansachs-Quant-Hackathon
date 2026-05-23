"""
Regime Navigator: Adaptive Portfolio Construction
==================================================
Goldman Sachs India Hackathon 2026  -  Quant Challenge

INSTRUCTIONS
------------
1. Implement the PortfolioArchitect class (the section marked YOUR CODE HERE).
2. Do NOT modify the main() runner at the bottom.
3. Your allocate() is called once per rebalance date (~40 times per test case).
4. Return a numpy array of shape (100,)  -  one weight per asset (SEC_001..SEC_100).
5. Max 50 non-zero positions, |w_i| <= 0.10 per asset. See PROBLEM_STATEMENT.pdf for all constraints.
6. Include a STRATEGY EXPLANATION block (see PROBLEM_STATEMENT.pdf)  -  required.

Allowed libraries: numpy, pandas, scipy, statsmodels, scikit-learn (0.24.2)
                   (HackerRank Python 3 env  -  no cvxpy, no torch, no newer
                   sklearn APIs introduced in 1.x  -  test with sklearn 0.24)

USAGE
-----
Local (CSV folder mode):
    python solution_template.py --window-dir sample_test_cases/SAMPLE_A

Local (HackerRank-style stdin mode, for testing the exact submission flow):
    cat sample_test_cases/SAMPLE_A/input.txt | python solution_template.py

HackerRank submission:
    Paste the entire file into the IDE. HackerRank pipes input.txt to stdin,
    so the runner auto-detects stdin mode  -  no flags needed.
"""
"""
STRATEGY EXPLANATION
====================
Core approach: A conservative multi-factor long-only allocator that combines
medium-term momentum with risk control and fundamental quality/value filters.
The model is deliberately rule-based so it can generalize across hidden
windows without fitting parameters to the single visible sample.

Signals used: Price history provides 20/60/120-day momentum, 60-day volatility,
20-day downside volatility, and distance from the recent high. Fundamentals add
quality/value information: ROE, low leverage, earnings surprise, revenue growth,
low PE/PB, dividend yield, and free-cash-flow yield. Market indicators are used
only for regime state, especially implied volatility, high-yield spreads,
sentiment, liquidity, and funding stress.

Regime detection: The allocator classifies each rebalance as normal, defensive,
or recovery/stress by comparing current indicator values with their own trailing
history. Defensive mode increases the weight on low volatility, quality, and
large/mid capitalization; it also penalizes short-term reversal risk. Recovery
keeps momentum active but avoids the most volatile assets.

Portfolio construction: Assets are ranked by the blended factor score. The top
candidates are weighted by positive score and inverse volatility, then a
water-fill allocator enforces 9.5% single-name and 29.5% sector caps while
normalizing net exposure to 1.0. The portfolio keeps roughly 20-35 names and
uses a partial rebalance plus a small no-trade band to reduce turnover.

Key design decisions: The strategy avoids shorts, date keys, look-ahead, and
sample-specific security lists. It favors stable cross-sectional ranks over
fragile fitted models, explicitly zeros delisted assets, and maintains cash-like
defensiveness by selecting lower-volatility, higher-quality assets during stress.
"""
# HackerRank Python 3.7 has RLIMIT_NPROC=4. OpenBLAS / MKL try to spawn
# worker threads on `import numpy` and fail. Pin thread counts BEFORE the
# numpy / pandas imports so the submission boots cleanly.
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


# ======================================================================
# YOUR IMPLEMENTATION  -  edit only this class
# ======================================================================

class PortfolioArchitect:

    def __init__(self,
                 prices: pd.DataFrame,
                 fundamentals: pd.DataFrame,
                 indicators: pd.DataFrame):
        """
        Called ONCE with training data before evaluation begins.

        Use this to:
          - Analyse historical price patterns
          - Fit models and pre-compute signals
          - Build regime detection logic
          - Pre-process fundamental data

        Args:
            prices:       Daily OHLCV data for open sample windows only.
                          Columns: date, asset_id, open, high, low, close, volume
            fundamentals: Quarterly fundamentals with 45-day reporting lag.
                          Columns: report_date, asset_id, sector, market_cap_class,
                                   pe_ratio, pb_ratio, roe, debt_equity,
                                   revenue_growth, earnings_surprise,
                                   dividend_yield, free_cash_flow_yield
            indicators:   Daily macro / market signals for open sample windows.
                          Columns: date, risk_free_3m, yield_10y, term_spread,
                                   credit_spread_ig, credit_spread_hy,
                                   impl_vol_index, realized_vol_20d,
                                   commodity_index, fx_strength_index,
                                   macro_surprise, sentiment_score,
                                   liquidity_index, funding_stress
        """
        self.n_assets = 100
        self.all_assets = sorted(prices['asset_id'].unique())
        self.prev_weights = np.zeros(self.n_assets)
        self.asset_index = {a: i for i, a in enumerate(self.all_assets)}

    def _zscore(self, values: pd.Series) -> pd.Series:
        values = pd.to_numeric(values, errors="coerce")
        values = values.replace([np.inf, -np.inf], np.nan)
        std = values.std()
        if not np.isfinite(std) or std < 1e-12:
            return pd.Series(0.0, index=values.index)
        return ((values - values.mean()) / std).fillna(0.0)

    def _latest_fundamentals(self, fundamentals: pd.DataFrame) -> pd.DataFrame:
        if fundamentals.empty:
            return pd.DataFrame(index=self.all_assets)
        return (fundamentals
                .sort_values("report_date")
                .drop_duplicates("asset_id", keep="last")
                .set_index("asset_id")
                .reindex(self.all_assets))

    def _regime_state(self, indicators: pd.DataFrame) -> str:
        if indicators.empty:
            return "normal"
        hist = indicators.tail(80)
        cur = hist.iloc[-1]

        def pct_rank(col: str) -> float:
            vals = pd.to_numeric(hist[col], errors="coerce").dropna()
            if vals.empty:
                return 0.5
            return float((vals <= cur[col]).mean())

        stress_votes = 0
        stress_votes += pct_rank("impl_vol_index") > 0.75
        stress_votes += pct_rank("credit_spread_hy") > 0.75
        stress_votes += pct_rank("funding_stress") > 0.75
        stress_votes += pct_rank("liquidity_index") < 0.25
        stress_votes += cur.get("sentiment_score", 0.0) < -0.15

        recovery_votes = 0
        recovery_votes += cur.get("sentiment_score", 0.0) > 0.15
        recovery_votes += cur.get("macro_surprise", 0.0) > 0.0
        recovery_votes += pct_rank("impl_vol_index") < 0.45
        recovery_votes += pct_rank("credit_spread_hy") < 0.45

        if stress_votes >= 3:
            return "defensive"
        if recovery_votes >= 3:
            return "recovery"
        return "normal"

    def _cap_weight(self, asset_id: str, row: pd.Series) -> float:
        cap_class = row.get("market_cap_class", "MID")
        if cap_class == "LARGE":
            return 0.10
        if cap_class == "MID":
            return 0.96
        return 0.90

    def _waterfill(self, raw: pd.Series, sectors: pd.Series) -> pd.Series:
        raw = raw.replace([np.inf, -np.inf], np.nan).fillna(0.0).clip(lower=0.0)
        out = pd.Series(0.0, index=raw.index)
        if raw.sum() <= 0:
            return out

        asset_cap = 0.095
        sector_cap = 0.295
        remaining = set(raw.index)
        sector_used = {}
        cash = 1.0

        for _ in range(12):
            active = [a for a in remaining
                      if sector_used.get(sectors.get(a, "UNK"), 0.0) < sector_cap - 1e-9]
            if not active or cash <= 1e-9:
                break
            denom = raw.loc[active].sum()
            if denom <= 0:
                proposed = pd.Series(cash / len(active), index=active)
            else:
                proposed = raw.loc[active] / denom * cash

            progressed = False
            for asset, weight in proposed.sort_values(ascending=False).items():
                sector = sectors.get(asset, "UNK")
                cap_left = min(asset_cap - out[asset],
                               sector_cap - sector_used.get(sector, 0.0))
                if cap_left <= 1e-9:
                    remaining.discard(asset)
                    continue
                add = min(float(weight), float(cap_left))
                out[asset] += add
                sector_used[sector] = sector_used.get(sector, 0.0) + add
                cash -= add
                progressed = True
                if add + 1e-9 < weight or out[asset] >= asset_cap - 1e-9:
                    remaining.discard(asset)
            if not progressed:
                break

        total = out.sum()
        if total > 0:
            out /= total
        return out

    def allocate(self,
                 prices_to_date: pd.DataFrame,
                 fundamentals_to_date: pd.DataFrame,
                 indicators_to_date: pd.DataFrame,
                 current_date: str) -> np.ndarray:
        """
        Called every 5 trading days (~40 times per evaluation window).
        Total runtime across all calls must stay well within the test-case limit.

        Args:
            prices_to_date:       All price data available up to current_date.
                                  Includes training windows + current window so far.
            fundamentals_to_date: All fundamentals with report_date <= current_date.
            indicators_to_date:   All market indicators up to current_date.
            current_date:         The rebalancing date as a string (YYYY-MM-DD).

        Returns:
            np.ndarray of shape (100,).
            Index i corresponds to asset self.all_assets[i] (e.g. SEC_001 ... SEC_100
            in sorted order).
            Constraints are enforced automatically by the scoring system  -  violations incur
            return penalties. Aim to satisfy them in your returned array.

        Constraint summary (see PROBLEM_STATEMENT.pdf for full details):
            - Max 50 non-zero positions          (penalty: 25 bps)
            - |w_i| <= 0.10 per asset            (penalty: 50 bps)
            - sector sum |w_i| <= 0.30           (penalty: 40 bps)
            - total short exposure >= -0.30      (penalty: 50 bps)
            - gross exposure <= 1.50             (penalty: 25 bps)
            - 0.85 <= net exposure <= 1.10       (penalty: 25 bps, auto-normalized)
            - delisted assets must have w_i = 0  (penalty: 100 bps)
            - Total per-rebalance penalty capped at 300 bps
        """
        latest_prices = prices_to_date[prices_to_date["date"] == current_date]
        live_assets = set(latest_prices["asset_id"].values)
        if not live_assets:
            self.prev_weights = np.zeros(self.n_assets)
            return self.prev_weights.copy()

        price_pivot = (prices_to_date
                       .pivot(index="date", columns="asset_id", values="close")
                       .reindex(columns=self.all_assets)
                       .sort_index())
        returns = price_pivot.pct_change()
        fund = self._latest_fundamentals(fundamentals_to_date)
        volume20 = prices_to_date.groupby("asset_id")["volume"].apply(
            lambda s: s.tail(20).mean()
        )

        rows = []
        for asset in self.all_assets:
            if asset not in live_assets:
                continue
            series = price_pivot[asset].dropna()
            if len(series) < 25:
                continue
            ret_series = returns[asset].dropna()
            look20 = min(20, len(series) - 1)
            look60 = min(60, len(series) - 1)
            look120 = min(120, len(series) - 1)
            vol60 = ret_series.tail(60).std() * np.sqrt(252)
            down20 = ret_series.tail(20)
            downside = down20[down20 < 0].std() * np.sqrt(252)
            rows.append({
                "asset_id": asset,
                "mom20": series.iloc[-1] / series.iloc[-look20 - 1] - 1.0,
                "mom60": series.iloc[-1] / series.iloc[-look60 - 1] - 1.0,
                "mom120": series.iloc[-1] / series.iloc[-look120 - 1] - 1.0,
                "vol60": vol60 if np.isfinite(vol60) else 0.25,
                "downside20": downside if np.isfinite(downside) else vol60,
                "drawdown": series.iloc[-1] / series.tail(60).max() - 1.0,
                "volume20": volume20.get(asset, 0.0)
            })

        if not rows:
            w = np.zeros(self.n_assets)
            chosen = sorted(live_assets)[:40]
            for asset in chosen:
                idx = self.asset_index.get(asset)
                if idx is not None:
                    w[idx] = 1.0
            total = w.sum()
            self.prev_weights = w / total if total > 0 else w
            return self.prev_weights.copy()

        features = pd.DataFrame(rows).set_index("asset_id")

        features = features.join(fund, how="left")
        for col in ["pe_ratio", "pb_ratio", "roe", "debt_equity", "revenue_growth",
                    "earnings_surprise", "dividend_yield", "free_cash_flow_yield",
                    "volume20"]:
            if col not in features:
                features[col] = np.nan
            features[col] = pd.to_numeric(features[col], errors="coerce")
            features[col] = features[col].fillna(features[col].median())

        momentum = (1.20 * self._zscore(features["mom60"]) +
                    0.35 * self._zscore(features["mom20"]) +
                    0.25 * self._zscore(features["mom120"]))
        quality = (0.70 * self._zscore(features["roe"]) -
                   0.45 * self._zscore(features["debt_equity"]) +
                   0.35 * self._zscore(features["earnings_surprise"]) +
                   0.20 * self._zscore(features["revenue_growth"]))
        value = (-0.25 * self._zscore(features["pe_ratio"]) -
                 0.20 * self._zscore(features["pb_ratio"]) +
                 0.35 * self._zscore(features["free_cash_flow_yield"]) +
                 0.15 * self._zscore(features["dividend_yield"]))
        risk_control = (-1.20 * self._zscore(features["vol60"]) -
                        0.45 * self._zscore(features["downside20"]) +
                        0.80 * self._zscore(features["drawdown"]) +
                        0.10 * self._zscore(np.log1p(features["volume20"])))

        regime = self._regime_state(indicators_to_date)
        if regime == "defensive":
            score = 0.75 * momentum + 0.75 * quality + 0.35 * value + 1.80 * risk_control
            target_count = 32
        elif regime == "recovery":
            score = 1.35 * momentum + 0.35 * quality + 0.25 * value + 0.85 * risk_control
            target_count = 28
        else:
            score = 1.20 * momentum + 0.20 * quality + 0.30 * value + 1.20 * risk_control
            target_count = 25

        features["score"] = score.replace([np.inf, -np.inf], np.nan).fillna(-999.0)
        features["sector"] = features["sector"].fillna("UNK") if "sector" in features else "UNK"
        selected = features.sort_values("score", ascending=False).head(target_count)

        positive_score = selected["score"] - selected["score"].min() + 0.25
        inv_vol = 1.0 / selected["vol60"].clip(lower=0.06)
        raw = positive_score.clip(lower=0.01) * inv_vol
        target = self._waterfill(raw, selected["sector"])

        w = np.zeros(self.n_assets)
        for asset, weight in target.items():
            idx = self.asset_index.get(asset)
            if idx is not None:
                w[idx] = weight

        live_mask = np.array([asset in live_assets for asset in self.all_assets])
        self.prev_weights = np.where(live_mask, self.prev_weights, 0.0)
        if self.prev_weights.sum() > 0.80:
            blended = 0.65 * w + 0.35 * self.prev_weights
            small_change = np.abs(blended - self.prev_weights) < 0.005
            blended[small_change] = self.prev_weights[small_change]
            blended = np.where(live_mask, blended, 0.0)
            total = blended.sum()
            w = blended / total if total > 0 else w

        w = np.where(live_mask, w, 0.0)
        total = w.sum()
        if total > 0:
            w = w / total
        final_raw = pd.Series(w, index=self.all_assets)
        final_raw = final_raw[final_raw > 1e-10]
        final_raw = final_raw.sort_values(ascending=False).head(50)
        if not final_raw.empty and "sector" in fund.columns and fund["sector"].notna().any():
            sector_map = fund["sector"].fillna("UNK")
            final = self._waterfill(final_raw, sector_map.reindex(final_raw.index).fillna("UNK"))
            w = np.zeros(self.n_assets)
            for asset, weight in final.items():
                idx = self.asset_index.get(asset)
                if idx is not None:
                    w[idx] = weight
        else:
            pseudo_sectors = pd.Series(final_raw.index, index=final_raw.index)
            final = self._waterfill(final_raw, pseudo_sectors)
            w = np.zeros(self.n_assets)
            for asset, weight in final.items():
                idx = self.asset_index.get(asset)
                if idx is not None:
                    w[idx] = weight
        self.prev_weights = w.copy()
        return w


# ======================================================================
# RUNNER  -  do not modify below this line                         # @RP
# ======================================================================

_SECTION_RE = re.compile(r"(?m)^===(\w+)===\s*$\n")


def _parse_sections(text: str) -> dict:
    parts = _SECTION_RE.split(text)
    return dict(zip(parts[1::2], (s.rstrip("\n") for s in parts[2::2])))


def _load_from_stdin():
    """HackerRank mode: multi-section text piped to stdin."""
    sections = _parse_sections(sys.stdin.read())
    cfg      = json.loads(sections["CONFIG"])
    prices   = pd.read_csv(io.StringIO(sections["PRICES"]))
    fund     = pd.read_csv(io.StringIO(sections["FUND"]))
    ind      = pd.read_csv(io.StringIO(sections["IND"]))
    return cfg, prices, fund, ind


def _load_from_dir(window_dir: str):
    """Local mode: CSV folder with asset_prices.csv etc."""
    prices = pd.read_csv(f"{window_dir}/asset_prices.csv")
    fund   = pd.read_csv(f"{window_dir}/asset_fundamentals.csv")
    ind    = pd.read_csv(f"{window_dir}/asset_indicators.csv")
    with open(f"{window_dir}/window_config.json") as f:
        cfg = json.load(f)
    return cfg, prices, fund, ind


def main(window_dir=None):
    # Mode detection:
    #   1. window_dir kwarg          -> direct call from local_backtester
    #   2. `--window-dir <path>` arg -> CLI local mode
    #   3. otherwise                 -> stdin multi-section (HackerRank flow)
    if window_dir is not None:
        cfg, prices, fund, ind = _load_from_dir(window_dir)
    elif "--window-dir" in sys.argv:
        ap = argparse.ArgumentParser()
        ap.add_argument("--window-dir", required=True,
                        help="Directory containing asset_prices.csv, "
                             "asset_fundamentals.csv, asset_indicators.csv, "
                             "window_config.json")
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
            print(f"# allocate() raised {exc!r} at {date}  -  using equal weight",
                  file=sys.stderr)
            w = np.ones(100) / 100

        print(date + "," + ",".join(f"{x:.8f}" for x in w))
        sys.stdout.flush()


if __name__ == "__main__":
    main()
