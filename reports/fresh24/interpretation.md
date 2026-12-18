
## Why the main scanner waits

The active historical probability table predates this experiment. It uses a pooled rate by symbol, trading style and target, independent of the particular breakout, pullback or strength score. Its binary-equivalent rate translates gross payoff to a bracket probability. Costs then raise the required probability. At each of the 512 exact measured targets the stored rate misses the zero-cost break-even probability plus the default 0.03 margin. The best headroom above break-even was only 0.0173. Eight instruments have no measured rates. See gate_ceiling.csv. Nearby actual targets can have different thresholds. This diagnostic does not prove every conceivable setup fails.

The main scanner also requires deployment evidence and passes through session, direction, exposure and risk checks. The previously restored evidence permitted only USDCAD swing, whose dynamic selection prior was negative. Weakening these checks to force entries would not create an edge. The new journal fields probability_block, zero_cost_required and probability_shortfall separate a low base rate from a rejection caused by costs. Deployment eligibility has not been changed.

## Gold and crypto

Gold H1 was the only distinct candidate with positive protected double-spread means in both samples after removing the best week from each. The extra M5 execution check used New York rollover and weekend entry and exit cutoffs, retained the same signal schedule and excluded six missing M5 windows and one blocked entry. Exit deadlines were shortened for 67 of 123 later signals. Average result with doubled spreads was +0.059R early (101 trades) and +0.147R later (123 trades), or +0.009R and +0.106R after removing each period's best week. Of 27 later entry weeks 16 were positive. A descriptive 95% interval obtained by resampling entry weeks with replacement 10,000 times (Python random seed 1812) was -0.054R to +0.362R later. This includes zero and does not correct for strategy selection. Slippage, gaps, the broker's historical bar spread and overnight charges can change outcomes.

BTCUSD H1 breakout lost its advantage under doubled spreads with a protective stop. BTCUSD H4 pullback deteriorated between samples. ETHUSD, ETHBTC and SOLUSD had no qualifying variant across both periods. Crypto remains subject to the engine's enforced rollover rule even though it trades on weekends. No new crypto rule was deployed.

## Prospective check

The demo paper lab now includes gold_h1_breakout_20. After the next demo restart it observes closed H1 bars from MT5, tests a close beyond the prior 20 highs or lows, enters on the following bar, and scores 1.5 times 20-bar mean true range risk against a 2R target. The journal waits for the 12-bar horizon and the following exit open to be known. It uses bar spread, drops incomplete quotes and does not send orders. It tests the H1 variant, without the separate M5 rollover simulation. Treat these results separately from broker P&L. Before promotion, require new prospective evidence, an execution-matched replay including actual costs and all HM gates, and the existing governed approval checks. No probability margin, risk cap or account setting was changed.

## Research basis and reproduction

- [MetaTrader 5 history documentation](https://www.mql5.com/en/docs/python_metatrader5/mt5copyratesrange_py) describes spread fields and chart history limits. The local broker manifests document actual coverage.
- [Bailey et al., The Probability of Backtest Overfitting](https://www.davidhbailey.com/dhbpapers/backtest-prob.pdf) motivates reporting all variants and withholding deployment after selecting a historical winner.
- [Hudson and Urquhart, Technical trading and cryptocurrencies](https://link.springer.com/article/10.1007/s10479-019-03357-1) found different outcomes across cryptocurrencies and loss of Bitcoin predictability outside their estimation sample. That supports separately testing each asset.
- [Moskowitz, Ooi and Pedersen, Time series momentum](https://doi.org/10.1016/j.jfineco.2011.11.003) studies longer horizons. Those results do not establish intraday profitability here.

Run from the project root against the same cached snapshot. Preserve the existing results before using newer bars.

```powershell
python -m tools.research.fresh24
python -m tools.research.fresh24_brackets
python -m tools.research.fresh24_gold
python tools/backtests/run_mode_backtest.py --workers 1 --days 365 --styles H4_SWING --start 2026-06-17 --end 2026-12-17 --out reports/fresh24_after
python -m tools.research.fresh24_report
```
