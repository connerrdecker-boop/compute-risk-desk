"""Streamlit page for the compute risk desk. Interface only.

Every number on screen comes from pricing.py (formulas) or simulate.py (Monte Carlo).
Charts are built in charts.py. Run with:  streamlit run app.py
Streamlit reruns this whole script on every click or input change. See docs/streamlit.md.
"""
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd
import streamlit as st

import charts
import pricing as pr
import simulate as sim
import ui
from simulate import CAP, FUTURES, NO_HEDGE, RESERVE

DATA = Path(__file__).parent / "data"
REFERENCE_FILE = DATA / "reference-prices_2026-12-02.csv"
PSEUDO_FILE = DATA / "pseudo-h100-index_2026-12-02.csv"
STATUS_DATE = "Dec 2, 2026"
MONTH_DAYS = 30


def money(x: float, cents: bool = False) -> str:
    """Plain-text dollars for metrics and tables, e.g. -$21,900."""
    digits = 2 if cents else 0
    sign = "-" if round(x, digits) < 0 else ""
    return f"{sign}${abs(x):,.{digits}f}"


def md(x: float, cents: bool = False) -> str:
    """Dollars for markdown text. The backslash stops Streamlit reading $...$ as math."""
    return money(x, cents).replace("$", "\\$")


def nice_date(iso: str) -> str:
    """Turn 2026-11-24 into Nov 24, 2026."""
    d = date.fromisoformat(iso)
    return f"{d:%b} {d.day}, {d.year}"


@st.cache_data
def load_reference(path: str) -> dict:
    return pr.read_reference_prices(path)


@st.cache_data
def load_pseudo(path: str) -> list:
    return pr.read_daily_prices(path)


@st.cache_data(show_spinner="Simulating price paths")
def run_paths(spot, drift, vol, lead_days, n_paths, seed):
    return sim.simulate_index(spot, drift, vol, lead_days, MONTH_DAYS, n_paths, seed)


@st.cache_data(show_spinner="Pricing the cap by simulation")
def run_cap_mc(forward, strike, rate, vol, lead_days, n_paths, seed):
    return sim.asian_option_mc(forward, strike, rate, vol, lead_days, MONTH_DAYS, n_paths, seed)


@st.cache_data
def build_regime(gpus, on_demand_basis, futures_price, contracts, reserve_total):
    """Cheapest choice on a grid of index averages and actual use."""
    cells = []
    price_step, use_step = 0.0625, 2.0
    for i in range(81):
        index = 1.0 + price_step * i
        for k in range(51):
            use = use_step * k
            hours = pr.hours_used(gpus, use / 100)
            plain = pr.hedged_cost(hours, index, on_demand_basis, 0, futures_price).net_cost
            hedged = pr.hedged_cost(hours, index, on_demand_basis, contracts, futures_price).net_cost
            costs = {NO_HEDGE: plain, FUTURES: hedged, RESERVE: reserve_total}
            cells.append({
                "Index": index, "Use": use, "Cheapest": pr.cheapest_choice(costs),
                "X0": index - price_step / 2, "X1": index + price_step / 2,
                "Y0": max(use - use_step / 2, 0.0), "Y1": min(use + use_step / 2, 100.0),
                "No hedge": plain, "Futures": hedged, "Reserve": reserve_total,
            })
    return pd.DataFrame(cells)


st.set_page_config(page_title="Compute risk desk", page_icon="🖥️", layout="wide")
st.markdown(ui.style_sheet(), unsafe_allow_html=True)


def show(chart):
    """Draw a chart with our own styling instead of Streamlit's default chart theme."""
    st.altair_chart(chart, theme=None)


# ---------------------------------------------------------------- data files
try:
    ref = load_reference(str(REFERENCE_FILE))
    ref_on_demand = ref["h100_on_demand_index"]
    ref_reserved = ref["h100_one_year_rate"]
    ref_old = ref["h100_index_dec_2025"]
    ref_curve_spot = ref["h100_index_sep_2026"]
    ref_curve_3m = ref["h100_forward_3m_sep_2026"]
    ref_curve_12m = ref["h100_forward_12m_sep_2026"]
    days_between = (date.fromisoformat(ref_on_demand["as_of"]) - date.fromisoformat(ref_old["as_of"])).days
    last_year_trend = pr.annual_log_growth(ref_old["value"], ref_on_demand["value"], days_between)
except (OSError, KeyError, ValueError) as err:
    st.error(f"The reference price file in data/ could not be read, so the app has stopped. Details: {err}")
    st.stop()

try:
    pseudo_rows = load_pseudo(str(PSEUDO_FILE))
    pseudo_average = pr.settlement_average([p for _, p in pseudo_rows])
    pseudo_error = None
except (OSError, ValueError) as err:
    pseudo_rows, pseudo_average, pseudo_error = [], None, err

