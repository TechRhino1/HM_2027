# HM-AI-V6 | Symbol and crypto review
18 December 2026 · USD demo · Research only

## Decision

**No new automated strategy qualified for deployment.** Prioritize EURUSD day-trading shorts and gold swing shorts for a paper comparison. Study ETHUSD separately by direction. Keep SOLUSD and ETHBTC out of new short-horizon experiments that incur the full spread unless a new rule can first cover it. Existing positions, settings and risk limits were left untouched.

Across 247 closed bot positions the broker reported −$50.88. The three traded crypto symbols accounted for −$69.79 on 125 positions. The other 122 contributed +$18.91, including +$92.51 on gold. Excluding gold would leave the non-crypto group at −$73.60. These are historical results across builds. They do not measure the new engine. Partial exits are combined by position, manual entries and open positions excluded, and commissions, fees and swaps included.

## One selected candidate per symbol

The table shows **mean R per trade after stressing estimated trading costs by 50%**. One R is the modeled initial stop risk. Each candidate was chosen using only early-period returns. Even when all candidates lost money the table shows the least bad one. A positive figure in one period is insufficient. M15 is day trading, H1 is swing. First eligible signal per calendar day, target expressed in R. A dash means no matching bot history. Figures are rounded.

| Symbol | Broker USD / trades | Earlier-period choice | Early R | Later R / n | Interpretation and next experiment |
|---|---:|---|---:|---:|---|
| AUDUSD | −4.38 / 7 | M15 buy 3 | −0.006 | −0.593 / 98 | Reject this buy filter. Compare with two-sided H1 2R as a control. |
| BTCUSD | −20.40 / 52 | H1 buy 2 | +0.071 | −0.352 / 109 | Buy performance reversed. Compare weekday momentum with no trade before considering weekend exposure. |
| ETHUSD | +3.96 / 45 | H1 score ≥0.56, 3 | +0.206 | +0.556 / 76 | Split by side. Higher scores did not improve timing versus same-side candidates. |
| EURUSD | −13.54 / 21 | M15 sell 2.5 | +0.117 | +0.879 / 99 | Strongest paper candidate. Broker shorts still lost $4.71, so compare actual fills and missed signals against replay. |
| GBPUSD | −29.60 / 26 | M15 buy 1.5 | +0.060 | −0.294 / 97 | Avoid promoting this setup. Check stop distance relative to London-session volatility. |
| GER40 | — | M15 buy 2 | +0.033 | −0.178 / 99 | Separate cash-open conditions from midday signals and record execution spreads. |
| NAS100 | −0.15 / 1 | H1 lower cost 3 | +0.310 | −0.244 / 47 | Lower-cost entries alone failed in every later month with trades. Check session and volatility together. |
| NZDUSD | — | M15 sell 2 | −0.027 | +0.708 / 97 | Early stress loss. Check whether common USD direction explains the later gain. |
| SOLUSD | −53.35 / 28 | M15 weekend 3 | −0.024 | +0.249 / 33 | Both broker directions lost. Weekend result is too fragile to deploy. Evaluate wider-spaced, lower-turnover signals on paper. |
| UK100 | — | M15 buy 3 | +0.152 | −0.341 / 96 | Later swap averaged −0.096R. Compare pre-rollover exits against identical entries. |
| US30 | +10.30 / 2 | H1 sell 1.5 | +0.003 | +0.244 / 79 | Early edge near zero. One broker winner explains the gain. Collect more independent dates. |
| USDCAD | −0.07 / 5 | H1 score ≥0.49, 2.5 | +0.285 | +0.270 / 75 | Omitting one month turns mean negative. Compare threshold versus identical unfiltered days. |
| USDCHF | −19.96 / 8 | M15 buy 2.5 | +0.156 | +0.226 / 101 | Broker evidence conflicts. Measure conversion, slippage and correlated USD positions. |
| USDJPY | −15.32 / 12 | H1 buy 3 | +0.300 | +0.225 / 93 | Monthly sensitivity is high. Test Tokyo versus US hours and overnight carry separately. |
| XAGUSD | — | H1 buy 2 | +0.115 | −0.236 / 81 | Reject buy rule. Later estimated cost 0.069R. Compare same-day gold and silver signals under one risk budget. |
| XAUUSD | +92.51 / 27 | H1 sell 3 | +0.231 | +0.298 / 87 | Second paper candidate. Compare 3R with actual dispatch targets. $80.56 came from one trade. |
| WTI | −4.73 / 11 | No comparable replay | — | — | Check contract and rollover costs before collecting evidence. |
| US500 | +3.85 / 2 | No comparable replay | — | — | Removing the largest winner leaves −$0.17. More data required. |
| ETHBTC | — | Separate H1 test below | — | — | No closed bot sample. The cross has high relative execution costs. |

## What survives a closer look

Seven of sixteen training leaders had positive stressed means in both periods. Only EURUSD and ETHUSD also had later 95% weekly bootstrap intervals above zero. These intervals are descriptive and unadjusted for the 688 comparisons. The older, separately defined [976-cell selection study](../SELECTION_RESULTS_2026-12-10.md) had zero passes under its full criteria. The archive has been inspected before, so this is not independent confirmation.

