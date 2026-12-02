"""
Calculations for the Group I Conservative Home-Deposit Portfolio app.

Every function follows the Group I notebook (2270 Financial Modeling) step by step,
so the app reproduces the prospectus numbers with the default settings:
  - data:          Section 3.1  (Yahoo Finance via yfinance, daily, total return)
  - weights:       Section 2    (rebalance_flags, compute_weights, portfolio_returns)
  - costs:         Section 3.4  (net_of_costs)
  - measures:      Section 4.3  (perf_measures)
The only change is that compute_weights uses NumPy arrays instead of pandas .loc
inside the loop, so the app reacts quickly. The formulas are identical.
"""

import numpy as np
import pandas as pd
import yfinance as yf

# ---- Group I base case (Sections 2, 3.1, 3.4 and 4.1 of the notebook) ----
TICKERS = ["SHY", "AGG", "VTI", "GLD"]
TARGET_WEIGHTS = pd.Series({"SHY": 0.50, "AGG": 0.25, "VTI": 0.15, "GLD": 0.10})
REBALANCE_FREQ = "Q"
TC_RATE = 0.001          # 0.10% per unit of portfolio value traded
RF_TICKER = "^IRX"       # 13-week T-bill yield, % p.a.
BENCH = "VASIX"          # Vanguard LifeStrategy Income Fund
START, END = "2005-01-01", "2025-10-31"   # END is exclusive in yfinance -> last day 2025-10-30
PPY = 252                # trading days per year


# ---------------------------------------------------------------------------
# Data (notebook Sections 3.1 and 4.1)
# ---------------------------------------------------------------------------
def _no_tz(x):
    if x.index.tz is not None:
        x.index = x.index.tz_localize(None)
    return x


SNAPSHOT = "yahoo_snapshot.csv"   # backup copy of the same Yahoo Finance data (see README)


def _prepare(etf_close, irx, bench_raw):
    """Same cleaning as the notebook: keep days where all four ETFs trade, align the
    T-bill yield and the benchmark to those days and carry the last value forward."""
    prices = etf_close[TICKERS].dropna()
    irx = irx.dropna().reindex(prices.index).ffill()
    rf_daily = (1 + irx.shift(1) / 100) ** (1 / PPY) - 1       # yield known at t-1 (no look-ahead)
    rf_daily.name = "rf"
    bench_px = bench_raw.dropna().reindex(prices.index).ffill()
    return prices, rf_daily, bench_px


def _download_live(start, end):
    def get(tickers, adjust):
        d = yf.download(tickers, start=start, end=end, interval="1d", auto_adjust=adjust,
                        progress=False, timeout=20)
        return _no_tz(d["Close"])
    etf = get(TICKERS, True)
    irx = get(RF_TICKER, False).squeeze()
    bench = get(BENCH, True).squeeze()
    if (len(etf.dropna()) < 250 or not set(TICKERS) <= set(etf.columns)
            or irx.dropna().empty or bench.dropna().empty):
        raise RuntimeError("Yahoo Finance returned incomplete data")
    return _prepare(etf, irx, bench)


def _load_snapshot(start, end, path=SNAPSHOT):
    snap = pd.read_csv(path, index_col=0, parse_dates=True)
    snap = snap[(snap.index >= pd.Timestamp(start)) & (snap.index < pd.Timestamp(end))]   # END exclusive
    return _prepare(snap[TICKERS], snap[RF_TICKER], snap[BENCH])


def load_data(start=START, end=END):
    """Adjusted ETF prices, daily risk-free rate and benchmark prices on the same trading days.
    Tries the Yahoo Finance API first. If Yahoo blocks the request (common on shared cloud
    servers), it uses the backup copy of the same Yahoo data stored in the repository."""
    try:
        return (*_download_live(start, end), "live")
    except Exception:
        return (*_load_snapshot(start, end), "snapshot")


