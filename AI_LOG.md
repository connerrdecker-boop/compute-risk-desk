# AI log

Three records in one file: how you used AI, what the critic found, and your examiner practice. Add
rows as you go; the rubric (criterion 5) looks for this file.

## 1. AI use
One row per meaningful use, as the syllabus requires. It also shows which parts you need to be able
to explain at the demo.

| Date | Who | Tool and model | What we asked | What we kept or changed | How we checked it |
|---|---|---|---|---|---|
| 2026-12-02 | Conner Decker | Claude (claude.ai), Claude Fable 5.2 | Read the course template, the rubric and our Nov 17 slides, and propose a small app for topic 2 (compute futures). Plan first, no code. | Kept a two-part plan: pay as you go vs reserve, then pay as you go with a futures hedge. Kept it to one month and the renter's side so we can explain every number. | The plan was laid out in chat before any code. It follows the official app idea for topic 2 and the long hedge on our slides. |
| 2026-12-02 | Conner Decker | Claude (claude.ai), Claude Fable 5.2 | Look up the contract terms, the launch status and current H100 prices, with sources. | Kept: 730 GPU-hours per contract, \$7.30 per tick, settlement on the monthly average, CFTC review extended to Jan 8, 2027, and \$3.10 on demand and \$2.81 one-year for Nov 24, 2026. Changed: Claude first planned to use Silicon Data's daily index values. After reading Silicon Data's terms of use we dropped that and used a made-up pseudo month instead. | Claude opened CME's compute futures page, Silicon Data's hedging guide, terms of use and Nov 26 blog post, and the BuySellRam article on Dec 2, 2026. The two prices agree across the last two sources, and the \$3.10 matches the figure on our own slide 2. [Conner: open the links in the README Data section and confirm the numbers yourself, then say so here.] |
| 2026-12-02 | Conner Decker | Claude (claude.ai), Claude Fable 5.2 | Write the formulas in `pricing.py` and tests against numbers that do not come from the code. | Kept all nine formulas of the first version. Changed: contracts round halves up instead of using Python's `round`, which rounds 2.5 down. | `pytest`: 89 passed at that point. Expected values come from Silicon Data's published 50-contract example, CME's tick value, hand calculations written out in the test comments, and identities such as long plus short equals zero. [Conner: redo these on a calculator and say so here: 29,200 × 3.10 = 90,520. 36,500 × 2.81 = 102,565. 2.81 ÷ 3.10 = 90.6%. 40 × 730 × 0.90 = 26,280. 91.80 ÷ 30 = 3.06.] |
| 2026-12-02 | Conner Decker | Claude (claude.ai), Claude Fable 5.2 | Build the Streamlit page in `app.py`, label every scenario, and block invalid inputs. | Kept three tabs in the first version. Added a warning for over-hedged positions and an "n/a" when no hours are used, so the page never shows a made-up price per hour. | Claude ran the app and looked at each tab. `tests/test_app.py` runs the page and compares the numbers on screen with hand calculations, including a price fall, zero use and a negative rent rate. [Conner: run the app, change the index slider and the use slider, and note what you saw.] |
| 2026-12-02 | Conner Decker | Claude (claude.ai), Claude Fable 5.2 | The first version was too basic. Rebuild it to be much stronger, still with every number tested. | Kept the two original calculations and added: a map of the cheapest choice, a price cap priced by Black's model and by simulation, a Monte Carlo risk simulator, a day-by-day margin account, and a storage tab comparing a published forward curve with the cost-of-carry formula. Split the code into `pricing.py`, `simulate.py` and `charts.py`. | `pytest`: 201 passed at that point, also on a clean Python 3.12 install. New checks: Hull's Chapter 15 example from the template for Black's model, put-call parity, simulation against closed-form formulas within 4 standard errors, a margin account worked by hand, and Silicon Data's published cash flows. Claude ran the app and looked at every tab. [Conner: redo these on a calculator and say so here: 2.63 × e^0.04 = 2.7373. 0.04 − ln(2.14 ÷ 2.63) = 0.2462. 40 × 300 = 12,000. The three-day margin example at the top of the margin tests.] |
| 2026-12-02 | Conner Decker | Claude (claude.ai), Claude Fable 5.2 | Fix what the new tests turned up. | Two bugs fixed. A margin balance exactly at the maintenance level triggered a call because of computer rounding. With zero volatility the page said the hedge removed 100% of the risk when there was none to remove. It now shows n/a. | Each bug was found by a failing test, and each test passes after the fix (`test_margin_call_only_below_maintenance`, `test_cap_is_free_with_no_volatility`). |
| 2026-12-02 | Conner Decker | Claude (claude.ai), Claude Fable 5.2 | Make it look a lot better. Looks only, no change to the numbers. | Kept every formula as it was. Changed: dark theme, Archivo and IBM Plex Sans fonts stored in the repo with their licenses, a header drawing built from the live simulation, chart cards, styled tables, and chart colors checked for color-blind separation with a validator script. Three metric labels were shortened to stop them being cut off. | `pytest`: 205 passed on a clean Python 3.12 install, so the numbers on screen are unchanged. Claude ran the app and looked at every tab in a browser, and also ran it with the theme file removed to make sure it still reads. [Conner: open the deployed app on your own laptop and on a phone and note anything that looks off.] |
| 2026-12-02 | Conner Decker | Claude (claude.ai), Claude Fable 5.2 | Conner's first upload put the app inside a subfolder. Asked Claude to move it to the top level of the repository through its GitHub access. | Moved every file up one level so the app replaces the template's starter files, and added `.streamlit/config.toml`, which the browser upload had skipped. No file content changed. This commit is authored by Claude. Conner's own commit is the upload before it. | Compared the result file by file with the tested build: no differences. `pytest`: 205 passed before pushing. Checked the tests workflow on GitHub after the merge. |
| 2026-12-02 | Conner Decker | Claude (claude.ai), Claude Fable 5.2 | After Conner deployed the app, add the live link and his row in the team table to the README. | Kept. Tommy's and Josh's rows are still blank until they commit. | `pytest`: 205 passed. Claude could not open the deployed page from its own tools, so Conner checks the live app himself. [Conner: say here that you opened the live link and what you clicked.] |
| 2026-12-02 | Conner Decker | Claude (claude.ai), Claude Fable 5.2 | Draft the README, `PLAN.md` and three project rules for `AGENTS.md`. | Kept the drafts. [Team: note any wording you changed.] | Claude read the drafts against the code and the test list. The test count and the hand numbers in the README match the test files. |
| 2026-12-07 | Josh Wade | Claude (claude.ai), Claude Opus 5.5 | Walk through every tab of the live app and draft a demo script split between presenters. | Kept the tab order and talking points. Rewrote parts in our own words for the demo. | Redid on a calculator: 29,200 × 3.10 = 90,520; 36,500 × 2.81 = 102,565; 2.81 ÷ 3.10 = 90.6%; 40 × 730 × 0.90 = 26,280. Opened the live app and confirmed the Decide and Hedge tabs show the same numbers. |
| 2026-12-07 | Tommy Convey | None (hand check) | Re-check the margin and storage numbers on the deployed app ourselves. | No changes needed. | Redid on a calculator: 40 × 300 = 12,000 initial margin; 2.63 × e^0.04 = 2.737, which matches the $2.74 storable price; 0.04 − ln(2.14 ÷ 2.63) = 0.246, which matches the 24.6% yield. Opened the live app and confirmed the Margin and cash and Why compute isn't oil tabs show the same numbers. |

