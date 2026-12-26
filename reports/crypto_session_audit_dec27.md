# Crypto session review · 27 December 2026 IST

HM had no recorded engine activity between 23 December 21:10 and 25 December 23:53 UTC. Windows logged unexpected shutdowns. Broker BTC candles were available during the missed 25 December window. The 48-hour momentum condition was present, but other execution checks and fills cannot be reconstructed with certainty. A Windows watchdog cannot operate during a power outage.

## Historical comparison

Run `python -m tools.research.crypto_session_audit` from the project root. See [full results](crypto_session_audit_dec27.csv). Each row is an independent scenario and period. R is the original stop distance. Results below include an extra entry spread and 0.02R per trade beyond modeled bid/ask costs.

|BTCUSD start UTC, unchanged exit|Trades|Jan–Apr R|May–Aug R|Sep–Dec R|
|---|---:|---:|---:|---:|
|12:00|266|−5.93|+5.95|+9.01|
|08:00|353|−2.05|+11.20|−6.03|
|00:00|716|−15.86|−27.21|+0.18|

The sample starts no earlier than 10 January and ends with available complete paths in December 2026. Tested BTCUSD, ETHUSD, SOLUSD and ETHBTC with 48-bar momentum, a 1.5 ATR stop, 2R target, eight-hour horizon and New York rollover exclusion. Crossed three session starts with three filters and three exits. Filters use either no additional check, tick volume at least the prior same-hour median split by weekday/weekend, or that volume check plus six-hour direction. Tested original exits and raising the stop to +0.2R after +0.5R or +0.5R after +1R on completed five-minute bars.

None of the 108 variants had at least 30 trades and positive stressed returns in each block. Keep these exploratory. The blocks share one historical sample. Five-minute candles cannot establish tick sequence, execution quality or availability during outages. Same-bar conflicts assume stop first. Incomplete paths are excluded. Results exclude portfolio constraints and are not broker earnings.

[Bitcoin intraday patterns](https://www.sciencedirect.com/science/article/abs/pii/S1544612319301904) motivated the session comparison. [Backtest overfitting](https://www.davidhbailey.com/dhbpapers/backtest-prob.pdf) is a reason to require independent forward evidence before changing deployment.
