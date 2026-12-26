# HM Algo | MT5 demo trading and strategy research

HM Algo connects to MetaTrader 5, evaluates trading signals, applies account and execution checks, and serves a local dashboard. It also runs independent strategy tests and offline historical comparisons.

**27 December 2026 · Demo evaluation**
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

## Paper observers and demo eligibility

On Windows, starting HM in **demo mode** launches independent paper observers. The [observer guard](tools/research/observer_guard.py) checks all six readers at startup and every minute. It attempts to start a reader if its snapshot is missing or more than 30 seconds old. Windows file locks prevent duplicate writers. HM must be running and the PC must be awake to collect quotes.

| Paper comparison | What changes | Demo eligibility |
| --- | --- | --- |
| Gold Asia | Compare the 03:00 and 10:00 broker-time exits on the same long entry and initial stop. | At least 120 completed pairs. The early exit must also match or improve the mean and worst percentage outcome, with at most 60% of the original standard deviation. |
| SOLUSD H4 | Keep the 20/50 EMA crossover and ADX threshold of 20. Require agreement with the 200 EMA, spread within 10% of initial risk and spread plus five days of estimated financing within 20%. | At least 60 closes and 30 entry dates per version. Five days is a cost estimate, not a timed exit. |
| SOLUSD spread comparison | On the same H4 signal and quote, compare 10% and 15% of initial stop distance. Both retain the 20% combined spread and financing limit. | Paper only. Each arm has one independent slot. Neither contributes to demo eligibility. |
| Gold and BTCUSD H1 | Test six-hour confirmation for gold, volume and extension checks for BTCUSD, and a profit lock after a 1R move. | A separate [momentum protocol](reports/momentum_forward_protocol_dec26.md) applies. |
| Gold volatility and BTCUSD activity | Compare a volatility exclusion and a higher tick-volume threshold with fixed exits. | [Research only](reports/risk_plan_dec27.md). These results cannot enable orders. |
| Adaptive exits | Compare stop, trailing and invalidation methods across the scanner universe. | The [adaptive study](reports/adaptive/README.md) found no qualifying historical group. |

**Gold Asia and SOLUSD** must beat their controls after stressed costs in both chronological halves, remain profitable without their best trade, and pass drawdown and statistical checks. An interruption over 60 seconds during an open paper path resets that symbol's comparison. The [session protocol](reports/session_trials_dec27.md) explains the costs and evidence rules.

Paper readers never submit orders. The engine rechecks eligibility, demo account identity and quote freshness for new entries. Existing sizing, risk and strategy switches still apply. If evidence becomes stale or fails validation, future entries use the original rules. Open positions retain their original management.

### Check observer health

Run from the repository root. These commands read local snapshots without starting another observer.

```powershell
.\.venv\Scripts\python.exe -B -m tools.research.session_forward --status
.\.venv\Scripts\python.exe -B -m tools.research.momentum_forward --status
.\.venv\Scripts\python.exe -B -m tools.research.sol_spread_forward --status
.\.venv\Scripts\python.exe -B -m tools.research.exit_trials_dec27 --status
```

| Reader covered by automatic recovery | Where to check it |
| --- | --- |
| Gold Asia and SOLUSD H4 | `session_forward --status` |
| Gold and BTCUSD H1 | `momentum_forward --status` |
| Gold volatility and BTCUSD activity | Research section of `momentum_forward --status` |
| SOLUSD 10% and 15% comparison | `sol_spread_forward --status` |
| Adaptive exits | Dashboard → Portfolio → Open positions |
| Financing, volatility and BTC exit confirmation | `exit_trials_dec27 --status` |

Check snapshot age separately from quote age. A reader can be healthy while the market is closed. If a snapshot stays stale across two checks, verify that HM is in demo mode, MT5 is connected and the PC is awake.

### Read the SOLUSD spread comparison

