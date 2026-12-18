# HM demo research | 18 December 2026

## Decision

Retain the current deployment and risk limits. Gold H1 merits a prospective paper test. None of the results below qualifies a new main-scanner order. The December 3 evidence remains in place. The current history overlaps earlier research and cannot serve as independent confirmation.

## Broker data and scope

MT5 supplied six timeframes for 24 registered instruments. See coverage.csv for broker aliases, actual dates and counts. CA60 and NETH25 H4 came from the successful retry. One-minute history spanned 66 to 69 days and was too short for both windows. The comparison uses M5, M15, H1 and H4 only. M5 begins later for many symbols. No history was padded.

HM native replay used H4_SWING only, June 17 through the December 17 00:00 UTC bar cutoff, 100 primary bars of warmup, actual spread where available, live exit settings and a simulated 10,000 balance with 0.5% risk. The H4 replay is a diagnostic, not a complete train and holdout promotion run. A zero-trade result has no measurable expectancy.

## Native scanner and separate rule comparisons

First failure is the most frequent recorded reason across bars. Multiple gates may fail on one bar. The next columns average the two unfiltered 12-bar rules equally across four timeframes in the later period, in units of 1.5 times the prior 20-bar mean true range. This diagnostic average is not portfolio P&L. Survivors require 30 or more fills and positive mean after double spread in each period. Duplicate variants count separately in this column.

| Symbol | H4 trades | Most frequent first rejection | Gross | Spread | After spread | Survivors / 16 |
|---|---:|---|---:|---:|---:|---:|
| AUDUSD | 0 | NO_TRADE: Positive Expected Value (294) | -0.002 | +0.217 | -0.219 | 1 |
| BTCUSD | 0 | NO_TRADE: Positive Expected Value (532) | +0.025 | +0.081 | -0.056 | 3 |
| CA60 | 0 | ROLLOVER_ENTRY_CUTOFF (159) | -0.069 | +0.211 | -0.279 | 0 |
| CHN50 | 0 | NO_TRADE: Positive Expected Value (296) | -0.067 | +0.352 | -0.418 | 0 |
| ETHBTC | 0 | ROLLOVER_ENTRY_CUTOFF (332) | +0.016 | +1.279 | -1.263 | 0 |
| ETHUSD | 0 | NO_TRADE: Positive Expected Value (490) | +0.038 | +0.262 | -0.224 | 0 |
| EURJPY | 0 | NO_TRADE: Positive Expected Value (326) | -0.016 | +0.159 | -0.175 | 0 |
| EURUSD | 0 | SESSION_BLACKOUT (188) | +0.083 | +0.148 | -0.065 | 0 |
| GBPJPY | 0 | NO_TRADE: Positive Expected Value (305) | -0.081 | +0.151 | -0.233 | 0 |
| GBPUSD | 0 | NO_TRADE: Positive Expected Value (192) | +0.047 | +0.129 | -0.082 | 0 |
| GER40 | 0 | SESSION_BLACKOUT (188) | -0.098 | +0.055 | -0.152 | 0 |
| NAS100 | 0 | SESSION_BLACKOUT (188) | -0.024 | +0.025 | -0.049 | 0 |
| NETH25 | 0 | ROLLOVER_ENTRY_CUTOFF (209) | -0.061 | +0.158 | -0.219 | 0 |
| NZDUSD | 0 | NO_TRADE: Positive Expected Value (350) | +0.033 | +0.347 | -0.314 | 0 |
| SOLUSD | 0 | NO_TRADE: Positive Expected Value (498) | +0.005 | +0.815 | -0.810 | 0 |
| UK100 | 0 | SESSION_BLACKOUT (186) | -0.114 | +0.146 | -0.260 | 0 |
| US30 | 0 | SESSION_BLACKOUT (188) | -0.074 | +0.054 | -0.128 | 0 |
| US500 | 0 | SESSION_BLACKOUT (188) | -0.100 | +0.054 | -0.154 | 0 |
| USDCAD | 0 | SESSION_BLACKOUT (188) | +0.095 | +0.272 | -0.178 | 0 |
| USDCHF | 0 | SESSION_BLACKOUT (188) | -0.077 | +0.200 | -0.277 | 0 |
| USDJPY | 0 | NO_TRADE: Positive Expected Value (350) | -0.017 | +0.099 | -0.116 | 0 |
| WTI | 0 | SESSION_BLACKOUT (188) | +0.158 | +0.066 | +0.092 | 0 |
| XAGUSD | 0 | NO_TRADE: Positive Expected Value (280) | +0.018 | +0.137 | -0.118 | 0 |
| XAUUSD | 0 | NO_TRADE: Positive Expected Value (257) | +0.052 | +0.016 | +0.036 | 4 |

Native H4 fills before and after corrections were 0 and 0. The leading first rejections were NO_TRADE: Positive Expected Value (5309), ROLLOVER_ENTRY_CUTOFF (4966), SESSION_BLACKOUT (1878), PROFILE_SESSION_WINDOW (1162), WEEKEND_ENTRY_CUTOFF (856).

## Exploratory rule comparison

The early period starts December 19, 2025 and ends June 13, 2026. The later period covers June 17 through December 17, 2026. The split separates the calculations chronologically. Selecting candidates after observing both periods makes this exploratory. Each variant takes non-overlapping trades at the next open after a 20-bar channel break or a recross of the 20 EMA in the direction of the 20 versus 100 EMA trend. Optional spread filter requires prior spread no greater than 8% of the risk unit. Exit is 12 bars later. Bid OHLC plus ask spread on the buy leg, using broker point size and a typical-spread fallback for missing spread. No commissions, financing, latency, tick slippage, margin or portfolio constraints in this comparison. Doubling spread tests sensitivity and cannot capture every cost.

