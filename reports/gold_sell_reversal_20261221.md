# Gold Asia SELL research — 21 December 2026

Read-only study. Run `python -B -m tools.research.gold_sell_reversal` with a connected demo terminal. The terminal returns a rolling window of 99,999 completed bars. The event day is excluded from model comparisons.

A [study of gold and silver futures reversals](https://www.kci.go.kr/kciportal/landing/article.kci?arti_id=ART002169364) motivates testing volatility and reversal conditions. These local rules are separate hypotheses for GOLD.i#.

## Method

Model one buy at 01:05 on M5 or 01:15 on M15 broker time with the incident’s proportional stop and 0.42% capped profit trigger. Only consider a short after a profitable simulated trailing exit before 10:00. Start at the next bar open after the first qualifying closed bar, using at least one hour of history. The four rules use immediate re-entry, a bearish failed high, a close below the prior hour’s low or a bearish close below its mean close. Stop distance equals twice the preceding hour’s mean true range. Target 2R, time limit one or three hours. R is the initial short risk distance.

Use bid to enter and estimated ask to cover. Charge an extra 0.10 price points per round trip. Double short spreads and extra costs in stress tests. Count stop first for ambiguous bars. Split complete sessions chronologically 70/30. Exclude nonpositive spreads and gaps. Results are incremental short returns, excluding long P&L. The tests assume no other competing positions. Bar fills and risk sizing approximate execution.

## Three-hour comparison

| Signal | Earlier R | Later trades | Later R | Later stressed R | Later drawdown R |
|---|---:|---:|---:|---:|---:|
| M5 immediate | 8.05 | 64 | 7.24 | 6.03 | 8.79 |
| M5 failed high | 17.05 | 48 | 1.93 | 0.97 | 6.02 |
| M5 low break | 15.49 | 57 | 13.82 | 12.66 | 8.65 |
| M5 below mean | 2.75 | 63 | 20.97 | 19.75 | 7.18 |
| M15 below mean | −11.52 | 179 | 7.13 | 3.53 | 13.05 |
| M5 below mean with M1 fills | −0.20 | 15 | 15.38 | 15.21 | 2.02 |

M5 covers 361 sessions from July 2025, with testing from 21 July 2026. M15 covers 1,088 from September 2022, with testing from 11 September 2025. M1 fills cover 72 overlapping sessions from September 2026, with testing from 19 November 2026. All end on 18 December. The M1 study overlaps M5 and is not independent confirmation.

On 21 December, M5 with M1 fills simulated a below-mean SELL at 3678.44 and cover at 3658.29 for +1.99R. The actual buy remained open. No broker short occurred.

Keep both M5 below-mean and low-break rules research-only. Comparing 16 variants introduces selection bias. Before deployment, collect a new untouched sample with tick-level spread, execution delay, real long-exit timing and occupancy checks.