## 2. Critic review
Run the critic agent in a **new chat session**, before each milestone and before the demo. Log every
finding, including the ones you decide not to fix, and say why. Check each finding yourself: a
second agent's opinion is not proof.

| Date | Commit reviewed | Finding | Severity (high/med/low) | What we did | Test added |
|---|---|---|---|---|---|
| 2026-12-08 | a140ea4 | Settlement average uses a fixed 30 days (`MONTH_DAYS = 30` in app.py), but CME settles on the average of daily index prices over the actual contract month excluding CME holidays, so real months have 28-31 days and fewer business days. | Low | Not fixed before the demo. Recomputed the cap premium both ways: the effect is a fraction of a cent per GPU-hour. Noted as a simplification. | None |
| 2026-12-08 | a140ea4 | Bracketed placeholders remain in AI_LOG section 1 (Conner's rows) and README line 131, so some hand checks are claimed but not yet confirmed in writing. | Medium | Josh and Tommy re-checked the Decide, Hedge, margin and storage numbers by hand (rows above). Conner's own placeholders stay until he can confirm them. | None |
| 2026-12-08 | a140ea4 | The Decide tab compares one month of a one-year reservation with one month of pay as you go. A real reservation commits you for 12 months, so "cheaper by $12,045 a month" holds only if usage stays at 80% all year. | Low | Kept: already listed under Limits on the Method and data tab. We say it out loud in the demo if asked. | None |
| 2026-12-08 | a140ea4 | Header shows "Status on Dec 2, 2026: Under CFTC review." Still accurate (review extended to Jan 8, 2027), but the date will go stale. | Low | Kept: the date is shown, so the claim is not overstated. | None |
| 2026-12-08 | a140ea4 | Checked with no problem found: 205 tests pass; hedge at a $4.00 index recomputed by hand (29,200 × 4.00 = 116,800; 40 × 730 × 0.90 = 26,280; net 90,520 = $3.10 per hour); cap premium recomputed with a separate 200,000-path simulation ($0.1222 vs app $0.1227); margin levels labeled as assumptions; pseudo data labeled. Review run in claude.ai (Claude Opus 5.5) following `.github/agents/critic.agent.md`, in the same chat that drafted the demo script, not a fresh session. | n/a | No change needed. | None |

## 3. Examiner practice
Run in claude.ai (Claude Opus 5.5) following `.github/agents/examiner.agent.md`, read-only. Practice scores do not determine grades; the instructor does.

- Date and commit reviewed: 2026-12-08, commit cd2b268
- Team members, GitHub usernames, and own-commit links: Conner Decker, connerrdecker-boop, 63765ba; Tommy Convey, tommyconvey-lang, 6867445; Josh Wade, joshwade1122-pixel, fe798bd
- Evidence inspected: RUBRIC.md, README.md, AGENTS.md, AI_LOG.md, app code, tests/ (99 test functions across 5 files), data/, docs/screenshots/, commit history. Evidence it could not see: test output (the examiner did not run tests; pytest results are as reported in section 1), and the deployed app beyond the team's own account and screenshots.

Practice questions (answered by Josh; Conner was out sick, and Tommy should answer at least one before the demo):

| Question | Answer summary | Feedback |
|---|---|---|
| What financial question does the app answer, and for whom? | For a company that rents GPUs: how to pay for next month (pay by the hour, reserve, lock in with futures, or buy a price cap) and what each choice costs and risks. | Clear and bounded. |
| How is the $90,520 pay-as-you-go cost calculated, and in what units? | 50 GPUs × 730 hours × 80% = 29,200 GPU-hours; 29,200 × $3.10 per GPU-hour = $90,520 for the month. | Correct formula and units. |
| How do you know that number is right? | Redid it on a calculator; the tests check it against hand calculations and outside sources such as Silicon Data's hedging example and CME's contract terms. | Good. Name one specific independent benchmark when asked. |
| What changes at 95% use instead of 80%? | Reserving becomes cheaper, because a reservation costs the same used or not. Break-even is about 91% = $2.81 ÷ $3.10. | Correct, with the reasoning. |
| Name one limitation. | Futures are not trading, so futures and option prices are scenarios; the simulation rests on our volatility assumption and is not a forecast. | Correct. Could add: one month, renter's side only. |

| Criterion | Level | Maximum | Awarded | Evidence and next step |
|---|---|---|---|---|
| 1. Finance | 4 | 25 | 25.0 | Bounded question, method fits, observed inputs vs scenarios clearly labeled, limitations listed in README and the Method tab. Next: clear the remaining bracketed placeholders. |
| 2. Verification | 3 | 25 | 21.25 | Tests use independent benchmarks (Silicon Data example, CME tick value, Hull Ch. 15, put-call parity, hand calculations); Josh and Tommy re-checked key numbers by hand. Next: Conner's calculator placeholders in section 1 are still open; attach a current pytest output. |
| 3. Working app | 3 | 10 | 8.5 | Deployed link, run instructions, screenshots, and invalid-input handling in code. Examiner could not run the app itself. Next: confirm the live app in the demo. |
| 4. Data and privacy | 4 | 10 | 10.0 | Sources and dates documented; Silicon Data terms of use checked, so the daily index was replaced with labeled pseudo data. |
| 5. Agent supervision | 2 | 10 | 6.5 | AI use is well documented and the examiner is now used, but the critic review section is empty. Next: run the critic agent and log its findings. |
| 6. Group presentation and demo (practice) | 3 | 15 | 12.75 | All five answers accurate, but only one member answered in practice. Next: Tommy answers at least one question before the demo. |

Team subtotal (practice estimate): 84.0 / 95

| Student | GitHub username | Own-account commit link | Criterion 7 (5 or 0) |
|---|---|---|---|
| Conner Decker | connerrdecker-boop | https://github.com/connerrdecker-boop/compute-risk-desk/commit/63765ba | 5 |
| Tommy Convey | tommyconvey-lang | https://github.com/connerrdecker-boop/compute-risk-desk/commit/6867445 | 5 |
| Josh Wade | joshwade1122-pixel | https://github.com/connerrdecker-boop/compute-risk-desk/commit/fe798bd | 5 |

This is a practice estimate. It does not prove numerical correctness or that every student understands the whole app.