# ---------------------------------------------------------------- inputs shared by every tab
with st.sidebar:
    st.header("Your workload")
    gpus = st.number_input("GPUs you need", min_value=1, max_value=100_000, value=50, step=1)
    use_pct = st.slider("Planned use: % of the month each GPU is busy", 0, 100, 80)
    st.caption(f"One month for one GPU is counted as {pr.HOURS_PER_CONTRACT:.0f} hours, the size of one futures contract.")

    st.header("Prices today")
    on_demand = st.number_input("On-demand price (\\$ per GPU-hour)", min_value=0.01, max_value=100.0,
                                value=float(ref_on_demand["value"]), step=0.05, format="%.2f")
    reserved = st.number_input("Reserved price (\\$ per GPU-hour)", min_value=0.01, max_value=100.0,
                               value=float(ref_reserved["value"]), step=0.05, format="%.2f")
    st.caption(
        f"Starting values are published H100 figures for {nice_date(ref_on_demand['as_of'])}: "
        f"{md(ref_on_demand['value'], True)} on Silicon Data's on-demand index and {md(ref_reserved['value'], True)} "
        "for a one-year rental. Anything you change becomes your own scenario."
    )

    st.header("Your hedge (scenario)")
    futures_price = st.number_input(
        "Futures price you lock in (\\$ per GPU-hour)", min_value=0.01, max_value=100.0,
        value=float(ref_on_demand["value"]), step=0.05, format="%.2f",
        help="There is no futures market yet, so this is your assumption. It starts equal to the on-demand index.")
    hedge_pct = st.slider("Share of planned hours to hedge (%)", 0, 150, 100, step=5)
    basis = st.number_input(
        "Your provider's rate minus the index (basis, \\$ per GPU-hour)", min_value=-5.0, max_value=20.0,
        value=0.00, step=0.05, format="%.2f",
        help="0.15 means your provider charges 15 cents above the index. Futures do not cover this gap.")

    st.header("Price model (assumptions)")
    trend_options = {
        "No trend": 0.0,
        f"Repeat the last year ({last_year_trend:+.1%} a year)": last_year_trend,
        f"Reverse the last year ({-last_year_trend:+.1%} a year)": -last_year_trend,
        "Type my own": None,
    }
    trend_choice = st.selectbox("Price trend", list(trend_options))
    if trend_options[trend_choice] is None:
        drift = st.number_input("Expected price growth (% a year)", min_value=-95.0, max_value=300.0, value=0.0, step=5.0) / 100
    else:
        drift = trend_options[trend_choice]
    vol_pct = st.slider("Volatility (% a year)", 0, 120, 30, step=5)
    lead_days = st.slider("Days until the contract month starts", 0, 330, 30, step=5)
    rate_pct = st.number_input("Risk-free rate (% a year)", min_value=0.0, max_value=20.0, value=4.0, step=0.25)
    st.caption(
        f"For scale: Silicon Data's index went from {md(ref_old['value'], True)} on {nice_date(ref_old['as_of'])} to "
        f"{md(ref_on_demand['value'], True)} on {nice_date(ref_on_demand['as_of'])}. Volatility and the rate are our assumptions."
    )
    with st.expander("Simulation settings"):
        n_paths = st.select_slider("Simulated paths", options=[2_000, 5_000, 10_000, 20_000, 50_000], value=10_000)
        seed = st.number_input("Random seed", min_value=0, max_value=999_999, value=8615, step=1)

vol = vol_pct / 100
rate = rate_pct / 100
total_days = lead_days + MONTH_DAYS

try:
    planned_hours = pr.hours_used(gpus, use_pct / 100)
    pay_go = pr.on_demand_cost(planned_hours, on_demand)
    reserve = pr.reserved_cost(gpus, reserved)
    breakeven = pr.breakeven_utilization(on_demand, reserved)
    contracts = pr.contracts_to_hedge(planned_hours, hedge_pct / 100)
    times = pr.fixing_times(lead_days, MONTH_DAYS)
    pay_time = times[-1]
    expected_average, second_moment = pr.average_moments(on_demand, vol, times, drift)
    paths = run_paths(on_demand, drift, vol, lead_days, n_paths, int(seed))
    averages = sim.monthly_average(paths, MONTH_DAYS)
    bands = sim.percentile_bands(paths, on_demand)
    sample_ids = np.random.default_rng(int(seed) + 3).choice(paths.shape[0], size=min(6, paths.shape[0]), replace=False)
    sample_paths = [[on_demand] + [float(v) for v in paths[i]] for i in sample_ids]
    input_error = None
except ValueError as err:
    input_error = err

# ---------------------------------------------------------------- header
if input_error is None:
    art = ui.header_art(list(bands["day"]), list(bands[5]), list(bands[25]), list(bands[50]), list(bands[75]), list(bands[95]),
                        sample_paths[:4], futures_price, lead_days)
else:
    art = ""
