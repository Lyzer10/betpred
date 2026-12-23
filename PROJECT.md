# BetPredz project handbook (read this first)

**Every AI agent (Claude Code, Codex or any other) must read this whole file before doing
anything in this repository, and must update it in the same commit as any change it makes**
(sections 5, 6, 7 and the change log at the end). If this file and the code disagree, stop and
fix the disagreement first.

Last updated: 2026-12-07 (Africa/Dar_es_Salaam), by Claude.

---

## 1. The owner's rules (non-negotiable)

1. **Accuracy first.** The goal is the most accurate probabilities and slips possible.
2. **Consistency.** Same method, same checks, every league, every day.
3. **Decisions are supported by data, never by feelings.** A change (new factor, new model, new
   setting) goes live only if it beats the current method on data it was never tuned on
   (champion vs challenger). Report the evidence with uncertainty (CIs, z-scores, sample sizes).
4. **No mistakes.** Verify before claiming. Run the tests, look at real outputs, check
   screenshots, reproduce CI failures. Never fake a passing check (e.g. averaging a failing value
   until it passes). If a check fails, say so and fix the cause.
5. **Be honest about uncertainty.** Profitability is NOT yet proven (see section 6). Never promise
   wins. A Safe slip at odds 2.5 wins roughly 40% of the time; that is maths, not a model flaw.
6. **Don't change the live strategy for an idea that isn't proven.** Test it, report it, and leave
   it out if it doesn't beat the current method (the owner explicitly asked this).
7. **Respect data sources.** Only use sources whose robots.txt/terms allow it. Never bypass bot
   protection (SportyBet, Sofascore, PredictZ and scores24 feeds are off-limits; Betpawa's
   public API is allowed by its robots.txt).
8. **Keep this file current** (top of this file).

## 2. Who does what

- **Owner** (Tanzania, bets in TSh on Betpawa and SportyBet): decides goals and priorities.
- **Claude Code**: lead data analyst and engineer. Does the hard work: modelling, statistics,
  evaluation, anything that can change predictions. Reviews and merges Codex's work.
- **Codex**: simple, well-specified tasks from prompts written by Claude (e.g. badges, docs).
  Works on a separate branch, never pushes to `main`; Claude reviews before merging.

## 3. What the owner wants (product requirements)

- **Accumulators only** (no singles). Tiers by total odds: **Safe 2.5-3.5 (2-4 legs)**,
  **Medium 3.5-8 (3-6 legs)**, **Big 8-12 (4-8 legs)**. One leg per match.
- **Live slip markets, in priority order: over goals, double chance, 1Up** (team goes 1 goal ahead
  at any point), then **team to win**. Under goals and BTTS remain in the model and match-page
  probability lists but are not live slip legs or headline best picks; first scorer and draw also
  remain model outputs rather than slip legs.
- Each day (Tanzania time, EAT) has its own slips, built from **all live leagues together**,
  choosing the most likely combination in each tier's odds range.
- **Betpawa** for Safe/Medium, **SportyBet** (Flexi: win if at least k of n legs win) for Big.
- **Money management in TSh**: balances per bookmaker, "I placed this bet", deposits/withdrawals
  separate from profit, automatic settlement, stake recommendation.
- Calendar strip of days (from 24 Oct 2026 onwards) to look back at any day.
- "Why this bet" explanation when tapping a pick. Real club badges. Light/dark switch.
  BETPREDZ branding with the owner's logo. **No app lock / PIN** (owner removed it).
- Future: Champions League (needs a free results source), more leagues.

## 4. How the system works

### Data (all free)
| Source | What | Notes |
|---|---|---|
| football-data.co.uk | results, shots, corners, odds (opening/closing/average), upcoming `fixtures.csv` | per league: E0, SP1, I1, D1, F1 |
| Understat (understatapi) | xG, goal minutes (first scorer / led-at-any-point for 1Up), rosters | polite 1-2 s between requests |
| ESPN public scoreboards | fallback settlement of completed published matches | exact league, UTC day and canonical teams; goal sequence must reconcile before timing markets settle; never training data |
| Betpawa Tanzania public API | live odds for all modelled markets incl. 1Up | `engine/src/betpawa.py`, identified requests, 1 s apart |

Raw downloads are cached in `engine/data/raw/` (completed EPL seasons committed; current season
refreshed each run).

### Two prediction methods, chosen per league by out-of-sample accuracy
1. **Blended (Premier League)**: Dixon-Coles goal model fitted on goals+xG (blend w=0.3, time decay
   xi=0.005, goal level rescaled to actual goals), Platt calibration per market, minute-by-minute
   goal-timing simulation for 1Up / first scorer (reweighted onto the DC score matrix), then a
   logit blend with the bookmaker's de-margined probability (model weight learned on earlier legs;
   currently 0.25 live).
2. **Market mode (La Liga, Serie A, Bundesliga, Ligue 1)**: bookmaker consensus (average odds,
   margin removed, scoreline matrix implied) calibrated per market with logistic (Platt)
   calibration chosen on 2021/22-2023/24 and fitted on validation+test seasons
   (`engine/src/market_live.py`, saved in `data/processed/<LEAGUE>/market_calibrators.json`).
   A calibrator is used only with >=300 legs, >=30 of each outcome and a positive slope.

Evidence for the choice (test seasons 2024/25-2026/27, lower log loss = better):
| League | Blended 1X2 log loss / Safe won | Market 1X2 log loss / Safe won | Live |
|---|---|---|---|
| Premier League | **0.9927 / 34.9%** | 0.9956 / 33.1% | Blended |
| La Liga | 0.9540 / 33.5% | **0.9534 / 40.4%** | Market |
| Serie A | 0.9637 / 36.2% | **0.9596 / 37.6%** | Market |
| Bundesliga | 0.9812 / 32.7% | **0.9776 / 35.4%** | Market |
| Ligue 1 | 0.9737 / 34.0% | **0.9700 / 35.3%** | Market |

### Daily pipeline (`engine/src/predict.py`)
Refresh data -> EPL blended predictions -> each market-mode league (current season only, a failing
league is skipped, not fatal) -> Betpawa odds for every league -> legs per market with value edge and
stale-price warning (Betpawa > market average by 8%: halve stake) -> drop league x market pairs that
FAILED the gates (`data/processed/market_gates.json`, `predict.failed_gates`) -> per-day Safe/Medium/Big slips
(exact DP search, `accumulators.best_slip`) with Flexi chances -> slip history frozen at first
kickoff -> per-day archive `web/public/data/archive/<day>.json` settled from results -> live record
and **health check** (`engine/src/health.py`: accuracy vs bookmaker, calibration, slips; "warning"
halves all stakes) -> `web/public/data/predictions.json`. Every run appends the Betpawa prices of the slip
markets (next two local days) to `engine/data/live/prices/<day>.csv` (`src/prices.py`); price-only
snapshots before kick-offs add the closing price; `clv` in predictions.json = published price / last
price logged within 90 min before kick-off - 1, overall and per league, market and tier.

### App (`web/`, React + Vite + Tailwind PWA)
Tabs: **Bets** (shared 15-day date strip, Safe/Medium/Big slips, "why this bet", Flexi, "I placed this bet",
and expandable past slip results with scores), **Matches** (league groups, one best-pick panel per match,
league pages with fixtures/table/news, and tabbed Insights/Line-ups/H2H/Stats/Form match pages), **Money** (balances, staking mode, ledger), and
**Record** (model health, live record, backtest). The old `#history` route opens Bets. Data stays
on the device (localStorage).
Staking (`web/src/lib.ts` `STAKING`): smart = quarter Kelly with tier caps (3/2/1%), or % of balance,
or fixed TSh; never a stake without a 3% edge; **pilot cap: max 3% of balance per slip until 30 of
the user's slips have settled**.

### Deployment
- Repo: GitHub `Lyzer10/betpred` (public; the owner changes visibility manually), branch `main`.
  Standard GitHub-hosted runners have unlimited Actions minutes for public repositories. Repository
  visibility does not expose Actions secrets: notification and external-timer credentials remain in
  GitHub Secrets and are passed only to the steps that need them.
- GitHub Actions `.github/workflows/daily-predictions.yml`, woken every 15 minutes (06:00-23:45 EAT; every 30 minutes until 2026-10-29) by
  an external timer (cron-job.org POSTs the workflow_dispatch API with a fine-grained token limited to
  Actions on this repo), plus GitHub's own schedule at 07:07 / 13:17 / 18:17 EAT as backup (GitHub's
  schedule started 3-4 hours late on 24 Oct 2026, so it cannot time the final run). Each wake-up runs
  `scripts/run_mode.py`, which picks one mode:
  - **final**: from 55 minutes before today's first match (with the 15-minute timer the run starts ~40-55 min before kick-off, around line-up time),
    full run with `--final`: today's slips become final (never replaced or added to, even by later
    runs), then `scripts/notify.py` sends the phone notification (ntfy topic in secret `NTFY_TOPIC`).
  - **full**: 07:00, 13:00, 18:00 EAT runs (tests, `src.predict`, publish); slips are "Preview" until final.
    Also when fixtures.csv shows new upcoming matches with odds not yet published (max ~hourly).
  - **prices**: a match kicks off within 35 minutes: `python -m src.prices` logs Betpawa prices only.
  - **skip**: nothing due (costs ~1 of the 2,000 free private-repo minutes a month).
  Publishing commits predictions, archive and `engine/data/live` (resets rebuilt research files, pulls, pushes).
  Full, final and price runs also execute `python -m src.settle_results`: fill missing archive scores,
  slip outcomes and the app's saved-bet results from ESPN, independently of Understat. Verified
  outcomes survive later source outages. This step never fits models or selects/reprices slips.
- Vercel serves `web/` at **https://betpredz.vercel.app**; every push redeploys.
- Backup: `scripts/daily.sh` + `scripts/install_schedule.ps1` (Windows Task Scheduler). The task
  "PL Predictor daily update" WAS installed and ran in parallel with GitHub; on 25 Oct 2026 its 18:00 run
  collided with GitHub's data (stuck merge in the working folder). It is now DISABLED (not deleted;
  `schtasks /change /tn "PL Predictor daily update" /enable` restores it). GitHub + the external timer
  replace it; never run both.

### How to run locally
```
cd engine; .venv\Scripts\python.exe -m pytest -q          # 79+ tests
.venv\Scripts\python.exe -m src.predict --no-refresh       # full pipeline on cached data
.venv\Scripts\python.exe -m src.settle_results             # results only, no prediction rebuild
cd ..\web; npm ci; npm run dev                             # install exactly from the lockfile; http://localhost:5173
npm run build; npx vite preview --port 4173; npm run check:e2e   # browser checks, phone width
```

## 5. Current status (2026-12-23)

- **LIVE, owner decision 2026-12-23: Solid and Value replace Safe and Medium** (`predict.LIVE_TIERS`, `LIVE_RULES`).
  Solid: odds 2.20-3.20, 2-3 legs, at most one leg below 60%. Value: odds 3.30-5.50, 2-4 legs, built after Solid from
  the picks Solid did not use. Every leg >= 55%; a pure home/away win >= 62%; bet types: home/away win, double chance,
  home/away 1UP, over 0.5/1.5/2.5. The exact search still picks the combination with the highest chance of the whole
  slip; a tier with no slip meeting the rules is skipped (app: "No Value slip today: not enough strong picks"), never
  loosened. Internal keys stay `safe`/`medium` so history, simulation and health checks carry on; the app shows the
  new names from 23 Dec and old names and ranges for earlier days (`web/src/ui.tsx` `tierInfo`). New slips carry
  `rules: "solid_value"`; `simulation.methods` splits old / new (fresh, Safe/Medium) / solid_value. Evidence: the
  22 Dec design study (change log): better actual return on history, not proven; the cost is about 1-2.4 points more
  margin per slip. Trial unchanged; a Trial-only day now gets its final run and notification too.

- **Outage 14-19 Dec, fixed 19 Dec.** Betpawa changed its data format on 14 Dec between 07:00 and 13:00 EAT (see
  the change log). No new slips were built from then until the fix; missed days are NOT filled in afterwards
  (hindsight). The 14 Dec slips are the 07:00 previews, frozen at kick-off, not final ones. Live over/under,
  first-goal, half and team-goal prices are missing for that period: a gap in the price logs, value watch and
  research counts. The 21 Dec check-in will therefore have fewer than the planned 30 new-method slips.
- **LIVE, owner decision 2026-12-07 (supersedes the two methods in section 4 for slips):** `predict.use_fresh_prices`.
  Chances = Betpawa's current 1X2 and over/under 2.5 without the margin (method N2). Matches without all five prices keep
  the older method on their match page and stay out of slips. Task 31 had missed its locked rule narrowly; task 33
  supports N2. **Big is dropped** (`LIVE_TIERS`). New slips carry `method: "fresh"`; `simulation.methods` splits old/new.
- **Trial v2:** only the five bet types that passed task 32 (`CALIBRATED_V2`, `RAW_PAIRS_V2`), on fresh prices. They are
  not in Safe/Medium until the Trial shows they survive selection. Pause rule unchanged.
- **Value watch (task 35, paper only):** `src/value_watch.py`, `data/live/value_watch.json`, Record screen. Betpawa price vs
  Betfair Exchange (already in fixtures.csv). Judge at 300 settled bets. Expect about 5 a week.
- Simulation 27 Nov - 6 Dec: 5 of 32 slips won, staked 48,000, returned 27,190, balance TSh -5,810. Health: warning
  (calibration z -2.9), all stakes halved.
- Task 29 (big favourites study): done, KEEP current method. Task 30 (health per slip tier): live.
- Task 28 (audited by Claude and merged to `main` 2026-11-23; live from the next daily run): Daily Trial slip wired into the
  pipeline and Bets screen with zero impact on Safe/Medium/Big. Pure-numeric cached calibrators committed
  at `engine/data/processed/trial_calibrators.json` (`2026/27`, 9 leagues, 141 eligible pairs across 22
  markets, `data_last_match_date: 2026-05-24`; 2UP, DNB, and Task 10 team overs excluded). Daily runs
  never refit, run under a 20-second timeout budget and `try/except`, freeze in separate
  `engine/data/live/trial_history.json`, settle from `engine/data/live/research/results.csv`, enforce the
  pause guard (`n >= 30`, `z < -2.5`), and render one separate frosted-glass `Trial` card on Bets.
  Profitability is **not proven** (`max stake 1% of balance`).
- App look (owner requests 2026-11-08): frosted glass in light and dark with solid colours only (no
  gradients); slip cards, past slips and the match header are part of the glass card (no blue block;
  replaces the earlier #001339 past-slip colour). Inter font. Date strip: equal-width days, today (or
  the selected day) centred. Explanations cut to one short line. No data or logic changed.
- Check-in reminders (owner request 2026-11-08): `scripts/notify.py` `CHECKINS` (16 Nov weekly
  check, 28 Nov check-in done, 1 Dec team overs and closing-odds test, 5 Dec new markets and DNB test)
  adds one line to the final-slips notification on the first match day on or after each date. The
  final notification also lists each slip's Betpawa booking code. Change dates there when plans move.
  On a check-in date without matches (e.g. an international break) the first run after 07:00
  Tanzania sends the reminder on its own (`notify.py --morning`, run_mode output `morning`).
- Task 23 merged (Claude review, 2026-11-08): Betpawa research prices now also logged for 6 extra
  leagues (Championship, Serie B, 2. Bundesliga, Segunda, Greece, Scotland; Ligue 2 not on Betpawa
  today), and ESPN settles the research markets for all 16 leagues into
  `engine/data/live/research/results.csv`. Count progress with `python -m src.research_status`.
  These leagues never enter predictions, slips or the app.
- Tasks 18-22 reviewed and merged (Claude, 2026-11-07): 30 research markets logged from Betpawa;
  timing markets (first goal, 1-10 minutes) and team-half markets mostly calibrated in both test
  periods; simulated Betpawa prices show no market with reliable profit. Next: collect >= 300 settled
  real-priced legs per market, then judge with real prices.
- Task 18 Betpawa market catalogue and research price logging (`src/betpawa_catalogue.py`,
  `reports/betpawa_market_catalogue.md`): catalogued all 128 `marketType` IDs across 27 real upcoming
  events (3 per league across all 9 live leagues). Only one time-interval market exists (`28000173`
  00:01-09:59; no 15-minute market exists). Added 10 new keys to `RESEARCH_MARKETS` (`first_goal_home`,
  `first_goal_away`, `interval_10_home`, `interval_10_away`, `home_score_both_halves`,
  `away_score_both_halves`, `home_win_both_halves`, `away_win_both_halves`, `home_fh_over_0.5`,
  `away_fh_over_0.5`, `home_sh_over_0.5`, `away_sh_over_0.5`) with real trimmed fixture and isolation
  tests. No live change.
- Tasks 15-17 reviewed by Claude (reproduced exactly; task 17 calibration aligned to the
  pre-registration, decisions unchanged). Next step for all candidate markets: collect >= 300 settled
  Betpawa-priced legs per market (logging is live since 21e66d1), then judge them with real prices.
  Watch: Betpawa 2UP looks priced near zero margin vs ~4% on 1X2 (29 matches, 2026-11-07).
- Task 17 Double Chance 1UP and 1X2 2UP backtest (`reports/up_markets_study.md`, five main leagues):
  **24 PASS / 1 FAIL** across 25 league x market pairs on 2024/25+ (`EPL` 4/5, `LALIGA` 5/5, `SERIEA`
  5/5, `BUNDES` 5/5, `LIGUE1` 5/5). Only `EPL home_2up` failed (C2 level -0.0343, CI [-0.0657, -0.0041])
  and stays out; the 24 PASS pairs are **eligible pending real Betpawa prices** (>= 300 settled priced
  legs and one-sided level check passing). No live change.
- Task 16 goals by half and win either half backtest (`reports/half_markets_study.md`, all nine live
  leagues): **49 PASS / 5 FAIL** across 54 league x market pairs on 2024/25+ (`EPL` 4/6, `LALIGA` 6/6,
  `SERIEA` 6/6, `BUNDES` 6/6, `LIGUE1` 6/6, `EREDIV` 5/6, `JUPILER` 5/6, `PRIMEIRA` 5/6, `SUPERLIG`
  6/6). The 49 PASS pairs are **eligible pending real Betpawa prices** (>= 300 settled priced legs and
  one-sided level check passing); the 5 FAIL pairs (`EPL fh_over_1.5`, `EPL sh_over_0.5`, `EREDIV sh_over_1.5`,
  `JUPILER sh_over_0.5`, `PRIMEIRA fh_over_0.5`) stay out. No live change.
- Task 15 first look at team goals and Draw No Bet with real Betpawa prices (`reports/team_goals_dnb_live_study.md`):
  97 settled archived matches (550 scored legs; 13 drawn matches refunded on DNB) have logged
  pre-kickoff Betpawa prices. All 6 markets are **INSUFFICIENT** (84-97 legs each, still needing
  203-216 settled priced legs to reach 300). No live change.
- Candidate market price logging expanded (research only, no live model or slip changes): verified
  from real Betpawa responses across all nine leagues (`4958` first-half O/U -> `fh_over_0.5`,
  `fh_over_1.5`; `4976` second-half O/U -> `sh_over_0.5`, `sh_over_1.5`; `80000` Double Chance 1UP ->
  `dc1up_1x`, `dc1up_x2`, `dc1up_12`; `28000850` 1X2 2UP -> `home_2up`, `away_2up`; `1096806`/`1096809`
  Win Either Half -> `home_win_either_half`, `away_win_either_half`; `28000173` 10-minute interval
  1X2 -> `interval_10_draw` for `"X"`). Added to `RESEARCH_MARKETS` with real-fixture isolation tests.
- Results repair: the Understat results endpoint returned HTML instead of JSON. The independent
  ESPN settlement step repaired 20 missing original-five results from 1 and 2 November, with all
  timing outcomes verified against complete goal sequences. All 21 scores checked independently
  against football-data agree. Predictions, chosen slips and stake settings are unchanged.
  The owner explicitly authorized merging and publishing this repair, an exception for this task
  only. Tests: 162 passed, 4 skipped. Build and Chrome browser assertions passed in both themes.
- Date strips now open with the selected day positioned so the following two days are visible; on
  the default route this keeps Today plus the next two days in view instead of starting at 24 October.
  This is UI-only. Sunday/Monday settlement, previously blocked by Understat, is now repaired by
  the independent results fallback described above.
- Daily Action reliability fix is ready on `codex/fix-daily-action-reliability`: a full/final run
  retries the unchanged live refresh three times after transient source failures, then publishes from
  the latest cached data if all retries fail. This addresses repeated Understat connection timeouts
  without changing models, calibration, data transformation, market gates or slip selection.
- Live integration is implemented only on unmerged codex/new-leagues, acceptance INCOMPLETE.
  Existing-five replay equals baseline exactly; 149 tests pass, 4 skip; existing browser checks pass.
  Refreshed run produces Belgium/Portugal/Turkey but no N1 fixture (none published in fixtures.csv,
  next Betpawa game beyond the unchanged 48-hour horizon). STOP rule applied; new-league screenshots
  and all-four-output acceptance remain incomplete. See reports/new_leagues_integration.md.
- Next-round research (2026-10-29): all four candidate leagues meet the registered READY rule
  (Eredivisie 7/8, Belgium 8/8, Portugal 7/8, Turkey 8/8 markets PASS), with Betpawa and ESPN
  coverage verified. None is live. Task 14 retains independent slips. Candidate market prices are
  collected for research only. Browser checks now replay real captured data without service-worker
  interference and pass in both themes at 375px.
- Public-repo readiness (2026-10-29): the complete reachable history (145 commits, all branches) has
  no committed secret value, private key, webhook URL, push subscription, ntfy topic, cron-job.org key,
  or personal contact detail outside commit-author metadata. Both workflows avoid
  `pull_request_target`, do not print secrets, and request only `contents: write`, which their publish
  steps require. The owner still controls the actual GitHub visibility change.
- Live slips and match-page headline picks are overs-only for goal totals (2026-10-29): under 2.5
  and under 3.5 stay available as probability information but cannot be selected. BTTS remains out
  of slips. Tie priority is over goals, double chance, 1Up, then team win.