The [paper comparison](tools/research/sol_spread_forward.py) starts both variants together. The limits are percentages of the initial stop distance. For example, a spread of 0.12 against a stop distance of 1.00 exceeds `cap10` but fits `cap15`. Both still require trend confirmation and a combined spread and five-day financing estimate within 20% of initial risk.

Check the last signal for each variant's decision. An occupied slot can prevent a new entry even when the spread passes. Compare completed trades, net and stressed R, drawdown and financing separately. A zero count means there is no result yet. A gap over 60 seconds during an open path resets both comparison arms. The original 10% session trial keeps its own evidence, and the 15% comparison cannot authorize demo orders.

For Gold Asia and SOLUSD, compare the observer heartbeat with the **last fresh quote age**. After quotes recover, `waiting for H4 close` means SOLUSD is between entry windows. `outside Asia entry window` means gold is waiting for the next session. The startup guard tolerates up to one second of clock skew when a snapshot is replaced during a check.

### Financing and exit trials

The [sixth observer](tools/research/exit_trials_dec27.py) records 12 paper variants in a separate local journal. It cannot place broker orders or qualify strategies for demo trading. Use `exit_trials_dec27 --status` above to compare completed trades, wins, financing, net return, stressed return and drawdown. One **R** is the initial risk of a trade.

| Instrument | What the observer compares |
| --- | --- |
| SOLUSD H4 | Four combinations of 10% or 15% spread limits and one-day or five-day financing estimates. Two further variants use 15%, one projected day, a 120-hour maximum hold and either a 3R or 4.5R target. All six charge modeled financing for each broker midnight crossed. |
| Gold Asia | Fixed 03:00 and 10:00 exits versus a choice made at entry in broker time. If the latest completed hourly ATR20 is at or above the median of the preceding 120 readings, the trial chooses 03:00. Otherwise it chooses 10:00. Results count once the 10:00 control has settled. |
| BTCUSD M5 | Baseline, original adaptive exit and a version that waits for a second losing close below the breached level with negative momentum. Existing protective stops remain active. The separate H1 momentum strategy is unchanged. |

The [36 SOLUSD backtests](reports/sol_financing_dec27.csv) identified two 120-hour variants with positive stressed returns in each year tested. Each had only 51 trades. The [full research report](reports/financing_exits_dec27.md) documents the assumptions, losing periods and reasons to collect fresh forward results.

### ETCUSD and SOLUSD intraday research

`ETCUSD#` is Ethereum Classic. The [historical replay](tools/research/crypto_intraday_review.py) tested momentum and failed-breakout reversals with and without trend and volume filters on 45,000 hourly bars per instrument. All four approaches lost money after stressed costs on both instruments. ETCUSD remains research-only. See the [annual results](reports/crypto_intraday_dec27.csv) and [earlier observer review](reports/observer_review_dec27.md).

### Closed-market retries in demo mode

If MT5 rejects a scheduled rollover or weekend close because the market is closed, HM retries when the position price changes. At the same price, HM waits 60 seconds before checking quote age. If the quote is still over 60 seconds old, HM defers another close request until quotes recover or 15 minutes have passed since the rejection. This rule leaves protective stops and other exit paths unchanged.

In **Overview → Broker results**, compare rolling 24-hour and 48-hour realised results with current open P&L and the last close time. **Portfolio → Open positions** shows the adaptive paper comparison. Keep broker results separate from simulations. The [crypto session audit](reports/crypto_session_audit_dec27.md) and [risk comparison](reports/risk_review_dec27.csv) use historical prices.

## Advanced Indian Options AI

Open **India Lab → Option buying**. Orders remain manual. Set capital, risk per trade and a daily loss limit. **Live** requires a fresh, executable quote, validated results and an affordable lot. **Research** separates delayed observations from fresh ones. **My trades** tracks personal entries and exits separately from the paper results in **Performance**.

The desk compares aggressive and confirmed CE and PE entries across six horizons. Three exit methods produce 72 primary combinations, alongside 96 single-lot comparisons. Forecasts use historical outcomes, volatility, market regime and available order book and institutional context. Probabilities can stay blank until enough independent observations exist.

