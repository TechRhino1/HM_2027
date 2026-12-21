# India options adviser

Open India Lab → Option buying. The integrated desk runs with the local HM markets recorder. An isolated dashboard can run alongside an older engine using the instructions below. No order action exists on this page. Telegram controls and the dashboard change journal records only. A stop notification cannot protect a position at the broker.

## Start and stop

Use Python 3.12 with project requirements. Run `npm run build:india` inside frontend and `python -B -m tools.research.india_preview` at project root for the standalone local viewer on http://127.0.0.1:8512/. It hands off to the integrated worker once the upgraded local HM responds on port 8501. The account and journal endpoints are restricted to loopback. A file lock prevents concurrent recording. Avoid publishing this interface through a tunnel.

The live page shows only verified entries. Research separates live observations from delayed ones. Use My trades to record your own position and exit. Use Performance to review completed simulated trades separately from directional forecasts. Enter capital, risk per trade and daily loss limit before expecting a buy. One lot must fit the remaining risk and premium budgets. Estimates include an assumed brokerage schedule and slippage, not a guarantee of execution or a broker statement.

## Optional connections

### NIFTY 50 and SENSEX quotes

Generate a [read-only Analytics Token](https://upstox.com/developer/api-documentation/analytics-token/) in Upstox Developer Apps. Save it privately as `HM_UPSTOX_TOKEN` in the project root `.env` and restart HM in demo mode. Leave `HM_UPSTOX_ACCOUNT` unset for quotes only. Never commit or paste the token into chat. An Upstox account and access to the relevant exchanges are required.

During the Indian session the first [full quote](https://upstox.com/developer/api-documentation/get-full-market-quote/) request locates both indices. Subsequent batches target a 1.5-second interval, including five nearby strikes on each side and watched contracts. The dated directory supplies expiry, lot size and tick size. Each fresh pair supplies its own depth, cumulative volume and open interest. The model estimates volatility from paired mid-prices and the forward implied by put-call parity. Look for the broker name, bid, ask and IST quote time on each side in **Early signals**. A connected feed alone does not qualify a recommendation.

The fastest horizon requires two-second freshness. Others require at most ten seconds. Missing depth, absent quote timestamps, future times and excessive book skew prevent use. Delayed public references remain visible when broker quotes expire. A BSE publication timestamp can support delayed research only. TradingView charts are for independent visual checks. [BSE derivatives are delayed by default](https://www.tradingview.com/support/solutions/43000777677/).

The default is free exchange snapshots. Configure these environment variables privately for the process you run. The isolated preview reads inherited environment variables. Do not commit any credentials. No subscription or account is created by this project.

| Integration | Market data | Optional personal sync |
| --- | --- | --- |
| Upstox | HM_UPSTOX_TOKEN | HM_UPSTOX_ACCOUNT |
| Dhan | HM_DHAN_TOKEN and HM_DHAN_CLIENT_ID | HM_DHAN_ACCOUNT |
| Groww | HM_GROWW_TOKEN | HM_GROWW_ACCOUNT |

Use a stable local account alias for each ACCOUNT variable. Omit it to disable position and fill reads. Use the minimum possible permissions. Upstox Analytics account reads require an approved static IP. Dhan and Groww subscriptions and access rights depend on your account. The adapters implement market and portfolio reads only. A provider token may have broader permissions than HM uses. Expired credentials need replacement by the account holder.

Automatic mapping uses current dated public instrument catalogues. A local optional override at data/india_lab/broker-instruments.json can supply a date (YYYY-MM-DD) and a provider dictionary keyed by EXCHANGE:UNDERLYING:DD-Mon-YYYY:STRIKE:CE or PE. Each value requires option, spot, lot and tick. Ambiguous or absent mappings cannot qualify. Read the last sync time and investigate incomplete fills manually. Do not sum broker records and journal P&L.

Use a dedicated private Telegram bot. Set HM_INDIA_TELEGRAM_TOKEN and HM_INDIA_TELEGRAM_OWNER (numeric private chat user ID). Enable Telegram in preferences. Use a dedicated bot because this process consumes getUpdates. Existing webhooks or another poller can conflict. Press Entered or Exited then send the requested fill details within three minutes. Skipped only updates the personal journal. The bot never asks for credentials. Browser alerts require site permission and an open page. Background throttling and network outages can delay messages.

## Evidence and recovery

The [December 21 review](../reports/india_options_audit_20261221.md) covers session recovery, the one-lot paper portfolio and the first recorded Upstox sample. Cohorts prefixed `cepe-1` are legacy pooled experiments. The new `cepe-2-NIFTY` and `cepe-2-SENSEX` cohorts train separately. Calibration and model comparison use different, later sessions. Base rates alone cannot qualify an index entry. A fresh market check is required every 90 seconds. The intraday sampling window ends at 15:30 IST and HM stops proposing new trades at 15:20 IST.

Use `python -B -m jarvis.markets.index_decision` to recompute the separate ₹3 lakh paper comparison from recorded trials. It selects at most one one-lot position per observation window and reserves the slot through the horizon. A missing outcome stops allocation for that session. Earlier experiments are retained. No order is submitted.

- `python -B -m tools.research.option_matrix` runs six generated paths per method in temporary storage. It tests all 72 primary and 96 single-lot comparisons. Its results cannot qualify a strategy.
- `python -B -m tools.research.option_replay` reads the local chain archive in receipt order and creates a temporary replay database. Sparse, stale or missing books cannot establish a fill.
- The worker seeds an empty private data/india_lab/options-v1.sqlite journal once. Later observations are separate from replay. Missing executions and unknown target order are excluded from profit. A delayed forecast can be scored using a later exchange timestamp without creating a fill.
- Probabilities may remain blank. Model fitting uses completed earlier observations, later calibration days, a historical-rate baseline, logistic regression and gradient boosting. The volatility filter uses fixed parameters, so its output is a model feature, not a validated probability. Institutional context comes from available publications. Book imbalance is a proxy, not a record of institutional orders.
- The first eligible calibration cohort requires at least 150 scored observations and 20 days. When the archive is insufficient the initial observations become a discovery cohort. Later independent checks require 50 additional observations and 20 sessions. Neither is a promise of qualification. Executable signals must also pass HM’s net return, stressed return, drawdown, probability and session confidence tests. The selector has its own evaluation.
- Keep the journal private. Before migration use SQLite backup or stop the isolated worker and preserve the database with its WAL. Set HM_OPTION_DESK=0 before the next integrated startup to disable this worker. To revert, restore the prior build and keep the separate journal for analysis. The existing MT5 engine does not depend on this journal.

## Known limits

The worker samples REST quotes. It cannot reconstruct unseen intratick movements. The fastest horizon requires a two-second book. Longer horizons require quotes no older than ten seconds. A feed without reliable timestamps or depth cannot establish a buy. A provider connection, sample size and available quote frequency determine coverage. Unmatched broker executions and partial fills need review. Estimated returns exclude bespoke account pricing. Automatic qualification is not a profit guarantee.
