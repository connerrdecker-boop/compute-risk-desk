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
| | | | | | |

## 3. Examiner practice
Before the demo, run the examiner agent with `RUBRIC.md` and paste its report here. Practice scores
do not determine grades.

- Date and commit reviewed:
- Team members (3-5), GitHub usernames, and own-commit links:
- Evidence inspected and evidence it could not see:

| Criterion | Level | Maximum | Awarded | Evidence and next step |
|---|---|---|---|---|
| 1. Finance | | 25 | | |
| 2. Verification | | 25 | | |
| 3. Working app | | 10 | | |
| 4. Data and privacy | | 10 | | |
| 5. Agent supervision | | 10 | | |
| 6. Group presentation and demo (practice) | | 15 | | |

| Student | GitHub username | Own-account commit link | Criterion 7 (5 or 0) |
|---|---|---|---|
| | | | |

Use the level conversion in `RUBRIC.md`. Mark evidence the examiner could not see "not assessed",
and report a complete total only when every criterion is assessed.