Free snapshots are the default. See the [setup and evidence guide](docs/india-option-desk.md) for optional Upstox, Dhan, Groww, read-only position sync and Telegram controls. Alerts cannot close a broker position. Keep credentials and the local journal private.

Run these checks from the repository root with the project environment active. The first checks simulated paths. The second replays recorded quotes. Generated paths cannot qualify a strategy.

```powershell
python -B -m tools.research.option_matrix
python -B -m tools.research.option_replay
```

### NIFTY 50 and SENSEX forward tests

In **India Lab → Option buying**, select **Compare 27 paper strategies** or open **Performance**. Choose a timeframe and exit to compare three entry rules side by side. Expand **CE / PE breakdown** for wins and net results by index and option side.

| Setting | Choices |
| --- | --- |
| Entry | Trend acceleration, pullback recovery, or a regime switch that chooses between them and skips high volatility |
| Holding period | 5, 15 or 30 minutes |
| Exit | First target, trailing stop or adaptive exit |

Each of the 27 simulations starts with **₹3,00,000** and reserves one lot at a time across both indices. Planned risk is ₹1,500 per trade with a ₹3,000 daily loss budget. Price jumps can exceed a planned stop. The confirmed 15-minute benchmark and personal trade settings remain separate. The simulations may share trades, so never add their returns together.

The dashboard shows verified net returns, fees, drawdown, directional accuracy and win rate. The stress test deducts another fill spread and 0.1% of exit value. A missing outcome stops allocations for that simulation for the day. Review requires at least 60 verified trades over the latest 30 active sessions with no unresolved outcomes, positive cumulative net and stressed returns, and positive stressed returns in each ten-session block. Passing the screen only flags a strategy for independent review. It cannot trigger a buy or place an order.

### Quotes, charts and evidence

With Upstox configured locally, the index views show CE and PE books, selectable chart intervals and individual option contracts. The personal selector withholds an entry when directions conflict. Buffered quotes preserve intermediate paper stops during short recorder delays. A valid quote on a watched leg can still update an exit when its opposite leg is unavailable. Only fresh paired books can start new index experiments.

**No strategy has established consistent profitability.** The December 21 replay encountered an incomplete quote path in all 27 simulations. The separate candle studies reuse historical sessions and do not count as fresh forward results.

- [Forward testing rules and research sources](reports/index_forward_protocol_20261221.md) · [27-case replay](reports/index_experiment_replay_20261221.csv)
- [Loss and data-gap investigation](reports/index_options_review_20261221.md) · [Options audit](reports/india_options_audit_20261221.md)
- [60 historical comparisons](reports/index_options_matrix_20261221.md) · [36 dynamic variations](reports/dynamic_options_20261221.csv)
- [Gold SELL reversal study](reports/gold_sell_reversal_20261221.md)

Run `python -B -m jarvis.markets.index_decision` to inspect the benchmark using an existing local journal. Historical replay and candle studies require the original private journal or candle cache. These files and broker credentials stay local.

## What can place a trade?

| Component | Scope | How to verify |
| --- | --- | --- |
| Main scanner | The [checked-in configuration](config/settings.json) allows USDCAD, uses H1 as its primary timeframe and disables practice mode. | Check scanner decisions and rejection reasons. A scan can finish without an order. |
| Gold forward test | XAUUSD demo orders run independently of the scanner allowlist. | Original `FT_GM12_XAUUSD` or validated `FT_GM6L_XAUUSD`. |
| Gold Asia | Long only. The H1 strategy skips occupied symbols. | `FT_GAS` exits at 10:00 broker time. Only validated `FT_GAS_03` trades use the 03:00 session exit. |
| SOLUSD H4 | Trend crossover with the original stop and 4.5R target. | Original `FT_SOL_H4` or validated `FT_SOL_H4_C`. |
| Bitcoin forward test | BTCUSD uses a session filter and independent demo orders. | Original `FT_BM48_BTCUSD` or validated `FT_BMVL_BTCUSD`. |
| GER40 forward test | Five-minute volume breakouts with hourly trend confirmation. | Look for `FT_GV5_GER40` in broker comments and `FT_GV5` in logs. |
| Offline research | The research scripts replay historical bars across a wider universe. | Count simulated results separately from MT5 fills and floating P&L. |