- Final-slip churn study (task 12, 2026-10-29): **KEEP F**, the current final selection. K's return
  improvement was +1.14 points per unit, but its whole-day 95% CI was -1.86 to +4.03 points, so the
  lower bound failed the pre-registered -1.00-point requirement. No live preview/final behavior changed.
- Live: five leagues, Betpawa odds for all, slips across leagues, badges for all clubs,
  pilot stake cap, health check ("insufficient data" until ~30 settled matches), glass surfaces,
  a four destination floating menu with past slip results on Bets, and announced line-ups drawn on
  a full pitch by formation, with a safe numbered-list fallback when placement is uncertain. Bets and
  Matches share their URL date; Matches also includes schedule-only days, league tables/news and tabbed details.
- Profitability: **not proven**. Backtest ROI used estimated odds (indicative only). Real Betpawa
  prices are archived from 24 Oct 2026 onwards: the live period is the **untouched holdout**;
  never tune any setting on it, only judge.
- Verified out-of-sample: Serie A calibration lifts on away favourites are real (lifted legs:
  bookmaker 57.5%, calibrated 63.7%, actual 66.9%, n=160). La Liga away-win lifts look too high
  (calibrated 72.3% vs actual 62.0%, n=50, not yet significant).
- League x market gates (task 1, run 2026-10-25, `engine/reports/market_gates.md`, rules as amended
  2026-10-25): 49 PASS, 6 FAIL, 5 INSUFFICIENT (over 0.5, too few priced legs). FAIL, removed from
  slips, all over-confident: EPL over 2.5 (C4: legs we rated >3 points above the bookmaker won 2.76 sd
  less than we said); Serie A home 1Up (said 56.8%, won 53.3%); Bundesliga home 1Up (61.0% vs 56.9%)
  and home-or-draw (67.6% vs 64.2%); Ligue 1 away 1Up (51.7% vs 46.4%, low in all three seasons) and
  away-or-draw (56.5% vs 53.1%, low in all three). Serie A and Bundesliga home 1Up failures come mostly
  from one season and 2026/27 so far runs the other way (small n): the monthly re-check (same rules,
  more data) is how a pair comes back, never a manual override.
- Tier diversity study (task 5, `engine/reports/slip_diversity.md`): independent tiers (A) KEPT.
  No-shared-matches (B) passed the pre-registered rule, but the rule's metric was biased (see task 5):
  per TSh staked B lost more (-11.6% vs -8.4%), and all-loss days fell by one day in 402.

## 6. Open tasks (in priority order)
Claude (hard, affects predictions):
1. **Per league x market gates** (DONE 2026-10-25, `python -m src.market_gates`; rerun monthly). PRE-REGISTERED RULES, committed 2026-10-24 before
   any result was computed; do not change them after seeing results:
   - Data: test seasons (2024/25 onwards), each league's legs table, the exact probability the slips
     use (EPL: blended `probability`; market leagues: walk-forward `market_probability`), the 12 slip
     markets. Fewer than 300 legs = INSUFFICIENT (kept in slips, flagged).
   - C1 slope: logistic regression of outcome on logit(p); 95% CI upper bound must be >= 0.8.
   - C2 level: mean(outcome) - mean(p); 95% bootstrap CI (1,000 resamples by matchday) upper bound >= 0.
   - C3 bins: 10 equal-count bins, every z >= -3.
   - AMENDMENT 2026-10-25 (after the first run; direction only, thresholds unchanged): C1-C3 were
     two-sided, so La Liga over 1.5 (said 71.4%, won 74.9%) and EPL under 3.5 (said 64.7%, won 68.3%)
     were removed for being too CAUTIOUS. A market that wins more than stated makes slips safer than
     shown, so every check now guards against over-confidence only, like C4 already did. This can only
     restore pairs, never remove more; it was a flaw in the rule's design, not tuning to results.
   - C4 winner's curse: legs with p - bookmaker p > 0.03 (if >= 50 such legs): actual rate must not be
     significantly below mean p (one-sided z >= -2).
   - Reported, not gating: log loss vs bookmaker with bootstrap CI (non-inferiority vs superiority).
   - A league x market failing any of C1-C4 is removed from slip legs (still shown on match pages);
     the league stays live. Re-checked monthly.
2. **Closing-line value tracking** (DONE 2026-10-25: price log, CLV report, Record page "Are we
   beating Betpawa's prices?"; judge after >= 200 final legs). Still to test: whether fresh Betpawa
   prices should feed the probabilities (Bet365 closing beat the early average by 0.0020 log loss;
   Betpawa must show the same on our logged data before any change).
3. **Per-league and per-market monitoring** (DONE 2026-10-25, `health.pair_monitor`): every settled
   published prediction per league x slip market, z = (wins - sum p)/sqrt(sum p(1-p)) from 30
   predictions, one-sided; z < -3 pauses the pair (kept out of slips, `engine/data/live/paused_pairs.json`)
   until z >= -2; -3..-2 = watch. Slip legs reported separately (shown only). Record page lists them.
4. **EPL model weight** (DONE 2026-10-25, `python -m src.weight_study`: KEEP V, the live 0.25). PRE-REGISTERED RULES, committed 2026-10-25 before any result:
   - Procedures: V (current live) fits the weight with `fit_model_weight` on earlier TEST-era legs only
     (2024/25 onwards); A fits it on validation legs (2021/22-2023/24, `build_validation_leg_table`)
     plus earlier test-era legs. Both walk-forward: the weight for season S uses only seasons before S.
   - Evaluation: every EPL leg of the 12 slip markets in 2025/26 and 2026/27 (the seasons where V has
     history), not only legs chosen for slips, so no procedure can win by betting less. Metric: mean
     log loss; paired difference V - A per leg; 95% CI by bootstrap of whole days (2,000, seed 20261025).
   - Decision: switch the live weight to procedure A only if the CI of V - A is entirely above 0
     (A clearly more accurate). Otherwise keep V. Reported, not deciding: the weights each procedure
     picks, and the task-1 gates (C1-C4) for each procedure on the same legs.
   - Result (4,919 legs, 137 days): log loss V 0.61285, A 0.61252; V - A +0.00033 (95% CI -0.00166 to
     +0.00231): no clear difference, so V is kept. Weights V 0.35 (2025/26), 0.20 (2026/27); A 0.05, 0.05.
   - Found while checking: the stored EPL legs `probability` equals V, but rebuilding the legs table now
     fills it with A (`build_leg_table` passes validation legs). `market_gates.gate_column` therefore
     recomputes the live V blend, so a rebuild cannot make the gates judge numbers the app does not use
     (gate results unchanged today).
5. **Tier diversification** (DONE 2026-10-25, `python -m src.diversity_study`; independent tiers KEPT,
   see the review after the result).
   PRE-REGISTERED RULES, committed before any result was computed; do not change them after seeing results:
   - Data: test seasons 2024/25 onwards. Combine all five leagues' `paths(code).accumulator_legs`
     tables because the live app pools all leagues. Use `probability` for EPL and
     `market_probability` for La Liga, Serie A, Bundesliga and Ligue 1. Keep only `SLIP_MARKETS`,
     exclude league x market pairs marked FAIL in `engine/data/processed/market_gates.json`, use the
     legs' `odds` column, identify matches by league plus `match_id`, and group days by the `date`
     column's calendar day exactly as `backtest_slips` does.
   - Variant A (current): choose each tier independently with `best_slip`.
   - Variant B (no shared matches): choose Safe, remove its matches, choose Medium, remove its
     matches, then choose Big.
   - Variant C (at most one shared match): use the same tier order, but a later tier may reuse at
     most one match already used by an earlier tier. Implement this exactly by trying every allowed
     single reuse and keeping the best, not approximately.
   - Primary metric: bankroll growth. Each day stake a fixed fraction of current bankroll on every
     offered tier: Safe 3%, Medium 2%, Big 1%. Daily growth is
     `log(1 + sum(stake_i * (won_i * odds_i - 1)))`. Report mean daily log growth for each variant,
     and B-A and C-A differences with 95% bootstrap CIs from 2,000 whole-day resamples using seed
     20261025.
   - Secondary metrics, reported but not deciding: share of days where every offered slip lost;
     per-tier win rate with predicted versus actual and Wilson CIs; maximum simulated-bankroll
     drawdown; and number of days each tier was offered.
   - Decision: adopt B or C, whichever has the higher mean daily log growth, only if the CI of its
     difference versus A includes zero or is above zero, and its every-slip-lost share is below A's.
     If both pass, take the higher log growth. If neither passes, keep A.
   - Result: A mean daily log growth -0.00599 and 54.0% all-loss days; B -0.00580, difference
     +0.00019 (95% CI -0.00383 to +0.00442), and 53.7% all-loss days; C -0.00506, difference
     +0.00093 (95% CI -0.00240 to +0.00401), and 54.0% all-loss days. B passed both adoption
     conditions. C failed the lower-all-loss condition. Safe / Medium / Big actual win rates were
     A 35.7% / 27.2% / 10.2%, B 35.7% / 25.9% / 8.0%, C 35.7% / 26.2% / 11.2%.
   - REVIEW (Claude, 2026-10-25), why B was NOT adopted although it passed: every backtest slip loses
     on average (estimated odds include the margin), so a variant that offers fewer slips "grows" the
     bankroll just by betting less. B offers 220 fewer Medium/Big slips. Measured without that bias,
     B is worse: ROI per unit staked A -8.4%, B -11.6%, C -8.7%; on the 207 days where A and B offer
     the same tiers, B-A daily log growth -0.0013 (95% CI -0.0075 to +0.0049); the 220 slips B drops
     were well calibrated (won 19.5%, predicted 19.3%); all-loss days A 198, B 197 of 402. The flaw
     was in the rule (Claude's design), not in Codex's work. Shared matches do not cause the all-loss
     days: about half of days lose every slip in all variants because each slip's chance is low.
6. Champions League (needs a free results source). Monthly automatic re-check: DONE 2026-10-25
   (`.github/workflows/monthly-gates.yml`, 1st of each month): the gates re-run with the same rules on
   the backtest legs plus every settled live published prediction (`market_gates.live_legs`), so a
   removed pair returns automatically once the evidence says so. The full backtest is not rebuilt
   monthly: one league takes ~32 min (goal timing 26.5 min) and the raw Understat history (128 MB)
   is not in the repository; live predictions are the better new data anyway (truly out of sample).
7. **Betpawa's own 1Up price** (PRE-REGISTERED 2026-10-25, `python -m src.betpawa_1up_study`; data
   collecting since 24 Oct, needs >= 300 evaluation legs, about two months). Settled archived home/away
   1Up predictions with a Betpawa price; first 60% of match days fit won ~ logit(ours) + logit(1/odds),
   the last 40% compare it with won ~ logit(ours) fitted the same way (so a gain is Betpawa's
   information, not a recalibration of ours). Paired log loss difference, 95% CI by whole days (2,000,
   seed 20261025). Use it only if the CI is entirely above 0.
8. **Team tendencies the prices miss** (PRE-REGISTERED 2026-10-29, before any result,
   `python -m src.team_tendency_study`; full rules in the module docstring). Owner's ideas: teams that
   tend to lead first (1Up), and teams the market keeps over- or underrating ("Juventus"). Two families,
   lead (home/away 1Up) and win (home/away win). Features from each team's previous 38 league matches:
   its own mean (outcome - bookmaker probability) and its opponents' against it. Primary: five leagues
   pooled, seasons 2017/18+, fitted on earlier seasons only, baseline that also recalibrates the price
   (`won ~ logit(p) + away`) vs baseline + team features; paired log loss, 95% CI by whole days (2,000,
   seed 20261029). Secondary: the live probabilities on 2024/25+ legs, first 60% of days fit, last 40%
   scored. USE only if the primary CI is entirely above 0 AND the secondary gain is above 0. Checked on
   synthetic data first (`tests/test_team_tendency_study.py`: finds a planted effect, rejects none).
   - Result (DONE 2026-10-29, `reports/team_tendency_study.md`): DO NOT USE, both families. Lead: 32,910
     legs, gain -0.00009 (95% CI -0.00018 to -0.00000), live -0.00044; win: -0.00004 (-0.00013 to
     +0.00005), live -0.00336. A team's season residual does not carry into the next season (r = 0.016
     lead, 0.021 win, 886 team pairs): the prices already hold what is lasting about a team.
9. **Blended vs market re-test with more data** (PRE-REGISTERED 2026-10-29, `python -m src.method_retest_study`):
   La Liga, Serie A, Bundesliga, Ligue 1; validation + test seasons, all 12 slip markets (the original
   choice used 1X2 on 2024/25+ only). Blend weight fitted walk-forward on earlier seasons; scored
   2022/23 onwards; paired log loss market - blended, 95% CI by whole days (2,000, seed 20261029).
   Switch a league to blended only if the CI is entirely above 0.
   - Result (DONE 2026-10-29, `reports/method_retest_study.md`): KEEP MARKET in all four. Gain (market -
     blended log loss): La Liga -0.00183 (95% CI -0.00391 to +0.00013, 17,761 legs), Serie A -0.00166
     (-0.00278 to -0.00055), Bundesliga -0.00286 (-0.00447 to -0.00117), Ligue 1 -0.00301 (-0.00495 to
     -0.00114). The fitted model weight falls every season (e.g. Ligue 1 0.75 -> 0.20).