st.markdown(
    ui.header(art, [
        ("Planned contract", "CME H100 futures", ""),
        ("Contract size", f"{pr.HOURS_PER_CONTRACT:.0f} GPU-hours", ""),
        ("One-cent move", f"${pr.tick_value():.2f} per contract", ""),
        ("Settles on", "Monthly average", ""),
        (f"Status on {STATUS_DATE}", "Under CFTC review", "wait"),
    ]),
    unsafe_allow_html=True,
)
st.markdown('<p class="team">MSF 8615 Derivatives, Villanova University. Team: Tommy Convey, Conner Decker, Josh Wade.</p>', unsafe_allow_html=True)

if pseudo_error is not None:
    st.error(f"The pseudo price file in data/ could not be read, so the pseudo month is switched off. Details: {pseudo_error}")
if input_error is not None:
    st.error(f"Check your inputs: {input_error}")
    st.stop()

hedged_hours = contracts * pr.HOURS_PER_CONTRACT
tabs = st.tabs(["Decide", "Hedge with futures", "Price cap", "Risk simulator", "Margin and cash", "Why compute isn't oil", "Method and data"])

# ---------------------------------------------------------------- tab: decide
with tabs[0]:
    gap = abs(pay_go - reserve)
    if gap < 0.005:
        head, color = "Pay as you go and reserve cost the same", ui.MUTED
    elif pay_go < reserve:
        head, color = f"Pay as you go is cheaper by {money(gap)} a month", charts.COLORS[NO_HEDGE]
    else:
        head, color = f"Reserving is cheaper by {money(gap)} a month", charts.COLORS[RESERVE]
    if breakeven <= 1:
        rule = f"Reserving only wins if each GPU is busy more than {breakeven:.1%} of the month. You plan {use_pct}%."
    else:
        rule = "Reserving never wins at these prices, because the reserved price is above the on-demand price."
    st.markdown(ui.verdict(head, rule, color), unsafe_allow_html=True)

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Hours you plan to use", f"{planned_hours:,.0f}")
    c2.metric("Pay as you go", money(pay_go))
    c3.metric("Reserve", money(reserve))
    c4.metric("Break-even use", f"{breakeven:.1%}" if breakeven <= 1 else "Never")

    left, right = st.columns(2)
    with left:
        with st.container(border=True, key="card_use"):
            st.markdown(ui.card_title("Today's prices: cost against use",
                                      "Reserving is a flat line because you pay for every hour, used or not. Compute can't be stored, so a reserved hour you don't use is gone."),
                        unsafe_allow_html=True)
            rows = []
            for u in range(0, 101, 5):
                rows.append({"Use": u, "Choice": NO_HEDGE, "Cost": pr.on_demand_cost(pr.hours_used(gpus, u / 100), on_demand)})
                rows.append({"Use": u, "Choice": RESERVE, "Cost": reserve})
            show(charts.cost_vs_use(pd.DataFrame(rows), use_pct, breakeven * 100 if breakeven <= 1 else None))
    with right:
        with st.container(border=True, key="card_map"):
            try:
                plan_contracts = pr.contracts_to_hedge(planned_hours, 1.0)
                regime = build_regime(gpus, basis, futures_price, plan_contracts, reserve)
            except ValueError as err:
                st.error(f"Check your inputs: {err}")
                st.stop()
            st.markdown(ui.card_title("Next month: which choice ends up costing least",
                                      f"A scenario map, not a forecast. Futures means {plan_contracts:,} contracts locked at {money(futures_price, True)}, sized to your {use_pct}% plan. "
                                      "Across is the price. Up and down is your actual use."),
                        unsafe_allow_html=True)
            show(charts.regime_map(regime, use_pct, futures_price))