- **EURUSD** gained 0.168R over the average of all same-day, same-side candidates at the same width and style. The descriptive interval was +0.055 to +0.290R. Its lowest later mean after omitting any single month was +0.678R.
- **Gold** gained 0.304R over that same-side comparison. The absolute stressed interval still included zero, from −0.003 to +0.618R. Historical broker shorts gained $100.73, buys lost $8.22.
- **ETHUSD** returned −0.488R on 35 buy signals and +1.447R on 41 sells. The selected entry lagged the same-side average by 0.017R. This is consistent with exposure to a falling market, with little evidence that the score improves timing.
- **Common risk** matters. EURUSD and NZDUSD sells plus USDCHF and USDJPY buys all lean toward USD strength. Treat them as correlated exposures when evaluating a portfolio. Do not add the per-symbol returns as though every trade could execute.

## Crypto broker results

| Symbol | Buys | Sells | Profit factor | Net excluding best trade |
|---|---:|---:|---:|---:|
| BTCUSD | −$36.26 / 30 | +$15.86 / 22 | 0.68 | −$33.12 |
| ETHUSD | −$22.61 / 16 | +$26.57 / 29 | 1.11 | −$7.14 |
| SOLUSD | −$37.97 / 10 | −$15.38 / 18 | 0.47 | −$97.20 |

## Separate crypto test on 36,000 broker H1 bars

Follow or fade the previous 24-hour move at 01:00, 08:00 and 15:00 broker time. Exit six hours later. Use closed data, require contiguous hours and positive spreads, and charge the entry ask on buys or exit ask on sells. The H1 spread is a proxy for the actual fill. No rollover, separate commission, slippage or stop management is modeled. This diagnostic is more optimistic than a fully executable strategy. One basis point is 0.01% of notional, not account equity.

| Pair | Later n per rule | Early momentum net bp | Later gross momentum | Average spread bp | Later momentum net | Later reversal net | Momentum at 1.5× spread |
|---|---:|---:|---:|---:|---:|---:|---:|
| BTCUSD | 391 | −2.60 | +5.31 | 2.16 | +3.15 | −7.47 | +2.07 |
| ETHUSD | 391 | −10.61 | −4.15 | 9.13 | −13.28 | −5.02 | −17.85 |
| SOLUSD | 391 | −40.80 | −3.88 | 48.99 | −52.87 | −45.12 | −77.37 |
| ETHBTC | 386 | −33.41 | −2.93 | 35.63 | −38.56 | −32.68 | −56.37 |

BTC later weekday momentum earned +9.57 bp versus −13.66 bp on weekends. Earlier weekday momentum lost 4.15 bp. The later stressed weekday interval was −5.52 to +25.10 bp. This does not justify enabling a weekday or short-only rule. The project's [earlier BTC/ETH H4 test](../CRYPTO_DIRECTION_RESULT_2026-12-13.md) also failed on later data.

## Method and evidence limits

The archive covers 6 December 2025 through 5 December 2026, with 1,747,976 candidate rows. The earlier window ends before 3 August 2026. Testing begins 10 August after a seven-day gap. The crypto H1 panel runs into 18 December. All comparisons are historical. The archive lacks exit timestamps for enforcing non-overlap across days. One signal per day reduces repeats but cannot reproduce portfolio constraints or broker fills.

Tested four targets per style, 1.5/2/2.5/3R, across H1 and M15. Rules were unrestricted, below-median estimated cost, top-quartile score, buys, sells, and for crypto also weekdays or weekends. Thresholds were set per earlier sample. Select the largest earlier mean after costs with ≥60 dates. Add signed swap to recorded P&L and deduct half the estimated spread and slippage again for stress. Resample calendar weeks 3,000 times. Month counts include partial months. Same-side comparisons are retrospective controls rather than executable signals.

For a forward comparison, freeze the first eligible EURUSD M15 sell at 2.5R and XAUUSD H1 sell at 3R separately. Record hypothetical orders without overriding existing protections. Compare to the current rule at identical timestamps using broker bid/ask, slippage, swap, actual lot steps and available position slots. Track rejected signals as well as trades. Require later positive net returns, stable weekly results, controlled drawdown and an advantage over the matched control after cost stress and multiple-testing correction before considering any change. A single day can reveal operational faults but cannot validate profitability.

## Research references

- [Liu and Tsyvinski, Risks and Returns of Cryptocurrency](https://www.nber.org/papers/w24877) motivates testing time-series momentum. Its market and horizons differ from these CFDs.
- [Hansen, Kim and Kimbrough, Periodicity in Cryptocurrency Volatility and Liquidity](https://arxiv.org/abs/2109.12142) motivates the session and weekend checks.
- [BIS, Currency Momentum Strategies](https://www.bis.org/publications/working-paper-366-currency-momentum-strategies) addresses trading frictions and limits to implementation in FX.
- [Bailey et al., The Probability of Backtest Overfitting](https://www.davidhbailey.com/dhbpapers/backtest-prob.pdf) explains why testing many configurations requires additional validation.
- [MT5 profit calculation](https://www.mql5.com/en/docs/python_metatrader5/mt5ordercalcprofit_py) describes estimating profits in account currency.

Run `python -m tools.research.symbol_edge_review` in the project root with the USD demo connected. This refreshes the aggregate CSVs using the latest 9,000 H1 bars per crypto pair. The narrative above is the December 18 snapshot.
