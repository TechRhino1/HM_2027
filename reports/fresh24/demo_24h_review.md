# HM demo hourly monitoring

The baseline excludes positions entered before 18 December 2026 at 10:49:19 UTC. Use broker position IDs to count completed positions once. Report cumulative net realized USD separately from open positions.

## Baseline at 2026-12-18 11:20:28 UTC

MT5 demo verified. Engine PID 3204. No new positions open or closed. Realized net $0.00. Profitability undetermined. The three earlier positions had protective stops and a combined floating gain of $0.54. No post-restart losses to investigate.
## 2026-12-18 14:22:37 UTC

MT5 demo verified. HM logged a clean shutdown at 11:55:34 UTC. No Python engine or port 8501 listener. Automatic approval review blocked the earlier relaunch due to a usage limit. Monitoring gap since baseline. Broker history shows zero new open or completed positions, zero partial fills and $0 realized net for the cohort. No new losses to investigate. Three older positions remain protected with broker stops. Floating USD by symbol was SOLUSD -0.11, GOLD +11.17 and NZDUSD -0.84, totaling +10.22. No profitability verdict yet.

## 2026-12-18 15:21:15 UTC

Demo verified. HM remains offline (terminal64 only). Cohort 888999 since 10:49:19 UTC has zero opens, partial fills or closes, net USD 0.00. Profitability unknown. Older NZDUSD position-1 closed by broker stop 0.53403 at 0.53402 from 0.53562, one entry and exit of 0.012, net -1.92 with zero costs and swap, excluded. Older SOLUSD position-2 (0.18) -1.46 and GOLD position-3 (0.01) +16.64 remain protected, floating +15.18 combined with zero booked. No cohort losses.

## 2026-12-18 16:20:43 UTC

MT5 demo verified. HM remains offline, terminal64 only. Magic 888999 since 10:49:19 UTC has no new opens, partial fills or closes, USD 0.00 realized net. Profitability undetermined. Older SOLUSD position-2 -2.56 and GOLD position-3 +5.94 remain protected, combined floating +3.38 and zero booked. Prior NZDUSD closure excluded. No new losses.

## 2026-12-18 17:05:33 UTC

User-requested demo restart at 17:04:56 UTC, PID 13064. Verified MT5 demo before and after. Dashboard HTTP 200, decisions resumed. No cohort activity before restart, zero new positions or partials, realized USD 0.00. Older protected SOLUSD -3.64 and GOLD +3.39 combined -0.25 floating. Prior NZDUSD broker stop matches journal initial stop 0.53403, exit one point lower. Keep prior baseline and separate restart time.

## 2026-12-18 17:13:51 UTC - manual gate audit

MT5 demo, magic 888999. USDJPY position-4 opened 17:05:46 UTC via FT_UJST before rollback, 0.025 at 161.697, protected, floating -0.43. No new closures or partials, net USD 0.00. Older GOLD position-3 closed at protected stop +3.49 net. Older SOLUSD -3.38 floating. Empty NO_REPLAY v4 replaced via governed rollback to verified v3. See demo_gate_audit_20261218.md. 53 tests passed.

## 2026-12-18 17:45:17 UTC

MT5 demo verified. HM PID 13064, dashboard HTTP 200 and decisions updated 17:45:23 UTC. Magic 888999 since 10:49:19 UTC has zero closes, wins or losses, USD 0.00 net. Protected USDJPY position-4 (0.025) floating -0.51, one entry, nothing booked and no partial fills. Older SOLUSD position-2 short 0.18 from 55.04 exited in full at broker stop 57.54, -4.50 net with zero commission, fee and swap. All three older positions now closed, combined -2.93 including GOLD +3.49 and NZDUSD -1.92, excluded. No cohort losses to investigate. Profitability undetermined.