# ---------------------------------------------------------------- tab: hedge with futures
with tabs[1]:
    st.markdown(ui.lead(
        "You keep renting by the hour, so you only pay for what you use. You also buy H100 futures today. "
        "If the price rises, the futures pay you the difference. If it falls, you pay the difference back."), unsafe_allow_html=True)
    a, b = st.columns(2)
    with a:
        options = ["Type my own scenario"]
        if pseudo_average is not None:
            options.append("Average of the pseudo month")
        source = st.radio("Where the index ends up", options, horizontal=True)
        if source == "Type my own scenario":
            index_price = st.slider("Index average for the month (scenario, \\$ per GPU-hour)", 0.50, 8.00, 4.00, step=0.05, format="%.2f")
        else:
            index_price = pseudo_average
            st.caption(f"Pseudo month average: {md(pseudo_average, True)} per GPU-hour. Made-up prices, see the bottom of this tab.")
    with b:
        differs = st.checkbox("My actual use turns out different from the plan")
        actual_pct = st.slider("Actual use (% of the month)", 0, 100, use_pct) if differs else use_pct

    try:
        actual_hours = pr.hours_used(gpus, actual_pct / 100)
        hedged = pr.hedged_cost(actual_hours, index_price, basis, contracts, futures_price)
        unhedged = pr.hedged_cost(actual_hours, index_price, basis, 0, futures_price)
    except ValueError as err:
        st.error(f"Check your inputs: {err}")
        st.stop()

    m1, m2, m3, m4, m5 = st.columns(5)
    m1.metric("Contracts bought", f"{contracts:,}", help=f"Each contract is {pr.HOURS_PER_CONTRACT:.0f} GPU-hours, so this covers {hedged_hours:,.0f} hours.")
    m2.metric("Rent paid", money(hedged.rent_paid))
    m3.metric("Futures gain or loss", money(hedged.futures_gain))
    m4.metric("Net cost", money(hedged.net_cost))
    m5.metric("Net price per hour", money(hedged.price_per_hour, True) if hedged.price_per_hour is not None else "n/a")

    if hedged.price_per_hour is None:
        st.info("You used zero hours, so there is no price per hour to show. The net cost is only the futures gain or loss.")
    else:
        direction = "paid you" if hedged.futures_gain >= 0 else "cost you"
        st.markdown(
            f"You used {actual_hours:,.0f} GPU-hours and paid {md(index_price + basis, True)} an hour in rent. "
            f"The futures {direction} {md(abs(hedged.futures_gain))}. Net, you paid {md(hedged.net_cost)}, "
            f"which is {md(hedged.price_per_hour, True)} per hour used. "
            f"With no hedge you would have paid {md(unhedged.net_cost)}, and reserving would have cost {md(reserve)}."
        )

    extra = hedged_hours - actual_hours
    if contracts == 0:
        st.info("You hold no futures, so your cost moves one for one with the index.")
    elif extra > pr.HOURS_PER_CONTRACT / 2:
        st.warning(
            f"You hold futures on {hedged_hours:,.0f} hours but only used {actual_hours:,.0f}. The extra "
            f"{extra:,.0f} hours of futures are a bet on the price, not a hedge. They gain if the index rises and lose if it falls."
        )
    elif extra < -pr.HOURS_PER_CONTRACT / 2:
        st.info(f"{-extra:,.0f} of your {actual_hours:,.0f} hours are not hedged. That part of your bill still moves with the index.")

    try:
        levels = sorted({2.50, round(futures_price, 2), 4.00, round(index_price, 2)})
        columns = ["Index average", "Rent paid", "Futures gain or loss", "Net cost with futures", "Net per hour used", "Cost with no hedge", "Cost if reserved"]
        table_rows = []
        for level in levels:
            h = pr.hedged_cost(actual_hours, level, basis, contracts, futures_price)
            n = pr.hedged_cost(actual_hours, level, basis, 0, futures_price)
            table_rows.append([money(level, True), money(h.rent_paid), money(h.futures_gain), money(h.net_cost),
                               money(h.price_per_hour, True) if h.price_per_hour is not None else "n/a", money(n.net_cost), money(reserve)])
        curve = []
        for step in range(31):
            level = round(0.5 + 0.25 * step, 2)
            if level + basis < 0:
                continue
            curve.append({"Index": level, "Choice": NO_HEDGE, "Cost": pr.hedged_cost(actual_hours, level, basis, 0, futures_price).net_cost})
            curve.append({"Index": level, "Choice": FUTURES, "Cost": pr.hedged_cost(actual_hours, level, basis, contracts, futures_price).net_cost})
            curve.append({"Index": level, "Choice": RESERVE, "Cost": reserve})
    except ValueError as err:
        st.error(f"Check your inputs: {err}")
        st.stop()

    with st.container(border=True, key="card_bill"):
        st.markdown(ui.card_title("Your bill wherever the price ends up",
                                  "A scenario chart, not a forecast. A full hedge makes the futures line flat. Reserving is flat too, but it charges for idle hours and the futures do not."),
                    unsafe_allow_html=True)
        show(charts.cost_vs_index(pd.DataFrame(curve), [NO_HEDGE, FUTURES, RESERVE], index_price, "Net cost for the month"))
    with st.container(border=True, key="card_levels"):
        st.markdown(ui.card_title("The same position at other index levels", "Dollars for the month. The highlighted row is your scenario."), unsafe_allow_html=True)
        st.markdown(ui.table(columns, table_rows, emphasize="Net cost with futures", pick=money(round(index_price, 2), True)), unsafe_allow_html=True)

    with st.expander("How the settlement price is set (pseudo data)"):
        if pseudo_average is None:
            st.write("The pseudo price file could not be read.")
        else:
            st.markdown(
                "The contract does not settle on one day's price. It settles on the average of the daily index over the "
                "contract month. A renter who uses about the same hours every day pays each day's price, which adds up to "
                "hours times that same average, so the futures gain lines up with the rent bill."
            )
            pseudo_df = pd.DataFrame(pseudo_rows, columns=["Date", "Price"])
            pseudo_df["Date"] = pd.to_datetime(pseudo_df["Date"])
            show(charts.pseudo_month(pseudo_df, pseudo_average))
            st.caption(
                f"Pseudo data: {len(pseudo_rows)} made-up daily prices that look like an H100 index. They are not market data. "
                f"Their average is {md(pseudo_average, True)}. Silicon Data's terms of use do not allow copying its daily index values, so we do not publish them here."
            )

