# Conservative Home-Deposit Portfolio – interactive backtest

**Group I · 2270 Financial Modeling · Nova SBE**

**Live app:** https://fm-group-i-home-deposit.streamlit.app/

An interactive version of the strategy in our investor prospectus. The portfolio is 50% SHY, 25% AGG, 15% VTI and 10% GLD, rebalanced quarterly, and is compared with the Vanguard LifeStrategy Income Fund (VASIX).

## What you can change
- **Target weights** of the four ETFs. For example, raise the stock share and see whether the maximum drawdown stays within the client's 10–15% tolerance.
- **Rebalancing frequency:** monthly, quarterly, yearly or never.
- **Transaction costs:** 0–0.50% per unit traded.
- **Sample period.**

For any setting, the app shows the value of $1 against VASIX and T-bills, the drawdowns and the full table of performance measures. It puts your version next to the Group I base case.

## Files
| File | Content |
|---|---|
| `app.py` | the Streamlit interface |
| `strategy.py` | all calculations, following the Group I notebook step by step |
| `requirements.txt` | Python packages needed |

## Run locally
```bash
pip install -r requirements.txt
streamlit run app.py
```

## Consistency with the notebook
`strategy.py` uses the same data source and settings, allocation rule, transaction-cost formula and performance measures as the notebook. With the default settings, the app reproduces Table 3 of the prospectus. Yahoo Finance revises adjusted prices whenever a fund pays a distribution, so the last decimal places may differ slightly from the prospectus, which used data downloaded on 29 November 2026.

## Data
Yahoo Finance via the `yfinance` package: daily adjusted prices (total return) for SHY, AGG, VTI, GLD and VASIX, and the 13-week T-bill yield (^IRX). No API key is needed.

Yahoo Finance often blocks requests from shared cloud servers such as Streamlit Community Cloud (HTTP 429, "too many requests"). The app always tries the live API first. If Yahoo blocks the request, the app uses `yahoo_snapshot.csv`, a copy of the same Yahoo Finance data that we downloaded through the same API in Google Colab, and says so on screen.
