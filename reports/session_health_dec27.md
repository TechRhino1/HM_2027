# Session checks and cost sensitivity · 27 December 2026 IST

The four observers each had a single running process. The separate Gold Asia and SOLUSD trials had no completed paths. Gold was closed. SOL's most recent completed H4 bar at 18:00 UTC on 26 December had ADX 27.87 and no EMA crossover. The session status command now derives the waiting state from the current quote and entry window, even if a prior quote was stale.

## SOLUSD paper filter review

MT5 broker history, 2024 through 26 December 2026. Recompute the 20/50 EMA cross and ADX with 250 completed H4 bars. For the filtered cases require the sign of close minus EMA200 to match the cross, spread plus five daily carry estimates within 20% of initial risk, and the spread cap shown below. All rules retain the broker spread ceiling. One slot per method, no simultaneous entries. The 2026 H4 screen had 15 baseline signals, seven matching the longer trend, five passing the 10% spread test independently and two passing all checks.

| Rule | 2024 closes / stressed R | 2025 | 2026 through Dec 26 |
|---|---:|---:|---:|
| Baseline | 15 / −0.72 | 14 / −4.73 | 12 / +1.34 |
| Candidate, 10% | 8 / +1.69 | 7 / −7.86 | 2 / −2.24 |
| Sensitivity, 15% | 9 / +0.41 | 8 / −3.59 | 5 / +5.07 |

The replay enters at the next H1 open using bid/ask estimates. Stop distance is the smaller of twice ATR and 6% of entry, plus spread. Target is 4.5R. Resolve same-bar ambiguity stop first. Deduct the current adverse swap estimate of 0.0503 price units per broker date change, another 0.02R and one entry spread for stress. These are indicative historical estimates. Hourly bars may miss intrabar paths and outages, and the historical swap schedule may have differed. Neither change earns consistent yearly profits. Keep the registered 10% filter in paper testing. A 60-close threshold may take years at this rate.

## BTCUSD

The H1 reference gained 0.354R, or 0.337R stressed, on one completed path. There were no completed filtered paths. The separate eight M5 paths returned −1.245R for baseline, −2.540R adaptive and −0.045R for the early 0.2R lock after +0.5R. After one additional cost allowance the respective outcomes were −1.861R, −3.156R and −0.661R. The adaptive exit turned a +1.126R baseline gain into −0.193R on one path. One interrupted path is excluded. No promotion is supported.

## Gold Asia

Three earlier matched shadow sessions summed to +0.364% for the 03:00 exit and −0.990% for 10:00. They predate the new paired trial and do not count toward its 120-pair minimum. No live-session verification of the new gold reader is possible until fresh quotes return.
