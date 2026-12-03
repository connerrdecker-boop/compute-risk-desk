# PLAN.md

The team's working plan. Agents read and update this file, so a new session can pick up where
the last one stopped. Keep it short; replace old content instead of adding to it.

## Current goal
Ship the compute-cost app for the Dec 8 demo: deployed on Streamlit, critic and examiner run, every member with a commit.

## Decisions so far
- 2026-12-02: The question is pay as you go vs reserve vs pay as you go with H100 futures, for one month, from the renter's side. It follows our Nov 17 presentation and the official app idea for topic 2.
- 2026-12-02: Prices in dollars per GPU-hour, use and hedge share as decimals in code and percentages on screen, one GPU-month = 730 hours to match the contract.
- 2026-12-02: The contract is not trading, so every futures price is a user scenario and is labeled that way. No futures price is ever shown as a market price.
- 2026-12-02: Starting prices are two published figures for Nov 24, 2026, stored with their source in `data/reference-prices_2026-12-02.csv`.
- 2026-12-02: Silicon Data's terms of use do not allow copying its daily index values, so the daily series in the app is a made-up pseudo month, labeled as such.
- 2026-12-02: Second pass the same day. The first version was two tabs and too plain. Added a decision map, a price cap priced two ways, a Monte Carlo risk simulator, a margin account and a storage tab, each with its own independent checks.
- 2026-12-02: Price model is geometric Brownian motion with daily steps and a fixed seed, because it is the model from class and it has closed-form checks. It is a simplification and the app says so.
- 2026-12-02: The cap is priced with Black's model after matching the average's mean and variance, and by simulation next to it, so one number has two methods.
- 2026-12-02: Volatility (30%), the risk-free rate (4%) and margin (300 and 225 dollars a contract) are assumptions and are labeled that way. CME has not published margins.
- 2026-12-02: Third pass, looks only. Dark theme, bundled open-license fonts, a header drawn from the live simulation, chart cards and styled tables. No formula changed. The page repeats its colors in CSS so it still looks right if `.streamlit/config.toml` is missing.
- 2026-12-02: Repository is connerrdecker-boop/compute-risk-desk, deployed at https://compute-risk-desk.streamlit.app/. Backup screenshots are in docs/screenshots/.
- 2026-12-02: Still left out: fees, bid-ask spread, the provider's short hedge, more than one month, jumps and mean reversion in the price model.
- 2026-12-02: Contracts round to whole numbers with halves rounding up (not Python's round, which rounds 2.5 down).

## Next steps
1. Run the critic in a new session. Log every finding in `AI_LOG.md` section 2, check each one ourselves, fix or explain.
2. Run the examiner, answer its questions as a team, paste its report into `AI_LOG.md` section 3, and save the conversation for Brightspace.
3. Tommy and Josh each make their own commit. Fill in usernames and contributions in the README.
4. Open the live app (https://compute-risk-desk.streamlit.app/) on a laptop and a phone and click through every tab.

## Open questions
- Check the contract status again on Dec 7 in case the CFTC or CME announces something before the demo.
- Decide who presents which part on Dec 8. Seven tabs is a lot for one demo, so pick the three we will show live.
- Ask the professor whether she has a view on a sensible volatility for GPU rental prices.