# ---------------------------------------------------------------- tab: price cap
with tabs[2]:
    st.markdown(ui.lead(
        "Futures lock the price both ways. A cap is a call option on the month's average price. You pay a premium today, "
        "it pays you if the average ends above the strike, and you keep the savings if prices fall. No such option is listed, "
        "so this is a what-if priced with our volatility assumption."), unsafe_allow_html=True)
    k1, k2 = st.columns([1, 3])
    with k1:
        strike = st.number_input("Cap strike (\\$ per GPU-hour)", min_value=0.05, max_value=100.0,
                                 value=float(round(futures_price, 2)), step=0.05, format="%.2f")
    try:
        cap_today = pr.asian_option_approx(futures_price, strike, rate, vol, times, "call")
        plain_today = pr.black76(futures_price, strike, rate, vol, pay_time, "call")
        cap_mc, cap_se = run_cap_mc(futures_price, strike, rate, vol, lead_days, n_paths, int(seed) + 1)
        cap_later = pr.future_value(cap_today, rate, pay_time)
        cap_ceiling = pr.capped_cost(pr.HOURS_PER_CONTRACT, strike, basis, 1, strike, cap_later).price_per_hour
    except ValueError as err:
        st.error(f"Check your inputs: {err}")
        st.stop()

    p1, p2, p3, p4 = st.columns(4)
    p1.metric("Cap premium", money(cap_today, True), help="Dollars per GPU-hour, paid today. Black's model on the monthly average, with the average's mean and variance matched.")
    p2.metric("Premium by simulation", money(cap_mc, True), help=f"The same premium from a Monte Carlo run with {n_paths:,} paths. Standard error {cap_se:.4f}.")
    p3.metric("Premium for your contracts", money(cap_today * hedged_hours))
    p4.metric("Most you can pay an hour", money(cap_ceiling, True), help="Strike plus the premium grown to the settlement date plus your basis, with every hour covered.")

    gap_mc = abs(cap_mc - cap_today)
    agree = "The two methods agree" if gap_mc <= 4 * cap_se + 0.01 * max(cap_today, 0.01) else "The two methods differ by more than the simulation's noise, so treat the premium with care"
    st.markdown(
        f"{agree}: {md(cap_today, True)} from the formula and {md(cap_mc, True)} from {n_paths:,} simulated paths. "
        f"An option on one day's price would cost {md(plain_today, True)}. The cap is cheaper because an average moves less than a single day's price."
    )
    try:
        cap_curve = []
        window_low = max(0.25, round(min(futures_price, strike) - 1.5, 2))
        for step in range(int(round((max(futures_price, strike) + 1.5 - window_low) / 0.05)) + 1):
            level = round(window_low + 0.05 * step, 2)
            if level + basis < 0:
                continue
            one = pr.HOURS_PER_CONTRACT  # one GPU for the month, covered by one contract
            cap_curve.append({"Index": level, "Choice": NO_HEDGE, "Cost": pr.hedged_cost(one, level, basis, 0, futures_price).price_per_hour})
            cap_curve.append({"Index": level, "Choice": FUTURES, "Cost": pr.hedged_cost(one, level, basis, 1, futures_price).price_per_hour})
            cap_curve.append({"Index": level, "Choice": CAP, "Cost": pr.capped_cost(one, level, basis, 1, strike, cap_later).price_per_hour})
    except ValueError as err:
        st.error(f"Check your inputs: {err}")
        st.stop()
    with st.container(border=True, key="card_cap"):
        st.markdown(ui.card_title("What you pay per hour with each hedge",
                                  "A scenario chart for a fully covered position. Futures are flat at the locked price. The cap follows the market down, stops at the strike, and sits above the others by the premium."),
                    unsafe_allow_html=True)
        show(charts.cost_vs_index(pd.DataFrame(cap_curve), [NO_HEDGE, FUTURES, CAP], index_price, "Net price per hour, every hour covered", "$.2f"))

