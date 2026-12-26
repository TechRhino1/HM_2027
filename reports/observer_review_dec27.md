# Paper performance review · 27 December 2026 IST

## Forward results through 02:41 IST

Two samples 13 seconds apart showed one process per reader with snapshot ages under five seconds. The Gold Asia observer has not received an open-session quote since launch. The paired SOLUSD experiment had zero crossovers and zero interrupted paths. The separate session trial and the paired comparison have no closed trades. The BTC H1 control earned +0.354R (+0.337R stressed) on one path. The H1 candidate has no closed trades.

Eight completed BTC M5 paths returned −1.245R for baseline, −2.540R adaptive and −0.045R for the early lock. Stressed totals were −1.861R, −3.156R and −0.661R respectively. One interrupted path is excluded. The early lock's entire 1.20R advantage came from a single trade. The adaptive method turned a +1.126R baseline winner into a −0.193R loss. Keep the comparisons separate.

## SOLUSD spread and financing sensitivity

Historical broker H4 crossover signals from 2022 through 26 December 2026, 250 completed bars per evaluation, EMA200 confirmation, next hourly open plus recorded entry spread for buys, ask-side exits for shorts. The spread limit is a fraction of initial risk. Both rules include the 20% combined entry spread and five-day financing ceiling. Each method holds one simulated trade at a time with the original stop and 4.5R target. Stop first on ambiguous hourly bars. Charge 0.02R plus estimated financing for each broker date change. Stress adds one more entry spread. R is initial risk.

| Spread limit | Closes | Net R | Stressed R | Stressed R excluding best | Stressed drawdown R |
|---|---:|---:|---:|---:|---:|
| 10% | 25 | −11.469 | −13.324 | −17.699 | 16.556 |
| 15% | 30 | −0.607 | −3.029 | −7.405 | 12.211 |

The five additional trades at 15% included three winners. The wider limit displaced no 10% entries. In 2024–2026 alone, the 15% trial earned +1.887R stressed, falling to −2.489R without its largest win.

Holding the spread limit at 15%, varying the projected financing horizon over 0, 1, 2, 3 and 5 days produced +12.684R, +12.684R, −0.372R, −2.366R and −3.029R stressed. Each replay still deducted modeled carry over the full holding period. The one-day result depended on +14.42R in 2023. Excluding that year reverses the gain. For all five projection horizons the 2024–2026 results were identical. The current 0.0503 price-unit daily swap estimate may misrepresent earlier market conditions. No filter change is justified.

## Gold Asia timing sensitivity

246 complete weekday sessions from the 2026 local M5 archive through 18 December. Simulate a 01:00 broker-clock ask entry with a fixed stop, bid exit at 03:00 or 10:00 and adverse stop gaps. Stress includes 0.02R and an additional spread. The two stop widths are diagnostic scenarios. The demo engine sizes its stop separately and can apply a trailing lock.

| Stop width | 03:00 stressed R | 10:00 stressed R | 03:00 drawdown R | 10:00 drawdown R |
|---|---:|---:|---:|---:|
| 0.42% | +18.313 | +28.071 | 12.820 | 26.527 |
| 0.90% | +4.973 | +0.090 | 7.643 | 23.692 |

The earlier exit reduced drawdown in both scenarios. Which exit earned more depended on stop width. Both exits lost in the fourth-quarter sample at each width. The three earlier shadow pairs and historical replays do not count toward the 120-pair forward requirement.

These comparisons use already studied periods. They are sensitivity checks, not independent validation. See [Bailey et al. on backtest overfitting](https://www.davidhbailey.com/dhbpapers/backtest-prob.pdf). Keep the registered paper rules frozen and review new after-cost outcomes separately.
