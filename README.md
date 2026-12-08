# Compute risk desk

MSF 8615 Derivatives, Villanova University. Team: Tommy Convey, Conner Decker, Josh Wade.

**Live app:** https://compute-risk-desk.streamlit.app/

Backup screenshots of the running app (Dec 2, 2026) are in [`docs/screenshots/`](docs/screenshots/).

## The question
A company needs GPUs for a month. Should it pay by the hour, reserve capacity at a lower rate, pay by the hour and lock the price with CME's planned H100 compute futures, or buy a price cap? The app shows the cost of each choice, how risky each one is, how much cash a futures hedge can tie up, and why compute futures can't be priced like oil or gold futures.

This follows our Nov 17 presentation on compute futures. The contract is not trading yet, so every futures and option price in the app is a scenario.

## Inputs and outputs
- **Inputs:** number of GPUs, planned use (% of the month each GPU is busy), on-demand price, reserved price, the futures price you lock in, the share of planned hours you hedge, your provider's rate minus the index (basis), a price trend, a volatility, a risk-free rate, days until the contract month, the cap strike, margin per contract, and optionally an actual use that differs from the plan. All prices are in dollars per GPU-hour.
- **Outputs, by tab:**
  - **Decide:** cost of paying as you go and of reserving, the break-even use, and a map of which choice ends up cheapest for each mix of next month's price and your actual use.
  - **Hedge with futures:** contracts bought, rent paid, futures gain or loss, net cost and net price per hour used, with warnings when the position is over or under hedged.
  - **Price cap:** the premium of a call option on the month's average price, by formula and by simulation, and the most you can pay per hour with the cap.
  - **Risk simulator:** thousands of simulated price paths, the range of the month's average price, and the spread of the monthly bill under each choice.
  - **Margin and cash:** a day-by-day futures margin account on a simulated path, with margin calls and the cash they need.
  - **Why compute isn't oil:** a published H100 forward curve next to what the cost-of-carry formula would give for a stored commodity.
  - **Method and data:** the formulas, what is published and what is assumed, and the limits.

One month for one GPU is counted as 730 hours, the same size as one futures contract. The contract month has 30 daily readings.

## Data
| File in `data/` | Source | Date and time saved | Terms of use: can it be public? |
|---|---|---|---|
| `reference-prices_2026-12-02.csv` | Six H100 figures quoted from three Silicon Data posts, each with its date and link in the file. (1) Spot rental index \$3.10 and 12-month term rate \$2.81 for Nov 24, 2026, from the post on GPU rental curves (Nov 26, 2026). BuySellRam's "AI GPU Market Update" (Nov 28, 2026) reports the same two. (2) Index \$2.00 on Dec 9, 2025, from the post on the H100 price spike (Jan 9, 2026). (3) Index \$2.63 on Sep 7, 2026 and Silicon Data's forward curve at \$2.50 three months out and \$2.14 twelve months out, from "A practitioner's guide to the compute futures hedge" (Sep 14, 2026). | Dec 2, 2026, evening ET | Six published numbers quoted with their sources. Yes. |
| `pseudo-h100-index_2026-12-02.csv` | Made up by us. 30 daily prices between \$2.90 and \$3.20 that look like an H100 index. Not market data. | Dec 2, 2026, evening ET | Our own file. Yes. |

