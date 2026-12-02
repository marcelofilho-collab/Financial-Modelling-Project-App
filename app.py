"""
Group I – Conservative Home-Deposit Portfolio: interactive backtest.
2270 Financial Modeling, Nova SBE.

Run locally:  pip install -r requirements.txt   then   streamlit run app.py
All calculations live in strategy.py and follow the Group I notebook.
"""

import datetime as dt

import pandas as pd
import streamlit as st

import strategy as s

st.set_page_config(page_title="Group I – Home-Deposit Portfolio", layout="wide")

LABELS = {"SHY": "SHY – 1-3Y Treasuries", "AGG": "AGG – US aggregate bonds",
          "VTI": "VTI – US stocks", "GLD": "GLD – Gold"}
FREQS = {"Monthly": "M", "Quarterly (Group I)": "Q", "Yearly": "Y", "Never (buy and hold)": None}
BASE = {"SHY": 50, "AGG": 25, "VTI": 15, "GLD": 10}


def reset_to_base():
    for t, v in BASE.items():
        st.session_state[f"w_{t}"] = v
    st.session_state["freq"] = "Quarterly (Group I)"
    st.session_state["tc"] = 0.10
    st.session_state["start"] = dt.date(2005, 1, 1)
    st.session_state["end"] = dt.date(2025, 10, 31)


if "w_SHY" not in st.session_state:
    reset_to_base()

# ---------------------------------------------------------------------------
# Sidebar: the assumptions the user can change
# ---------------------------------------------------------------------------
st.sidebar.header("Your assumptions")
st.sidebar.button("Reset to the Group I strategy", on_click=reset_to_base)

st.sidebar.subheader("1. Target weights (%)")
weights_pct = {t: st.sidebar.slider(LABELS[t], 0, 100, step=5, key=f"w_{t}") for t in s.TICKERS}
total = sum(weights_pct.values())
st.sidebar.caption(f"Total: **{total}%**" + ("" if total == 100 else " – must equal 100%"))

st.sidebar.subheader("2. Rebalancing")
freq_label = st.sidebar.selectbox("Back to target weights", list(FREQS), key="freq")

st.sidebar.subheader("3. Transaction costs")
tc_pct = st.sidebar.slider("Cost per unit traded (%)", 0.0, 0.50, step=0.05, key="tc", format="%.2f")

st.sidebar.subheader("4. Sample period")
start = st.sidebar.date_input("Start", key="start", min_value=dt.date(2005, 1, 1), max_value=dt.date.today())
end = st.sidebar.date_input("End (exclusive)", key="end", min_value=dt.date(2006, 1, 1), max_value=dt.date.today())

# ---------------------------------------------------------------------------
# Header
# ---------------------------------------------------------------------------
st.title("Conservative Home-Deposit Portfolio")
st.markdown(
    "For US savers building a home deposit over **5–7 years** who can tolerate a loss of at most "
    "**10–15%**. Change the assumptions on the left to see how the strategy would have performed "
    "against the benchmark, **Vanguard LifeStrategy Income Fund (VASIX)**."
)

if total != 100:
    st.error(f"The target weights add up to {total}%. Adjust them so they add up to 100%.")
    st.stop()
if end <= start + dt.timedelta(days=365):
    st.error("Choose a sample of at least one year.")
    st.stop()

# ---------------------------------------------------------------------------
# Data and backtests
# ---------------------------------------------------------------------------
load = st.cache_data(ttl=6 * 3600, show_spinner=False)(s.load_data)
try:
    with st.spinner("Downloading prices from Yahoo Finance…"):
        prices, rf_daily, bench_px, source = load(str(start), str(end))
except Exception as e:
    st.error(f"Could not load the data ({e}). Please try again in a minute.")
    st.stop()

if source == "snapshot":
    st.caption("Yahoo Finance is not responding to this server right now, so the app is using the backup "
               "copy of the same Yahoo Finance data stored in its GitHub repository.")

target = pd.Series(weights_pct, dtype=float)[s.TICKERS] / 100
freq = FREQS[freq_label]
tc = tc_pct / 100

returns = prices.pct_change().dropna()
rf = rf_daily.reindex(returns.index)
bench_ret = bench_px.pct_change().reindex(returns.index)
bench_wealth = bench_px / bench_px.iloc[0]

r_user, w_user, weights_user, turnover_user = s.run_strategy(prices, target, freq, tc)
r_base, w_base, _, _ = s.run_strategy(prices, s.TARGET_WEIGHTS, s.REBALANCE_FREQ, s.TC_RATE)
wealth_rf = s.wealth(rf, prices.index[0])

is_base = (bool((target - s.TARGET_WEIGHTS).abs().max() < 1e-9) and freq == s.REBALANCE_FREQ
           and abs(tc - s.TC_RATE) < 1e-9)
USER = "Group I portfolio" if is_base else "Your portfolio"
BASE_COL, BENCH_COL = "Group I portfolio (base case)", "Benchmark: VASIX"

# ---------------------------------------------------------------------------
# Headline numbers
# ---------------------------------------------------------------------------
perf_user = s.perf_measures(r_user, rf, w_user, bench=bench_ret)
perf_bench = s.perf_measures(bench_ret, rf, bench_wealth)

c1, c2, c3, c4 = st.columns(4)
c1.metric("Value of $1 at the end", f"${w_user.iloc[-1]:.2f}",
          f"{w_user.iloc[-1] - bench_wealth.iloc[-1]:+.2f} vs VASIX")
