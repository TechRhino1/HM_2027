# India options desk review · 21 December 2026

## Decision

Continue paper testing. No model has earned a live recommendation based on today's results. Keep orders manual. Personal limits are ₹30,000 capital, ₹150 risk per idea and ₹300 daily. Paper limits are ₹3 lakh, ₹1,500 and ₹3,000 respectively. A simulated fill does not authorize a personal trade.

## What was checked

| Plan area | Findings and remaining evidence |
|---|---|
| CE and PE for both indices | Upstox data reached the journal for both sides of NIFTY and SENSEX during the session. BSE publication-only data stays in delayed research. The revised recorder needs another open-session check. |
| Entry styles and exits | Six horizons × two styles × two sides × three exits give 72 primary cases. Four single-lot alternatives give another 96. Six controlled paths per case produced 672 closes, 168 gaps and 168 missed entries. These exercises do not measure returns. |
| Direction and user controls | Only a confirmed index candidate can be actionable. Current conflicting directions suppress the recommendation. Journal controls and Telegram cannot place orders. Telegram delivery and personal broker reconciliation have not been verified end to end. |
| Personal vs paper | The separate portfolio replays recorded original 15-minute adaptive signals chronologically, one lot at a time. The larger experiment matrix can contain overlapping and opposing paper trials. Do not sum the matrix as portfolio P&L. |
| Charts | Both indices have spot and paired premium charts with eight intervals. These are sampled books. Premium bars use the midpoint. They cannot prove an execution price. |
| Market intelligence | Implied volatility, spread, imbalance, trend, activity, volatility regime and contextual inputs are model features. Book depth does not identify institutional orders. Dedicated index books do not provide a full institutional or news feed. Coverage of all eligible contracts and event feeds has not been certified. |
| Qualification | New cohorts separate NIFTY and SENSEX. Train, calibration and model selection periods use distinct dates. An index candidate also needs a learned directional model above both its base rate and 50%, plus the existing profitability, evidence, execution and budget gates. Prior pooled results remain historical. A later independent forward sample is required. |

## Incident and repair

The broad scanner's last status was 14:27:36 IST. A second SQLite lock during error handling terminated its thread. The index reader continued to trust a persistent open flag. SQLite quick check passed. GET requests now use a read-only snapshot, status writes handle contention, expensive metrics run before taking the write lock and session permission expires in 90 seconds. HM stops new ideas at 15:20 IST and limits its sampling window to 09:15–15:30 IST. These are conservative application cutoffs. Charts exclude out-of-window samples. The journal retains them for audit.

## Evidence before changes

Original Upstox index trials, 15-minute adaptive exits, completed outcomes only. These are correlated experiments from one session, including multiple signals on the same underlying. R is initial planned risk.

| Style | Closed | Profitable | Correct direction | Mean R |
|---|---:|---:|---:|---:|
| Confirmed | 75 | 26 | 27 | −0.33 |
| Aggressive | 96 | 34 | 41 | −0.24 |

An additional 288 trials in this slice had data gaps and 12 missed entry. Missing outcomes can bias averages. Only 15 completed trials had any profit probability, including baseline estimates. The observed results cannot demonstrate a calibrated edge. The separate budgeted simulation recorded one verified close at +₹207.05 and one unresolved gap.

## Next-session checks

Check the recorder heartbeat, session status, quote source and age, chart timestamps, direction conflicts and failed writes. Flag late fills and exits. Track model scores against base rates and report gaps alongside returns. Keep older pooled experiments separate from the new index-specific cohorts. No prediction accuracy or profitability claim should be made until enough independent sessions have accumulated.