# ---------------------------------------------------------------- tab: risk simulator
with tabs[3]:
    st.markdown(ui.lead(
        "Instead of picking one price, simulate thousands of possible months and look at the whole range of bills. "
        "The model is a random walk in the price (geometric Brownian motion) with your trend and volatility."), unsafe_allow_html=True)
    noise = st.slider(
        "Basis noise: how much your provider's rate wanders from the index (std dev, \\$ per GPU-hour)", 0.00, 0.50, 0.00, step=0.01,
        help="0 means your rate always equals the index plus the fixed basis. Above 0, the futures cannot remove all the risk.")
    try:
        shocks = np.random.default_rng(int(seed) + 2).normal(0.0, noise, size=averages.shape) if noise > 0 else None
        costs = sim.strategy_costs(averages, planned_hours, basis, contracts, futures_price, reserve, strike, cap_later, shocks)
        stats = {name: sim.summarize(costs[name]) for name in sim.STRATEGIES}
        effectiveness = sim.hedge_effectiveness(costs[NO_HEDGE], costs[FUTURES])
        average_stats = sim.summarize(averages)
    except ValueError as err:
        st.error(f"Check your inputs: {err}")
        st.stop()

    r1, r2, r3, r4, r5 = st.columns(5)
    r1.metric("Expected average", money(average_stats["mean"], True), help=f"The formula gives {money(expected_average, True)}. The simulation should land close to it.")
    r2.metric("Low month", money(average_stats["p5"], True), help="One month in twenty averages this or less: the 5th percentile of the simulated month averages.")
    r3.metric("High month", money(average_stats["p95"], True), help="One month in twenty averages this or more: the 95th percentile of the simulated month averages.")
    r4.metric("Ends above futures", f"{sim.share_above(averages, futures_price):.0%}", help="Share of simulated months whose average is above the futures price you locked.")
    r5.metric("Risk removed", f"{effectiveness:.0%}" if effectiveness is not None else "n/a",
              help="1 minus the variance of the hedged bill over the variance of the unhedged bill.")

    with st.container(border=True, key="card_fan"):
        st.markdown(ui.card_title(f"{n_paths:,} possible paths for the H100 index",
                                  f"Starting from today's {money(on_demand, True)}. Dark band: the middle half of paths. Light band: the middle 90%. Thin lines: six single paths."),
                    unsafe_allow_html=True)
        band_df = pd.DataFrame({"Day": bands["day"], "p5": bands[5], "p25": bands[25], "p50": bands[50], "p75": bands[75], "p95": bands[95]})
        sample_rows = [{"Path": k, "Day": d, "Price": price} for k, path in enumerate(sample_paths) for d, price in enumerate(path)]
        show(charts.fan_chart(band_df, pd.DataFrame(sample_rows), lead_days, total_days, futures_price))

    with st.container(border=True, key="card_hist"):
        st.markdown(ui.card_title("Your bill for the month under each choice",
                                  f"Each bar is a share of the simulated months. Bills use your planned {planned_hours:,.0f} hours, {contracts:,} contracts, "
                                  f"futures at {money(futures_price, True)} and a cap struck at {money(strike, True)}."),
                    unsafe_allow_html=True)
        varying = [NO_HEDGE, FUTURES, CAP]
        low = min(float(costs[n].min()) for n in varying + [RESERVE])
        high = max(float(costs[n].max()) for n in varying + [RESERVE])
        if high - low < 1.0:
            low, high = low - 0.5, high + 0.5
        edges = np.linspace(low, high, 61)
        for position, name in enumerate(varying):
            counts, _ = np.histogram(costs[name], bins=edges)
            bin_rows = [
                {"Low": float(edges[i]), "High": float(edges[i + 1]), "Share": count / len(costs[name])}
                for i, count in enumerate(counts) if count
            ]
            show(charts.bill_histogram(pd.DataFrame(bin_rows), name, (low, high), reserve, position == len(varying) - 1))

    with st.container(border=True, key="card_numbers"):
        st.markdown(ui.card_title("The same bills in numbers", "Good and bad months are the 5th and 95th percentiles. Beats reserving is the share of months the bill comes in under the reserved bill."), unsafe_allow_html=True)
        summary_rows = [
            [name, money(stats[name]["mean"]), money(stats[name]["p5"]), money(stats[name]["p95"]), money(stats[name]["std"]),
             f"{sim.share_below(costs[name], reserve):.0%}" if name != RESERVE else "n/a"]
            for name in sim.STRATEGIES
        ]
        st.markdown(ui.table(["Choice", "Average bill", "Good month (1 in 20)", "Bad month (1 in 20)", "Swing (std dev)", "Beats reserving"],
                             summary_rows, colors=charts.COLORS, emphasize="Bad month (1 in 20)"), unsafe_allow_html=True)
    worst_plain, worst_hedged = stats[NO_HEDGE]["p95"], stats[FUTURES]["p95"]
    st.markdown(
        f"In a bad month, one in twenty, the unhedged bill is {md(worst_plain)} or more. With futures the bad-month bill is {md(worst_hedged)}. "
        "The hedge does not make compute cheaper on average. It makes the bill predictable."
    )