c2.metric("Annualized volatility", f"{perf_user['Annualized volatility']:.2%}",
          f"{(perf_user['Annualized volatility'] - perf_bench['Annualized volatility']) * 100:+.2f} pp vs VASIX",
          delta_color="inverse")
c3.metric("Sharpe ratio", f"{perf_user['Sharpe ratio']:.2f}",
          f"{perf_user['Sharpe ratio'] - perf_bench['Sharpe ratio']:+.2f} vs VASIX")
c4.metric("Maximum drawdown", f"{perf_user['Max drawdown']:.2%}",
          f"{(perf_user['Max drawdown'] - perf_bench['Max drawdown']) * 100:+.2f} pp vs VASIX")

mdd = -perf_user["Max drawdown"]
if mdd > 0.15:
    st.warning(f"Largest loss: {mdd:.1%}. That is **beyond the client's 10–15% tolerance**, "
               "so this allocation would not suit a home-deposit saver.")
elif mdd > 0.10:
    st.info(f"Largest loss: {mdd:.1%}. That is **within the client's 10–15% tolerance**, but close to its limit.")
else:
    st.success(f"Largest loss: {mdd:.1%}. That is **below the client's 10% minimum tolerance**.")

# ---------------------------------------------------------------------------
# Charts
# ---------------------------------------------------------------------------
st.subheader(f"Value of $1 invested on {prices.index[0]:%d %b %Y}")
cum = pd.DataFrame({USER + " (net of costs)": w_user, BENCH_COL: bench_wealth,
                    "13-week T-bills (cash)": wealth_rf})
if not is_base:
    cum[BASE_COL] = w_base
st.line_chart(cum, y_label="Value of $1")

left, right = st.columns(2)
with left:
    st.subheader("Drawdown: loss from the previous peak")
    dd = pd.DataFrame({USER: s.drawdown(w_user), BENCH_COL: s.drawdown(bench_wealth)}) * 100
    st.line_chart(dd, y_label="%")
    st.caption("The client's maximum tolerable loss is 10–15%.")
with right:
    st.subheader("Weights held (drift between rebalances)")
    st.area_chart(weights_user.resample("ME").last() * 100, y_label="%")

# ---------------------------------------------------------------------------
# Performance table (same measures and formatting as notebook Section 4.3)
# ---------------------------------------------------------------------------
st.subheader("Performance measures")
series = {USER + " (net of costs)": r_user}
cols = {USER + " (net of costs)": perf_user}
if not is_base:
    series[BASE_COL] = r_base
    cols[BASE_COL] = s.perf_measures(r_base, rf, w_base, bench=bench_ret)
series[BENCH_COL] = bench_ret
cols[BENCH_COL] = perf_bench
table = pd.DataFrame(cols)
table.loc["Alpha (annualized)", BENCH_COL] = 0.0     # benchmark against itself: alpha 0, beta 1
table.loc["Beta", BENCH_COL] = 1.0
table.loc["Beta vs US stock market (VTI)"] = [s.beta_to(r, returns["VTI"], rf) for r in series.values()]
table.loc["CAGR (compound growth p.a.)"] = [s.cagr(r) for r in series.values()]

PCT = ["Annualized average return", "Annualized volatility", "Alpha (annualized)",
       "Max drawdown", "CAGR (compound growth p.a.)"]
shown = table.astype(object)
for row in table.index:
    f = "{:.2%}" if row in PCT else "{:.2f}"
    shown.loc[row] = ["–" if pd.isna(x) else f.format(x) for x in table.loc[row]]
st.dataframe(shown)

rebal = turnover_user[turnover_user > 0]
st.caption(
    f"{len(returns):,} daily returns, {returns.index[0]:%d %b %Y} – {returns.index[-1]:%d %b %Y}. "
    f"Rebalances: {len(rebal)}"
    + (f", average turnover {rebal.mean():.2%} per rebalance." if len(rebal) else ".")
)

with st.expander("Calculation assumptions"):
    st.markdown(
        """
- **Data:** daily prices from Yahoo Finance (yfinance), adjusted for splits and distributions (total returns, net of fund expenses). Only days on which all four ETFs trade are kept.
- **Returns:** daily simple returns. The portfolio is net of transaction costs. VASIX is net of its own fund expenses and is not charged trading costs.
- **Rebalancing:** on the last trading day of each period, at the closing price. The weights held on day *t* are set at the close of *t−1*, so no future information is used.
- **Transaction costs:** 1 + r_net = (1 + r_gross) × (1 − cost × turnover).
- **Risk-free rate:** 13-week US Treasury bill (^IRX), the yield known on the previous day.
- **Annualization:** 252 trading days. Average return and alpha × 252, volatility × √252.
- **Sharpe ratio:** average excess return over T-bills ÷ volatility of the excess return.
- **Alpha and beta:** regression of the portfolio's daily excess returns on VASIX's. Beta is not annualized.
- **Information ratios:** alpha ÷ residual volatility, and average return above VASIX ÷ tracking error.
- **Maximum drawdown:** the largest fall in the value of $1 from a previous peak.

With the default settings, the app reproduces Table 3 of the prospectus. Yahoo Finance revises adjusted prices whenever a fund pays a distribution, so the last decimal places can differ slightly from the prospectus, which used data downloaded on 29 November 2026.
"""
    )

st.caption(
    "Past performance is not a reliable indicator of future results. This is a hypothetical backtest "
    "of a lump-sum investment and ignores taxes. Built by Group I for 2270 Financial Modeling, Nova SBE."
)