10. **New candidate markets: team over 0.5 / 1.5 goals, Draw No Bet** (PRE-REGISTERED 2026-10-29,
   `python -m src.new_markets_study`; owner's request, full rules in the module docstring). Probability =
   score matrix implied by the bookmaker average, Platt-calibrated per league x market on earlier seasons
   only; judged by the unchanged task-1 gates (one-sided C1-C4, >= 300 legs) on 2024/25 onwards. DNB is
   scored on non-drawn matches (draw = refund). A PASS pair may enter slips only after implementation
   and Betpawa price logging; FAIL/INSUFFICIENT stays out.
   - Result (DONE 2026-10-29, `reports/new_markets_study.md`): 28 PASS, 2 FAIL (Serie A home over 0.5:
     said 74.7%, won 71.7%; Bundesliga DNB home: said 60.9%, won 55.7%). The raw matrix (no Platt) passed
     all 30; using raw instead would need its own pre-registered test, not a switch after seeing this.
     NOT LIVE: Betpawa parsing and research price logging added 2026-10-29; still needs slip
     maths for DNB refunds (a draw turns the leg into odds 1.00).
11. **Owner's market preference (DONE/LIVE 2026-10-29): no under goals, no BTTS in slips.** Backtest (not
   pre-registered; owner's product rule, checked for cost): 367 days, 2024/25+, five leagues, gate FAILs
   excluded. Without under 2.5/3.5: Safe won 37.6% vs 35.7% (predicted 38.4% vs 38.6%), Medium 28.8% vs
   27.2%, Big 9.8% vs 10.2%; matched-day differences all within chance (Safe +0.019, 95% CI -0.011 to
   +0.049). No measurable cost. The owner approved it: live slip construction and match-page best
   picks now exclude under 2.5/3.5, while research `SLIP_MARKETS`, model outputs and gates are unchanged.
12. **Final-run preview churn** (PRE-REGISTERED 2026-10-29, before any result; research only,
   `python -m src.final_churn_study`):
   - Module `engine/src/final_churn_study.py`, report `engine/reports/final_churn_study.md`, tests in
     `engine/tests/test_final_churn_study.py`.
   - Data: five leagues (EPL, LALIGA, SERIEA, BUNDES, LIGUE1), seasons 2019/20 onwards, matches with
     both the average odds (`avg_odds_*`) and closing odds (`close_odds_*`) for 1X2 and over/under 2.5.
   - Probabilities: `accumulators.bookmaker_implied(odds..., league_rho(league))` with the league's rho
     from `market_live.league_rho`. "Preview" uses the average (early) odds; "final" uses the closing
     odds. Use the same probabilities for every variant (no calibration) so only the selection rule differs.
   - Legs: the live slip markets after task 11 (`SLIP_MARKETS` minus under 2.5 and under 3.5), excluding
     league x market pairs that FAIL in `engine/data/processed/market_gates.json`. Leg odds are what the
     bettor gets at final time: `1 / (p_final * (1 + accumulators.RETAIL_MARGIN))`; legs with odds below
     1.05 are excluded. Days are grouped by calendar date of kick-off and all leagues pooled per day,
     as the live app does.
   - Variants, with each Safe, Medium and Big tier selected by `accumulators.best_slip`:
     F (current) builds from final probabilities and odds. P (never change) builds from preview
     probabilities, then bets those legs at final odds. K (keep unless clearly better) takes P unless
     (i) P's total final odds fall outside the tier's range, or (ii) F's product of final probabilities
     exceeds P's product of final probabilities by more than 3% relative (`F > 1.03 * P`). If either
     condition holds, K takes F.
   - Primary metric: return per unit staked, `won * total_odds - 1`, per day and tier, on days and tiers
     where F offers a slip, so all variants are matched on the same days and tiers. Report K - F and
     P - F with 95% confidence intervals from 2,000 bootstrap resamples of whole days, seed 20261029.
   - Secondary metrics, reported but not deciding: win rate per tier with Wilson confidence intervals,
     predicted versus actual, share of days where K kept the preview, and number of slips.
   - Decision: adopt K only if the K - F point estimate is at least zero AND its confidence-interval
     lower bound is at least -0.01. Otherwise keep F (current). P is reported only.
   - Before real data: synthetic known-answer tests must show (1) identical preview and final gives
     identical K, P and F; (2) K takes F when F is more than 3% better; and (3) K takes F when P's
     final odds fall outside the tier range. Report the result exactly, including if it says keep F.
   - Result (DONE 2026-10-29, `reports/final_churn_study.md`): **KEEP F**. Across 3,106 matched slips
     on 1,182 days, mean estimated return per unit was F -17.35%, P -13.74%, K -16.21%. P - F was
     +3.61 points (95% whole-day bootstrap CI -5.39 to +12.81); K - F was +1.14 points (-1.86 to
     +4.03). K kept 510 previews (16.4%) on 430 days. Its point estimate passed, but the CI lower
     bound was below -1.00 point, so the registered adoption rule failed. These margin-based estimated
     returns compare selection rules; they do not prove profitability. No live churn behavior changed.
Codex (simple): README upkeep, UI polish tasks given as prompts. Daily Action timeout resilience is
implemented on `codex/fix-daily-action-reliability`, pending review/merge and a successful live run.
Results availability repair (4 November): completed with regression tests and verified archive
backfill. ESPN is a settlement fallback only; no prediction strategy change or new study.

13. **Four new leagues** (PRE-REGISTERED 2026-10-29, before results; research only).
   Module `src/new_leagues_study.py`, report `reports/new_leagues_study.md`, tests
   `tests/test_new_leagues_study.py`. Eredivisie N1, Belgian Pro League B1, Primeira Liga P1,
   Super Lig T1: football-data season CSVs 2014/15 through 2026/27. Use AvgH/D/A and
   Avg>2.5/<2.5, otherwise older BbAvH/D/A and BbAv>2.5/<2.5. Verify real column names;
   report matches and complete-odds counts per season. Drop incomplete rows without filling.
   Raw probabilities: `accumulators.bookmaker_implied`, rho fixed to the median of
   `market_live.league_rho` over the five live leagues; report rho. Markets: home_win,
   away_win, double_1x, double_x2, double_12, over_0.5, over_1.5, over_2.5. No 1Up or unders.
   Platt calibration per league/market, LogisticRegression(C=1.0) on logit(raw), fitted
   on earlier seasons only; first season unscored. Judge 2024/25 onwards with unchanged
   `market_gates.evaluate` (one-sided C1-C4, >=300 legs), bookmaker_probability = raw.
   Verify Betpawa competition IDs from its public API and ESPN league slugs with actual
   scores/fixtures responses; report evidence. READY only if >=6 of 8 markets PASS and
   both Betpawa and ESPN cover it; otherwise NOT READY with reason. No live league additions.
   Result (DONE 2026-10-29, `reports/new_leagues_study.md`): all four READY. Eredivisie 7/8
   (double_12 FAIL), Belgium 8/8, Portugal 7/8 (home_win FAIL), Turkey 8/8. Fixed rho -0.054288.
   Betpawa IDs respectively 12125, 12128, 12124, 12182; ESPN ned.1, bel.1, por.1, tur.1 has both
   scheduled fixtures and verified completed scores. Full per-season coverage and unchanged gate
   details are in the report. Downloads and real responses are cached. No live integration.
   Integration follow-up: implemented on codex/new-leagues only; STOPPED with incomplete acceptance
   because the refreshed real output has no EREDIV fixture within the existing source/horizon rules.
   Not merged or deployed; details in reports/new_leagues_integration.md.
14. **At most two slips per match** (PRE-REGISTERED 2026-10-29, before results; research only).
   Module `src/overlap_study.py`, report `reports/overlap_study.md`, tests
   `tests/test_overlap_study.py`. Pool exactly `diversity_study.load_legs` (five leagues,
   2024/25+, gate FAILs excluded), additionally excluding under_2.5/under_3.5.
   A independently selects Safe/Medium/Big with best_slip. M keeps A's Safe/Medium;
   Big uses best_slip after excluding every match appearing in BOTH Safe and Medium.
   If no valid Big remains, M offers none. Primary: return per unit staked,
   won * total_odds - 1, on matched day/tier pairs offered by both. M-A 95% CI from
   2,000 whole-day bootstrap resamples, seed 20261029. Secondary: all-offered-slips-lost
   day share, days with a match on all three under A, per-tier predicted/actual win
   rates and Wilson CIs, Big slip counts. Adopt M only if M-A >=0, CI lower >=-0.01,
   and M all-loss share <= A; otherwise keep A. Known-answer tests before real run:
   no shared matches => M=A; Safe/Medium intersection never enters M Big; no valid
   Big after removal => M offers none. No live change in this task.
   Result: KEEP A. Matched return M-A -0.045543 (95% CI -0.144478 to +0.045067),
   884 matched slips. All-loss day share A 48.01%, M 46.27%; Big offers A 265, M 194.
   A had a match on all three tiers on 241 days. Return and CI criteria fail; live unchanged.
15. **Team goals and Draw No Bet with real Betpawa prices** (PRE-REGISTERED 2026-11-07, before results;
   report only, `python -m src.team_goals_dnb_live_study`):
   - Module `engine/src/team_goals_dnb_live_study.py`, report `engine/reports/team_goals_dnb_live_study.md`,
     tests in `engine/tests/test_team_goals_dnb_live_study.py`.
   - Data: every settled archived match (`web/public/data/archive`, `predict.settled_predictions`) with
     logged Betpawa prices (`engine/data/live/prices`, last price logged before kick-off) for
     `home_over_0.5`, `away_over_0.5`, `home_over_1.5`, `away_over_1.5`, `dnb_home`, `dnb_away`.
   - Probability: rebuild the score matrix from the archived fair `home_win`, `draw`, `away_win`,
     `over_2.5` and `under_2.5` probabilities (`market_probability` in the archived fixture) with
     `accumulators.bookmaker_implied` and the league's rho (`market_live.league_rho`), then apply the
     task-10 method (`new_markets_study.py`) with Platt (`LogisticRegression(C=1.0)` on logit(raw))
     fitted per league x market on seasons before 2026/27 only. DNB is scored on non-drawn matches
     (draw = refund).
   - Report per market: legs, our mean probability vs actual win rate (Wilson 95% CI), Betpawa's mean
     implied probability (`1 / odds`) and margin, and the return per unit staked (`won * odds - 1`) if
     every leg with `probability * betpawa_odds - 1 >= 0.03` had been backed.
   - Decision rule: none yet; a market may enter slips only when it has >= 300 settled priced legs and
     its one-sided level check (actual - predicted, 95% CI upper bound >= 0) passes. State plainly how
     many legs are still needed. No live change.
   - Result (DONE 2026-11-07, `reports/team_goals_dnb_live_study.md`): **INSUFFICIENT** across all 6
     markets (97 settled priced matches, 550 scored legs; 13 draws refunded on DNB). Per market:
     `home_over_0.5` n=92 (208 needed), our mean p 0.7908 vs actual 0.7826 (Wilson 95% CI 0.6879-0.8546),
     Betpawa mean implied 0.8038 (+0.0130 over our p), 5 value legs (return -0.2040/unit);
     `away_over_0.5` n=96 (204 needed), p 0.7288 vs actual 0.6667 (0.5676-0.7529), Betpawa implied
     0.7444 (+0.0156), 5 value legs (-0.4740/unit);
     `home_over_1.5` n=97 (203 needed), p 0.4875 vs actual 0.5670 (0.4677-0.6612), Betpawa implied
     0.5099 (+0.0224), 14 value legs (+0.3757/unit);
     `away_over_1.5` n=97 (203 needed), p 0.3857 vs actual 0.3299 (0.2444-0.4284), Betpawa implied
     0.4121 (+0.0264), 7 value legs (-0.7129/unit);
     `dnb_home` n=84 (216 needed), p 0.5781 vs actual 0.6548 (0.5483-0.7477), Betpawa implied 0.5996
     (+0.0215 vs our p; 2-way DNB margin +0.0502), 8 value legs (+0.4175/unit);
     `dnb_away` n=84 (216 needed), p 0.4219 vs actual 0.3452 (0.2523-0.4517), Betpawa implied 0.4506
     (+0.0287 vs our p; 2-way DNB margin +0.0502), 10 value legs (+0.2020/unit).
     One-sided level CI upper bounds are all >= 0, but 203-216 more settled priced legs are needed
     before any pair can be judged for slip eligibility.
16. **Goals by half and win either half** (PRE-REGISTERED 2026-11-07, before results; research backtest
   only, `python -m src.half_markets_study`):
   - Module `engine/src/half_markets_study.py`, report `engine/reports/half_markets_study.md`, tests in
     `engine/tests/test_half_markets_study.py`.
   - Data: all nine live leagues (`EPL`, `LALIGA`, `SERIEA`, `BUNDES`, `LIGUE1`, `EREDIV`, `JUPILER`,
     `PRIMEIRA`, `SUPERLIG`), football-data season files 2014/15 onwards (`FTHG`/`FTAG`/`HTHG`/`HTAG`
     and the average odds as in `new_leagues_study.odds_columns`); five main leagues from their
     `matches.parquet` (`ht_home_goals`, `ht_away_goals` and `avg_odds_*` from the football-data average
     columns), the four new leagues from their cached raw CSVs. Drop matches missing any needed value;
     never fill.
   - Raw probability: `lambda_home` and `lambda_away` from `accumulators.bookmaker_implied` (league rho
     from `market_live.league_rho`); first-half goal share `s` per league = mean first-half goals /
     mean total goals over EARLIER seasons only; each team's goals per half Poisson with mean
     `s * lambda` (first) and `(1 - s) * lambda` (second), independent.
   - Markets: `fh_over_0.5`, `fh_over_1.5`, `sh_over_0.5`, `sh_over_1.5`, `home_win_either_half`,
     `away_win_either_half`.
   - Calibration: Platt (`LogisticRegression(C=1.0)` on logit(raw)) per league x market, walk-forward
     by season (first season unscored).
   - Judgement: `market_gates.evaluate` unchanged (one-sided C1-C4, >= 300 legs, seed 20261029) on
     2024/25 onwards with `bookmaker_probability = raw`.
   - Decision rule: a PASS pair is only "eligible pending real Betpawa prices" (>= 300 settled priced
     legs and one-sided level check passing, as in task 15); FAIL or INSUFFICIENT stays out. Report the
     typical fair odds (`median(1 / probability)`). Synthetic known-answer tests before real data verify
     exact Poisson half-goal and win-either-half formulas for a fixed lambda and share `s`. No live change.
   - Result (DONE 2026-11-07, `reports/half_markets_study.md`): **49 PASS / 5 FAIL** across 54 league x
     market pairs (`EPL` 4/6, `LALIGA` 6/6, `SERIEA` 6/6, `BUNDES` 6/6, `LIGUE1` 6/6, `EREDIV` 5/6,
     `JUPILER` 5/6, `PRIMEIRA` 5/6, `SUPERLIG` 6/6; first-half goal share `s` 0.4329-0.4474 across
     leagues). Typical fair odds (`median(1 / probability)` across leagues): `fh_over_0.5` 1.29-1.51,
     `fh_over_1.5` 2.32-3.31, `sh_over_0.5` 1.19-1.32, `sh_over_1.5` 1.87-2.52,
     `home_win_either_half` 1.64-1.79, `away_win_either_half` 2.12-2.40. The 5 FAIL pairs stay out:
     `EPL fh_over_1.5` (C2 level -0.0349, CI [-0.0694, -0.0000]), `EPL sh_over_0.5` (C1 slope -0.138,
     CI [-0.894, 0.619]; C3 min_z -3.31), `EREDIV sh_over_1.5` (C4 lifted legs z -2.53, n=69),
     `JUPILER sh_over_0.5` (C2 level -0.0467, CI [-0.0789, -0.0159]), and `PRIMEIRA fh_over_0.5`
     (C4 lifted legs z -2.07, n=68). The 49 PASS pairs are **eligible pending real Betpawa prices**
     (same >= 300 settled priced legs and one-sided level rule as task 15).
17. **Double Chance 1UP and 2UP** (PRE-REGISTERED 2026-11-07, before results; research backtest only,
   `python -m src.up_markets_study`):
   - Module `engine/src/up_markets_study.py`, report `engine/reports/up_markets_study.md`, tests in
     `engine/tests/test_up_markets_study.py`.
   - Data: five main leagues only (`EPL`, `LALIGA`, `SERIEA`, `BUNDES`, `LIGUE1`, seasons 2014/15
     onwards: they have Understat goal minutes in `engine/data/processed/<league>/goals.parquet` and
     `matches.parquet`). Drop matches missing average odds (`avg_odds_*`), scores, or goal-minute
     coverage (matches with total goals > 0 must reconcile with `goals.parquet`); never fill.
   - Outcomes from goal minutes in event order (matching the settlement rules confirmed from Betpawa's
     API explainers and real price inequalities in Part A):
     `dc1up_1x` wins if the home team led at any point OR the final result is home win or draw;
     `dc1up_x2` wins if the away team led at any point OR the final result is away win or draw;
     `dc1up_12` wins if either team led at any point OR the final result is not a draw (equivalently,
     any goal is scored);
     CORRECTION 2026-11-07 (settlement definition corrected before any task-17 result was computed):
     real Betpawa prices prove 2UP is an early-payout enhancement of 1X2 that includes normal 1-goal
     full-time wins: across all 9 real events fetched (and the 6 reviewed: e.g. Torino v Lecce 1.77 vs
     1.82; Fulham v Newcastle 2.01 vs 2.09; Espanyol v Deportivo 2.49 vs 2.58; Paderborn v Frankfurt
     2.70 vs 2.87; Auxerre v Paris FC 4.54 vs 4.76; Arsenal v Hull 1.14 vs 1.16), the 2UP `"1"` and
     `"2"` prices are always strictly below the plain 1X2 `"1"` and `"2"` prices. Likewise, across all
     active DC 1UP quotes in the 9 real events, DC 1UP `1X`, `X2`, `12` are strictly below plain
     Double Chance (`4693`) `1X`, `X2`, `12` (e.g. Torino v Lecce 1.16/1.66/1.03 vs 1.21/1.99/1.29;
     Espanyol v Deportivo 1.30/1.38/1.05 vs 1.41/1.53/1.35; Arsenal v Hull DC 1UP `1X` and `12` are
     `0.0` suspended, skipped by the parser's `odds > 1` rule). Therefore:
     `home_2up` wins if the home team was ever two goals ahead OR the home team won (mirror for
     `away_2up`).
   - Raw probability from the bookmaker score matrix (`accumulators.bookmaker_implied`, league rho):
     `dc1up_1x = sum over scores of P(score) * [1 if home >= away else P(home led at some point | score)]`
     (mirror for `dc1up_x2`; `dc1up_12 = 1 - P(0-0)` since any goal produces a leader), using the same
     exchangeable goal-order assumption as `accumulators.PRIORS`; for 2UP:
     `home_2up = sum over scores of P(score) * [1 if home > away else P(home ever 2 ahead | score)]`
     (mirror for `away_2up`), computing `P(lead reached 2 | final score)` exactly by enumerating every
     goal order of that score (equally likely). Verify on small scores (1-0, 2-1, 3-1) that enumeration
     matches hand counts before running real data.
   - Calibration and judgement: Platt (`LogisticRegression(C=1.0)` on logit(raw)) per league x market,
     walk-forward by season; judged with `market_gates.evaluate` unchanged (one-sided C1-C4, >= 300
     legs, seed 20261029) on 2024/25 onwards with `bookmaker_probability = raw`. Same eligibility rule
     and typical fair odds reporting as task 16. No live change.
   - Result (DONE 2026-11-07, `reports/up_markets_study.md`): **24 PASS / 1 FAIL** across 25 league x
     market pairs (`EPL` 4/5, `LALIGA` 5/5, `SERIEA` 5/5, `BUNDES` 5/5, `LIGUE1` 5/5). Exact goal-order
     enumeration verified on small scores (`1-0`: 0/1 reach +2, `home_2up` weight 1.0; `2-1`: 1/3 (`HHA`)
     reaches +2, `home_2up` weight 1.0; `3-1`: 4/4 reach +2, `home_2up` weight 1.0; `2-2`: 1/6 (`HHAA`)
     reaches +2, weight 1/6; `2-3`: 1/10 (`HHAAA`) reaches +2, weight 1/10; `3-3`: 6/20 reach +2,
     weight 0.30). Typical fair odds (`median(1 / probability)` across leagues): `dc1up_1x` 1.29-1.31,
     `dc1up_x2` 1.49-1.57, `dc1up_12` 1.05-1.09, `home_2up` 2.17-2.45, `away_2up` 3.10-3.58. Only
     `EPL home_2up` failed (n=830, said 0.4680, won 0.4337, C2 level -0.0343, CI [-0.0657, -0.0041])
     and stays out; the 24 PASS pairs are **eligible pending real Betpawa prices** (>= 300 settled
     priced legs and one-sided level check passing).

18. **Betpawa market catalogue and additional research price logging** (PRE-REGISTERED 2026-11-07,
   before results; read-only research and price logging only, `python -m src.betpawa_catalogue`):
   - Module `engine/src/betpawa_catalogue.py`, report `engine/reports/betpawa_market_catalogue.md`.
   - For each of the 9 live leagues, fetch the upcoming events list and the full detail of up to 3
     events (>= 1 s apart, `betpawa.HEADERS`, cached under gitignored `engine/data/raw/betpawa/`).
   - For every `marketType` id observed: report `id`, `name`, `displayName`, outcome names, handicap
     values and their meaning (`handicap / 4 = line`, verified on each market), how many fetched
     events offer it, the event ids as evidence, `"can we settle it from our data"` (`goal minutes` /
     `HT-FT score` / `corners HC,AC` / `cards HY,AY,HR,AR` / `no`), and `"historical outcomes
     available"` (which leagues, seasons).
   - Search specifically for every time-interval market (e.g. 1-10, 1-15, 15-30 minutes, `"goal
     before"`, `"first goal time"`). Report what exists and on which events; if a 15-minute market
     does not exist, state so plainly.
   - For corners and bookings markets, check Betpawa's settlement rule in Betpawa's own published
     rules/explainers; if not found in Betpawa's published rules, write `"rule unverified"` and do not
     study it.
   - Add to `RESEARCH_MARKETS` logging (prices only, never slips) after verifying every id, outcome
     name and handicap on real responses first, with a real trimmed event fixture and parser/isolation
     tests: `28000224` (`"Goal 1"`: `"1"`, `"2"`, `"None"`) -> `first_goal_home`, `first_goal_away`;
     `28000173` `"1"` and `"2"` -> `interval_10_home`, `interval_10_away`; `1096807`/`1096814` `"Yes"` ->
     `home_score_both_halves`, `away_score_both_halves`; `1096805`/`1096808` `"Yes"` ->
     `home_win_both_halves`, `away_win_both_halves`; `4964`/`4961`/`4982`/`4979` Over 0.5 ->
     `home_fh_over_0.5`, `away_fh_over_0.5`, `home_sh_over_0.5`, `away_sh_over_0.5`.
   - Result (DONE 2026-11-07, `reports/betpawa_market_catalogue.md`): catalogued 128 `marketType` IDs
     across 27 upcoming events (3 per league across all 9 leagues): 94 settleable from `HT-FT score`
     (all 9 leagues, 2014/15-2026/27), 6 from `goal minutes` (5 main leagues, 2014/15-2026/27), 7 FT
     corner markets from `corners HC,AC` (5 main leagues 2014/15-2026/27; 4 new leagues
     2017/18-2026/27), 3 dismissal markets from `cards HY,AY,HR,AR`, and 18 `no` (8 player props, 9
     1H/sequence corner markets, 5 1H booking markets, plus FT booking totals where Betpawa counts a
     2nd yellow leading to red as 2 bookings rather than 3, which `HY,AY,HR,AR` cannot separate from a
     straight red, and team/3-way booking markets whose card-point formula is unverified in the API
     explainer). Only one time-interval market exists (`28000173`, 00:01-09:59; no 15-minute market
     exists). All 10 new `RESEARCH_MARKETS` keys verified on real responses and added with trimmed
     real fixture `38916500` in `tests/fixtures/betpawa_research.json`.
19. **Goal-minute accuracy check** (PRE-REGISTERED 2026-11-07, before results; must pass before task
   20 uses minutes, `python -m src.goal_minute_check`):
   - Module `engine/src/goal_minute_check.py`, report `engine/reports/goal_minute_check.md`, tests in
     `engine/tests/test_goal_minute_check.py`.
   - Data: >= 300 goals across the 5 main leagues (`EPL`, `LALIGA`, `SERIEA`, `BUNDES`, `LIGUE1`) and
     at least 3 seasons, comparing Understat's `minute` (`engine/data/processed/<league>/goals.parquet`)
     with ESPN summary `keyEvents` (`scoringPlay`; `clock.value` in seconds, `clock.displayValue`,
     `period.number`, fetched >= 1 s apart with `User-Agent: "BetPredz research"`, cached under
     gitignored `engine/data/raw/espn/`).
   - Determine the exact mapping between ESPN clock and Understat `minute` and how first-half stoppage
     goals (`45+x`) are stored.
   - Betpawa's 10-minute window is `"00:01-09:59"`: a goal counts if it is before `10:00` on the match
     clock (`clock.value < 600` in period 1).
   - Rule: Understat may be used for the 10-minute window and timing markets in task 20 only if the
     mapping assigns >= 98% of the compared goals to the same side of `10:00` as ESPN, AND goal ORDER
     agrees in >= 99% of compared matches. Otherwise task 20 uses only the HT/FT-based markets and
     reports the timing ones as `INSUFFICIENT`.
   - Report the agreement tables and every disagreement example (match, ESPN seconds, Understat minute).
   - Result (DONE 2026-11-07, `reports/goal_minute_check.md`): **PASS** across 332 goals in 73 matches
     (all 5 main leagues, seasons `2023/24`, `2024/25`, `2025/26`). Understat stores 0-indexed completed
     minutes (`minute = floor(seconds / 60) = display_minute - 1` for regular time, matching `293/296` =
     `98.99%` exactly and differing by `-1` minute on the remaining `3`), `44 + x` for first-half
     stoppage (`45'+x'`, `16/16` = `100.00%`), and `89 + x` for second-half stoppage (`90'+x'`, `20/20` =
     `100.00%`). Under `minute <= 9`, `< 10:00` (`clock.value < 600.0s` in period 1) agrees in
     **`332/332` (`100.00%` >= `98%`)** goals (naive `minute <= 10` misclassifies two 11th-minute goals at
     `608.0s` and `646.0s`, giving `330/332` = `99.40%`). Sorting `goals.parquet` by `minute` reproduces
     ESPN's full goal-scoring team sequence in **`73/73` (`100.00%` >= `99%`)** matches (unsorted raw
     `goals.parquet` groups `home` before `away`, agreeing in `36/73` = `49.32%`). Task 20 is cleared to
     use Understat minutes with `minute <= 9` and sorted `goals.parquet`.
20. **Goal-timing and half markets backtest** (PRE-REGISTERED 2026-11-07, before results; research
   backtest only, `python -m src.timing_half_markets_study`):
   - Module `engine/src/timing_half_markets_study.py`, report
     `engine/reports/timing_half_markets_study.md`, tests in
     `engine/tests/test_timing_half_markets_study.py`.
   - Markets: `first_goal_home`, `first_goal_away`, `interval_10_home`, `interval_10_draw`,
     `interval_10_away` (5 main leagues, goal minutes from reconciled `goals.parquet` and
     `matches.parquet` 2014/15+, only if task 19 passes; otherwise `INSUFFICIENT`);
     `home_score_both_halves`, `away_score_both_halves`, `home_win_both_halves`,
     `away_win_both_halves`, `home_fh_over_0.5`, `away_fh_over_0.5`, `home_sh_over_0.5`,
     `away_sh_over_0.5` (all 9 live leagues, HT/FT scores 2014/15+).
   - Raw probability from `accumulators.bookmaker_implied` lambdas (league rho), as in task 16:
     first-half share `s` and 10-minute share `w` (fraction of all goals scored before `10:00`) per
     league from EARLIER seasons only; each team's goals in a period ~ `Poisson(share * lambda)`,
     independent; `first_goal_home = lambda_h / (lambda_h + lambda_a) * (1 - P(no goal))` (mirror for
     `first_goal_away`). Outcomes from goal order / HT-FT.
   - Synthetic known-answer tests before real data (fixed lambdas: exact formulas, and a simulated
     league where the answer is known).
   - Calibration and judgement: Platt (`LogisticRegression(C=1.0)` on `logit(raw)`) per league x
     market, walk-forward by season; `market_gates.evaluate` unchanged (one-sided C1-C4, >= 300 legs,
     seed 20261029), `bookmaker_probability = raw`. Judged on `2024/25+` (primary) AND on
     `2019/20-2023/24` (replication, each season scored with a calibrator fitted on earlier seasons
     only). `"Strong candidate"` = `PASS` in both periods; otherwise stays out. No live change.
   - Result (DONE 2026-11-07, `reports/timing_half_markets_study.md`):
     - **Timing markets** (5 main leagues x 5 markets = 25 pairs, Understat `goals.parquet` after Task 19
       PASS, dropping 3 matches with earliest-minute home/away ties out of 20,305): Primary `2024/25+`
       **25 PASS / 0 FAIL**; Replication `2019/20-2023/24` **24 PASS / 1 FAIL** (`LIGUE1 first_goal_home`);
       **24 / 25 Strong candidates** (`PASS` in both periods, pending real Betpawa prices).
     - **Team-half markets** (9 live leagues x 8 markets = 72 pairs, `HTHG`/`HTAG` & `FTHG`/`FTAG`):
       Primary `2024/25+` **68 PASS / 4 FAIL** (`EPL home_sh_over_0.5`, `LALIGA away_win_both_halves`,
       `JUPILER away_win_both_halves`, `JUPILER away_sh_over_0.5`); Replication `2019/20-2023/24`
       **61 PASS / 11 FAIL**; **58 / 72 Strong candidates** (`PASS` in both periods, pending real Betpawa
       prices).
     - **Combined**: **82 / 97 Strong candidates** (`PASS` in both periods), **15 stay out**.
21. **Replication of tasks 16 and 17 on 2019/20-2023/24** (PRE-REGISTERED 2026-11-07, before results;
   research backtest only, `python -m src.replicate_tasks_16_17`):
   - Module `engine/src/replicate_tasks_16_17.py`, report
     `engine/reports/tasks_16_17_replication.md`, tests in
     `engine/tests/test_replicate_tasks_16_17.py`.
   - Re-judge the markets of task 16 (9 leagues x 6 half markets = 54 pairs) and task 17 (5 main
     leagues x 5 UP markets = 25 pairs) on `2019/20-2023/24` with the exact same code and rules (no
     other change; each season calibrated on earlier seasons only with `LogisticRegression(C=1.0)` on
     `logit(raw)`, judged with `market_gates.evaluate` unchanged, seed 20261029).
   - Report `PASS`/`FAIL` per pair across both periods (`2024/25+` and `2019/20-2023/24`); `"Strong
     candidate"` = `PASS` in both periods. Do not change the earlier reports' numbers. No live change.
   - Result (DONE 2026-11-07, `reports/tasks_16_17_replication.md`):
     - **Task 16 replication** (9 leagues x 6 half markets = 54 pairs): Primary `2024/25+` **49 PASS /
       5 FAIL**; Replication `2019/20-2023/24` **48 PASS / 6 FAIL** (`LALIGA sh_over_1.5`,
       `LALIGA home_win_either_half`, `PRIMEIRA fh_over_0.5`, `PRIMEIRA fh_over_1.5`,
       `SUPERLIG fh_over_0.5`, `SUPERLIG fh_over_1.5`); **44 / 54 Strong candidates** (`PASS` in both
       periods, pending real Betpawa prices).
     - **Task 17 replication** (5 main leagues x 5 UP markets = 25 pairs): Primary `2024/25+` **24 PASS /
       1 FAIL** (`EPL home_2up`); Replication `2019/20-2023/24` **25 PASS / 0 FAIL**; **24 / 25 Strong
       candidates** (`PASS` in both periods, pending real Betpawa prices).
     - **Combined**: **68 / 79 Strong candidates** (`PASS` in both periods), **11 stay out**. Earlier
       reports (`reports/half_markets_study.md`, `reports/up_markets_study.md`) unchanged.
22. **Simulated Betpawa-price value check** (PRE-REGISTERED 2026-11-07, before results; clearly
   labelled `SIMULATED`, never `"real prices"`, `python -m src.simulated_value_study`):
   - Module `engine/src/simulated_value_study.py`, report `engine/reports/simulated_value_study.md`,
     tests in `engine/tests/test_simulated_value_study.py`.
   - From `engine/data/live/prices` (last pre-kickoff snapshot per match) and the archived consensus
     fair probabilities (same reconstruction as task 15), compute per research market the ratio
     `r = (1 / Betpawa odds) / raw_consensus_probability`. Report median, 25th and 75th percentile,
     and `n`. Fewer than 50 priced matches for a market = `INSUFFICIENT` for that market.
   - For each market with `r` (`n >= 50`), over the historical matches of tasks 16/17/20 (`2014/15+`):
     simulated return per unit = `mean(won / (raw * r)) - 1`, with 95% CI by bootstrap of whole days
     (2,000 resamples, seed 20261029), pooled and per league, also at the 25th and 75th percentile `r`
     (sensitivity).
   - Decision rule: report only. A market whose CI lower bound is above 0 at the median `r` AND the
     75th percentile `r` becomes `"priority for the real-price test"`; nothing enters slips from this
     task.
   - Result (DONE 2026-11-07, `reports/simulated_value_study.md`, **SIMULATED** only):
     - Checked all 30 `RESEARCH_MARKETS`: **17 markets meet `n >= 50`** priced matches (`11` from Tasks
       16/17 with `n = 52–71` and `6` from Tasks 10/15 with `n = 163–171`), while **13 markets are
       `INSUFFICIENT` (`n < 50`)** (`interval_10_draw` has `n = 41` in the 5 main leagues where 10-minute
       share `w` is defined from Understat `goals.parquet`, and the 12 newly added Task-18 markets have
       `n = 0`).
     - Observed median `r = (1 / Betpawa odds) / raw_consensus_probability`: lowest on 2UP (`away_2up`
       `0.9980`, `home_2up` `1.0059`, `n = 71`), `sh_over_0.5` (`1.0238`), `fh_over_0.5` (`1.0316`),
       `home_over_0.5` (`1.0326`), `away_over_0.5` (`1.0348`), `dc1up_12` (`1.0390`), `sh_over_1.5`
       (`1.0418`), `dnb_home` (`1.0446`), `dnb_away` (`1.0552`), `home_over_1.5` (`1.0628`), `dc1up_1x`
       (`1.0669`), `dc1up_x2` (`1.0733`), `away_over_1.5` (`1.0735`), `fh_over_1.5` (`1.0804`),
       `home_win_either_half` (`1.0806`), `away_win_either_half` (`1.0919`).
     - Over `2014/15+` historical matches (2,000 whole-day bootstrap resamples, `SEED = 20261029`),
       `home_2up` has a positive **SIMULATED** pooled return at `p25 r` (`+0.0243`, 95% CI `+0.0074` to
       `+0.0419`), but at `median r` (`-0.0207`, CI `-0.0368` to `-0.0042`) and `p75 r` (`-0.0401`, CI
       `-0.0562` to `-0.0243`) its CI lower bound is below 0. **0 markets** have a 95% CI lower bound `> 0`
       at both `median r` and `p75 r` (**no market flagged as priority**; report only, no live change).

23. **Extra research leagues price collection and settlement** (PRE-REGISTERED 2026-11-08, before code or results):
   - Scope: Collect Betpawa prices for the 30 RESEARCH_MARKETS on 7 extra leagues (E1 Championship,
     I2 Serie B, D2 2. Bundesliga, F2 Ligue 2, SP2 Segunda, G1 Greece Super League, SC0 Scottish
     Premiership) for RESEARCH ONLY to reach the 300 settled legs threshold sooner.
   - Isolation: These 7 leagues must NEVER appear in predictions, slips, best picks, the web app,
     tables, health checks, or calibrations. The owner explicitly excluded them from betting.
     Research collection failure must fail safely (log one line and continue); a crash in research
     collection must never alter main predictions or live pipeline output.
   - Storage:
     - Prices: engine/data/live/research/prices/<EAT date>.csv (snapshot at most once per hour; skip
       if latest snapshot is < 55 minutes old; only events kicking off within next 48 h).
     - Each price row records: snapshot time (EAT/UTC), league, home team, away team, kickoff, 30 research
       markets, Betpawa 1X2 (including draw) and over/under 2.5, and football-data consensus average odds
       (AvgH, AvgD, AvgA, Avg>2.5, Avg<2.5) from fixtures.csv.
     - Settlement: engine/data/live/research/results.csv from ESPN completed event summaries (FT score,
       HT score, goal minutes/clock seconds).
   - Settlement rules:
     - Score markets settled from FT / HT scores.
     - 10-minute interval settled from ESPN clock seconds in period 1 (< 600 s = first 10 minutes).
     - UP markets settled per task 17 corrected rules.
     - Half markets settled per task 16 rules.
   - Reporting: python -m src.research_status writes engine/reports/research_status.md tabulating
     settled priced legs count across live 9 leagues, research 7 leagues, and total vs 300 target.
   - Implementation & Verification (2026-11-08):
     - Identified Betpawa competition IDs: E1 (12101), I2 (12241), D2 (12091), SP2 (12142), G1 (12332), SC0 (12281). F2 verified with 0 upcoming events / no active competition on Betpawa (safely set to None).
     - Verified ESPN slugs: eng.2, ita.2, ger.2, fra.2, esp.2, gre.1, sco.1.
     - Saved 6 real trimmed Betpawa event responses as test fixtures in `engine/tests/fixtures/research_leagues/`.
     - Built `engine/src/research_aliases.json` with 225 exact, verified team name mappings across Betpawa, football-data, and ESPN.
     - Implemented `engine/src/research_leagues.py` (collection with 48h horizon and >= 55 min debounce; settlement from ESPN scoreboard and summaries with 100% HT and goal-minute resolution).
     - Integrated fail-safe call into `engine/src/predict.py` (reusing `_fixtures_csv()`).
     - Implemented `engine/src/research_status.py` (report written on demand to `engine/reports/research_status.md`).
     - Initial live run stats: 493 Betpawa prices collected across 17 upcoming matches in 5 leagues (96.7% candidate market coverage); 34 completed matches settled across 7 leagues with 100% HT score and goal-minute resolution.
     - Settled priced legs: all 30 candidate markets currently have < 300 settled priced legs (highest: away_over_1.5: 121, home_over_1.5: 121, away_over_0.5: 119, home_over_0.5: 116, dnb_home: 101, dnb_away: 101 in live leagues; 0 in research leagues as the 17 priced matches have not yet kicked off). Status: INSUFFICIENT for all 30 markets; live betting unchanged.
     - Test verification: 7 dedicated unit tests pass in `tests/test_research_leagues.py`. Full test suite passes: 188 passed, 0 failures. No research league touches predictions.json, slips, best picks, tables, or models.
   - Claude review (2026-11-08), fixes before merge:
     - Consensus over/under columns were always empty (`itertuples()` renames `Avg>2.5`/`Avg<2.5`);
       now read as dict rows (`consensus_lookup`, tested). Real run: 17 matches, 494 rows, AvgH and
       Avg>2.5 filled on 100% of rows.
     - Goal-time markets (first goal, 10-minute interval, 1UP/2UP) are settled only when ESPN's goal
       list is complete (every goal has a side and per-side counts equal the final score); goals are
       sorted by period and clock first. Half markets need 0 <= HT <= FT. Otherwise unsettled.
     - Settlement now asks ESPN one day at a time (date ranges return HTTP 400), backfills from
       2026-10-25 (first Betpawa research price file), then looks back 3 days; at most every 3 hours
       and 150 ESPN requests per run. It also settles the 9 live leagues (team names via
       `lineups.event_teams`), research markets only, because nothing settled their logged
       half/timing/UP prices before. The live archive, slips and models are untouched.
     - Results keyed by ESPN match id; the status report matches price to result by league, teams
       and kickoff day (Scottish teams meet up to 4 times a season).
     - Added verified SP2 names (Andorra, Castellon, Eibar, Granada, Mallorca, Tenerife; Betpawa names
       only where seen). The status report is a counter only; generated time is EAT; single copy.
     - `predict.py` calls only `run_research_safely`, which catches each step separately (tested).
   - Verification (2026-11-08): ESPN backfill recorded 316 matches in 16 leagues, all with HT and
     a complete goal list; against football-data 2026/27 files, FT and HT agree on 175/175
     comparable matches (the rest not yet in football-data). Ligue 2 (F2) has no Betpawa
     competition today, so it has results but no prices.

24. **No identical leg on two slips** (PRE-REGISTERED 2026-11-22, before any result; owner's request: "the
   same match with the same pick on several slips kills them all together"; research only,
   `python -m src.distinct_legs_study`, tests `tests/test_distinct_legs_study.py`).
   - Pool exactly as task 14 (`diversity_study.load_legs`, five leagues, 2024/25+, gate FAILs and under
     2.5/3.5 excluded). A = live (independent `best_slip` per tier). D = Safe as A; Medium and Big may
     reuse a match but never the same match AND market already on an earlier slip (a match can return
     with a different bet, e.g. win on one slip and double chance on another).
   - Primary: return per unit staked `won * total_odds - 1` on matched day/tier pairs offered by both;
     D - A with 95% CI from 2,000 whole-day bootstrap resamples, seed 20261122. Secondary: all-loss day
     share, mean matches shared between slips per day, per-tier predicted/actual with Wilson CIs.
   - Adopt D only if D - A >= 0, CI lower bound >= -0.01 and D all-loss share <= A's; otherwise KEEP A.
   - Limit: the backtest pool has only the five main leagues, the live app now has nine.
   - Result (DONE 2026-11-22, `reports/distinct_legs_study.md`): **KEEP A**. Matched return D - A -0.0257
     per unit (95% CI -0.1519 to +0.0942, 955 matched slips): no clear difference, the CI is far too wide
     to say D is better or worse. All-loss days fell from 47.8% to 41.3% and shared matches per day from
     4.10 to 3.19, so D does spread the risk, but no return gain is shown. Predicted vs actual win rates
     are close in both variants. Made LIVE on 2026-11-22 as the owner's product decision (see change log). `diversity_study.load_legs` now names the five main
     leagues explicitly (`MAIN_LEAGUES`), because `LEAGUES` grew to nine and only five have a legs table.
   - Live overlap measured 2026-11-22 from the archive (17 slip days): 2 to 4 matches sit in every one of
     the day's slips on most days (e.g. 22 Nov: 8 matches, 4 on 2+ slips).
25. **Slip leg quality: minimum leg probability and tighter leg caps** (PRE-REGISTERED 2026-11-23, before
    any result; research only, `python -m src.leg_quality_study`, report `engine/reports/leg_quality_study.md`,
    tests `engine/tests/test_leg_quality_study.py`).
    - Motivation (owner observation on 43 settled live slips, 24 Oct - 22 Nov 2026): 30 lost, 29 of those
      contained a leg with probability < 0.70, and 19 lost on exactly one leg. To reach each tier's minimum
      odds from 1.05-1.30 legs, `accumulators.best_slip` often adds a weaker leg. Test whether restricting
      weak legs or tightening leg caps improves return without shrinking calibration.
    - Pool: `diversity_study.load_legs()` (five main leagues: EPL, LALIGA, SERIEA, BUNDES, LIGUE1; test
      seasons 2024/25+; gate FAILs excluded; odds >= 1.05), additionally excluding `under_2.5` and `under_3.5`,
      grouped by calendar day (`date.dt.strftime("%Y-%m-%d")`).
    - Variants (all per day, tiers selected via `accumulators.best_slip`):
      - `A` (baseline): current independent `best_slip` per tier (`TIERS`: Safe 2.5-3.5 / 2-4 legs,
        Medium 3.5-8.0 / 3-6 legs, Big 8.0-12.0 / 4-8 legs).
      - `L` (leg floor >= 0.70): exclude any leg with `probability < 0.70`; independent `best_slip` per tier;
        a tier with no valid slip is not offered.
      - `F` (fewer-legs cap): cap max legs at Safe 3, Medium 4, Big 6 (`Tier("safe", 2.5, 3.5, 2, 3)`,
        `Tier("medium", 3.5, 8.0, 3, 4)`, `Tier("big", 8.0, 12.0, 4, 6)`); otherwise as `A`.
      - `D` (distinct legs, now live in `predict.build_slips`): `A` except no identical `match_key + "|" + market`
        may repeat on a later tier (Safe -> Medium -> Big).
    - Primary metric: return per unit staked (`won * total_odds - 1`) on matched `(date, tier)` pairs offered
      by BOTH the challenger variant and `A` (so no variant can win by betting less). For each challenger `V`
      in `(L, F, D)`, compute `V - A` with a 95% CI from 2,000 whole-day bootstrap resamples (ratio of
      resampled day sums to resampled day slip counts), fresh RNG seed `20261123` per comparison.
    - Secondary metrics (reported, not deciding): per-tier predicted vs actual win rate with Wilson 95% CIs;
      number of slips offered per tier; all-loss-day share (fraction of offered days with >= 1 slip on which
      every offered slip lost; also report raw all-loss days / offered days / total pool days); difference in
      offered days vs `A`; how often each tier becomes unavailable under `L` (and `F`, `D`).
    - Decision rule: adopt a challenger `V` only if its matched return point estimate `V - A >= 0` AND its
      95% CI lower bound `>= -0.01` AND its all-loss-day share (on offered days) `<= A`'s. If multiple pass,
      choose the highest point estimate; otherwise **KEEP A**. Research only: no live changes in this task.
    - Descriptive checks (not deciding): win rate of legs by probability band (`<0.50`, `0.50-0.60`,
      `0.60-0.70`, `0.70-0.80`, `0.80-0.90`, `>=0.90`) with `n`, mean predicted probability, actual win rate,
      and Wilson 95% CI in (i) the backtest pool (all eligible legs and legs selected by `A`) and (ii) the
      live archive (`web/public/data/archive`, read-only: settled slip legs and settled archived slip-market
      predictions) to compare the live pattern against the backtest.
    - Known-answer synthetic tests before real data: (1) `L` never selects a leg `< 0.70` and omits tiers
      without a valid slip; (2) `F` never exceeds the leg cap (Safe 3, Medium 4, Big 6); (3) identical
      variants yield identical slips and zero difference; (4) `D` never repeats `match_key + "|" + market`.
    - Result (DONE 2026-11-23, `reports/leg_quality_study.md`; research only, no live changes):
      - Pool: 31,571 eligible legs across 3,850 matches and 402 calendar days (5 main leagues, 2024/25+,
        estimated 7% retail-margin odds).
      - `L` (`p >= 0.70`): **FAIL**. Matched return `L - A = -0.0860` per unit (95% whole-day bootstrap CI
        `[-0.3148, +0.1406]`, 596 matched slips across 251 days, 585 selections changed). Offered-day
        all-loss share rose from `52.32%` (`A`) to `64.14%` (`L`), and `L` lost 116 offered days (`-31.6%`
        of Safe, `-40.9%` of Medium, `-41.9%` of Big days; 151 zero-offer days vs 35 for `A`). Requiring
        `p >= 0.70` at the same tier odds forces more legs per slip (Safe 3.75 vs 2.21, Medium 4.97 vs 3.06,
        Big 7.85 vs 4.06), compounding the margin and reducing predicted and actual win rates (Safe actual
        `32.67%` vs `37.87%`, Medium `25.13%` vs `28.48%`, Big `10.39%` vs `9.43%`).
      - `F` (Safe <= 3, Medium <= 4, Big <= 6): **FORMALLY PASSES (`ADOPT F`) WITH MAJOR CAVEAT**. Matched
        return `F - A = +0.0026` (95% CI `[-0.0000, +0.0080]`, 955 matched slips across 367 days);
        offered-day all-loss share `52.04%` vs `A`'s `52.32%` (191 vs 192 days). However, `A` exceeded `F`'s
        caps on only **5 of 955 slips** (5 Safe > 3, 0 Medium > 4, 0 Big > 6), changing only 5 selections
        and 2 payouts (1 Safe slip flipping loss to win), because uniform 7% backtest margin already favours
        short slips. `F` is effectively untested for Medium/Big in this pool; no live change made.
      - `D` (distinct legs, live since 2026-11-22 as product decision): **FAIL** on return rule (`D - A =
        -0.0257`, 95% CI `[-0.1474, +0.0922]`, 955 matched slips, 483 changed), while offered-day all-loss
        share fell from `52.32%` to `45.23%` (all-pool-days `47.76%` -> `41.29%`, matching task 24).
      - Descriptive calibration by probability band: live archive (`2026-10-24` to `2026-11-22`, 43 settled
        slips: 13 won, 30 lost, 29 with a `< 0.70` leg, 19 lost by 1 leg; 172 slip legs) shows 0.60-0.70 at
        `58.62%` vs `65.34%` predicted (`n=29`, Wilson `40.74%-74.49%`) and 0.70-0.80 at `67.65%` vs `76.23%`
        (`n=34`, Wilson `50.84%-80.87%`), while `0.80-0.90` won `89.74%` (`n=39`) and `>=0.90` won `97.37%`
        (`n=38`). Against all 2,648 settled live fixture slip-market predictions (`0.60-0.70`: `65.54%` vs
        `64.94%`, `n=325`; `0.70-0.80`: `76.58%` vs `74.92%`, `n=538`) and the 31,571-leg backtest pool
        (`0.60-0.70`: `65.98%` vs `65.45%`, `n=4,636`; `0.70-0.80`: `75.19%` vs `74.60%`, `n=7,234`), all
        bands are well calibrated; `A`'s selected backtest legs show only mild winner's curse in `0.60-0.70`
        (`63.43%` vs `65.33%`, `n=711`, Wilson `59.83%-66.89%`).
26. **Team over 1.5 / over 2.5 goals tendencies** (PRE-REGISTERED 2026-11-23, before any result; research
    only, `python -m src.team_goals_tendency_study`, report `engine/reports/team_goals_tendency_study.md`,
    tests `engine/tests/test_team_goals_tendency_study.py`).
    - Motivation: owner saw social-media claims that specific teams are "profitable" for over 1.5 / over 2.5
      goals. Test honestly using the walk-forward method of `src/team_tendency_study.py`.
    - Data: five main leagues (`EPL`, `LALIGA`, `SERIEA`, `BUNDES`, `LIGUE1`) pooled from `matches.parquet`,
      seasons 2014/15 onwards, dropping rows missing average odds (`avg_odds_home`, `avg_odds_draw`,
      `avg_odds_away`, `avg_odds_over25`, `avg_odds_under25`) or `home_goals`/`away_goals`.
    - Markets (decided separately): `over_1.5` (`home_goals + away_goals > 1.5`) and `over_2.5`
      (`home_goals + away_goals > 2.5`), one row per match. Bookmaker probability `p` = de-margined average
      odds read through `accumulators.bookmaker_implied(..., league_rho(league))`.
    - Features (strictly no look-ahead): for each team in each league, mean `(outcome - bookmaker probability)`
      over its previous 38 league matches (home and away combined, `MIN_HISTORY = 10`, else `0.0`), giving
      `r_home` (home team's own past residual) and `r_away` (away team's / opponent's past residual) per match.
    - Primary evaluation: for each season `S` from `2017/18` onwards, fit on seasons `2015/16 .. S-1`
      baseline `won ~ 1 + logit(p)` vs challenger `won ~ 1 + logit(p) + r_home + r_away`, and score season `S`.
      Metric: paired per-match log-loss gain `loss(base) - loss(challenger)` (positive = challenger better),
      95% CI from 2,000 whole-day bootstrap resamples, seed `20261123`.
    - Secondary evaluation (live-era probabilities, 2024/25+): `accumulator_legs.parquet` across the five
      leagues using `market_gates.gate_column` (`blended` for EPL, `market` for the other four), filtered to
      `over_1.5` and `over_2.5`, merged with `(r_home, r_away)` from historical matches; fit on the first 60%
      of calendar days, score the last 40% with `p = live_p`, same paired log-loss gain and 95% whole-day
      bootstrap CI (2,000 resamples, seed `20261123`).
    - Decision per market: **USE** only if the primary 95% CI lower bound `> 0` AND the live-era secondary
      gain `> 0`; otherwise **DO NOT USE** (report that social-media "profitable team" lists are in-sample
      selection / noise, without reproducing their figures).
    - Secondary diagnostics (reported, not deciding): per-league primary gains, logistic coefficients by
      season and in secondary, and season-to-season persistence correlation `r` of a team's season residual
      (`>= 30` matches in consecutive seasons).
    - Known-answer synthetic tests before real data: (1) planted team goals tendency (`effect = 0.5`) yields
      primary CI lower bound `> 0`; (2) zero tendency (`effect = 0.0`) yields primary CI lower bound `<= 0`;
      (3) no look-ahead (perturbing a future match outcome leaves all earlier `r_home`/`r_away` unchanged).
    - Result (DONE 2026-11-23, `reports/team_goals_tendency_study.md`; research only, no live changes):
      - `over_1.5`: **DO NOT USE**. Primary (`2017/18+`, 16,455 matches, 1,695 days): paired log-loss gain
        `-0.00002` (95% whole-day CI `-0.00033` to `+0.00031`). Secondary (`2024/25+` live probabilities,
        1,422 matches, 161 days): gain `-0.00061` (95% CI `-0.00190` to `+0.00065`). Season-to-season
        persistence `r = 0.004` (886 team-season pairs).
      - `over_2.5`: **DO NOT USE**. Primary (`2017/18+`, 16,455 matches, 1,695 days): paired log-loss gain
        `-0.00018` (95% whole-day CI `-0.00039` to `+0.00001`). Secondary (`2024/25+` live probabilities,
        1,466 matches, 161 days): gain `-0.00011` (95% CI `-0.00089` to `+0.00066`). Season-to-season
        persistence `r = 0.085` (886 team-season pairs).
      - Social-media lists of "profitable" over 1.5 / over 2.5 teams are in-sample selection; bookmaker
        prices already reflect teams' scoring rates, so past residuals do not beat the odds out of sample.

27. **Daily Trial slip design, margin check and dry run** (PRE-REGISTERED 2026-11-23, before any result;
    research and dry run only, `python -m src.trial_slip --dry-run`, module `engine/src/trial_slip.py`,
    report `engine/reports/trial_slip_dryrun.md`, tests `engine/tests/test_trial_slip.py`; note: tasks 25
    and 26 live on unmerged branch `gemini/slip-leg-quality`).
    - Owner decision (2026-11-23): design one extra daily "Trial" slip, separate from Safe/Medium/Big (which
      stay unchanged), built only from markets that passed backtests but are not yet allowed in main slips
      (they need >= 300 settled Betpawa-priced legs). Purposes: (1) see whether these markets survive being
      selected by the slip search (winner's curse), which average accuracy cannot show; (2) use them earlier,
      labelled Trial; (3) see real slip behaviour with real prices. Stake cap fixed at `0.01` (1% of balance)
      per Trial slip. Does not collect more data than research price logging already does, and does not prove
      profit. Nothing goes live in this task.
    - Margin check (read-only, no model): from `engine/data/live/prices` (main nine leagues) and
      `engine/data/live/research/prices` (research leagues), last logged snapshot strictly before kick-off per
      match, compute overround `sum(1 / odds) - 1` for every complete mutually exclusive outcome set logged
      (`1X2`, `over/under 2.5`, `DNB two-way`, `10-minute interval 1X2`, plus any other verified complete set
      present in the logged columns). For markets with no complementary price logged (e.g. first-half over 0.5,
      team overs, 2UP, DC 1UP, first goal, win either half, team-half markets), report `"margin not measurable"`
      and the count of logged matches. Report `n`, `mean`, `10th` and `90th` percentile per market and per
      league group (`main nine` vs `research leagues`).
    - Eligible list: parse exact league x market PASS lists from `engine/reports/new_markets_study.md`,
      `engine/reports/half_markets_study.md`, `engine/reports/up_markets_study.md`,
      `engine/reports/timing_half_markets_study.md`, and `engine/reports/tasks_16_17_replication.md`. A pair is
      TRIAL-ELIGIBLE only if it PASSED in the original study AND in the replication period (`2019/20-2023/24`,
      the reports' "Strong candidates") and is not FAIL/INSUFFICIENT in any backtest report. Copy every
      eligible pair into the report with source file and line number. Exclude Draw No Bet in v1 (a draw refunds
      the leg at odds 1.00; slip maths not implemented) and exclude Task 10 team overs in v1 because no
      replication-period report exists in the repo (document both exclusions with exact source lines).
    - Live probability: reuse each study's exact raw-probability function (`half_markets_study`,
      `up_markets_study`, `timing_half_markets_study`) and walk-forward Platt calibrator
      (`LogisticRegression(C=1.0)` on `logit(raw)`, fitted on seasons strictly before the current season,
      `< "2026/27"`), driven by `accumulators.bookmaker_implied` on the cached fixture's fair 1X2 and
      over/under 2.5 `market_probability` with `market_live.league_rho(league)`. Drop any market whose
      probability cannot be reproduced exactly from data available at run time and report why; never create a
      new model.
    - Build & dry run: `accumulators.Tier("trial", 3.0, 5.0, 2, 4)` selected via `accumulators.best_slip` on
      a pool containing only TRIAL-ELIGIBLE legs with a real Betpawa price (`odds >= 1.05`), one leg per match,
      excluding any leg whose `match + market` is already on that day's Safe/Medium/Big slips. Each leg and the
      slip carry `"trial": True`, the Step-2 margin figure where measurable (else `None`), and `stake_cap = 0.01`.
      `python -m src.trial_slip --dry-run` reads cached `web/public/data/predictions.json` and logged pre-kickoff
      Betpawa prices (read-only) and writes ONLY `engine/reports/trial_slip_dryrun.md`; never modifies
      `web/public/data` or `engine/data/live`, and does not import or modify anything that publishes.
    - Pre-registered judgement rules (for later live evaluation; do not change after seeing results):
      - **PROMOTION** of a league x market to main slips: unchanged existing rule (>= 300 settled priced legs,
        one-sided level check passes, `pair_monitor` not paused).
      - **PAUSE** of the whole Trial: after >= 30 settled Trial slips, if actual win rate is below predicted
        with one-sided `z < -2.5` (`z = (wins - sum p) / sqrt(sum p(1 - p))`), pause it.
      - **Report every 30 Trial slips**: predicted vs actual win rate with Wilson 95% CI, return per unit
        staked, per-market leg results, and the share of days every slip (main + Trial) lost.
    - Known-answer tests before real data: (1) pool with no eligible legs -> no Trial slip; (2) Trial slip
      legs never repeat a `match + market` of Safe/Medium/Big; (3) legs are only from the eligible list;
      (4) total odds always in `3.0-5.0` and `2-4` legs, one leg per match; (5) `stake_cap` is `0.01` and
      `"trial": True` is set on slip and legs; (6) running `--dry-run` leaves `git status` for
      `web/public/data` and `engine/data/live` unchanged.
    - Result (DONE 2026-11-23, `reports/trial_slip_dryrun.md`; research and dry run only, no live changes):
      - **Margin check** (last pre-kickoff snapshot, `sum(1/odds) - 1`):
        - Main nine (`engine/data/live/prices`): `over_under_2.5` `n=278`, mean `+4.01%` (`p10 +3.87%`,
          `p90 +4.18%`); `dnb` `n=246`, mean `+5.01%` (`+4.83%`, `+5.25%`); `interval_10_1x2` `n=41`, mean
          `+7.01%` (`+6.78%`, `+7.26%`); `1x2` not measurable (`draw` not in `SLIP_MARKETS`).
        - Research leagues (`engine/data/live/research/prices`): `1x2` `n=45`, mean `+3.82%` (`+1.96%`,
          `+5.75%`); `over_under_2.5` `n=45`, mean `+4.74%` (`+3.93%`, `+6.00%`); `dnb` `n=45`, mean
          `+5.18%` (`+4.85%`, `+5.75%`).
        - All 35 other logged markets (no complete complementary set logged) reported as `margin not
          measurable` with exact logged match counts.
      - **AMENDMENT 2026-11-23 (owner decision, Claude audit):** `home_2up` and `away_2up` are EXCLUDED from
        Trial v1 until they have 300 settled real-priced legs. Reasons: Betpawa's 2UP price showed near-zero
        margin (29 matches), the simulated-price check found no edge, and the dry-run 2UP leg's calibrated
        probability sat 4.5 points above its raw value (winner's-curse risk). Eligible list is now
        **141 pairs across 22 markets** (the 150/24 figures below are as first reported, before this change).
      - **Eligible list**: **150 TRIAL-ELIGIBLE pairs** across 24 distinct markets (`task16_half` 44,
        `task17_up` 24, `task20_timing` 24, `task20_team_half` 58), all Strong candidates (`PASS` in both
        `2024/25+` and `2019/20-2023/24`) with exact `file:line` references. Excluded in v1: Draw No Bet
        (10 pairs; draw-refund `1.00` slip maths not implemented), Task 10 team overs (20 pairs; 19 passed
        `2024/25+` but have no `2019/20-2023/24` replication report in `engine/reports/`, plus `SERIEA
        home_over_0.5` FAIL), and 26 other FAIL pairs across Tasks 16, 17, and 20.
      - **Live probability**: 0 eligible markets dropped; exact study raw functions and walk-forward Platt
        calibrators (`< 2026/27`) reproduced from cached fixture fair 1X2 + O/U 2.5 probabilities.
      - **Dry run** (`2026-11-23`, cached `predictions.json` generated `2026-11-23 07:02 EAT`, 4 fixtures,
        63 priced eligible candidate legs across 4 matches): selected 2-leg Trial slip @ **3.05**
        (`trial: true`, `stake_cap: 0.01`, predicted win **34.12%**, EV `+0.0405`, margin not measurable):
        `LALIGA` Levante v Elche `home_sh_over_0.5` @ `1.58` (raw `0.5943`, cal `0.6133`) + `SERIEA` Monza
        v Fiorentina `away_2up` @ `1.93` (raw `0.5111`, cal `0.5564`).
28. **Live Trial slip wiring (cached calibrators, safe pipeline hook, settlement, and Bets UI)**
    (PRE-REGISTERED 2026-11-23 on branch `gemini/trial-live`, before writing code).
    - Goal: run the Task 27 Trial slip in the daily pipeline without slowing it (<= 20 s budget), without
      any chance of breaking or altering main Safe/Medium/Big slips, and display it as a separate Trial
      card on the Bets screen. Unchanged standing rules from Task 27: `home_2up`/`away_2up`, Draw No Bet,
      and Task 10 team overs stay excluded (141 eligible pairs across 22 markets); stake cap fixed at 1%
      (`0.01`); Trial legs never repeat a `match + market` from Safe/Medium/Big; pause rule locked at
      `>= 30` settled Trial slips with one-sided `z < -2.5`.
    - Step 1 (Cached calibrators): add `python -m src.trial_slip --refit` fitting all live leagues with
      the exact Task 27 walk-forward functions (seasons `< current_season` only) and saving pure numeric
      JSON (`coef`, `intercept`, `rho`, `shares`, `season`, `fitted_at_eat`, `data_last_match_date` — no
      pickles) to `engine/data/processed/trial_calibrators.json`. Add `load_calibrators(current_season)`
      returning `None` if missing, unreadable, or built for another season. Daily runs never refit.
      Known-answer test: cached predictions match `fit_league_calibrators` to `<= 1e-9` on the same input.
      Run `--refit` once and commit `engine/data/processed/trial_calibrators.json`.
    - Step 2 (Pipeline hook in `src/predict.py`, minimal diff): after `build_slips` for each day, call
      `trial_slip.build_day_trial(...)` wrapped in `try/except` and a 20-second timeout budget. On any
      error, missing/stale cache, or Trial PAUSED status, log one line and continue with no Trial slip.
      Output goes under a separate `trial_slip` key on each day object in `predictions.json` (never inside
      `slips`) and under `trial_slip` in `web/public/data/archive/<day>.json`. Use real Betpawa prices
      (`odds >= 1.05`) from the same Betpawa snapshot as the main slips. Freeze once final or once the
      day's first Trial leg kicks off via a separate `engine/data/live/trial_history.json` mirroring
      `update_history`/`displayed_slips` so main `slip_history.json`, `history`, `health`, `clv`, and
      `realised` stay completely untouched. Acceptance tests: `predict.py --no-refresh` with Trial ON vs
      OFF produces byte-for-byte identical `slips` and every other existing key; forced exception inside
      Trial still publishes main slips cleanly; extra runtime `< 20` seconds.
    - Step 3 (Settlement): settle Trial legs from `engine/data/live/research/results.csv` matched by
      `(league, home, away)` and kickoff date (within 1 day). Missing/unverified outcomes stay pending;
      a source outage never resets a known outcome. Slip wins only if every leg won. Hook into both
      `predict.py` and `settle_results.py` (fail-safe). Tests using real rows from `results.csv`.
      Extend `evaluate_trial_pause` to read settled Trial slips from `trial_history.json` and suppress
      publishing when `PAUSED`.
    - Step 4 (App `web/`): add ONE separate frosted-glass `Trial` card on the Bets screen below the three
      tiers (`UpcomingDay` and `PastDay`), clearly labelled `Trial`, `max stake 1% of balance`, and
      `Testing new markets. Not proven.`, showing legs, odds, probability, and settled status. Leave
      Safe/Medium/Big, Money, settlement, and notifications untouched. Render nothing and error-free when
      `trial_slip` is absent. Verify with `npm run build` and `npm run check:e2e` at 375px in light and
      dark (with screenshots checked), plus a check that the page is unchanged when `trial_slip` is absent.
    - Workflow files (`.github/workflows/*`): do not edit; report whether any change is needed and why.
    - Result (DONE 2026-11-23 on branch `gemini/trial-live`; awaiting Claude audit before merge):
      - **Step 1 (Cached calibrators)**: `python -m src.trial_slip --refit` wrote pure-numeric JSON
        `engine/data/processed/trial_calibrators.json` (`season: "2026/27"`, `fitted_at_eat:
        "2026-11-23T15:05:49+03:00"`, `data_last_match_date: "2026-05-24"`, 9 leagues, 141 eligible
        league x market pairs across 22 markets; 0 2UP/DNB/team-over pairs). `load_calibrators()`
        validates season and numeric fields, returning `None` if missing/corrupt/stale; daily runs never
        refit. Known-answer test verified cached predictions match live `fit_league_calibrators()` to
        `<= 1e-9` (including against the committed JSON).
      - **Step 2 (Pipeline hook)**: minimal fail-safe hook in `engine/src/predict.py`
        (`_run_day_trial_safely`, 20 s `ThreadPoolExecutor` timeout budget with `wait=False`, `try/except`
        logging one line and returning `None`). Publishes under separate `days[].trial_slip` and
        `archive/<day>.json` `trial_slip` using the run's Betpawa prices (`odds >= 1.05`). Freezes via
        separate `engine/data/live/trial_history.json` (same final/first-kickoff freeze pattern as
        `slip_history.json`, leaving `slip_history.json`, `history`, `health`, `clv`, and `realised`
        untouched). Acceptance test (`predict.py --no-refresh`, Trial ON vs OFF) proved byte-for-byte
        identity for `slips` and every other existing key in `predictions.json` and `archive/*.json`,
        extra runtime strictly `< 20` s, and forced-exception isolation.
      - **Step 3 (Settlement & pause)**: `settle_trial_slip` / `settle_trial_files` settle Trial legs
        from `engine/data/live/research/results.csv` matched by `(league, home, away)` and kickoff within
        1 day, never overwriting verified outcomes on source outage, hooked into both `predict.py` and
        `settle_results.py`. Verified on real rows (`SERIEA Inter v Fiorentina 2026-10-25`, `JUPILER Genk
        v Standard 2026-10-25`). `evaluate_trial_pause` reads `trial_history.json` and suppresses Trial
        when `n >= 30` and one-sided `z < -2.5`.
      - **Step 4 (Web UI)**: added separate frosted-glass `TrialSlipCard` in `web/src/views/Slips.tsx`
        (`web/src/types.ts`) below the three tiers on upcoming and past Bets days, labelled `Trial`,
        `Max stake 1% of balance`, and `Testing new markets. Not proven.`, rendering nothing when
        `trial_slip` is absent. `npm run build` passed; all 24 Trial & absent-Trial assertions in
        `web/e2e/app.check.mjs` passed at 375px in light and dark modes (screenshots visually verified).
        (Pre-existing Windows Transparency Effects `backdrop-filter` check and one transient external
        ESPN league-news fetch check noted as environment/external.)
      - **Step 5 (Tests & workflow)**: full engine suite **228 passed, 4 skipped** (0 failed).
        `.github/workflows/daily-predictions.yml` was NOT edited and needs **no immediate change**
        because line 120 already stages `web/public/data/predictions.json`, `web/public/data/archive`,
        and `engine/data/live` (automatically picking up `trial_history.json`). Note for next season
        (Aug 2027): run `python -m src.trial_slip --refit` once when `current_season` rolls over to
        `2027/28` (until then, `load_calibrators` safely returns `None` and skips Trial without error).
29. **Big favourites: do they win more often than predicted?** (PRE-REGISTERED 2026-11-23, before any
    backtest result; research only, `python -m src.favourites_study`, report `engine/reports/favourites_study.md`,
    tests `engine/tests/test_favourites_study.py`; no live change in this task).
    - Motivation (owner, 2026-11-23): "big teams" (e.g. Liverpool and Milan on 22 Nov, Como on 21 Nov)
      won but were not on the slips; owner asks whether their bets deserve priority. Live archive check
      (descriptive only; the live period is the untouched holdout and must not be used to fit anything),
      24 Oct - 22 Nov 2026, known outcomes only, favourite = side with higher `*_win` probability:
      favourites with predicted win `>= 0.70` won `91.6%` of 131 legs vs `85.5%` predicted (win `87.5%` vs
      `78.4%`, n=48; 1Up `94.3%` vs `85.6%`, n=35; win-or-draw `93.8%` vs `92.4%`, n=48). Not significant
      on its own (about 48 matches). Literature name: favourite-longshot bias.
    - Definitions (fixed): per match, favourite side `S` = `home` if `p(home_win) >= p(away_win)` else
      `away`, using the leg pool's `probability` (the probability the slips use). Favourite strength
      `F = p(S_win)`. Favourite markets: `S_win`, `S_1up`, and `S`-or-draw (`double_1x` for home, `double_x2`
      for away). Bands: `F < 0.60`, `0.60-0.70`, `0.70-0.80`, `>= 0.80`; **big favourite = `F >= 0.70`**.
      Only legs with a known outcome (`won` not null) count; unknown is never counted as lost.
    - Primary data: `diversity_study.load_legs()` pool (EPL, LALIGA, SERIEA, BUNDES, LIGUE1; seasons
      2024/25+), but WITHOUT removing gate-FAIL pairs (calibration of every favourite leg is the question;
      report gate-FAIL legs as a separate row too).
    - Replication data: 2019/20-2023/24, all 9 live leagues, probabilities produced walk-forward exactly as
      the live method for that league (EPL blended model; other leagues calibrated bookmaker consensus),
      each season fitted only on earlier seasons. Reuse the existing walk-forward code of tasks 20/21/27;
      do not write a new model. If a league or market cannot be reproduced exactly, report it as NOT
      AVAILABLE; never substitute.
    - Step 1 metric (per market and band, separately for primary and replication): gap = mean(actual -
      predicted), with `n` (legs and matches), mean predicted, actual, Wilson 95% CI, and a 95% CI for the
      gap from 2,000 whole-day bootstrap resamples (seed `20261124`). Also per league for `F >= 0.70`.
    - Step 2 (only for a market whose big-favourite gap passes Step 1): walk-forward correction. For each
      test season, fit on earlier seasons only a single logit shift `d` applied to that market's legs with
      `F >= 0.70` (all other legs unchanged; clip to `(0.001, 0.999)`; keep win <= win-or-draw and
      win <= 1Up). Metric: log-loss change on the test-season legs (corrected minus current) with whole-day
      bootstrap 95% CI.
    - Step 3 (only if Step 2 passes): slip-level check as in task 25. Rebuild Safe/Medium/Big each day with
      `accumulators.best_slip` (with the live task-24 no-identical-leg rule) using corrected probabilities
      (`C`) vs current (`A`), same odds. Matched return `C - A` on `(date, tier)` pairs offered by both, 95%
      whole-day bootstrap CI (seed `20261124`), plus all-loss-day share and offered days.
    - Decision rule: a market's big-favourite correction is ADOPTED only if ALL hold: (1) Step 1 gap 95% CI
      lower bound `> 0` in the primary data; (2) replication gap point estimate `> 0` with 95% CI lower bound
      `> 0`; (3) Step 2 log-loss change 95% CI upper bound `< 0`; (4) Step 3 matched return `C - A >= 0` with
      95% CI lower bound `>= -0.01` and all-loss-day share `<= A`'s. Otherwise **KEEP the current method**.
      Even if adopted, the live change is a separate task with its own owner approval.
    - Known-answer synthetic tests before real data: (1) perfectly calibrated synthetic favourites give a
      gap CI covering 0 and FAIL; (2) synthetic favourites that win 8 points more than predicted PASS
      Steps 1-2; (3) the correction never changes a leg with `F < 0.70` or a non-favourite market; (4)
      unknown outcomes are excluded, never counted as losses; (5) corrected probabilities keep
      win <= win-or-draw and win <= 1Up.
    - Result (DONE 2026-11-23 on branch `gemini/favourites-study`, `reports/favourites_study.md`; research
      only, no live changes): **KEEP current method** for all three markets (`win`, `1up`, `win_or_draw`);
      every market failed Step 1, so Steps 2 and 3 were not run.
      - **`win` (`F >= 0.70`)**: Primary (`2024/25+`, 5 leagues, `n=501` legs/matches) predicted `77.37%`,
        actual `78.84%`, gap **`+1.47%`** (95% whole-day CI `[-2.53%, +5.22%]`); Replication (`2019/20-2023/24`,
        9 leagues, `n=2,096`) predicted `77.89%`, actual `77.48%`, gap **`-0.41%`** (CI `[-2.29%, +1.49%]`).
      - **`1up` (`F >= 0.70`)**: Primary (`n=448`) predicted `84.89%`, actual `82.59%`, gap **`-2.30%`**
        (CI `[-6.15%, +1.70%]`; gate-FAIL `n=61` `-6.31%`, gate-PASS `n=387` `-1.67%`); Replication
        (`n=1,033`, 5 main leagues) predicted `85.56%`, actual `85.58%`, gap **`+0.02%`** (CI `[-2.01%, +2.08%]`).
      - **`win_or_draw` (`F >= 0.70`)**: Primary (`n=152`, `>=0.80` `n=0` due to Stage-4 `odds >= 1.05`)
        predicted `89.94%`, actual `90.79%`, gap **`+0.85%`** (CI `[-4.30%, +5.58%]`); Replication
        (`n=1,997`, 9 leagues) predicted `92.27%`, actual `92.19%`, gap **`-0.09%`** (CI `[-1.25%, +1.06%]`).
      - **NOT AVAILABLE (never substituted)**: EPL blended replication for `2019/20`, `2020/21` (no stored
        calibrated/goal-timing/blended legs before `2021/22`) and `2021/22` (no prior season for walk-forward
        `model_weight`, so EPL replication covers `2022/23-2023/24` only); `1up` replication for `EREDIV`,
        `JUPILER`, `PRIMEIRA`, `SUPERLIG` (football-data-only leagues lack Understat led-at-any-point data).
      - **Live archive holdout (descriptive only, never fitted on)**: 277 settled fixtures (`2026-10-24` to
        `2026-11-22`, 61 unknown outcomes excluded): `F >= 0.70` win `87.50%` vs `78.42%` (`n=48`, CI `[-5.72%, +19.73%]`),
        1Up `94.29%` vs `85.57%` (`n=35`, CI `[-3.87%, +14.96%]`), win-or-draw `93.75%` vs `92.42%` (`n=48`,
        CI `[-4.27%, +7.37%]`). The short live hot run is within sampling noise; big favourites are well
        calibrated out of sample across both backtest periods.
      - Tests: `tests/test_favourites_study.py` 5/5 passed before real data; full suite in fresh worktree
        `231 passed, 5 skipped, 1 failed` (the 1 failure is pre-existing `test_trial_slip.py` ON/OFF test
        missing gitignored `data/raw/understat/` while Understat returns HTML).
30. **Health check per slip tier** (PRE-REGISTERED 2026-11-24, owner request "measure health by the
    betslips it gives too"; before code). Keep the three existing checks and the global status/stake factor
    unchanged. Add `health.tiers` with one row each for Safe, Medium, Big (`slip_history.json`) and Trial
    (`trial_history.json`, read-only): last 100 settled slips of that tier, `settled`, `won`, `expected`
    (sum of predicted win chances), `roi` (1 unit per slip at published odds), and one-sided
    `z = (won - expected) / sqrt(sum p(1-p))`. Rule (same as the global slips check): fewer than 20 settled =
    insufficient; `z < -2.5` = warning; `z < -1.5` = watch; else ok. A warning halves the stakes of THAT tier
    only (`stake_factor 0.5`, combined with the global factor by taking the lower). Trial keeps its own
    pre-registered pause rule (task 27); its row is shown only and never changes main stakes. Losing money
    alone never raises an alarm (expected with bookmaker margins); only winning clearly less than predicted.

31. **Fresh Betpawa price instead of the older average price** (PRE-REGISTERED 2026-12-07, before any result of
    this task; owner: "reshuffle our method"; this is also the postponed closing-odds test, 267 of 200 CLV legs;
    `python -m src.fresh_price_study`). Suspected flaw: our chances come from football-data's older average odds but
    slips are picked against today's Betpawa odds, so the search prefers legs whose price moved against us.
    Already known when writing this (disclosed): simulation 5 of 32 slips won, health calibration z -2.9,
    626 live value bets returned -6.5%.
    - C (live) = published probability. N2 = Betpawa's own 1X2 + over/under 2.5 from the same run, margin removed, read
      through `bookmaker_implied`, nothing else. N1 = the live method with those prices as input (market leagues:
      same stored calibrators; EPL: the 0.75 market part of the logit blend is replaced).
    - Markets: the 10 live slip markets. Live data: every settled archived match with all five Betpawa prices; a leg
      needs its own Betpawa price >= 1.05 and a known outcome. Nothing is fitted on live data.
    - Test A (history, five main leagues, 2019/20+): closing odds vs average odds, log loss gain per leg, CI > 0.
    - Test B (live, all legs): log loss gain C - X, point estimate > 0.
    - Test C (live, legs where the live method sees value, p_C x odds > 1): log loss gain C - X, CI > 0.
    - CIs: 2,000 whole-day bootstrap resamples, seed 20261207. Adopt X only if A, B and C all hold; if N1 and N2
      both pass take the larger gain in B; otherwise KEEP C.
    - Reported, not deciding: slips rebuilt daily with C, N1, N2 (predicted vs won, return, legs per slip).
    - Synthetic checks first: test C must favour X when Betpawa is right and C when our number is right.
    - Result of task 31 (2026-12-07, `reports/fresh_price_study.md`): **KEEP C** by the locked rule. A passed (+0.00169,
      CI +0.00105 to +0.00232, 114,051 legs). B positive (N1 +0.00183, N2 +0.00125). C just missed: N1 +0.00510 (CI
      -0.00029 to +0.01056), N2 +0.00533 (-0.00317 to +0.01347), 852 legs. Value legs: we said 65.8%, won 62.9%,
      fair 62.1%. Reported: slips rebuilt with C cost -6.6% / -9.9% / -13.2% (Safe/Medium/Big) at Betpawa's fair
      price, with N2 -3.6% / -5.0% / -6.9%, because N2 needs fewer and cheaper legs.
32. **Other bet types at real Betpawa prices** (PRE-REGISTERED 2026-12-07, before results; `python -m src.real_price_markets`).
    The locked rule is unchanged: >= 300 settled priced legs and one-sided level check (actual - predicted, 95% CI upper
    bound >= 0) = ELIGIBLE. Legs as counted by `research_status` (live + research leagues, last price before kick-off).
    Probability: consensus score matrix, with the stored Trial / task-10 calibrator where one exists, else raw.
    Extra condition to enter main slips (can only keep markets out): median cost `consensus p x Betpawa odds - 1`
    is no worse than the median over today's slip markets measured the same way. DNB also needs refund slip maths.
    Actual return per unit of backing every leg is reported with a whole-day CI (2,000, seed 20261207).

    - Result (2026-12-07, `reports/real_price_markets.md`; slip markets' median cost -3.55%): ELIGIBLE and price ok:
      `home_over_0.5` (n=489, cost -3.0%), `fh_over_0.5` (418, -3.1%), `sh_over_0.5` (418, -2.5%), `home_2up` (418, -1.3%),
      `away_2up` (418, +0.6%). FAIL (win less than said): `away_over_0.5`, `fh_over_1.5`. WAIT (31-54 legs): the three
      `interval_10_*`. The other 20 are calibrated but too expensive, DNB included. No bet type has a proven profit.
      Earlier league x market FAILs still apply (e.g. `EPL home_2up`, `SERIEA home_over_0.5`). Not live.
33. **Slip selection by fresh fair price, on history** (PRE-REGISTERED 2026-12-07 AFTER seeing task 31's result, before
    any result of this one; `python -m src.fresh_selection_study`). It cannot overturn task 31 by itself: a pass is
    evidence for an OWNER DECISION, never an automatic switch.
    - Data: five main leagues, 2019/20+, average (early) and closing odds. Price offered = (1 + c) / closing fair
      probability, c = each bet type's mean Betpawa cost in task 31 (no match results used). Legs >= 1.05, live gates, live
      `build_slips`. C picks with the early probability, N with the closing one. Same days, same prices.
    - T1: on the legs C puts in slips, closing probability has lower log loss than early, CI > 0.
    - T2: N's slips win as often as N says: actual - predicted, CI upper bound >= 0.
    - T3: matched (day, tier) actual return N - C, point estimate > 0 (CI shown; expected to be wide).
    - Supports N only if T1, T2 and T3 all hold. CIs: 2,000 whole-day resamples, seed 20261207.
    - Limit: closing odds stand in for Betpawa's fresh price, and C is the raw early price without our calibration.
    - Result (2026-12-07, `reports/fresh_selection_study.md`, 12,800 matches, 3,108 matched slips): **SUPPORTS N**. T1 +0.0038
      (CI +0.0018 to +0.0057); T2 +0.4 points (-1.2 to +2.1); T3 +3.2 points (-5.4 to +12.0, so the return gain itself is not
      proven). C said 41.3 / 29.7 / 14.0% and won 36.7 / 24.6 / 10.7%; N said 37.6 / 26.4 / 11.3% and won 38.9 / 27.1 / 10.2%.

34. **Dixon-Coles model + 4% edge rule** (PRE-REGISTERED 2026-12-07, before results; from the guide the owner supplied;
    `python -m src.value_rules_study`). Five main leagues, 2024/25+, 10 slip markets, p = our walk-forward Dixon-Coles
    `model_probability`, price = (1 + task-31 cost) / fair average price. Bet every leg with p - 1/odds >= 0.04.
    USE only if the return per unit has a 95% CI above 0. Other thresholds are shown only.
35. **Sharp price filter** (PRE-REGISTERED 2026-12-07, before results; same module). Bet when sharp fair p x soft
    odds - 1 >= 0.02 and p >= 0.25; sharp fair = margin removed proportionally; home, away and over 2.5.
    - H (history, nine leagues): Bet365 vs Pinnacle at the same collection time, 2019/20-2025/26; also vs Betfair
      Exchange, 2024/25+ (football-data columns PSH.., BFEH..).
    - L (live, 2026/27): first logged Betpawa price of each match vs the Betfair Exchange pre-match price. Metrics:
      return, and CLV = first / last Betpawa price before kick-off - 1.
    - If H (Pinnacle) return CI > 0 OR L's CLV CI > 0: track it as a separate simulated Value list (no slips). Real use
      only after >= 300 settled live bets with return CI > 0. Otherwise drop it.
    - CIs: 2,000 whole-day resamples, seed 20261207.
    - Results of 34 and 35 (2026-12-07, `reports/value_rules_study.md`). **34: DO NOT USE.** 3,767 bets promised +19.4%, returned
      -9.2% (CI -14.3% to -4.4%); bigger claimed edges did worse (10%+: -15.4%). **35: TRACK on paper.** H: 127 bets, +12.8%
      (-14.6% to +39.5%), not proven. L: 40 bets, return -2.5% (-36.9% to +33.0%), CLV +2.89% (+0.60% to +4.69%), so the CLV
      condition is met. Data check after the result: some exchange prices are broken; keeping book sums 0.98-1.05
      leaves 32 bets, CLV +4.0% (+1.4% to +5.8%), return -10.6%. The tracker uses that check.

## 7. Studies already done (do not redo without a new reason)
Operational note (4 November): the results fallback is not a modelling study. It fills verified
outcomes for already published picks without changing any study decision below.

| Idea | Result | Decision |
|---|---|---|
| Dixon-Coles + 4% edge filter (task 34, 2026-12-07) | 3,767 bets: promised +19.4%, returned -9.2% | rejected; larger edges lose more |
| Betpawa vs Betfair Exchange price (task 35, 2026-12-07) | 40 live bets: CLV +2.9%, return not measurable yet | paper tracking to 300 bets |
| Fresh Betpawa price as the probability (tasks 31, 33, 2026-12-07) | Live test missed narrowly (852 value legs, CI -0.0003 to +0.0106); history supports it (3,108 slips) | KEEP C by rule; made LIVE by owner decision 2026-12-07 |
| Other bet types at real Betpawa prices (task 32, 2026-12-07) | 5 of 30 pass at a fair price; 2 fail; 3 wait; 20 too expensive | Trial v2 only |
| Big favourites (`F >= 0.70`) calibration & priority (task 29, 2026-11-23) | Primary (`2024/25+`, 5 leagues) / Replication (`2019/20-2023/24`, 9 leagues): `win` `+1.47%` (`[-2.53%,+5.22%]`, `n=501`) / `-0.41%` (`[-2.29%,+1.49%]`, `n=2,096`); `1up` `-2.30%` (`[-6.15%,+1.70%]`, `n=448`) / `+0.02%` (`[-2.01%,+2.08%]`, `n=1,033`); `win_or_draw` `+0.85%` (`[-4.30%,+5.58%]`, `n=152`) / `-0.09%` (`[-1.25%,+1.06%]`, `n=1,997`). All 3 failed Step 1 (Steps 2-3 not run) | KEEP current method (`src/favourites_study.py`); no favourite-longshot miscalibration |
| Team over 1.5 / over 2.5 goals tendencies (task 26, 2026-11-23) | 16,455 matches (5 leagues, 2017/18+): `over_1.5` gain `-0.00002` (CI `-0.00033`..`+0.00031`), live `-0.00061`, persistence `r=0.004`; `over_2.5` gain `-0.00018` (CI `-0.00039`..`+0.00001`), live `-0.00011`, persistence `r=0.085` | DO NOT USE (`src/team_goals_tendency_study.py`); social-media claims are in-sample |
| Slip leg quality: p >= 0.70 floor, tighter leg caps, distinct legs (task 25, 2026-11-23) | 31,571 legs / 402 days (5 leagues, 2024/25+): `L` (`p>=0.70`) FAIL (`-0.0860`, CI `-0.3148`..`+0.1406`, all-loss `64.1%` vs `52.3%`, loses 32-42% of tier-days); `F` (caps 3/4/6) formally PASS (`+0.0026`, CI `-0.0000`..`+0.0080`) but only 5/955 Safe slips (0 Medium/Big) differed under uniform 7% margin; `D` FAIL on return (`-0.0257`, CI `-0.1474`..`+0.0922`), lower all-loss `45.2%` | Research only (`src/leg_quality_study.py`); reject `L`; `F` untested on Medium/Big in uniform-margin backtest; no live change |
| Daily Trial slip design, Betpawa margin check & dry run (task 27, 2026-11-23) | Main-nine margins: O/U 2.5 `+4.01%` (`n=278`), DNB `+5.01%` (`n=246`), 10-min 1X2 `+7.01%` (`n=41`); research-league 1X2 `+3.82%` (`n=45`), O/U 2.5 `+4.74%`, DNB `+5.18%`; 35 single-sided markets unmeasurable. 141 Strong-candidate pairs eligible, 22 markets (DNB, un-replicated Task 10 team overs and, by owner decision 2026-11-23, 2UP excluded in v1). Dry run `2026-11-23` after the 2UP exclusion: 3 legs @ `3.00` (`p=32.78%`, `stake_cap=0.01`) | Research & dry run only (`src/trial_slip.py`, `reports/trial_slip_dryrun.md`); not live; pause rule locked at `n>=30`, `z<-2.5` |
| OddsPapi free API as a Betpawa price history (owner found it, 2026-11-08) | Free plan 250 requests/month, history only since Jan 2026, 1 request per match; Betpawa only as `betpawa.cm` (Cameroon). Liverpool v Arsenal 1 Nov: Cameroon 2.74/3.74/2.39, DNB 1.96/1.69 vs our Tanzania log 2.94/2.47, DNB 2.10/1.74; Cameroon DNB first/second half equal full-time DNB (data looks wrong); SportyBet empty | not used for Tanzania prices; several accounts to get round the limit would break their terms. Possible later use: Pinnacle history as a sharp reference |
| SIMULATED Betpawa-price value check (task 22) | 17/30 research markets have `n >= 50` (`home_2up` med `r = 1.0059`, `away_2up` `0.9980`); 0 markets have SIMULATED 95% CI lower bound `> 0` at both median and p75 `r` | report only; keep logging real prices toward 300 settled legs |
| Replication of tasks 16 and 17 on 2019/20-2023/24 (task 21) | Task 16: 44/54 PASS both periods; Task 17: 24/25 PASS both periods (`68/79` Strong candidates) | 68 Strong candidates pending >= 300 real Betpawa priced legs |
| Goal-timing and team-half markets backtest (task 20) | Timing (5 leagues): 24/25 PASS both periods; Team-half (9 leagues): 58/72 PASS both periods (`82/97` Strong candidates) | 82 Strong candidates pending >= 300 real Betpawa priced legs |
| Goal-minute accuracy check, Understat vs ESPN (task 19) | 332 goals / 73 matches (5 leagues, 3 seasons): `< 10:00` (`minute <= 9`) `332/332` (`100%`), sorted goal order `73/73` (`100%`) | PASS; cleared Understat minutes for task 20 |
| Betpawa market catalogue, 9 leagues (task 18) | 128 `marketType` IDs across 27 events; only 00:01-09:59 interval exists; 10 new research keys logged | price logging expanded; bookings not studied (`HY,AY,HR,AR` lacks 2nd-yellow split / rule unverified) |
| Double Chance 1UP and 1X2 2UP, 5 main leagues (task 17) | 24/25 PASS, 1 FAIL (`EPL home_2up`) | 24 PASS eligible pending >= 300 real Betpawa priced legs; `EPL home_2up` stays out |
| Goals by half and win either half, 9 leagues (task 16) | 49/54 PASS, 5 FAIL (`EPL fh_over_1.5`, `EPL sh_over_0.5`, `EREDIV sh_over_1.5`, `JUPILER sh_over_0.5`, `PRIMEIRA fh_over_0.5`) | 49 PASS eligible pending >= 300 real Betpawa priced legs; 5 FAIL stay out |
| Team goals and DNB with real Betpawa prices (task 15) | 84-97 settled priced legs per market (need 203-216 more for 300) | INSUFFICIENT; keep collecting prices |
| Four candidate leagues (task 13) | N1 7/8, B1 8/8, P1 7/8, T1 8/8 PASS; Betpawa and ESPN verified | READY for a later integration task; not live |
| Limit a match to two slips (task 14) | matched return -4.55 points, CI -14.45 to +4.51; all-loss days slightly lower | KEEP A |
| League table, derbies, team home strength, rest days | none lowered log loss on unseen seasons | rejected |
| Missing players (Understat lineups; upper bound of injury news) | no improvement; team news already in prices | rejected |
| Shots+corners "pressure" (Wheatcroft 2020, LSE paper owner sent) | no reliable gain for over/under or 1Up; paper loses at average odds | rejected (`src/pressure_study.py`, `src/pressure_1up_study.py`) |
| Per-market model weights (EPL) | worse than one global weight (0.60164 vs 0.60147) | rejected (`src/market_weight_study.py`) |
| Blended model for La Liga/Serie A/Bundesliga/Ligue 1 | less accurate than market mode | market mode used |
| EPL weight from all seasons (A) vs test-era only (V, live) | log loss difference +0.00033, 95% CI -0.00166 to +0.00231 | V kept (`src/weight_study.py`) |
| Team tendencies: first-to-lead (1Up) and "market keeps misjudging a team" (2026-10-29) | no gain; season-to-season persistence r = 0.02 | rejected (`src/team_tendency_study.py`) |
| Blended vs market, 4 leagues, 5 seasons, 12 slip markets (2026-10-29) | market better in all four (3 of 4 significant) | market kept (`src/method_retest_study.py`) |
| No shared matches across Safe/Medium/Big | growth gain only from betting less; ROI per stake worse (-11.6% vs -8.4%); all-loss days 197 vs 198 of 402 | rejected (`src/diversity_study.py`) |
| Remove under 2.5/3.5 from live slips (owner's product rule, 2026-10-29) | no measurable cost on 367 days; Safe and Medium point estimates improved | approved; live slips and best picks are overs-only |
| Keep preview unless final is >3% better (2026-10-29) | K - F +1.14 return points, 95% CI -1.86 to +4.03; lower bound failed the registered -1.00 threshold | rejected; current final selection kept (`src/final_churn_study.py`) |

## 8. Lessons and pitfalls (read before changing things)

- A green run is not proof that slips exist: after 14 Dec 2026 runs stayed green for three days with no slips.
  Check the published data (fixture `mode`, slips per day), not only the run's colour.
- "Nothing to predict" is a normal day, not an error: every step after it (settlement, publishing) must
  still run (2026-10-27).
- Cross-check derived data with an independent source before showing it (league tables vs ESPN standings
  exposed both football-data's lag and an Understat home/away swap, 2026-10-25).
- Test data must be real: Codex's invented line-up hid a left/right ordering bug that the real
  Sunderland v Leeds line-ups exposed at once (2026-10-25).
- Workflow runs must check out `main`, not the triggering commit: a queued run otherwise starts from
  data older than the previous run's publish and its push fails on rebase conflicts.
- When comparing strategies that bet different amounts, compare per unit staked or on matched days:
  with negative-EV backtest odds, the variant that bets least always "grows" most (2026-10-25).
- Settlement must not wait for football-data.co.uk (results lag days); Understat is same-night.
  Understat itself can fail or return HTML: `src.settle_results` independently repairs pending
  published outcomes from ESPN, and a missing source must never reset a known outcome to pending.
- 24 Oct 2026: one result (Chelsea 0-2 Tottenham) lost all three slips: the same match was in every
  tier. Evidence for open task 5 (tier diversification).
- GitHub's scheduled runs can start hours late: never rely on them for timing (use the external timer).
- Closing odds beat early odds (2019/20-2025/26, 12,457 matches, five leagues: 1X2 log loss 0.9729 ->
  0.9705, O/U 2.5 0.6708 -> 0.6681, both 95% CIs above zero). Our consensus odds (fixtures.csv) are
  early odds; only Betpawa prices are fresh at run time.
- **Winner's curse**: the slip search picks legs where our probability most exceeds the price, so
  any over-confidence gets exploited. Always check calibration of the *selected* legs.
- Safety gates must be one-sided: being too cautious is not a reason to drop a market (2026-10-25
  mistake: La Liga over 1.5 and EPL under 3.5 were wrongly removed for winning more than stated).
- Calibrations need enough data (Ligue 1 over 0.5: 36 legs gave a 100% probability).
- Bookmaker average odds in `fixtures.csv` can be stale vs live Betpawa (team news): price warning.
- CI runs on Linux with the live raw cache: tests must not depend on the in-progress season.
- In Git Bash heredocs and `sed`, backslashes get stripped: edit regexes with the editor.
- `--no-refresh` runs (and tests that call `predict.main`) must make no network calls: gate new
  download steps on `args.no_refresh`.
- `DataFrame.itertuples()` renames columns that are not Python names (`Avg>2.5` becomes `_7`):
  read football-data rows with `to_dict("records")`.
- Windows working copies use CRLF; `*.sh` is forced to LF by `.gitattributes`.
- The workflow's push trigger only fires when the workflow file changes; otherwise use
  "Run workflow" (or the API).
- Leftover folder `Desktop\FOOTBALL-main` is an old temporary worktree, safe to delete.

## Change log
- 2026-12-23: LIVE Solid / Value (section 5). `best_slip(..., weak_cap=(threshold, n))` caps legs below a threshold
  (brute-force tested; without a cap the search is unchanged). `build_slips(..., rules=LIVE_RULES)`. Backtest card shows
  the design study (Solid 1,125 days, won 45.9%, shown 42.4%, odds 2.22; Value 953, 30.5%, 27.4%, 3.33). Notification
  names Solid / Value and includes the Trial slip; `run_mode` gives a Trial-only day its final run. Money risk line uses
  the Solid chance (0.42).
- 2026-12-22: STUDY owner's Solid/Value design (history, same data as the filter study). Solid 2.20-3.20, 2-3 legs,
  every leg >= 55%, at most one < 60%, pure wins >= 62%; Value 3.30-5.50, 2-4 legs, >= 55%, pure wins >= 62%.
  Solid: published 84% of days, won 45.9% (said 42.4%), margin 5.7%, actual +1.9% vs current Safe -1.8% (matched gain
  +4.6 points, -4.9 to +13.3). Value: 71% of days, won 30.5% (said 27.4%), margin 8.9%, actual +1.6% vs Medium -4.3%
  (+2.4, -11.2 to +15.2). Expected return at price is worse (-0.9 / -2.4 points, certain), so the gain rests on strong
  legs beating their price (favourite-longshot pattern, also seen in the correction test): consistent, not proven.
  Rule "model chance above Betpawa's implied chance" is impossible under the fresh method (chance = price minus margin).
- 2026-12-22: STUDY slip filters (owner question; history 2019/20-2026/27, 12,800 matches, 1,337 days, fair = closing
  price without margin, Betpawa-like cost per bet type). Pure home wins at 35-55% are honest every season (44.3-44.8%
  said, 41.8-46.4% won). Blocking pure wins below 50/52/55%: expected return -0.4/-0.6/-0.8 points (certain, more
  1UP and double chance margin); actual Safe -2.2/-0.5/+4.2, Medium -0.8/-3.2/-1.1, all inside noise and not monotone.
  Max one leg under 50% adds nothing. DECISION: no hard filters (builder unchanged). Favourite-longshot correction
  (Platt per bet type, fitted 2019/20-2023/24, judged 2024/25-2026/27, rule set before the run: CI lower bound > 0):
  +5.3 points actual return (-6.0 to +16.4), chances honest, weak pure wins per slip cut by about two thirds: FAILS the
  rule; promising, not proven. Not live. Candidate for a pre-registered real-price test (owner to decide).
- 2026-12-22: CHECK-IN (new method, 24 settled slips 7-21 Dec): 9 won vs 7.9 expected; 68 legs 50 vs 47.9: chances
  honest. Profit -1,540 (old method -20,810 on 32). home_win legs 3 of 13 vs 5.8 expected (z -1.57, not significant;
  task 31 showed 44.0% said vs 44.3% won on 445): NO change; re-test on 31 Dec with all data. Runs since the 19 Dec fix:
  238 of 238 green. Simulation balance -7,350. Report for the owner: Downloads/BetPredz_progress_2026-12-22.md.
- 2026-12-19: FIX missing slips and failed runs. Betpawa replaced a market row's `handicap` (line x 4) with `specifier`
  (`{"total": "2.5"}`, `{"number": "1"}`), so every bet type with a goal line vanished and no match had the five prices
  the fresh method needs. `betpawa.row_line` reads both forms (36 events in nine leagues checked); the 10-minute market
  moved from `28000173` to `92000` with `from 1 to 10`. From 17 Dec 18:00 to 18 Dec 17:00 EAT, 66+ runs also crashed in
  `add_betpawa_fixtures` on the missing column; it now adds nothing instead. `scripts/check_prices.py` is the new last
  step of full/final runs: red run when fewer than half of the next 24 hours' matches (at least 3) are in `fresh` mode.
  FIX old tables: in the Understat outage (since 8 Nov) the main leagues' tables, form and head-to-head stood still at
  1 Nov; they now take scores from football-data (`latest_scores`, display only, never settlement or chances).
  Method unchanged. `betpawa_catalogue.py` (one-off study) still reads the old `handicap`.
- 2026-12-07: Check-in reminders added: 21 Dec (new method, about 30 slips: do shown chances match results; value
  watch count) and 31 Dec (simulation ends).
- 2026-12-07: LIVE (owner decision): fresh Betpawa method, Big dropped, Trial v2, value watch, old/new split in the
  simulation, backtest figures from task 33. The owner's supplied guide was reviewed: its 2UP formula (win by 2+) does not
  match Betpawa (2 ahead at any time OR a win), and a 4% edge cannot exist when the chance comes from Betpawa's own
  price. Live-period gates and monitors now receive fresh-method chances from this date. 244 passed, 4 skipped; e2e and
  live parity ALL PASSED.
- 2026-12-07: Tasks 31-33 run (see section 5; no slip or model change). FIX late results: settlement never ran on `skip`
  wake-ups, so evening results waited for the next kick-off window or the 07:00 run; the 24 and 27 Nov entries saying
  "every 15-minute run" were wrong. `run_mode.decide` now returns `prices` (which settles) when a match on an undecided
  slip kicked off 110 minutes to 12 hours ago and has no result. The external timer still sleeps 23:45-06:00 EAT,
  so matches ending after that settle at about 06:00.
- 2026-11-28: Check-in. Research counts growing (0 on 21 Nov -> 139-288 settled priced legs per market);
  Understat still returns an error page (fallback works). Locked thresholds not met, so no decision:
  team overs (home/away over 0.5/1.5) 272-288 / 300, Draw No Bet 236 / 300, closing-odds test 174 / 200 CLV
  legs. Reminders moved: 1 Dec team overs + closing-odds test, 5 Dec new markets + Draw No Bet. Ligue 2
  0 prices is expected (not on Betpawa). No live change.
- 2026-11-27: Owner request: simulated Betpawa account (`engine/src/simulation.py`, `predictions.json`
  `simulation`, Money screen "Simulation" card). From 2026-11-27 to 2026-12-31 (until the owner says
  otherwise) every slip that becomes final, or whose first match kicked off, is "taken" on Betpawa at its
  published odds with fixed stakes Trial TSh 1,000, Safe 2,500, Medium 1,500, Big 1,000 (Big as a plain
  Betpawa accumulator, no Flexi), starting balance TSh 15,000. Won = stake x odds back; pending stakes are
  held; every slip is always staked, even when the balance is below zero (owner 2026-11-27: "continue in
  negative"), so the balance shows the true result. Recomputed by `predict.py` and by
  `settle_results` (every 15-minute run), so it follows results. Real Money records are untouched.
  Tests `tests/test_simulation.py`; e2e simulation checks. `web/e2e/app.check.mjs` accepts
  `E2E_BROWSER=chrome` (Edge 158 update broke automation today). Engine 238 passed, 4 skipped; e2e ALL
  PASSED (206, Chrome).
- 2026-11-24: Task 30 done: `health.tiers` (Safe/Medium/Big/Trial: won vs expected, return, same z rule,
  20 settled minimum; a tier warning halves only that tier; Trial shown only) on the Record health card.
  Today all four tiers are below 20 settled (Safe 8/17 won vs 7.6, +19%; Medium 4/15 vs 5.1, -6%; Big 1/14
  vs 2.3, -42%; Trial 0/1). Trial results no longer wait for the 3-hourly research settlement:
  `settle_results` (every 15-minute run) fetches ESPN only for league days with a Trial leg that kicked off
  110+ minutes ago (last 3 days) via `settle_research_events(only=...)`, same `settle_markets` rules.
  Trial cards now track live like the main slips (live score, won/lost per leg, live slip status):
  `liveRules.ts` handles all 22 Trial markets from ESPN goal minutes; `npm run check:live` now also checks
  1,254 real Trial legs (57 recorded matches) against the official Trial settlement, plus in-play cases.
  Engine 236 passed, 4 skipped; e2e ALL PASSED (198); live parity ALL PASSED.
- 2026-11-23: Owner request: Trial is now the first slip tab on upcoming days (Trial · Safe · Medium ·
  Big; Safe still opens by default) and the first card on past days. The Trial slip gets a verified
  Betpawa booking code like the main slips: Trial legs carry `betpawa_price_id` from the run's Betpawa
  prices and `predict.py` passes the Trial slip through `add_booking_codes` (fail-safe; no code on any
  error; the code is created, loaded back and checked against the exact price ids). Practice run on
  2026-11-23 data: Betpawa issued and confirmed a 3-leg Trial code. Trial slips frozen before this change
  have no price ids, so they show no code. Engine 233 passed, 4 skipped; e2e ALL PASSED (198).
- 2026-11-23: Claude audited task 29 and merged it: scope 4 files, pre-registration unchanged; primary
  `F >= 0.70` results reproduced independently (win n=501 77.37% vs 78.84%, 1Up n=448 84.89% vs 82.59%,
  win-or-draw n=152 89.94% vs 90.79%; all CIs cover 0), so **KEEP current method** stands. Fixed the
  Trial ON/OFF test to be fully offline (`predict.build` stubbed with the committed match tables): without
  the gitignored raw Understat cache it had skipped La Liga/Serie A, built no main slips and compared
  nothing, and could have failed the daily run's test step.
- 2026-11-23: Completed task 29 (`src/favourites_study.py`, `tests/test_favourites_study.py`,
  `reports/favourites_study.md`) on branch `gemini/favourites-study` (research only, no live changes).
  All three favourite markets (`win`, `1up`, `win_or_draw`) failed Step 1 (`F >= 0.70` gaps near zero in
  primary `2024/25+` and replication `2019/20-2023/24`, all CIs covering 0), so Steps 2 and 3 were not run;
  locked decision is **KEEP current method** for all three. Synthetic tests 5/5 passed; full worktree suite
  231 passed, 5 skipped, 1 pre-existing Understat-cache failure in `test_trial_slip.py`.
- 2026-11-23: Pre-registered task 29 (big favourites calibration study) before any backtest result, after
  the owner asked why big teams (Liverpool, Milan, Como) were not on the slips. Replay of 22 Nov: the
  12:47 EAT final Safe slip was the exact best_slip optimum (45.5%); the best slip with Milan was 46.2%
  on later prices (near tie). Live check of favourites (descriptive, holdout) in the task text.
- 2026-11-23: Claude audited and merged task 28. Main slips proven byte-identical with Trial ON vs OFF
  and with a forced Trial crash (test now also asserts main slips were really built, so it cannot pass
  on empty slips). Engine suite 228 passed, 4 skipped; e2e ALL PASSED (188 checks, light and dark,
  375px). Daily workflow needs no change (it already commits `engine/data/live`; requirements cover
  Trial). Fixed two pre-existing e2e test faults (also failing on `main`): the frosted-glass check now
  expects solid panels when the browser reports reduced transparency (Windows "Transparency effects"
  off; the app was right), and the ESPN news check waits for its result instead of a fixed 800 ms.
  Known noise: `pd.Timedelta(days=1)` emits a NumPy 2.5 DeprecationWarning from inside pandas 2.3.3.
- 2026-11-23: Completed task 28 on branch `gemini/trial-live` (not merged/pushed; awaiting Claude audit):
  committed pure-numeric cached Trial calibrators (`engine/data/processed/trial_calibrators.json`,
  `2026/27`, 9 leagues, 141 pairs across 22 markets, `data_last_match_date: 2026-05-24`), wired fail-safe
  20 s-budgeted Trial hook in `src/predict.py` (separate `days[].trial_slip`, archive `trial_slip`, and
  `engine/data/live/trial_history.json` freeze), hooked `research/results.csv` settlement in
  `src/predict.py` and `src/settle_results.py`, wired pause suppression (`n>=30`, `z<-2.5`), and added one
  separate frosted-glass `Trial` card on the Bets screen (`web/src/types.ts`, `web/src/views/Slips.tsx`,
  `web/e2e/app.check.mjs`). Full engine suite: 228 passed, 4 skipped; `web` build passed; 24/24 Trial e2e
  checks passed in light & dark at 375px. Zero edits to `web/public/data`, `engine/data/live`, or
  `.github/workflows/*`.
- 2026-11-23: Pre-registered task 28 (live Trial slip wiring: cached JSON calibrators, fail-safe pipeline
  hook with 20 s budget, results.csv settlement, pause guard, and Bets Trial card) in PROJECT.md on
  branch `gemini/trial-live` before writing code.
- 2026-11-23: Completed research tasks 25 (`src/leg_quality_study.py`, `reports/leg_quality_study.md`,
  `tests/test_leg_quality_study.py`) and 26 (`src/team_goals_tendency_study.py`,
  `reports/team_goals_tendency_study.md`, `tests/test_team_goals_tendency_study.py`) on branch
  `gemini/slip-leg-quality`. Task 25: `L` (`p >= 0.70`) FAILED (`-0.0860`, CI `[-0.3148, +0.1406]`,
  all-loss `64.14%` vs `52.32%`, loses 31.6%-41.9% of tier-days); `F` (caps 3/4/6) formally passed
  (`+0.0026`, CI `[-0.0000, +0.0080]`, all-loss `52.04%`) but changed only 5 of 955 slips (5 Safe, 0
  Medium/Big) because uniform 7% backtest margin already favours short slips; `D` matched task 24
  (`-0.0257`, CI `[-0.1474, +0.0922]`, all-loss `45.23%`). Task 26: **DO NOT USE** for both `over_1.5`
  (`-0.00002`, CI `[-0.00033, +0.00031]`, live `-0.00061`, `r=0.004`) and `over_2.5` (`-0.00018`, CI
  `[-0.00039, +0.00001]`, live `-0.00011`, `r=0.085`). Full suite: 214 passed, 4 skipped. No live changes.
- 2026-11-23: Pre-registered research tasks 25 (slip leg quality: >= 0.70 probability floor, tighter leg
  caps, distinct-legs comparison) and 26 (team over 1.5 / over 2.5 goals tendencies) in PROJECT.md before
  computing any results. Research only; no live changes.
- 2026-11-23: Claude audit of tasks 25-27 (rules committed before results, only expected files changed, no
  live files touched, 214 tests pass, dry run reproduced, margin numbers matched an independent check).
  Owner decision: `home_2up`/`away_2up` excluded from Trial v1 (eligible list 141 pairs, 22 markets).
  Trial slip is NOT wired into the live pipeline yet: the calibrator refit takes over 10 minutes per run.
- 2026-11-23: Completed task 27 (`src/trial_slip.py`, `reports/trial_slip_dryrun.md`,
  `tests/test_trial_slip.py`) on branch `gemini/trial-slip`. Margin check on logged Betpawa prices:
  main nine O/U 2.5 `+4.01%` (`n=278`), DNB `+5.01%` (`n=246`), 10-min 1X2 `+7.01%` (`n=41`); research
  leagues 1X2 `+3.82%`, O/U 2.5 `+4.74%`, DNB `+5.18%` (`n=45` each); 35 single-sided markets reported
  as `margin not measurable`. Parsed 150 Strong-candidate TRIAL-ELIGIBLE pairs (with source `file:line`),
  excluding DNB (refund slip maths) and Task 10 team overs (no replication report in repo). Offline dry
  run on cached `2026-11-23` predictions selected 2-leg Trial slip @ `3.05` (`p=34.12%`, `stake_cap=0.01`,
  `trial=true`). Research and dry run only; no live or published files changed.
- 2026-11-23: Pre-registered task 27 (daily Trial slip design, Betpawa margin check, eligible list,
  live probability reuse, dry run, and judgement rules) in PROJECT.md on branch `gemini/trial-slip` before
  computing any results. Research and dry run only; no live changes.
- 2026-11-22: LIVE (owner decision, like task 11): `predict.build_slips` no longer repeats the same
  match + market on a later slip (Safe unchanged; Medium and Big pick from legs not already used).
  Evidence: task 24 (no measurable return cost, all-loss days 47.8% -> 41.3%). Applies to slips not yet
  frozen (from 23 Nov); slips frozen at first kick-off are unchanged. Checked on a local run: 23 Nov
  has no identical pick across slips. Tests 206 passed. Judge on live results later.
- 2026-11-22: Task 24 (owner: same match and pick on many slips). Pre-registered and ran
  `distinct_legs_study`: no identical match+market on two slips. KEEP A (return D - A -0.026, CI -0.152
  to +0.094; all-loss days 47.8% -> 41.3%). No live change. Added `MAIN_LEAGUES` in `diversity_study`.
- 2026-11-21: Weekly check of the new-market leg counts found ZERO settled legs for every market:
  Understat has returned an error page since 8 Nov, so every full run falls back to
  `predict --no-refresh`, and that fallback skipped all research collection and ESPN settling.
  Fix (research only, no model or slip change): `research_online()` in `predict.py`; the workflow's
  fallback line sets `RESEARCH_ONLINE=1`. Plain `--no-refresh` stays offline. Test added; the old
  source-text test now pins the new guard. Counts restart now and backfill from 25 Oct (ESPN, capped
  per run). The 28 Nov and 5 Dec decisions depend on how many legs accrue; re-check the counts then.
  The two extra worktrees moved into `D:\FOOTBALL\.worktrees\` so D: has one repo folder.
- 2026-11-19: Repository moved from `C:\Users\user\Desktop\FOOTBALL` to `D:\FOOTBALL` (with the
  worktrees `D:\FOOTBALL-codex` and `D:\FOOTBALL-public-overs-churn`) to free space on C:. Files
  copied byte for byte (counts and sizes checked), git worktree links repaired, Python environment
  rebuilt with the identical 49 package versions, node_modules junctions recreated. Engine tests
  (204 passed, 4 skipped) and the web build pass from D. New `HANDOFF.md` holds the current state,
  recent decisions and where every secret is kept (no values). No code or data changed.
- 2026-11-19: Fix: the 16 Nov check-in reminder never arrived because 9-19 Nov was an international
  break (no match day, so no final notification to carry it). Check-in dates without matches now get a
  stand-alone reminder from the first run after 07:00 Tanzania; the missed 16 Nov reminder rides on
  the 20 Nov final notification. Tests added in `tests/test_schedule.py`.
- 2026-11-08: Slip cards full glass (no blue block), Inter font back, date strip centred on today with
  equal-width days; e2e checks updated (glass past slip, today centred).
- 2026-11-08: UI refresh: solid-colour blue glassmorphism (light + dark), shorter text across the app;
  e2e text checks updated. No logic change.
- 2026-11-08: Understat is down for maintenance (its data URL returns the "We will come back soon"
  page), so full runs fall back to `--no-refresh` (cached data). Booking codes now also run in that
  fallback (Betpawa prices are fetched there too); the cache file is written only when a code is added.
  Research collection still needs a refresh run and resumes when Understat is back.
- 2026-11-08: Final-slips notification now carries Betpawa booking codes and check-in reminders
  (`scripts/notify.py` CHECKINS; tests in `tests/test_schedule.py`).
- 2026-11-08: Betpawa booking codes for slips (`engine/src/booking_codes.py`, price ids carried from
  `betpawa.parse_market_prices` to slip legs, app Copy button, `tests/test_booking_codes.py`). Fixed:
  research collection ran in `--no-refresh` runs and tests (network calls, stray local files); now
  only in refresh runs. 200 engine tests pass.
- 2026-11-08: Claude reviewed task 23 and fixed it before merge: consensus over/under odds were never
  saved (itertuples renamed the columns); goal-time markets now settle only from a complete ESPN goal
  list; ESPN settlement goes day by day, backfills from 2026-10-25 and now also settles research
  markets for the 9 live leagues (316 matches, FT/HT 175/175 agree with football-data); results are
  keyed by match id and kickoff day; 6 Segunda teams added; tests rewritten (11). No live change.
- 2026-11-08: Task 23 complete. Implemented extra research leagues price collection (7 leagues, 30 candidate markets) and settlement module (engine/src/research_leagues.py, engine/src/research_aliases.json), research status command (engine/src/research_status.py), unit tests (tests/test_research_leagues.py), and fail-safe predict.py wiring. Initial live run collected 493 prices on 17 matches and settled 34 matches. Full test suite: 188 passed, 0 failures. Live betting unchanged.
- 2026-11-08: Pre-register task 23 (extra research leagues price collection and settlement).
- 2026-11-07: Claude reviewed tasks 18-22. Tests pass and all five reports reproduced byte for byte
  (sha256 identical). Independent boundary check of the task-19 minute mapping on 49 different goals
  recorded by Understat at minutes 8-11 (2022/23-2025/26, 10 random matches per league, seed
  20261107): 48/49 on the same side of 10:00 as ESPN's clock seconds (one miss: Roma v Lazio,
  Understat minute 9 vs ESPN 601 s). Fixes: task 20 now computes the task-19 gate instead of stating
  it (timing markets are skipped if it fails); task 22 report counts are computed, not typed;
  health.py imports moved to the top. Results unchanged. Plain reading for the owner: no candidate
  market shows a reliable profit at Betpawa's typical prices (simulated); 2UP is the cheapest
  (about -2% at the median price, vs -5% to -10% for most others). Real-price checks still need
  >= 300 settled priced legs per market.
- 2026-11-07: Added non-fatal badge coverage warning in `src/health.py` (`known_badge_teams`,
  `missing_badge_teams`, wired into `health_check` and `src/predict.py` without changing `status` or
  `stake_factor`) listing any team in published fixtures or tables without a badge in
  `web/src/badgeUrls.json` or `PL_BADGE_IDS` in `web/src/badges.tsx`, plus tests in
  `tests/test_health.py` verifying the badge warning and that every league country in `src/leagues.py`
  has a flag `case` in `web/src/badges.tsx`.
- 2026-11-07: Completed task 22 (`src/simulated_value_study.py`, `reports/simulated_value_study.md`,
  `tests/test_simulated_value_study.py`): computed pre-kickoff ratio `r = (1 / Betpawa odds) /
  raw_consensus_probability` across all 30 `RESEARCH_MARKETS` (`17` with `n >= 50`, `13` `INSUFFICIENT`)
  and evaluated **SIMULATED** historical returns (`2014/15+`, 2,000 whole-day bootstrap resamples,
  `SEED = 20261029`) pooled and per league at `p25`, `median`, and `p75` of `r`. Found 0 markets with 95%
  CI lower bound `> 0` at both `median r` and `p75 r`. Report only; no live change.
- 2026-11-07: Completed task 21 (`src/replicate_tasks_16_17.py`,
  `reports/tasks_16_17_replication.md`, `tests/test_replicate_tasks_16_17.py`): replicated Tasks 16
  (54 pairs) and 17 (25 pairs) on `2019/20-2023/24` with identical rules and `market_gates.evaluate`
  (`SEED = 20261029`). Found 44/54 Task-16 and 24/25 Task-17 Strong candidates (68/79 combined `PASS` in
  both `2024/25+` and `2019/20-2023/24`). Earlier reports unchanged. No live change.
- 2026-11-07: Completed task 20 (`src/timing_half_markets_study.py`,
  `reports/timing_half_markets_study.md`, `tests/test_timing_half_markets_study.py`): ran synthetic
  known-answer tests before real data, then evaluated 5 timing markets across 5 main leagues (25 pairs)
  and 8 team-half markets across 9 live leagues (72 pairs) on `2024/25+` (primary) and
  `2019/20-2023/24` (replication). Found 24/25 timing and 58/72 team-half Strong candidates (82/97
  combined `PASS` in both periods, pending real Betpawa prices). No live change.
- 2026-11-07: Completed task 19 (`src/goal_minute_check.py`, `reports/goal_minute_check.md`,
  `tests/fixtures/espn_summary_671408.json`, `tests/test_goal_minute_check.py`): compared 332 goals
  across 73 matches (5 main leagues, `2023/24`–`2025/26`) between Understat `goals.parquet` and ESPN
  `keyEvents`. Verified Understat's 0-indexed minute convention (`floor(seconds / 60)` in regular time,
  `44 + x` in 1H stoppage, `89 + x` in 2H stoppage); `minute <= 9` agrees with ESPN `< 600.0s` on
  `332/332` (`100.00%`) goals and sorting `goals.parquet` by `minute` agrees with ESPN goal order on
  `73/73` (`100.00%`) matches (PASS).
- 2026-11-07: Completed task 18 (`src/betpawa_catalogue.py`, `reports/betpawa_market_catalogue.md`,
  `src/betpawa.py`, `tests/fixtures/betpawa_research.json`, `tests/test_betpawa.py`,
  `tests/test_research_prices.py`): catalogued all 128 `marketType` IDs across 27 upcoming events (3 per
  league across all 9 leagues), verified that only the 00:01-09:59 interval market (`28000173`) exists
  (no 15-minute market), documented corners and bookings rules/limitations, and added 10 new keys to
  `RESEARCH_MARKETS` with real fixture and isolation tests. No live change.
- 2026-11-07: Pre-registered tasks 18 (Betpawa market catalogue and additional research price
  logging), 19 (Understat vs ESPN goal-minute accuracy check), 20 (goal-timing and half markets
  backtest on 2024/25+ and 2019/20-2023/24 replication), 21 (2019/20-2023/24 replication of tasks 16
  and 17), and 22 (simulated Betpawa-price value check) in PROJECT.md before computing any results.
- 2026-11-07: Added league flags for Netherlands, Belgium, Portugal and Turkey (`web/src/badges.tsx`;
  they showed a grey box). Checked all 168 team names in the published data and archive: every one
  has a badge URL, all 173 URLs load a real image and all 148 ESPN images are distinct.
- 2026-11-07: Claude reviewed tasks 15-17. All three reports reproduced byte for byte; 168 tests
  pass. Fixed task 17 to use the pre-registered Platt (`LogisticRegression(C=1.0)`; it had used
  `calibration.fit_calibrator`, C=1e6): probabilities moved by at most 0.0007, all 25 decisions
  unchanged. Task 15 report text no longer hard-codes counts. Independent check of the new market
  definitions on 29 real Betpawa matches (2026-11-07): our model probability built from Betpawa's
  own 1X2 + over/under 2.5 sits just below Betpawa's implied probability in every market (median
  ratio 1.00-1.10, i.e. Betpawa's margin), so no definition is wrong. Observation to test later,
  not a decision: 2UP is priced at about zero margin (ratio 1.00-1.01) while 1X2 carries about 4%.
- 2026-11-07: Completed task 17 (`src/up_markets_study.py`, `reports/up_markets_study.md`,
  `tests/test_up_markets_study.py`): backtested `dc1up_1x`, `dc1up_x2`, `dc1up_12`, `home_2up`,
  `away_2up` across the five main leagues (`EPL`, `LALIGA`, `SERIEA`, `BUNDES`, `LIGUE1`) on 2024/25+
  with exact goal-order enumeration for 2UP and walk-forward Platt calibration. 24 of 25 pairs PASS
  (eligible pending >= 300 settled Betpawa priced legs) and 1 FAIL (`EPL home_2up`). No live change.
- 2026-11-07: Completed task 16 (`src/half_markets_study.py`, `reports/half_markets_study.md`,
  `tests/test_half_markets_study.py`): backtested `fh_over_0.5`, `fh_over_1.5`, `sh_over_0.5`,
  `sh_over_1.5`, `home_win_either_half`, `away_win_either_half` across all nine live leagues on 2024/25+
  with earlier-season first-half goal share `s` and walk-forward Platt calibration. 49 of 54 pairs PASS
  (eligible pending >= 300 settled Betpawa priced legs) and 5 FAIL (`EPL fh_over_1.5`, `EPL sh_over_0.5`,
  `EREDIV sh_over_1.5`, `JUPILER sh_over_0.5`, `PRIMEIRA fh_over_0.5`). No live change.
- 2026-11-07: Completed task 15 (`src/team_goals_dnb_live_study.py`, `reports/team_goals_dnb_live_study.md`,
  `tests/test_team_goals_dnb_live_study.py`): 97 settled archived matches (550 scored legs) have logged
  pre-kickoff Betpawa prices for team over 0.5/1.5 and DNB; all 6 markets have 84-97 legs and still need
  203-216 legs to reach the 300-leg threshold. No live change.
- 2026-11-07: Corrected task 17 2UP settlement definition in PROJECT.md before computing any task-17
  results: real Betpawa prices (2UP `"1"`/`"2"` always below 1X2 `"1"`/`"2"`, and DC 1UP always below
  plain Double Chance) prove `home_2up`/`away_2up` win when the team is ever two goals ahead OR wins at
  full time (`sum over scores of P(score) * [1 if home > away else P(home ever 2 ahead | score)]`).
- 2026-11-07: Pre-registered study tasks 15 (team goals and Draw No Bet with real Betpawa prices),
  16 (goals by half and win either half across all nine leagues) and 17 (Double Chance 1UP and 2UP
  across the five main leagues) in PROJECT.md before computing any results.
- 2026-11-07: Expanded research-only Betpawa market parsing and price logging after verifying all
  seven market families across real events from all nine leagues (`4958` first-half Over 0.5/1.5,
  `4976` second-half Over 0.5/1.5, `80000` Double Chance 1UP `1X`/`X2`/`12`, `28000850` 1X2 2UP `1`/`2`,
  `1096806`/`1096809` Win Either Half `Yes`, and `28000173` 10-minute interval `X` as `interval_10_draw`).
  Trimmed real event 38292840 added to `tests/fixtures/betpawa_research.json`; parser and isolation
  tests pass. No live model, gate or slip behavior changed.
- 2026-11-04: Owner-authorized results repair and merge. Added independent ESPN settlement after
  full/final/price runs, complete-goal verification for 1Up/first scorer, exact competition/team/date
  matching, cached responses and outage-safe history. Backfilled 20 missing November results;
  every original prediction, chosen leg, odds and staking setting checked unchanged. 162 tests
  passed, 4 skipped; build and phone browser checks passed in Chrome (Edge failed to launch).
- 2026-11-03: Date strips initially position the selected day with two later days visible, keeping
  Today near the right side on the default Bets and Matches screens. Added a phone-width browser
  assertion. No prediction, settlement, or data-processing behavior changed.
- 2026-11-03: Daily predictions now retries the normal refreshed prediction three times when an
  external source fails, then uses the existing `--no-refresh` cached-data path so a prolonged
  Understat timeout does not prevent settlement/publication. Prediction and processing methods are
  unchanged. Local frontend setup is documented as `cd web; npm ci`; the repository root is not an
  npm package.
- 2026-10-29: Four-league integration implemented on codex/new-leagues only, not merged. Saved
  completed-season calibrators, fixed rho, strict source names, verified badges, ESPN score settlement,
  task-13 market blocking and resilient monthly gates. Exact original-five regression passed.
  STOPPED incomplete: no real N1 upcoming prediction at the current time; all-four acceptance and
  new-league screenshots cannot pass honestly. Original live artifacts restored; no push or merge.
- 2026-10-29: Began new-league integration preflight on a separate branch. Live Betpawa identities,
  football-data/Betpawa/ESPN team lists and 72 logo URLs verified; integration verification report
  records historical size evidence. No live prediction code changed.
- 2026-10-29: Research team-total parsing logs and skips invalid handicap rows so this optional
  collection cannot disrupt existing market parsing. Final full suite: 132 passed.
- 2026-10-29: Confirmed the browser replay root cause: service workers bypassed routed fixtures
  on reload. Test contexts now block them; ALL PASSED in light/dark at 375px, including 3 real
  schedule-only rows on 27 October. Final light/dark screenshots inspected; app unchanged.
- 2026-10-29: Completed task 13: four leagues READY by the pre-registered rule, real historical
  CSVs and ESPN/Betpawa responses cached; no live leagues changed. Source failures during the cached
  pipeline check were caught and publication finished with health ok and zero new fixtures; generated
  tracked data was restored. Browser replay now passes in both themes with service workers blocked.
- 2026-10-29: Task 14 overlap study keeps independent tiers; limiting a match to two slips failed
  the registered matched-return rule. Report and known-answer optimizer-state tests added.
- 2026-10-29: Candidate market prices (home/away over 0.5/1.5 and DNB) parsed from verified real
  Betpawa event 38781890 and logged as research only in full/price snapshots. Team handicaps are
  line times four; DNB names are 1/2. Real-response parser and selection-isolation tests pass.
  Additional monitor-isolation checks use real archive predictions; full engine suite:
  131 passed, 1 skipped (2026-10-29).
- 2026-10-29: Repository made public (unlimited Actions minutes). External timer (cron-job.org job 8716884)
  changed from every 30 to every 15 minutes, 06:00-23:45 EAT: final run and notification now ~40-55 min before
  the first kick-off (was ~25-55), and twice as many price snapshots before kick-offs. No code logic changed.
- 2026-10-29: Pre-registered research tasks 13 and 14 before any results; implementation pending.
- 2026-10-29: Browser checks select a real fixture's badge and an available league table from the
  committed test data; schedule days use Tanzania time explicitly and replay uses the captured
  publication time. Test contexts block service workers so reloads cannot bypass response routing
  and mix current production data with captured fixtures. The app already supports schedule-only days
  through MatchesRedesign; the earlier diagnosis from the unused Matches component was incorrect.
- 2026-10-29: Final-slip churn study (task 12) kept the current final selection: K improved estimated
  return by +1.14 points, but its 95% CI (-1.86 to +4.03) failed the pre-registered lower-bound rule.
  The report and synthetic known-answer tests were added; no live preview/final behavior changed.
- 2026-10-29: Pre-registered task 12, the final-slip churn study, before computing any result. It
  compares current final selection with never changing and a fixed 3%-relative "keep preview"
  threshold on matched day/tier returns; no live preview/final behavior has changed.
- 2026-10-29: Owner-approved overs-only live rule: under 2.5/3.5 cannot enter live slips or the
  match-page best pick, while their model probabilities and all research/gate markets remain intact.
  BTTS remains outside slips. Best-pick tie priority is over goals, double chance, 1Up, then team win.
- 2026-10-29: Prepared the repository documentation for public visibility after auditing all 145
  reachable commits and every workflow. No real secret was found; GitHub Secret names and the public
  cron job ID are references only. Workflow permissions were already minimal for their push steps, so
  no workflow or schedule change was needed.
- 2026-10-29: Studies only, no live change (tasks 8-11): team tendencies rejected; market mode re-confirmed
  for La Liga, Serie A, Bundesliga, Ligue 1; team over 0.5/1.5 and Draw No Bet pass the gates in 28 of 30
  league pairs (not live yet); dropping under goals costs nothing measurable (awaiting owner approval).
  Betpawa lists 107 markets per match (EPL); SportPesa's robots.txt allows reading (not used yet).
- 2026-10-27: Betpawa fallback (`predict.add_betpawa_fixtures`): a match football-data has not posted yet
  (e.g. the midweek Serie A round) is priced from Betpawa's 1X2 and over/under 2.5 instead of the
  bookmaker average, within 48 hours of kick-off; the method after that is unchanged and the match is
  marked `odds_source: "betpawa"` (label on its Insights tab). Checked first on 28 matches with both
  sources: mean difference +0.04 points, typical 1.9, log loss 0.5577 (Betpawa) vs 0.5621 (average).
  Betpawa prices are fetched once per run and reused.
- 2026-10-27: run_mode also starts a full run when football-data posts upcoming matches with odds that we
  have not published (late midweek rounds), at most about once an hour; it reads only fixtures.csv,
  so no wasted runs and no model change. Tests in test_schedule.
- 2026-10-27: FIX: with no upcoming fixtures in any league (football-data had not yet posted the midweek
  round), `predict` exited with an error, so every run failed from 07:00 and nothing was published (not even
  the night's settlement). It now settles, updates archive/tables/monitoring and publishes without slips.
- 2026-10-25: line-up pitch follows SofaScore (owner's reference): straight lines, players spread evenly
  across the width (back four at ~13/38/62/87, front two at a third / two thirds), lines evenly spaced from
  the goalkeeper; replaces the earlier up/down "shape" offsets.
- 2026-10-25: line-up pitch drawn as a real team shape (full-backs/wing-backs higher and wider, centre-backs
  tucked in, wide midfielders up, holding midfielders deeper, wingers just behind the striker); unknown
  ESPN codes (e.g. RCF for Pulisic in Milan's 4-4-1-1) are read from their letters instead of falling back
  to a list. FIX: moving from one match page to another kept the previous match's line-ups (and stats); each
  match page now starts fresh. Checked on six real line-ups of 25 Oct 2026, no overlapping names.
- 2026-10-25: official line-ups appear as soon as ESPN publishes them: the match page asks ESPN directly from
  90 minutes before kick-off and re-checks every 2 minutes (no waiting for a run). Display only.
- 2026-10-25: "Full table" from a match opens `#league/<CODE>/table/<home>/<away>` and highlights the two
  teams in light blue; from the league header nothing is highlighted.
- 2026-10-25: Bets page shows the health banner only when stakes are halved ("under review"); "on watch"
  is shown on the Record page only (owner request).
- 2026-10-25: merged Codex `codex/matches-redesign` (shared calendar, league pages with table and ESPN
  news, match tabs, expected line-ups) and reworked per the owner: Matches rows keep the 1/X/2
  percentages plus one slim best-pick column (code, odds, %; same height as the boxes; won = bold light
  blue ✓, lost = faint grey ✕; empty when no pick, no "Later" placeholders); scores beside the names;
  short list names for the longest clubs. Match tabs: Insights, Form & table, Stats (H2H + match stats),
  Line-ups, Overview (after kick-off: score, goals and cards with minutes, our pick's result). Played
  matches show the line-ups actually played (stored into the archive by `src/schedule.py`, or ESPN's
  match record). `predict.backfill_archive` completes older archive entries (last 14 days) with form,
  table and head-to-head as they stood BEFORE each match and the best pick from archived Betpawa prices.
- 2026-10-25: redesigned Matches around a single best-pick state, shared Bets/Matches calendar through
  the next 14 days, schedule-only "Later" rows, league fixture/table/ESPN-news pages, and URL-backed
  Insights/Line-ups/H2H/Stats/Form tabs with official or clearly labelled expected line-ups.
- 2026-10-25: FIX (settlement safety): Understat had Rennes v Paris SG (23 Aug 2026, ESPN: Rennes at home)
  as Paris SG v Rennes, which double-counted it in tables and could have settled the real reverse fixture
  later with that score. Now `merge_results` drops a same-night row matching an official match (same teams
  within 2 days, either order) and `result_lookup` settles only results within 3 days of the match date.
- 2026-10-25: data for the Matches redesign: `best_pick` per fixture (most likely slip-eligible market paying
  >= 1.20, gates/monitoring respected, owner's market priority breaks ties; display only), full league
  `tables` (P W D L GF GA GD Pts, form) including tonight's results: cross-checked with ESPN standings,
  96/96 teams identical. `src/schedule.py` (full/final runs, ~1 min): fixtures of the next 14 days and
  expected line-ups (each team's starting XI from its last league match, labelled as such) in
  web/public/data/schedule.json.
- 2026-10-25: FIX: matches already started or finished could not be opened (only upcoming ones had an id).
  The archive now keeps the full published record of each match; matches open by date and teams
  (`#matches/<day>/<home>/<away>`) on any day; Back keeps the chosen day; data files are cached in memory
  for a minute (`lib.cachedJson`), so returning to Matches is instant. Head-to-head distinguishes "not
  computed yet" from "no meetings".
- 2026-10-25: FIX (would have stopped Monday's runs): `load_fixtures` crashed once every match of a league
  had kicked off (an empty list filter made pandas select no columns); now a boolean array, with a test.
- 2026-10-25: match page: head-to-head (last 6 league meetings since 2014/15 from our own results, with a
  summary; display only, `predict.head_to_head`) and ESPN match stats once a match has started. Today's
  Matches list keeps matches already under way (from the archive) with live scores; the live feed follows
  every ESPN event of our five leagues.
- 2026-10-25: live tracking (display only; the official result still settles overnight). `src/lineups.py`
  writes ESPN event ids (`events` in lineups.json, last 18 h to next 36 h); the app (`web/src/live.ts`)
  polls ESPN scoreboards every 45 s while open and shows live minute and score on Matches, and per leg
  ✓ / ✕ / on track plus a slip state (Live x/y, Won, Lost; Flexi aware) on Bets and Money placed bets.
  Leg rules mirror `add_actuals`; own goals count for the benefiting team (as ESPN credits them).
  Verified: 69 real matches, 1,242 legs, 0 disagreements with the official settlement
  (`npm run check:live`, recorded fixture). Browser checks use a normal phone user agent: ESPN refuses
  "Headless" browsers (not real phones).
- 2026-10-25: line-ups on a full pitch by formation (Codex branch `codex/lineup-pitch`, code only; its
  local data files were not merged). Fixes before merging: left-to-right order now has five bands (wide
  left, inner left, centre, inner right, wide right; Codex's three bands put RB Hume inside CB-R
  Mukiele); surnames keep particles ("Le Fée"); the test example is the REAL ESPN line-ups of Sunderland v
  Leeds 25 Oct 2026 (Codex's example was invented). Browser check skips Flexi placement when the Big slip
  is already in play. Recovered 576 Betpawa price rows logged only by the local backup run.
- 2026-10-25: external timer live: cron-job.org job 8716884 "BetPredz" (owner's account), POST to the
  workflow_dispatch API every 30 min 06:00-23:30 Africa/Dar_es_Salaam with a fine-grained token (Actions
  read/write on betpred only). Phone notifications live (secret PUSH_SUBSCRIPTION; test sent OK).
  Workflow mode `test-notify` sends a test notification.
- 2026-10-25: monthly gate re-check workflow; gates include settled live predictions (same rules).
- 2026-10-25: Betpawa 1Up price study pre-registered and scripted (reports "insufficient" until enough
  settled data); its first draft compared against our raw probability, which a useless price could
  beat by recalibration alone. Fixed before any real data: baseline fitted the same way.
- 2026-10-25: EPL model weight study (pre-registered): live weighting kept; gates now recompute the live
  EPL blend (`gate_column`) so rebuilt legs tables cannot change what they judge.
- 2026-10-25: notifications from the app itself (Web Push): Money -> Notifications subscribes the
  phone and shows a code; the code goes into secret PUSH_SUBSCRIPTION; the final run signs with secret
  VAPID_PRIVATE_KEY (public key in `web/src/push.ts`, handler `web/public/push-sw.js`). ntfy kept as
  an optional second channel.
- 2026-10-25: announced line-ups from ESPN's public data (`src/lineups.py`, every non-skip run,
  `web/public/data/lineups.json`), shown on match pages; display only, not a model input until a study
  shows a gain over the odds. ESPN team names added to `team_names.py` (all five leagues map).
- 2026-10-25: per league x bet type monitoring with automatic pause (`health.pair_monitor`), slip-leg
  monitor, realised slip results; Record page: price tracking, bet-type checks, real results. Past-day
  slips use #001339 (owner's choice). Tests added.
- 2026-10-25: colours from the logo (navy #000f30, electric blue #0dd9fe, gold #f6c956), real-black
  dark mode without purple; past slips on logo-blue glass; Money placed bets as month summary + day
  strip + compact table, deposits/withdrawals in their own collapsed section.
- 2026-10-25: pre-registered tier diversity study (`src/diversity_study.py`, tests); its rule picked
  no-shared-matches, but review showed the metric rewarded betting less, so live tiers stay independent.
- 2026-10-25: glass surfaces and floating four destination menu; History removed and past slip
  statuses, scores and Flexi results moved to expandable cards on Bets.
- 2026-10-25: locked (in-play) slips are published complete, incl. Flexi, so past days can show
  whether Flexi paid.
- 2026-10-25: slips settle the same night from Understat (`build_dataset.understat_results`, settlement
  only, never training data); football-data rows replace them when they arrive. Check: scores agree on
  21,932 of 21,934 matches 2014/15-2026/27 (2 later disciplinary changes), EPL 2026/27 scores and 1Up
  outcomes 70/70. Football-data lagged days (25 Oct: EPL results only to 19 Oct).
- 2026-10-25: run modes (final / full / prices / skip) with an external 30-minute timer; final slips
  before the first match (locked, phone notification via ntfy); Betpawa price log and CLV report
  (`src/prices.py`); Bets page shows Preview / Final. Tests: test_schedule, test_prices, final history.
- 2026-10-25: accumulator legs now show the selected team's badge, or both badges for match-wide markets.
- 2026-10-25: gates made one-sided (over-confidence only): La Liga over 1.5 and EPL under 3.5 back in
  slips; 6 pairs remain excluded. Tests in `engine/tests/test_market_gates.py`.
- 2026-10-25: pre-registered league x market gates run (`engine/src/market_gates.py`); the 8 FAIL
  pairs are excluded from slip legs (`predict.failed_gates`, `build_slips(blocked=...)`), still shown
  on match pages. Tests added.
- 2026-10-25: match lists and details now show current table position and last-five form for display only.
- 2026-10-25: GitHub Actions now use the latest Node 24 action majors for checkout, Python setup and caching.
- 2026-10-24: fixtures now carry `context` (current-season table position, played, points, goal
  difference, last-5 form per team) for display only; the table is not a model input (rejected study).
- 2026-10-23..24: data pipeline, Dixon-Coles + backtest, calibration + goal timing, accumulators,
  live pipeline, React app, GitHub Actions + Vercel, Betpawa odds, per-day bets, money ledger,
  health check, factor/injury studies, five leagues (EPL blended, others market mode), badges,
  BetPredz logo, staking modes, "why this bet", pilot stake cap, this handbook.
