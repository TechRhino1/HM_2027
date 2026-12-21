# NIFTY 50 and SENSEX paper review · 21 December 2026

## Decision

Keep the manual buy gates unchanged. No new strategy qualified. The ₹300,000 one-lot simulation closed one winner for ₹207.05 and halted further allocations after one unresolved outcome. Ten batches had conflicting directions. Unknown exposure prevents treating ₹207.05 as the session result. Personal sizing remains separate.

## Replay of the 15-minute original adaptive trials

The 471 research rows overlap. They are independent experiments on correlated prices and cannot be added to a portfolio. Twelve missed their entry. The 171 with complete paths yielded the following results.

| Index | Side | Wins | Correct direction at 15m | Reached TP1 | Protective stops | Gross ₹ after simulated fills | Net ₹ |
|---|---|---:|---:|---:|---:|---:|---:|
| NIFTY | CE | 14/43 | 16 | 8 | 18 | −5,644.87 | −8,239.62 |
| NIFTY | PE | 19/46 | 17 | 12 | 32 | −10,383.98 | −13,025.82 |
| SENSEX | CE | 16/43 | 20 | 5 | 5 | −2,089.49 | −5,072.92 |
| SENSEX | PE | 11/39 | 15 | 3 | 10 | −12,226.53 | −14,776.98 |

Only 68/171 forecasts had the correct sign. Only 28 touched TP1. The adaptive protection that follows TP1 could rarely engage. NIFTY puts often stopped out, while 29 of 39 SENSEX puts exited on time. Changing the trailing rule alone cannot address the entry failures. Confirmed entries won 26/75 versus 34/96 aggressive. Charges added ₹10,770.47 to losses across the complete experiments. The observed paths may be biased because most filled experiments have incomplete evidence.

## Gap investigation

Run `python -m tools.research.index_gap_audit` with the private journal and research folder present. The reconciliation CSV retains all 288 identifiers. Replaying accepted quotes from signal time reproduced 20 uninterrupted executions through exit (aggregate −₹6,269.90), with incomplete later forecast paths. Another 249 had a break before exit and 19 had no recorded exit. Keep all 288 outside training. Candles cannot establish past bid, ask, depth or the sequence of stop and target events.

The original queue could discard snapshots when the writer fell behind. Paired validation could also suppress an independently valid held leg. The archive does not establish how many interruptions came from each cause or from the provider. The replacement buffer holds 80 batches, writes observations with receipt times and advances each trial in order. Only current paired snapshots can generate new proposals. Unpaired watched legs can update exits. An interruption after an exit preserves its recorded reason and execution status. Buffer overflow, unavailable quotes and prolonged database contention can still cause gaps. Check the next session before claiming a lower gap rate.

## Historical comparison

[Full matrix](index_options_matrix_20261221.md) · [Upstox historical candles](https://upstox.com/developer/api-documentation/v3/get-historical-candle-data/)

Run `python -m tools.research.index_monthly_study` and repeat with `--weekly` using the private candle cache. 68 contracts in two fixed expiry pairs, 19 index sessions, 23 November to 9 December for development and 10–18 December for comparison. Fixed expiries change time to maturity across sessions. Nominal session counts exceed usable coverage. Nearer SENSEX contracts passed the liquidity screen on just five days, all in the later period.

Each day uses the nearest strike at the 09:59 close. Every five minutes from 10:00 to 15:10, compare five-minute drift, range breakout, failed breakout, trend pullback and stretched-price reversal. Each runs with and without premium and volume confirmation. Test 12% fixed, volatility-scaled and volatility-scaled trailing stops with 1.5 times initial risk targets. Use completed inputs, next minute open, one lot, 15-minute reservation, NIFTY first on ties, ₹1,500 planned risk and ₹3,000 daily gross loss budget. Stops take precedence on ambiguous bars and gaps can exceed planned risk. Apply project charges and 0.25% slippage per leg, then rerun at 0.50%. Missing execution bars stop the day. Stress runs reapply sizing, so trade counts can differ. Historical OHLC cannot prove executable fills.

53 of 60 comparisons lost money on known later outcomes, four had no completed trades and three were positive. The largest positive result, ₹1,264 on three monthly confirmed pullbacks with volatility stops, had one unknown, lost ₹287 in development and failed to replicate on nearer expiries. Selecting it after examining all 60 creates [backtest overfitting risk](https://www.davidhbailey.com/dhbpapers/overfit-tools-at.pdf). Require new forward evidence.

### Separate index diagnostic

Each index independently received a paper slot for this diagnostic only. Nearer expiry five-minute drift with trailing stop, later period only.

| Index | Calls | Puts | Unresolved |
|---|---:|---:|---:|
| NIFTY | 9/18 wins, −₹2,629 | 4/24 wins, −₹10,199 | 0 |
| SENSEX | 7/9 wins, +₹5,145 | 4/16 wins, −₹5,114 | 4 |

The positive SENSEX call subset is exploratory. The four unresolved paths and absence of training coverage prevent qualification. Neither these separate allocations nor the 60 historical scenarios change the running paper account.
