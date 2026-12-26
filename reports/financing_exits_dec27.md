# Financing and exit research · 27 December 2026 IST

The new observer uses demo quotes only. Its journal is separate from session eligibility, the 10% and 15% comparison, and the earlier M5 samples. No new rule can place an order. Run `python -B -m tools.research.exit_trials_dec27 --status`. A closed market or a missing quote cannot create a simulated fill. R denotes initial stop risk.

## SOLUSD

The four primary arms cross a 10% or 15% initial spread ceiling with one or five projected financing days. Each requires spread plus projected costs within 20% of risk. Position sizing is normalized to R. All arms deduct modeled adverse financing for every broker midnight actually crossed, even when the entry screen projects only one day. The original 4.5R target and stop remain fixed. Two secondary arms use 15%, one day, a 120-hour maximum hold and targets of 3R or 4.5R. Each arm has one independent position slot. A gap over 60 seconds on an open path resets comparison eligibility for that symbol.

[Historical comparison of 36 combinations](sol_financing_dec27.csv). Broker H4 EMA20/50 crossover, ADX at least 20 and agreement with EMA200 over 250 completed bars. Use the next H1 open, add the recorded spread to buy entries and short exits, stop first on ambiguous bars. Stop width is the smaller of 2 ATR and 6% of entry plus spread. Add 0.02R cost and stress by one more entry spread. Swap is estimated from the current broker point charge, 0.0503 price units per night. Historical rates, fills and gaps may differ. The 99999 code means no scheduled time exit. The sample spans 2022 through 26 December 2026, grouped by entry year.

| Projection / spread / target / hold | Closes | Net R | Stressed R | Stressed drawdown R |
|---|---:|---:|---:|---:|
| 5 days / 10% / 4.5R / unlimited | 25 | −11.47 | −13.32 | 16.56 |
| 1 day / 10% / 4.5R / unlimited | 36 | +1.69 | −1.03 | 12.62 |
| 5 days / 15% / 4.5R / unlimited | 30 | −0.61 | −3.03 | 12.21 |
| 1 day / 15% / 4.5R / unlimited | 46 | +16.54 | +12.68 | 10.53 |
| 1 day / 15% / 3R / 120h | 51 | +18.72 | +14.44 | 4.50 |
| 1 day / 15% / 4.5R / 120h | 51 | +21.52 | +17.24 | 4.50 |

Only the last two were positive in every year. The 3R version made just +0.10R stressed in 2025, the 4.5R version just +0.29R in 2026. Both were selected using these same years. Small changes in costs could erase those margins. Keep forward results independent.

## Gold Asia

At entry compare H1 ATR20 with the median of the prior 120 ATR readings. At or above the median choose 03:00 broker time, otherwise 10:00. Freeze the choice for that position. All three arms share an initial stop and executable quote. Wait for the 10:00 control to resolve before counting the pair.

246 complete 2026 M5 sessions through 18 December, 01:00 ask entry, bid exit, fixed stop, 0.02R and another spread charged. With 0.42% stops, the volatility rule earned +16.44R stressed against +18.31R early and +28.07R normal. With 0.90% stops it earned +6.10R against +4.97R early and +0.09R normal. Both volatility runs lost in quarters two through four. These diagnostic widths do not replicate the exact account-based demo stop or trailing.

## BTCUSD

One earlier M5 long returned +1.126R on baseline and −0.193R on both invalidation and adaptive exits. The stored totals implicate invalidation, but did not record the exact trigger. The old rule could exit on one close below recent support with negative momentum, or on a stalled losing trade. It could also exit when a proposed profit stop was already above the current executable return.

The paper challenger requires a second close still below the breached level, underwater and with negative momentum. It ignores unreachable new profit floors and preserves existing stops. The original remains a matched control. Record exit bars and next-quote decisions. The separate eight-hour H1 strategy is unchanged.

On 4,822 archival BTC five-minute probes using next-bar entries, a maximum 12 bars, double cost allowance and rollover exclusion, the confirmed rule returned −1,288.72R, versus −1,336.82R adaptive and −1,314.55R baseline. It improved 745 paths and worsened 922. The aggregate comparison uses fixed risk units across repeated signals, not a funded equity curve. All three lost heavily. The first live interval uses observed quotes whereas historical bars are proxies.

## ETCUSD and SOLUSD intraday

[Annual results](crypto_intraday_dec27.csv) from [the replay](../tools/research/crypto_intraday_review.py) use 45,000 H1 bars per instrument. Compare 12-hour momentum and reversal after a failed 12-bar breakout, with and without EMA100 and volume confirmation. Trades end within six hours before broker midnight. Require spread within 15% of initial risk and continuous bars. Missing years have no qualifying paths. ETCUSD is Ethereum Classic and is distinct from ETHUSD.

The least negative stressed method was trend and volume confirmed reversal for both assets. ETCUSD lost 11.26R on 158 trades and SOLUSD lost 17.98R on 72. No ETCUSD strategy was enabled. The [intraday cryptocurrency literature](https://www.sciencedirect.com/science/article/abs/pii/S1062940822000833) motivated comparing continuation and reversal. The [MetaTrader constants reference](https://www.mql5.com/en/docs/constant_indices) describes the point-based swap convention. [Selection bias](https://www.davidhbailey.com/dhbpapers/backtest-prob.pdf) limits what can be inferred from the best historical result.