The scanner evaluates market context, multi-timeframe signals and calibrated probabilities before risk and execution checks. Forward tests use their own entry and exit rules with [shared sizing and order checks](jarvis/forward_tests/base.py). A forward-test fill does not establish that the main scanner generated a trade.

### Gold Asia profit protection

The standard demo lock for `FT_GAS` buys uses the smaller of the initial stop distance and 0.42% of entry as its activation distance. For one minimum lot, the monitor then requests a stop at least 30% of that distance above entry and trails 70% behind the observed peak when executable. The original risk budget stays unchanged. Polling, gaps and rejected stop requests can affect fills. An exit never triggers an automatic short.

Run `python -B -m tools.research.gold_asia_protection` with a connected demo terminal and GOLD.i# history. In a 65-session comparison using the December 21 stop width, the earlier lock reduced the aggregate loss from 299.08 to 224.02 price points. Both simulations lost money. This uses minute bars with estimated entry spreads, excludes fees and slippage, and checks the previous stop before raising it from the bar high. The separate December 21 tick replay varies the polling offset. Neither replay represents actual broker fills.

In **Signals → Scanner**, an empty list shows the latest decision, timestamp and available rejection reason. If filters hide setups, use **Show all**. The [gate review](reports/scanner_gate_review_20261219.csv) records the earlier validation snapshot. The [H1 comparison](reports/h1_comparison_20261219.csv) uses a separate momentum benchmark.

## GER40 volume breakout

The [demo strategy](jarvis/forward_tests/gold_momentum.py) checks the first 45 seconds of each weekday M5 bar from 07:00 up to 11:00 UTC (12:30–16:30 IST). A long signal requires the previous close above the prior 12 highs and a rising close over six completed hourly intervals. Shorts reverse both conditions. Tick volume must exceed the median of the last 36 completed bars.

The stop is twice the 20-bar mean true range. The target is 2R. Both the completed bar and current quote must have spreads within 20% of the stop distance. The engine checks for a demo account, fresh data, existing exposure and risk limits. It attempts a time exit 30 minutes from the entry bar open. After an early exit, the next completed M5 bar can qualify.

## H1 momentum rules

Both strategies compare the latest completed hourly close with a previous close. A move larger than the stop distance triggers a signal in the direction of the move. The stop distance is 1.5 times the simple mean of the last 20 true ranges. The profit target is twice that distance.

| Rule | [XAUUSD](jarvis/forward_tests/gold_momentum.py) | [BTCUSD](jarvis/forward_tests/gold_momentum.py) |
| --- | --- | --- |
| Lookback | 12 bars | 48 bars |
| Time exit from entry hour | 3 hours | 8 hours |
| Maximum spread as a share of stop distance | 5% | 25% |
| Eligible hour opens | Outside weekend and rollover exclusions | 12:00 UTC during New York daylight time, 12:00 and 13:00 UTC during standard time |

The BTCUSD session starts at 12:00 UTC and ends before 18:00 UTC. The eight-hour holding period must finish before 17:00 New York time, which narrows the eligible hours shown above. The strategy can evaluate weekend bars when the broker is open.

Entry checks run during the first three minutes of an eligible hour. They require a confirmed demo account, fresh broker data, an acceptable prior and current spread, and no existing position on the symbol. Gold H1, BTCUSD H1 and GER40 M5 record the signal bar before submission to prevent duplicates across restarts. A confirmed verifier timeout allows one fresh check within the entry window. Once flat, each strategy can evaluate the next completed bar.

## Research and monitoring

