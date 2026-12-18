# HM-AI-V6 demo review

## Finding

The connected USD demo lost **$50.88** on 247 closed positions attributed to magic number 888999 from August 24 through November 25, 2026. These are historical positions spanning earlier builds. Three open positions were excluded. All three had broker-side stops when checked. No evidence yet establishes a positive edge for the revised build.

| Measure | Demo broker history | Archived cost ledger |
|---|---:|---:|
| Automated closed positions | 247 | 1,035 |
| Winners / losers / flat | 71 / 175 / 1 | 289 / 739 / 7 |
| Win rate excluding flat trades | 28.86% | 28.11% |
| Mean win | 4.50 | 4.51 |
| Mean loss magnitude | 2.12 | 2.53 |
| Break-even win rate at observed payoff | 31.99% | 35.97% |
| Profit factor | 0.863 | 0.696 |
| Net P&L in account currency | −50.88 | −568.90 |

Break-even rate equals mean loss magnitude divided by the sum of mean win and mean loss magnitude. Profit factor divides total gains by absolute total losses. The broker calculation groups every deal on a matching position ID, sums profit, swap, commission and fees, excludes open IDs, and checks that entry and exit volume balance. These datasets may overlap. Never add them together.

The first 123 broker positions lost $95.89. The next 124 gained $45.01. Five winners provided 52.2% of gross gains. Gold contributed +$92.51 on 27 trades, SOLUSD −$53.35 on 28, GBPUSD −$29.60 on 26 and BTCUSD −$20.40 on 52. These retrospective rankings do not justify selecting a new universe.

The 166 positions whose final deal was a stop exit netted −$209.78. The 13 ending at take profit made $195.36. The 67 ending with an expert exit lost $36.71. One other position gained $0.25. This classification includes earlier partial exits in each position's net result. It cannot establish what would have happened with wider stops or later exits.

## What went wrong

- The archived ledger shows −563.46 from trading, −5.44 swap and zero separately reported fees or commissions. Spread and slippage can already affect fill prices. Strategy names are missing on 913 rows, limiting attribution. The 777 reconciled rows alone also lost money.
- The frozen selection study found 150 of 976 combinations positive in both windows and 121 at 1.5 times modeled costs. None passed all criteria. None passed the deflated Sharpe check. Selecting a historical winner after this search risks overfitting. See [Bailey et al., The Probability of Backtest Overfitting](https://www.davidhbailey.com/dhbpapers/backtest-prob.pdf).
- The December configuration contained 29 explicit practice exceptions covering combinations identified as losing in prior tests. Logs confirmed their use despite missing validation. They postdate the broker sample and cannot explain those earlier losses. The engine confirmed zero overrides after the change. Prior values are saved in demo_practice_previous.json.
- Data feed timeouts caused partial scans and skipped decisions. Cancelling expired queued scans reduces backlog. A running native MT5 request can still block. The data quality checks remain enabled.
- The current policy targets 1% risk, with separate broker minimum-lot allowances. One logged gold calculation reached 1.4% for a 0.92% target. The existing allowances remain in place. They permit materially higher risk on small balances.

## Corrections and validation

The optimizer uses earlier observations only, with an embargo. The calibrator freezes thresholds on an initial prefix, purges overlapping trade labels, excludes ineligible votes, and fits regime policies on unique closed trades before the final test block. It replays regime-specific exits and thresholds together. New metrics describe the newest holdout. Existing published profiles were left unchanged. See [TimeSeriesSplit](https://scikit-learn.org/stable/modules/generated/sklearn.model_selection.TimeSeriesSplit.html).

Risk calculations use the loss-side tick value where available, following [MT5 symbol properties](https://www.mql5.com/en/docs/constants/environment_state/marketinfoconstants). The entry and evidence gates reject nonfinite inputs. Calibrated profiles with at least ten observations and nonpositive holdout expectancy cannot pass on the strength of training performance. This is a rejection rule. Ten observations cannot demonstrate profitability.

Run `python tools/research/demo_review.py` for the archived data summary. Run `python -m pytest -q tests/test_demo_audit_regressions.py` for targeted checks. The historical allocator study needs four original M5 replay files in the SLEEVE subdirectory of HM_RESEARCH_OUT. Missing evidence cannot produce a pass.

## Remaining evidence needed

The current journal contained only two closed rows during the review. The archived candidate rows cannot reproduce all raw broker bars, fill conditions and competing position decisions for a fresh end-to-end replay. Before considering real funds, freeze the revised build and settings and measure new demo fills on unseen dates. Separate strategy, symbol, style and build. Include missed fills, spread, slippage, swap, commissions, exposure and drawdown. Compare against a frozen baseline on the same dates and stress costs. Keep failed or insufficiently tested combinations out of discretionary overrides.

No background LLM provider was configured. The governor used its heuristic fallback. A model key does not validate trading signals. Configure a supported key such as GEMINI_API_KEY locally and keep it out of chat and source control.

## Verification and activation

The default suite ran during edits and reported 4,823 passed, 9 failed, 34 skipped, 4 deselected and 1 expected failure. Five failures inspected edited source while old code was loaded. The other four concerned historical inputs, the dashboard symbol list, a forward-test fixture and restart timing. The final targeted run included every previous failure and reported **383 passed, 4 skipped, 16 subtests passed**. Three skipped tests need broker manifests and one needs the historical M5 replay files. The entire suite has not been rerun against the final tree.

The settings registry recorded v40 after bounds checks. The running process loaded zero deployment overrides. Python code changes and the full practice-mode setting require a restart. The process remained running to monitor open positions. Once positions are flat, stop the existing instance cleanly before starting one instance with the explicit demo argument. Check that both the terminal and the engine indicate DEMO. The dashboard change removing BTCUSD preceded the review's settings edit and was preserved.