# ---------------------------------------------------------------- tab: margin and cash
with tabs[4]:
    st.markdown(ui.lead(
        "Futures gains and losses are paid in cash every day, not at the end. If the price falls, a renter's hedge loses money day by day "
        "and the exchange asks for more margin, even though the cheaper rent has not been paid yet. A hedge can be right and still need cash."), unsafe_allow_html=True)
    choices = {
        "Prices fall hard (a 5th percentile month)": 5,
        "A typical month (median)": 50,
        "Prices spike (a 95th percentile month)": 95,
    }
    g1, g2, g3 = st.columns(3)
    with g1:
        path_choice = st.selectbox("Price path (from the simulation)", list(choices))
    with g2:
        initial_margin = st.number_input("Initial margin per contract (\\$, assumption)", min_value=1.0, max_value=100_000.0, value=300.0, step=25.0)
    with g3:
        maintenance_margin = st.number_input("Maintenance margin per contract (\\$, assumption)", min_value=1.0, max_value=100_000.0, value=225.0, step=25.0)

    if contracts == 0:
        st.info("You hold no futures, so there is no margin account. Raise the share of hours you hedge in the sidebar.")
    elif maintenance_margin > initial_margin:
        st.error("Check your inputs: the maintenance margin cannot be above the initial margin.")
    else:
        try:
            chosen_path = sim.path_at_percentile(paths, averages, choices[path_choice])
            settlements = [float(x) for x in sim.rescale_path(chosen_path, on_demand, futures_price)]
            account = pr.margin_account(contracts, futures_price, settlements, initial_margin, maintenance_margin, "long")
            totals = pr.margin_totals(account)
        except ValueError as err:
            st.error(f"Check your inputs: {err}")
            st.stop()
        initial_total = contracts * initial_margin
        deposits, calls, total_gain = totals["deposits"], totals["calls"], totals["gain"]
        q1, q2, q3, q4, q5 = st.columns(5)
        q1.metric("Initial margin posted", money(initial_total))
        q2.metric("Margin calls", f"{calls}")
        q3.metric("Extra cash wired", money(deposits))
        q4.metric("Most cash tied up", money(initial_total + deposits))
        q5.metric("Futures gain or loss", money(total_gain))
        day_df = pd.DataFrame({
            "Day": [d.day for d in account], "Settle": [d.settle for d in account], "Gain": [d.gain for d in account],
            "Before": [d.balance_before for d in account], "Deposit": [d.deposit for d in account], "Balance": [d.balance for d in account],
        })
        day_df["Direction"] = np.where(day_df["Gain"] >= 0, "Gain", "Loss")
        if calls:
            story = (
                f"On this path the futures lost {md(abs(total_gain))} over {len(account)} days and triggered {calls} margin "
                f"{'call' if calls == 1 else 'calls'}. You had to wire {md(deposits)} on top of the {md(initial_total)} you posted at the start. "
                "The offsetting saving shows up later, as a cheaper rent bill."
            )
        else:
            story = f"On this path there were no margin calls. The futures {'gained' if total_gain >= 0 else 'lost'} {md(abs(total_gain))} over {len(account)} days."
        st.markdown(story)
        with st.container(border=True, key="card_margin"):
            st.markdown(ui.card_title("Your margin account, day by day",
                                      "Each red triangle is a margin call: the balance fell below maintenance and you wired cash to get back to the initial margin."),
                        unsafe_allow_html=True)
            show(charts.margin_balance(day_df, initial_total, contracts * maintenance_margin))
        with st.container(border=True, key="card_flows"):
            st.markdown(ui.card_title("Cash in or out each day", "The futures settle in cash daily. Losses come out of the margin account the same day."), unsafe_allow_html=True)
            show(charts.margin_flows(day_df))
        st.caption(
            "Scenario. The path is one simulated month, rescaled to start at your futures price and used as the daily settlement price. "
            "CME has not published margin levels for this contract, so both margin numbers are our assumptions."
        )

# ---------------------------------------------------------------- tab: why compute isn't oil
with tabs[5]:
    st.markdown(ui.lead(
        "For gold or oil, storage ties the futures price to today's price. If futures get too expensive, a trader buys the commodity now, "
        "stores it and sells futures, and that trade pulls the two prices together. A GPU-hour can't be stored, so nothing ties compute futures "
        "to today's price. The curve is just the market's guess of future prices."), unsafe_allow_html=True)
    storage_pct = st.slider("Storage cost for the stored commodity (% of value a year)", 0.0, 20.0, 0.0, step=0.5)
    try:
        spot0 = ref_curve_spot["value"]
        published = [(0, spot0), (3, ref_curve_3m["value"]), (12, ref_curve_12m["value"])]
        carry_rows = [{"Months": m / 2, "Price": pr.carry_forward_price(spot0, rate, m / 24, storage_pct / 100), "Curve": "Stored commodity formula"} for m in range(25)]
        stored_12 = pr.carry_forward_price(spot0, rate, 1.0, storage_pct / 100)
        yield_12 = pr.implied_yield(spot0, ref_curve_12m["value"], rate, 1.0, storage_pct / 100)
        yield_3 = pr.implied_yield(spot0, ref_curve_3m["value"], rate, 0.25, storage_pct / 100)
    except ValueError as err:
        st.error(f"Check your inputs: {err}")
        st.stop()
    f1, f2, f3, f4 = st.columns(4)
    f1.metric("Index that day", money(spot0, True))
    f2.metric("12-month price if storable", money(stored_12, True), help="Spot times e to the power (rate + storage) times one year.")
    f3.metric("Published 12-month forward", money(ref_curve_12m["value"], True))
    f4.metric("Yield needed to match", f"{yield_12:.1%} a year", help="The y in F = S e^((r + u - y) T). For a stored commodity this would be a convenience yield.")
    point_rows = [{"Months": m, "Price": p, "Curve": "Published H100 curve"} for m, p in published]
    with st.container(border=True, key="card_curve"):
        st.markdown(ui.card_title(f"The H100 forward curve on {nice_date(ref_curve_spot['as_of'])} against the storage formula",
                                  "The three points are Silicon Data's own forward curve built from term rental rates, quoted in its Sep 14, 2026 hedging guide. They are not futures quotes. The pale line is a formula, not data."),
                    unsafe_allow_html=True)
        show(charts.forward_curve(pd.DataFrame(carry_rows), pd.DataFrame(point_rows)))
    st.markdown(
        f"On {nice_date(ref_curve_spot['as_of'])} the index was {md(spot0, True)} and Silicon Data's forward curve was {md(ref_curve_3m['value'], True)} "
        f"three months out and {md(ref_curve_12m['value'], True)} twelve months out. A stored commodity with a {rate_pct:g}% interest rate would be at "
        f"{md(stored_12, True)} in twelve months. To get from one to the other with the storage formula you would need a yield of {yield_12:.1%} a year "
        f"({yield_3:.1%} on the three-month point). No stored commodity pays its holder that much. The simpler reading is that buyers expected "
        "H100 rental prices to fall as newer chips arrive, and since nobody can store GPU-hours, nothing stops the curve from saying so."
    )