The [27 December session review](reports/session_health_dec27.md) covers SOLUSD trading costs, BTCUSD paper exits and the earlier Gold Asia comparison. Only two SOLUSD entries passed the 10% spread filter in the 2026 replay through 26 December. A 15% limit admitted five and improved that year's result, but lost money in 2025. The 10% filter remains in paper testing. The three earlier Gold Asia pairs do not count toward the new 120-pair requirement.

The following figures are historical simulations. **1R** is the initial planned risk per trade. The spread stress test doubles modeled spreads. Actual commissions, slippage and execution timing can change the result.

| Study | Trades | Spread-adjusted | Double spread |
| --- | ---: | ---: | ---: |
| XAUUSD 12-bar momentum, three selected periods | 554 | +12.41R | +8.57R |
| BTCUSD 48-bar session momentum ([results](reports/crypto_regimes/grid.csv)) | 145 | +18.65R | +15.11R |
| ETHUSD 24-bar momentum with a 3 ATR stop ([results](reports/crypto_wide/grid.csv)) | 96 | +8.20R | +3.09R |

### Scalping studies

The [initial M5 screen](reports/scalp_screen_20261219.csv) tested 288 combinations. The [advanced M5 study](reports/scalp_advanced/grid.csv) tested 2,304 combinations across 24 symbols. It ranked variants with at least 100 training trades by average return at double spread. Qualification also required positive stressed returns in training and in a second period with at least 25 trades.

[GER40](reports/scalp_advanced/selection.csv) was the only qualifier. Its 373 trades across all periods include 246 training trades and 79 selection checks. The final 48 trades from 1 November through 17 December 2026 returned **+6.74R** at modeled spreads and **+0.77R** at double spread. These bar simulations omit commissions and execution slippage.

The [M15 crypto screen](reports/crypto_m15/grid.csv) tested 384 variants across BTCUSD, ETHUSD, SOLUSD and ETHBTC with a 45-minute time exit. [No variant qualified](reports/crypto_m15/selection.csv). ETHBTC lacked the minimum training sample.

### Hourly study limitations

Gold lost money in the middle validation period. The Bitcoin and Ether variants were chosen after comparing results and both lost money in the earlier training period. ETHUSD, SOLUSD and ETHBTC variants from the wider-stop study remain research candidates. The [crypto study](tools/research/crypto_regimes.py) separates historical comparisons from selections made using earlier periods. See the [standard](reports/crypto_regimes/selection.csv) and [wider-stop](reports/crypto_wide/selection.csv) selections. Negative training scores indicate that even the highest-ranked candidate failed the training threshold.

- [Hourly selection results](reports/hourly_selection/folds.csv) include rejected candidates. Check the `qualified` column before aggregating.
- [Longer crypto comparison](reports/crypto_long/folds.csv) covers the earlier study, including the unfiltered BTCUSD baseline.
- [Demo review](tools/research/restart_review.py) reads MT5 history from a fixed December 2026 baseline. Check the date before attributing trades to a restart. Hourly monitoring is scheduled separately from HM_start.

### Reproduce the published studies

Run these commands from the repository root with the environment above. They require local broker history at `data/market/real/<symbol>/<symbol>_<timeframe>_365d.parquet` and a matching `.manifest.json` per symbol. Use H1 for hourly studies, M5 for scalping and M15 for the crypto screen. The [selection script](tools/research/hourly_selection.py) uses fixed December 2025–December 2026 boundaries and rewrites CSV results under `reports/`. Check symbol coverage before comparing runs.

```powershell
.\.venv\Scripts\python.exe -m tools.research.hourly_selection
.\.venv\Scripts\python.exe -m tools.research.hourly_selection --crypto
.\.venv\Scripts\python.exe -m tools.research.crypto_regimes
.\.venv\Scripts\python.exe -m tools.research.crypto_regimes --wide
.\.venv\Scripts\python.exe -m tools.research.scalp_screen
.\.venv\Scripts\python.exe -m tools.research.scalp_advanced
.\.venv\Scripts\python.exe -m tools.research.scalp_advanced --crypto-m15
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
