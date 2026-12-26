# Gold and Bitcoin review · 26 December 2026

## Reconciliation

The demo performance API returned +$23.87 for XAUUSD and +$1.08 for BTCUSD over the full journal. The automated cohort opened since 19 December 06:12 UTC is +$17.63 in gold (momentum +$27.46, Asia −$9.83) and +$1.08 in BTC. An earlier scanner trade (+$3.49) and manual gold trade (+$2.75) explain the $6.24 difference. Neither symbol had an open broker position when checked. The red watchlist badge denotes a directional bias. Historical scanner R, simulated probes and MT5 dollars have different meanings.

On 23 December the gold sell at 3577.82 followed a single hourly downswing of 1.26 times risk. Its best executable move was +0.55R, then the three-hour exit at 3591.05 realized −$13.23. BTC bought at 47254.25 after the long lookback was positive but 12-hour movement was negative and hourly tick volume was 57% of the preceding 20-bar median. It reached only +0.18R and stopped at 46346.75 for −$9.08. Those observations suggest testable hypotheses, not proven causes.

On 22 December gold ticket 2416155555 met the time limit at 11:00 UTC. The log shows 292 close failures during the disconnect. It eventually closed around 11:50 UTC for +$6.39. The updated gold and bitcoin pollers check the connection first and re-read the broker positions on reconnect. They cannot guarantee a timed fill during a network outage. Broker stops remain essential.

The independent BTC short probe opened 26 December 09:50:03 UTC at 48872.65. Windows denied replacement of the observer snapshot. The interrupted path was retained as incomplete. A separate read-only broker tick check showed the ask crossed +1R at 10:06:33 and the initial −1R at 10:32:16. No hypothetical result was credited.

## Scanner attribution

The later archived scanner sample lost 56.15R in gold, including −52.85R from scalping. BTC lost 40.10R, including −25.87R in day-trading trend pullbacks. These are summed retrospective opportunities across styles, not realized portfolio losses. They are distinct from the two dedicated H1 momentum strategies. No scanner gates were loosened.

## Dedicated H1 research

Run `python -B -m tools.research.metal_btc_check` from the repository root. [Results for every period](gold_btc_momentum_dec26.csv). This is an isolated comparison of H1 momentum signals, not an exact recreation of all HM risk gates or current trailing logic. The local 2026 M5 coverage begins in January and ends December 18 for gold and December 20 for BTC. All 5,653 gold and 8,326 BTC overlapping H1 and M5 opens matched. Only continuous available M5 trade windows are included. Excluding outages may understate risk.

The simulation uses the existing entry sessions, 12-hour gold and 48-hour BTC lookbacks, 1.5 times 20-hour ATR risk, 2R target, and three/eight hour horizons. Long entries pay estimated ask and shorts exit at estimated ask. Each variant permits one position per symbol. A 0.02R execution reserve and an additional entry spread for stress are assumptions. M5 spreads and exact stop fills are approximations. Stops take priority on ambiguous bars, adverse opening gaps are charged, and changed locks begin after a completed bar.

- Reference uses the above bracket and time exit. Volume requires at least 80% of the previous 20 hourly bars’ median tick volume. Extension rejects directional one-hour moves of 1R or more. Both combines those filters. Confirm6 requires six-hour directional agreement.
- Original keeps the initial bracket. Half attempts to lock 0.2R after 0.5R. One attempts to lock 0.5R after 1R.
- Gold confirm6 with the one lock returned +3.46R, +7.00R and +3.12R after stress. The latest drawdown was 17.31R. The December 23 gold sell would still have passed six-hour agreement and never reached 1R. This rule would not have saved that particular loss.
- BTC both with the one lock returned −0.67R, +5.45R and +7.29R. No BTC variant remained positive under stress in every window.
- These comparisons used previously examined periods and multiple hypotheses. They are research only. New matching observations and independent tick-level validation are needed before any promotion. No new orders, risk changes or stop changes were made by the study.

Research context: [Cryptocurrency momentum and reversal](https://www.sciencedirect.com/science/article/pii/S1062940822000833), [macroeconomic news and metals](https://www.sciencedirect.com/science/article/abs/pii/S0378426611001968), [Windows sharing semantics](https://learn.microsoft.com/windows/win32/api/fileapi/nf-fileapi-createfilea). No news event was attributed to a specific fill.