# ---------------------------------------------------------------- tab: method and data
with tabs[6]:
    st.subheader("What the app calculates")
    st.markdown(
        f"""
All prices are in dollars per GPU-hour. All costs are dollars for one month. Rates, volatility, use and hedge share are percentages on screen and decimals in the code. Time is in years in the code and days on screen.

| Number | Formula |
|---|---|
| Hours used | GPUs × {pr.HOURS_PER_CONTRACT:.0f} × use |
| Pay as you go | hours used × on-demand price |
| Reserve | GPUs × {pr.HOURS_PER_CONTRACT:.0f} × reserved price, used or not |
| Break-even use | reserved price ÷ on-demand price |
| Contracts bought | planned hours × hedge share ÷ {pr.HOURS_PER_CONTRACT:.0f}, rounded to a whole contract |
| Rent paid | hours used × (index average + basis) |
| Futures gain or loss | contracts × {pr.HOURS_PER_CONTRACT:.0f} × (index average − futures price) |
| Net cost | rent paid − futures gain or loss |
| Settlement price | average of the daily index over the month |
| Simulated price | each day: price × exp((trend − vol²/2) × 1/365 + vol × √(1/365) × random normal) |
| Cap premium | Black's model on the monthly average, after matching the average's mean and variance |
| Cap bill | rent paid − contracts × {pr.HOURS_PER_CONTRACT:.0f} × max(index average − strike, 0) + premium grown at the risk-free rate |
| Margin account | add each day's futures gain or loss, and top back up to the initial margin whenever the balance falls below maintenance |
| Stored commodity forward | spot × exp((rate + storage − yield) × years) |
"""
    )
    st.subheader("What is real and what is assumed")
    st.markdown(
        f"""
- **Published contract terms.** {pr.HOURS_PER_CONTRACT:.0f} GPU-hours per contract, quoted in dollars per GPU-hour, one-cent tick worth {md(pr.tick_value(), True)}, cash settled on the monthly average of Silicon Data's H100 index. Sources: CME Group's compute futures page and Silicon Data's hedging guide.
- **Published prices.** The two starting prices in the sidebar ({nice_date(ref_on_demand['as_of'])}), the index on {nice_date(ref_old['as_of'])} used for the trend presets, and the three forward-curve points for {nice_date(ref_curve_spot['as_of'])}. All from Silicon Data's own posts, listed in the README.
- **Assumptions.** Volatility, the risk-free rate, both margin levels, and the price model itself.
- **Scenarios.** The futures price, the cap strike, the index average, the basis, your use and anything you type over the starting prices.
- **Pseudo data.** The daily price month at the bottom of the futures tab is made up.
"""
    )
    st.subheader("Limits")
    st.markdown(
        """
- The contract is not trading, so there is no real futures price and no listed option. A real futures price could sit above or below today's index.
- The price model is a plain random walk with constant volatility. Real GPU prices can jump, and they may pull back toward a normal level. The simulation shows a range of outcomes under our assumptions. It is not a forecast.
- The cap premium uses a standard shortcut that treats the monthly average as lognormal. The app shows the simulated premium next to it so you can see how close the two are.
- One month and the renter's side only. A cloud provider's short hedge is the mirror image.
- No exchange fees, broker fees or bid-ask spread. Margin levels are assumed.
- Use is spread evenly over the month. A renter who uses most hours on a few days would not pay the monthly average.
- The reserved price is a one-year rate, and a real reservation commits you for the whole year. The app compares one month of it.
"""
    )

st.divider()
st.caption("Built with AI assistance (Claude). The numbers are checked by tests against independent sources. See AI_LOG.md and tests/ in the repository.")