Of 384 attempted variants, 715 of 768 period results had fills. 34 passed the early screen, 8 passed both. Five distinct trade sequences remained after deduplication. Missing combinations have no fills. Filtered means exclude empty variants and therefore change composition.

| Later period | Unfiltered mean | Filtered mean | Variants with filtered fills / 48 |
|---|---:|---:|---:|
| M5 | -0.521 | -0.047 | 36 |
| M15 | -0.243 | -0.021 | 38 |
| H1 | -0.114 | -0.112 | 42 |
| H4 | -0.067 | -0.065 | 46 |

## Protective exits

A second pass imposed a one-unit stop and two-unit target with the original maximum holding time. The stop wins simultaneous touches and adverse opening gaps fill at the open. Results below use twice the recorded spread. The last column removes the best later entry week.

| Rule | Early mean | Later mean | Later excluding best week |
|---|---:|---:|---:|
| AUDUSD H1 breakout | +0.031 | -0.069 | -0.164 |
| BTCUSD H1 breakout | -0.104 | -0.029 | -0.068 |
| BTCUSD H4 pullback | +0.264 | -0.150 | -0.215 |
| XAUUSD H1 breakout | +0.130 | +0.133 | +0.093 |
| XAUUSD M15 pullback | -0.039 | +0.076 | +0.053 |

## Why the main scanner waits

The active historical probability table predates this experiment. It uses a pooled rate by symbol, trading style and target, independent of the particular breakout, pullback or strength score. Its binary-equivalent rate translates gross payoff to a bracket probability. Costs then raise the required probability. At each of the 512 exact measured targets the stored rate misses the zero-cost break-even probability plus the default 0.03 margin. The best headroom above break-even was only 0.0173. Eight instruments have no measured rates. See gate_ceiling.csv. Nearby actual targets can have different thresholds. This diagnostic does not prove every conceivable setup fails.

The main scanner also requires deployment evidence and passes through session, direction, exposure and risk checks. The previously restored evidence permitted only USDCAD swing, whose dynamic selection prior was negative. Weakening these checks to force entries would not create an edge. The new journal fields probability_block, zero_cost_required and probability_shortfall separate a low base rate from a rejection caused by costs. Deployment eligibility has not been changed.

## Gold and crypto

Gold H1 was the only distinct candidate with positive protected double-spread means in both samples after removing the best week from each. The extra M5 execution check used New York rollover and weekend entry and exit cutoffs, retained the same signal schedule and excluded six missing M5 windows and one blocked entry. Exit deadlines were shortened for 67 of 123 later signals. Average result with doubled spreads was +0.059R early (101 trades) and +0.147R later (123 trades), or +0.009R and +0.106R after removing each period's best week. Of 27 later entry weeks 16 were positive. A descriptive 95% interval obtained by resampling entry weeks with replacement 10,000 times (Python random seed 1812) was -0.054R to +0.362R later. This includes zero and does not correct for strategy selection. Slippage, gaps, the broker's historical bar spread and overnight charges can change outcomes.

BTCUSD H1 breakout lost its advantage under doubled spreads with a protective stop. BTCUSD H4 pullback deteriorated between samples. ETHUSD, ETHBTC and SOLUSD had no qualifying variant across both periods. Crypto remains subject to the engine's enforced rollover rule even though it trades on weekends. No new crypto rule was deployed.

## Prospective check

The demo paper lab now includes gold_h1_breakout_20. After the next demo restart it observes closed H1 bars from MT5, tests a close beyond the prior 20 highs or lows, enters on the following bar, and scores 1.5 times 20-bar mean true range risk against a 2R target. The journal waits for the 12-bar horizon and the following exit open to be known. It uses bar spread, drops incomplete quotes and does not send orders. It tests the H1 variant, without the separate M5 rollover simulation. Treat these results separately from broker P&L. Before promotion, require new prospective evidence, an execution-matched replay including actual costs and all HM gates, and the existing governed approval checks. No probability margin, risk cap or account setting was changed.

## Research basis and reproduction

- [MetaTrader 5 history documentation](https://www.mql5.com/en/docs/python_metatrader5/mt5copyratesrange_py) describes spread fields and chart history limits. The local broker manifests document actual coverage.
- [Bailey et al., The Probability of Backtest Overfitting](https://www.davidhbailey.com/dhbpapers/backtest-prob.pdf) motivates reporting all variants and withholding deployment after selecting a historical winner.
- [Hudson and Urquhart, Technical trading and cryptocurrencies](https://link.springer.com/article/10.1007/s10479-019-03357-1) found different outcomes across cryptocurrencies and loss of Bitcoin predictability outside their estimation sample. That supports separately testing each asset.
- [Moskowitz, Ooi and Pedersen, Time series momentum](https://doi.org/10.1016/j.jfineco.2011.11.003) studies longer horizons. Those results do not establish intraday profitability here.

Run from the project root against the same cached snapshot. Preserve the existing results before using newer bars.

```powershell
python -m tools.research.fresh24
python -m tools.research.fresh24_brackets
python -m tools.research.fresh24_gold
python tools/backtests/run_mode_backtest.py --workers 1 --days 365 --styles H4_SWING --start 2026-06-17 --end 2026-12-17 --out reports/fresh24_after
python -m tools.research.fresh24_report
```
