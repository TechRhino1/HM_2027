# Indian options and forecast audit | 19 December 2026

## Decision

Keep Indian F&O in paper evaluation. The saved 18 November registry contains 20 Indian direction models and zero published forecasts. The local paper ledger had 21 open records and zero closed records at inspection. A paper recommendation is a scenario, not an execution. MT5 demo results belong to another system of record.

## What the evidence shows

For NIFTY, 2,151 out-of-sample test days produced a 55.79% direction hit rate. The underlying rose on 56.21% of those days. The model Brier score of 0.25802 was worse than the expanding baseline of 0.24854. Lower is better. The five-day labels overlap, so the number of test days overstates the independent sample size. See [the registry](../config/markets_models.json). This is existing evidence, not fresh model training.

The dashboard now separates underlying direction from expiry profit probability and shows the baseline, hit rate and validation date. An unpublished model supplies zero drift. The option scenario can still use forecast volatility. Probabilities depend on lognormal assumptions and do not describe path-dependent exits.

## Corrections and limitations

- Reject requests that return a different expiry, expired contracts, unknown lot sizes and unreliable provenance before volatility and institutional calls. The Greeks time floor is not proof that a contract is tradable.
- Reject one-sided, nonpositive, nonfinite or crossed quotes for strategy legs. Round expected value after multiplying by the lot size. The estimate uses entry spread and excludes taxes, brokerage, impact and exit slippage.
- One chain analysis per symbol and expiry per scoring pass prevents inconsistent snapshots between paper ideas. Conditional database updates prevent duplicate closes. Existing paper marks still use midpoint or last price and may overstate achievable returns.
- NSE book quantities provide an inferred lot size. A common divisor can overstate the lot. Reconcile against the dated contract file before relying on rupee values. Verify special sessions separately. The adviser uses the regular 15:30 IST expiry cutoff.
- Paper expiry payoffs use underlying close proxies. Physical delivery and funding for stock options remain outside this model. The paper ledger cannot substantiate executable after-tax returns.
- Vectorized rolling features matched the previous implementation on 2,500 seeded synthetic bars. A local timing sample took 3.025 s versus 0.0053 s for features alone. The walk-forward output also matched on a 650-bar subset. This tests equivalence, not forecast improvement.

## Next accuracy experiment

1. Record timestamped forecasts, chain provenance, expiry, lot source, executable bid/ask and cost assumptions at decision time. Preserve abstentions. Reconcile with licensed historical quotes and official contract data.
2. Evaluate the five-day underlying outcome separately from expiry payoff and actual stop/target outcomes. Compare expanding base rates, existing logistic regression and a regularized challenger on identical chronological splits. Fit calibration only inside earlier training windows. Purge overlapping labels and report block uncertainty across expiries.
3. Require improvement on untouched dates after costs. Report reliability by probability band, Brier score, coverage, drawdown and after-cost expectancy. Keep the existing publication gate and audit any challenger against the baseline before use. Use language models to explain evidence and missing data without assigning probabilities.

## Research sources

- [NSE contract specifications](https://betanseapi.nseindia.com/static/products-services/equity-derivatives-contract-specifications) covers expiry conventions. Use listed contracts and holiday adjustments.
- [NSE individual securities](https://betanseapi.nseindia.com/static/products-services/equity-derivatives-individual-securities) describes physical settlement and the dated contract file.
- [NSE option chain](https://www.nseindia.com/option-chain) describes reference IV and quote conventions.
- [SEBI derivatives study](https://www.sebi.gov.in/sebi_data/attachdocs/jul-2025/1751900271726.pdf) provides retail participation and loss context.
- [Scikit-learn probability calibration](https://scikit-learn.org/stable/modules/calibration) explains why calibration curves complement Brier scores.
