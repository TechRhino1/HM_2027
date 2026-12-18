# HM Algo | MT5 demo trading and strategy research

HM Algo connects to MetaTrader 5, evaluates trading signals, applies account and execution checks, and serves a local dashboard. It also runs independent strategy tests and offline historical comparisons.

**19 December 2026 · Demo evaluation**
Profitability remains unproven. The [24-symbol study](reports/hourly_selection/report.md) recorded **−7.61R** across 856 qualifying simulated trades after spread costs and **−25.70R** at twice the spread. Keep the system on a demo account.

## Start a demo session

Use Windows with Python 3.12 and the MT5 desktop terminal. Sign in to a **demo account** first. Demo mode can place broker orders on that account. Run the following in PowerShell.

```powershell
git clone https://github.com/TechRhino1/HM_2027.git
Set-Location HM_2027
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
$env:JARVIS_ENABLE_TUNNEL = "0"
$env:JARVIS_CONFIRM_LIVE = "0"
.\.venv\Scripts\python.exe HM_start.py demo
```

Confirm the startup log says **DEMO** and check the account in MT5. Open [the dashboard](http://127.0.0.1:8501). The commands disable automatic remote tunnels for this session. Set those environment variables again in a new shell.

**Optional Gemini setup.** If you do not already have a local `.env`, copy [the example](.env.example) to `.env` in the repository root. Set `GEMINI_API_KEY` there and restart the engine. Keep credentials out of Git, logs and screenshots. Without a provider key, the text features can fall back to rule-based output.

## What can place a trade?

| Component | Scope | How to verify |
| --- | --- | --- |
| Main scanner | The [checked-in configuration](config/settings.json) allows USDCAD, uses H1 as its primary timeframe and disables practice mode. | Check scanner decisions and rejection reasons. A scan can finish without an order. |
| Gold forward test | XAUUSD demo orders run independently of the scanner allowlist. | Look for `FT_GM12_XAUUSD` in broker comments and `FT_GM12` in logs. |
| Bitcoin forward test | BTCUSD uses a session filter and independent demo orders. | Look for `FT_BM48_BTCUSD` and `FT_BM48`. |
| Offline research | The research scripts replay historical bars across a wider universe. | Count simulated results separately from MT5 fills and floating P&L. |

The scanner evaluates market context, multi-timeframe signals and calibrated probabilities before risk and execution checks. Forward tests use their own entry and exit rules with [shared sizing and order checks](jarvis/forward_tests/base.py). A forward-test fill does not establish that the main scanner generated a trade.

## H1 momentum rules

Both strategies compare the latest completed hourly close with a previous close. A move larger than the stop distance triggers a signal in the direction of the move. The stop distance is 1.5 times the simple mean of the last 20 true ranges. The profit target is twice that distance.

| Rule | [XAUUSD](jarvis/forward_tests/gold_momentum.py) | [BTCUSD](jarvis/forward_tests/gold_momentum.py) |
| --- | --- | --- |
| Lookback | 12 bars | 48 bars |
| Time exit from entry hour | 3 hours | 8 hours |
| Maximum spread as a share of stop distance | 5% | 25% |
| Eligible hour opens | Outside weekend and rollover exclusions | 12:00 UTC during New York daylight time, 12:00 and 13:00 UTC during standard time |

The BTCUSD session starts at 12:00 UTC and ends before 18:00 UTC. The eight-hour holding period must finish before 17:00 New York time, which narrows the eligible hours shown above. The strategy can evaluate weekend bars when the broker is open.

Entry checks run during the first three minutes of an eligible hour. They require a confirmed demo account, fresh broker data, an acceptable prior and current spread, and no existing position on the symbol. A local cooldown is reserved before order submission, so even an unsuccessful submission can delay another attempt. Check the strategy log and broker result before counting a fill.

## Research and monitoring

The following figures are historical simulations. **1R** is the initial planned risk per trade. The spread stress test doubles modeled spreads. Actual commissions, slippage and execution timing can change the result.

| Study | Trades | Spread-adjusted | Double spread |
| --- | ---: | ---: | ---: |
| XAUUSD 12-bar momentum, three selected periods | 554 | +12.41R | +8.57R |
| BTCUSD 48-bar session momentum ([results](reports/crypto_regimes/grid.csv)) | 145 | +18.65R | +15.11R |
| ETHUSD 24-bar momentum with a 3 ATR stop ([results](reports/crypto_wide/grid.csv)) | 96 | +8.20R | +3.09R |

Gold lost money in the middle validation period. The Bitcoin and Ether variants were chosen after comparing results and both lost money in the earlier training period. ETHUSD, SOLUSD and ETHBTC variants from the wider-stop study remain research candidates. The [crypto study](tools/research/crypto_regimes.py) separates historical comparisons from selections made using earlier periods. See the [standard](reports/crypto_regimes/selection.csv) and [wider-stop](reports/crypto_wide/selection.csv) selections. Negative training scores indicate that even the highest-ranked candidate failed the training threshold.

- [Hourly selection results](reports/hourly_selection/folds.csv) include rejected candidates. Check the `qualified` column before aggregating.
- [Longer crypto comparison](reports/crypto_long/folds.csv) covers the earlier study, including the unfiltered BTCUSD baseline.
- [Demo review](tools/research/restart_review.py) reads MT5 history from a fixed December 2026 baseline. Check the date before attributing trades to a restart. Hourly monitoring is scheduled separately from HM_start.

### Reproduce the published studies

Run these commands from the repository root with the environment above. They require local broker history at `data/market/real/<symbol>/<symbol>_H1_365d.parquet` and a matching `.manifest.json` per symbol. The [selection script](tools/research/hourly_selection.py) uses fixed December 2025–December 2026 boundaries and rewrites CSV results under `reports/`. Check symbol coverage before comparing runs.

```powershell
.\.venv\Scripts\python.exe -m tools.research.hourly_selection
.\.venv\Scripts\python.exe -m tools.research.hourly_selection --crypto
.\.venv\Scripts\python.exe -m tools.research.crypto_regimes
.\.venv\Scripts\python.exe -m tools.research.crypto_regimes --wide
```

## Developer reference

- [Architecture and module boundaries](docs/ARCHITECTURE.md)
- [Engine startup and dashboard](HM_start.py)
- [Strategy registration and orchestration](jarvis/application/orchestrator.py)
- [Earlier architecture notes and historical benchmarks](https://github.com/TechRhino1/HM_2027/blob/836e6e8c04ae025c714db41330e784af7835a5ad/README.md)

### Run the test suite
Verify that the suite passes (network tests are deselected by default):
```powershell
.\.venv\Scripts\python.exe -m pytest tests/ -v
```