What is observed and what is assumed:
- **Observed:** the six reference prices above. Two are the starting prices in the sidebar, two set the "repeat the last year" trend preset, and three are the forward curve in the storage tab. The forward curve is Silicon Data's own curve built from term rental rates. It is not a set of futures quotes. Our Nov 17 slides also showed \$3.10 for the index on Nov 15, 2026.
- **Published contract terms (in `pricing.py`, not a data file):** 730 GPU-hours per contract, quoted in dollars per GPU-hour, one-cent tick worth \$7.30, cash settled on the monthly average of Silicon Data's H100 index. Sources: CME Group's compute futures page (https://www.cmegroup.com/markets/energy/power/compute-futures.html) and Silicon Data's hedging guide (https://www.silicondata.com/blog/practitioners-guide-compute-future-hedge-step-by-step). Both viewed Dec 2, 2026.
- **Contract status:** announced May 12, 2026. The Oct 5, 2026 launch was delayed and the CFTC review was extended to Jan 8, 2027, according to November 2026 news reports (for example https://startupfortune.com/cmes-nvidia-gpu-rental-futures-delayed-again-as-cftc-extends-review-to-january/). Checked Dec 2, 2026.
- **Assumptions:** volatility (30% a year to start), the risk-free rate (4% to start), both margin levels (\$300 and \$225 a contract to start, because CME has not published margins for this contract), 30 readings in the month, and the price model itself.
- **Scenarios:** the futures price, the cap strike, the index average, the basis, the use numbers, and anything typed over the starting prices. The app labels them.
- **Pseudo data:** the daily price month. The app labels it as made up.
- **Simulated data:** the price paths. They come from a random number generator with a fixed seed, so the same inputs always give the same paths.

Data we chose not to use: Silicon Data shows daily H100 index values on its public index page. Its terms of use (https://www.silicondata.com/terms-of-use, read Dec 2, 2026) do not allow copying or storing site content without written consent, as we read them, so we did not put that series in this repository or in the app. We use a pseudo month and single quoted figures instead.

- Licensed data (Bloomberg, FactSet, Risk.net, WRDS, ...) does not go into a public repository or into AI tools. None is used here.
- Fonts: Archivo and IBM Plex Sans, both under the SIL Open Font License, which allows redistribution. The font files and their license texts are in `assets/fonts/`. The drawing in the header is made from the app's own simulation.

## Method
Formulas are in `pricing.py`, the simulation is in `simulate.py`, charts are in `charts.py`, the page's styling is in `ui.py`, and `app.py` is only the page. Prices are dollars per GPU-hour. Rates, volatility, use and hedge share are decimals in code. Time is in years in code, with one day = 1/365. Costs are dollars for one month.

**Costs and the futures hedge (Hull, Options, Futures, and Other Derivatives, 11th ed., Chapter 3)**
- Hours used = GPUs × 730 × use
- Pay as you go = hours used × on-demand price
- Reserve = GPUs × 730 × reserved price. You pay for every hour, used or not.
- Break-even use = reserved price ÷ on-demand price. If it is above 100%, reserving never wins.
- Contracts bought = planned hours × hedge share ÷ 730, rounded to a whole contract
- Rent paid = hours used × (index average + basis)
- Futures gain or loss = contracts × 730 × (index average − futures price). This is the long side, the renter's hedge.
- Net cost = rent paid − futures gain or loss
- Settlement price = the plain average of the daily index over the month

With every hour hedged and no basis, the net cost is hours × futures price wherever the index ends up. That is the long hedge, and the basis is why a hedge is not perfect.

**Margin account (Hull, Chapter 2).** Each day the futures gain or loss is added to the balance. If the balance falls below the maintenance level, there is a margin call and the holder tops the account back up to the initial margin.

**Stored commodity forward (Hull, Chapter 5).** F = S × e^((r + u − y) × T), with rate r, storage cost u and yield y. The app backs out the y that a published compute forward curve would need. Compute can't be stored, so the cash-and-carry trade behind this formula does not exist for it.

**Price simulation (Hull, Chapter 21).** Geometric Brownian motion with daily steps: each day the price is multiplied by exp((trend − vol²/2) × 1/365 + vol × √(1/365) × Z), where Z is a standard normal draw. The month's average of each path is that path's settlement price, and each path gives one bill for each choice.

**Price cap (Hull, Chapter 26, average price options).** The cap is a call option on the month's average index. The average of lognormal prices is not exactly lognormal, so the app matches the average's mean and variance and uses Black's model for options on futures: c = e^(−rT) × [F N(d1) − K N(d2)]. The same premium is also computed by simulation and the two are shown side by side. Each daily reading is assumed to have expected value equal to the futures price. The bill with a cap is rent paid − contracts × 730 × max(index average − strike, 0) + the premium grown at the risk-free rate to the settlement date.

## Tests
Run `pytest`. There are 205 checks. Each one compares the code with a number that did not come from the code under test.

| Test file | What is checked | Checked against |
|---|---|---|
| `tests/test_pricing.py` | Contract size and tick value | CME's page: 730 GPU-hours, \$7.30 per tick |
| | Futures gains day by day, and the same flows through the margin account | Silicon Data's published example: 50 contracts entered at \$2.46, settlements \$2.49, \$2.47, \$2.52, \$2.50, \$2.55, cash flows +\$1,095, −\$730, +\$1,825, −\$730, +\$1,825, total \$3,285 |
| | Monthly rent for 50 GPUs at \$2.63 | Hand calculation from Silicon Data's inputs: 36,500 × 2.63 = \$95,995 |
| | The hedge locks the price | The long hedge from our Nov 17 slides (lock today's \$3.10), worked by hand for a rise to \$4.00 and a fall to \$2.50: net \$3.10 either way |
| | Basis adds to the locked price | Silicon Data's guide (futures price + \$0.15 basis) and a hand calculation: 36,500 × 2.61 = \$95,265 |
| | Over-hedged case, break-even use, contracts needed, settlement average | Hand calculations written out in the tests, plus identities |
| | Black's model | Hull's Chapter 15 example from the course template (c = 4.76, p = 0.81), priced on the forward 42 × e^0.05. Put-call parity. Zero-volatility limit |
| | Cap formula | One reading must equal Black's model. Put-call parity on the average. Must be cheaper than an option on one day's price. Zero-volatility limit |
| | Moments of the average | Known lognormal formulas for one reading, and a two-reading case worked by hand |
| | Cap as a hedge | Hand calculations (\$3.22 and \$2.62 an hour) and the identity price = min(index, strike) + premium + basis |
| | Margin account | A three-day account worked by hand with one margin call, accounting identities, the exact maintenance boundary, and the short side as a mirror image |
| | Stored commodity forward and implied yield | Hand calculations: 2.63 × e^0.04 = \$2.7373, yields of 24.618% and 24.277%, and a round-trip identity |
| | Trend between two published prices | Hand calculation: ln(3.10 ÷ 2.00) ÷ (350 ÷ 365) = 45.704% |
| | The decision map | Three points worked by hand, one where each choice wins |
| | Bad inputs | 48 cases such as negative GPUs, use above 100%, a zero price, maintenance above initial margin |
| `tests/test_simulate.py` | Simulated prices | Zero volatility must follow the trend exactly. The last day's mean must match spot × e^(trend × T). The monthly average's mean and standard deviation must match the closed-form moments |
| | Simulated bills | A hand calculation on two prices, agreement with the one-at-a-time formulas, a full hedge leaving zero spread, and basis noise leaving exactly hours × noise |
| | Cap by simulation | Must agree with the formula, with Black's model for one reading, and with put-call parity. A fair premium must leave the average bill unchanged |
| `tests/test_data.py` | The pseudo month and the six reference prices | Rows typed from the sources, the average worked by hand (91.80 ÷ 30 = \$3.06), the day count between two dates counted by hand, and 11 broken-file cases |
| `tests/test_ui.py` | Display helpers | Text is escaped, dollar signs cannot turn into math, the header drawing has one line per path |
| `tests/test_app.py` | The page itself | Runs the app and compares the numbers on screen with hand calculations listed at the top of the file, plus zero use, over-hedging, a negative rent rate, zero volatility, no hedge, and maintenance above initial margin |

Tolerances: dollar amounts must match to half a cent. Identities must match to a millionth of a dollar, which only allows for computer rounding. Counts must match exactly. Simulation results use a fixed seed, so they repeat exactly, and they must match the formulas within 4 standard errors. The cap by simulation gets a further 1% because the formula it is compared with is itself a shortcut.

What the tests cannot show: that our volatility, trend or margin assumptions are realistic, that GPU prices really follow a random walk, that a real futures price would be near today's index, or how the contract will behave once it trades. They show the code does what the method says. They do not show the method fits the market.

Two bugs the tests caught while we built this: a balance sitting exactly on the maintenance margin triggered a margin call because of computer rounding, and with zero volatility the app said the hedge removed 100% of the risk when there was no risk to remove. Both are fixed and both have a test.

The agent skill in `.agents/skills/check-the-numbers/` tells coding agents how to add checks like these.

## How to run
In a GitHub Codespace, or in VS Code on your laptop (first follow
[`docs/local-setup.md`](docs/local-setup.md); this also works where Codespaces are blocked):
```
pip install -r requirements.txt
pytest
streamlit run app.py
```
New to Streamlit? [`docs/streamlit.md`](docs/streamlit.md) explains how an app works (the script
reruns from top to bottom on every click), with caching, layout and deployment.

## Limitations
- The contract is not trading, so there is no real futures price and no listed option on it. A real futures price could sit above or below today's index, because nothing like storage ties the two together.
- The price model is a plain random walk with constant volatility. Real GPU prices can jump and may pull back toward a normal level, as electricity prices do. The simulation shows a range of outcomes under our assumptions. It is not a forecast.
- Volatility, the risk-free rate and the margin levels are our assumptions, not observed values.
- The cap premium uses a shortcut that treats the monthly average as lognormal, and it assumes each daily reading is expected to equal the futures price. The app shows the simulated premium next to it.
- The margin tab uses one simulated path, rescaled to start at the futures price, as the daily settlement price. A real futures price would move differently from the spot index.
- One month and the renter's side only. A cloud provider's short hedge is the mirror image.
- No exchange fees, broker fees or bid-ask spread. No interest on the margin account.
- Use is spread evenly over the month. A renter who uses most of their hours on a few days would not pay the monthly average.
- The basis is a fixed number plus optional random noise. In practice a provider's rate can drift away from the index.
- The reserved price is a one-year rate and a real reservation commits you for the year. The app compares one month of it.
- The forward curve in the storage tab is Silicon Data's curve for one day, Sep 7, 2026. Curves change, and by late 2026 some reports had the market expecting rents to rise.

## AI use
We used Claude (Anthropic) to plan the app, write the code and tests, and draft this README. The question comes from our Nov 17 presentation. Claude looked up the published numbers and their sources on Dec 2, 2026, and every expected value in the tests has its source or its arithmetic written next to it. [Team: add one sentence on what you re-checked by hand yourselves.] Details are in `AI_LOG.md`.

## Team contributions
| Name | GitHub username | Own-account commit | Main contributions |
|---|---|---|---|
| Conner Decker | connerrdecker-boop | [63765ba](https://github.com/connerrdecker-boop/compute-risk-desk/commit/63765bac85710e9753bb732646bee0c3373f8673) | Set the question from our Nov 17 presentation, directed the build with Claude, created the repository, uploaded the app and deployed it on Streamlit |
| Tommy Convey | tommyconvey-lang | [6867445](https://github.com/connerrdecker-boop/compute-risk-desk/commit/6867445) | Co-presented the Nov 17 compute futures presentation, presented the app demo, and re-checked the margin and storage numbers by hand |
| Josh Wade | joshwade1122-pixel | [fe798bd](https://github.com/connerrdecker-boop/compute-risk-desk/commit/fe798bd) | Co-presented the Nov 17 compute futures presentation, presented the app demo, and re-checked the Decide and Hedge numbers by hand |

---

## Project objective: explain and verify
The team can explain what the app computes, why the method fits the question, and how each
displayed number was verified, and every member presents part of the group demo. The team is
responsible for the output, whoever or whatever wrote the code. The evidence: tests against
independent numbers (`tests/`) and `AI_LOG.md` (AI use, the critic's review, examiner practice),
scored against [`RUBRIC.md`](RUBRIC.md). Every member also makes at least one commit under their
own GitHub account (criterion 7).

## Files in this repository
| File | Who uses it | What it is for |
|---|---|---|
| `README.md` | You | This page: the question, data, method, checks, limitations and team |
| `AI_LOG.md` | You | How you used AI, the critic's findings and your fixes, and examiner practice |
| `RUBRIC.md` | You read it | How the app is graded |
| `AGENTS.md` | The agent | Standing rules it reads every session. Add a rule when it repeats a mistake |
| `PLAN.md` | The agent | Notes on the current task, so a new session can pick up where the last one stopped |
| `app.py`, `charts.py`, `ui.py`, `pricing.py`, `simulate.py`, `tests/`, `data/` | Code | The page, the charts, the styling, the formulas, the Monte Carlo simulation, the checks, the dated data files |
| `assets/fonts/`, `.streamlit/config.toml` | Code | The fonts with their licenses, and the app's colors |
| `docs/` | You, when needed | Guides: [laptop setup](docs/local-setup.md), [coding agents](docs/agent-setup.md), [Streamlit](docs/streamlit.md), [git as a team](docs/git-and-teamwork.md) |

To read a `.md` file with its formatting: on github.com, click it. In a Codespace, right-click it
and choose **Open Preview** (Ctrl+Shift+V).

## Working with agents
Set up the agent you want with [`docs/agent-setup.md`](docs/agent-setup.md): GitHub Copilot (free
for students), Antigravity CLI, Codex or Claude Code. All of them read `AGENTS.md`. Use each tool's
built-in plan mode to plan a step. Two review helpers live in `.github/agents/`:
- `critic`: adversarial review in a new session; cannot edit files; findings go in `AI_LOG.md`
- `examiner`: asks practice questions for the group demo and scores them against `RUBRIC.md`

In Copilot, pick them from the agent menu. In other tools, start a new session and ask the agent
to read the file and follow it (`docs/agent-setup.md` has the prompt).

## Working as a team
See [`docs/git-and-teamwork.md`](docs/git-and-teamwork.md): pull before you start, one owner per
file, push when a piece of work is done, and what to do when git reports a merge conflict.