# ---------------------------------------------------------------------------
# Allocation rule (notebook Section 2)
# ---------------------------------------------------------------------------
def rebalance_flags(index, freq=REBALANCE_FREQ):
    """True on the last available date of each calendar period (month/quarter/year).
    freq=None means never rebalance (buy and hold)."""
    idx = pd.DatetimeIndex(index)
    if freq is None:
        return pd.Series(False, index=idx)
    s = pd.Series(idx, index=idx)
    last = s.groupby(idx.to_period(freq)).transform("max")
    return pd.Series(s.values == last.values, index=idx)


def compute_weights(returns, target=TARGET_WEIGHTS, freq=REBALANCE_FREQ):
    """Weights held during each period (decided at the close of t-1), drifting between
    rebalances, and turnover sum|w_target - w_drifted| traded at each rebalance."""
    returns = returns[target.index]
    flags = rebalance_flags(returns.index, freq).values
    R = returns.values
    tgt = target.values.astype(float)
    W = np.empty_like(R, dtype=float)
    turnover = np.zeros(len(R))

    current = tgt.copy()                      # start fully invested at target
    for t in range(len(R)):
        W[t] = current                        # weights known before observing r_t
        grown = current * (1 + R[t])          # drift with today's returns
        current = grown / grown.sum()
        if flags[t]:                          # end of period -> back to target
            turnover[t] = np.abs(tgt - current).sum()
            current = tgt.copy()
    return (pd.DataFrame(W, index=returns.index, columns=target.index),
            pd.Series(turnover, index=returns.index))


def portfolio_returns(returns, weights):
    return (weights * returns[weights.columns]).sum(axis=1)


def net_of_costs(r_gross, turnover, c):
    """Notebook Section 3.4: 1 + r_net = (1 + r_gross) * (1 - c * turnover)."""
    return (1 + r_gross) * (1 - c * turnover) - 1


def wealth(r, first_day):
    """Value of $1 invested at the close of `first_day` (starts at exactly 1)."""
    return pd.concat([pd.Series([1.0], index=[first_day]), (1 + r).cumprod()])


def run_strategy(prices, target, freq, tc_rate):
    """Full backtest as in notebook Sections 3.2-3.4. Returns net returns, wealth, weights, turnover."""
    returns = prices.pct_change().dropna()
    w, turnover = compute_weights(returns, target, freq)
    turnover.iloc[-1] = 0.0                   # a trade on the last sample day affects no return
    r_net = net_of_costs(portfolio_returns(returns, w), turnover, tc_rate)
    return r_net, wealth(r_net, prices.index[0]), w, turnover


# ---------------------------------------------------------------------------
# Performance measures (notebook Section 4.3)
# ---------------------------------------------------------------------------
def drawdown(w):
    return w / w.cummax() - 1


def perf_measures(r, rf, wealth_s, bench=None, ppy=PPY):
    ex = r - rf
    out = {"Annualized average return": r.mean() * ppy,
           "Annualized volatility": r.std() * np.sqrt(ppy),
           "Sharpe ratio": ex.mean() * ppy / (ex.std() * np.sqrt(ppy)),
           "Alpha (annualized)": np.nan,
           "Beta": np.nan,
           "Information ratio (alpha / residual vol.)": np.nan,
           "Information ratio (vs benchmark)": np.nan,
           "Max drawdown": drawdown(wealth_s).min()}
    if bench is not None:
        bex = bench - rf
        beta = ex.cov(bex) / bex.var()
        alpha = ex.mean() - beta * bex.mean()
        resid = ex - alpha - beta * bex
        active = r - bench
        out["Alpha (annualized)"] = alpha * ppy
        out["Beta"] = beta                    # not annualized
        out["Information ratio (alpha / residual vol.)"] = alpha * ppy / (resid.std() * np.sqrt(ppy))
        out["Information ratio (vs benchmark)"] = active.mean() * ppy / (active.std() * np.sqrt(ppy))
    return pd.Series(out)


def beta_to(r, market, rf):
    """Beta against another series (used for beta vs the US stock market, VTI)."""
    m = market - rf
    return (r - rf).cov(m) / m.var()


def cagr(r, ppy=PPY):
    return (1 + r).prod() ** (ppy / len(r)) - 1
