"""Checks for the formulas in pricing.py.

Every expected number here comes from somewhere other than our code. The source is named in a
comment above each test: a published figure, a hand calculation with the arithmetic written
out, our own Nov 17 presentation example, or an identity that must hold.

Tolerances: dollar amounts must match to half a cent (abs=0.005). Identities must match to
1e-6 dollars, which only allows for floating-point rounding. Counts must match exactly.
"""
import pytest

from pricing import (
    HOURS_PER_CONTRACT,
    breakeven_utilization,
    contracts_to_hedge,
    futures_gain,
    hedged_cost,
    hours_used,
    on_demand_cost,
    reserved_cost,
    settlement_average,
    tick_value,
)

CENT = 0.005      # half a cent, for dollar amounts
EXACT = 1e-6      # floating-point slack for identities


# ---------------------------------------------------------------- contract terms

# Published figure. CME Group's compute futures page lists the H100 contract (GPU1) as
# 730 GPU-hours with a value per tick of $7.30. Silicon Data's hedging guide (Sep 14, 2026)
# gives the tick as $0.01 per GPU-hour. Viewed Dec 2, 2026.
def test_contract_size_and_tick_value_match_cme():
    assert HOURS_PER_CONTRACT == 730
    assert tick_value() == pytest.approx(7.30, abs=CENT)


# Published figure. Silicon Data's hedging guide: buying 50 contracts one cent worse costs $365.
def test_one_cent_on_50_contracts_matches_silicon_data():
    assert futures_gain(50, 2.46, 2.47) == pytest.approx(365.00, abs=CENT)


# ---------------------------------------------------------------- hours and plain costs

# Hand calculation: 50 GPUs x 730 hours x 80% = 29,200 GPU-hours.
def test_hours_used_by_hand():
    assert hours_used(50, 0.80) == pytest.approx(29_200, abs=EXACT)


# Hand calculation with the inputs from Silicon Data's hedging guide: 50 H100s for one month at
# the $2.63 index is 50 x 730 x 2.63 = 36,500 x 2.63 = $95,995. The guide calls this
# "a little under $100,000" a month.
def test_on_demand_cost_matches_silicon_data_inputs():
    hours = hours_used(50, 1.0)
    assert hours == pytest.approx(36_500, abs=EXACT)
    assert on_demand_cost(hours, 2.63) == pytest.approx(95_995.00, abs=CENT)


# Hand calculation with the app's default prices:
# pay as you go at 80% use: 29,200 x 3.10 = $90,520
# reserve 50 GPUs:          36,500 x 2.81 = $102,565
def test_default_scenario_costs_by_hand():
    assert on_demand_cost(29_200, 3.10) == pytest.approx(90_520.00, abs=CENT)
    assert reserved_cost(50, 2.81) == pytest.approx(102_565.00, abs=CENT)


# Reserving costs the same whether the GPUs are busy or idle. That is the whole point.
def test_reserved_cost_does_not_depend_on_use():
    assert reserved_cost(10, 2.00) == pytest.approx(10 * 730 * 2.00, abs=EXACT)


# ---------------------------------------------------------------- break-even utilization

# Hand calculation: 2.81 / 3.10 = 0.90645... so reserving wins only above about 90.6% use.
def test_breakeven_by_hand():
    assert breakeven_utilization(3.10, 2.81) == pytest.approx(0.9065, abs=0.0001)


# Identity: at the break-even utilization the two ways of paying cost exactly the same.
# Below it paying as you go is cheaper, above it reserving is cheaper.
@pytest.mark.parametrize("on_demand, reserved", [(3.10, 2.81), (4.00, 2.00), (2.50, 2.40)])
def test_costs_cross_at_breakeven(on_demand, reserved):
    gpus = 50
    u = breakeven_utilization(on_demand, reserved)
    assert on_demand_cost(hours_used(gpus, u), on_demand) == pytest.approx(reserved_cost(gpus, reserved), abs=EXACT)
    assert on_demand_cost(hours_used(gpus, u - 0.03), on_demand) < reserved_cost(gpus, reserved)
    assert on_demand_cost(hours_used(gpus, u + 0.03), on_demand) > reserved_cost(gpus, reserved)


# Limit: if reserving costs more per hour than on-demand, the break-even is above 100%,
# which means reserving never wins.
def test_breakeven_above_one_when_reserved_is_dearer():
    assert breakeven_utilization(3.00, 3.30) == pytest.approx(1.10, abs=EXACT)


# ---------------------------------------------------------------- futures gains and losses

# Published worked example. Silicon Data, "A practitioner's guide to the compute futures hedge"
# (Sep 14, 2026): 50 long January contracts entered at $2.46. Daily settlements of $2.49, $2.47,
# $2.52, $2.50, $2.55 give daily cash flows of +$1,095, -$730, +$1,825, -$730, +$1,825,
# and a running total of $3,285.
def test_daily_gains_match_silicon_data_example():
    settlements = [2.46, 2.49, 2.47, 2.52, 2.50, 2.55]
    published = [1_095, -730, 1_825, -730, 1_825]
    flows = [futures_gain(50, before, after) for before, after in zip(settlements, settlements[1:])]
    for ours, theirs in zip(flows, published):
        assert ours == pytest.approx(theirs, abs=CENT)
    assert sum(flows) == pytest.approx(3_285, abs=CENT)
    # The same total in one step: entry $2.46 to $2.55.
    assert futures_gain(50, 2.46, 2.55) == pytest.approx(3_285, abs=CENT)


# Identity: futures are zero-sum. The long's gain is the short's loss at every price.
@pytest.mark.parametrize("settle", [1.50, 2.50, 3.10, 4.00, 6.00])
def test_long_plus_short_is_zero(settle):
    assert futures_gain(40, 3.10, settle, "long") + futures_gain(40, 3.10, settle, "short") == pytest.approx(0, abs=EXACT)


# Direction: a long gains when the price rises and loses when it falls. No move, no gain.
def test_long_gain_has_the_right_sign():
    assert futures_gain(1, 3.10, 4.00) > 0
    assert futures_gain(1, 3.10, 2.50) < 0
    assert futures_gain(1, 3.10, 3.10) == 0
    assert futures_gain(0, 3.10, 4.00) == 0


# ---------------------------------------------------------------- the hedge

# The long hedge from our Nov 17 presentation: an AI lab locks in today's price ($3.10 on
# slide 2) and ends up paying that price either way (slide 5). Worked by hand for two cases:
# index rises to $4.00: rent $4.00, futures +$0.90, net 4.00 - 0.90 = $3.10 per hour
# index falls to $2.50: rent $2.50, futures -$0.60, net 2.50 + 0.60 = $3.10 per hour
# One GPU for one month = 730 hours = exactly one contract.
@pytest.mark.parametrize("index, gain_per_hour", [(4.00, 0.90), (2.50, -0.60)])
def test_presentation_example_locks_in_3_10(index, gain_per_hour):
    result = hedged_cost(hours=730, index_price=index, basis=0.0, contracts=1, futures_price=3.10)
    assert result.rent_paid == pytest.approx(730 * index, abs=CENT)
    assert result.futures_gain == pytest.approx(730 * gain_per_hour, abs=CENT)
    assert result.price_per_hour == pytest.approx(3.10, abs=EXACT)


# Identity: with every hour hedged and no basis, the net cost is hours x futures price
# no matter where the index settles.
@pytest.mark.parametrize("index", [0.50, 1.80, 3.10, 3.20, 9.99])
def test_full_hedge_net_cost_ignores_the_index(index):
    result = hedged_cost(hours=40 * 730, index_price=index, basis=0.0, contracts=40, futures_price=3.10)
    assert result.net_cost == pytest.approx(40 * 730 * 3.10, abs=EXACT)


# Published relationship plus a hand calculation. Silicon Data's guide: the provider charges
# the index + $0.15, the hedge locks the futures price, and the renter ends up paying futures
# price + basis ($2.26 + $0.15 = $2.41 an hour over the year in their example).
# For their January contract alone: 50 GPUs, futures $2.46, basis $0.15, so
# 36,500 x (2.46 + 0.15) = 36,500 x 2.61 = $95,265 whether the index goes to $3.20 or $1.80.
@pytest.mark.parametrize("index", [1.80, 2.63, 3.20])
def test_basis_adds_to_the_locked_price(index):
    result = hedged_cost(hours=36_500, index_price=index, basis=0.15, contracts=50, futures_price=2.46)
    assert result.net_cost == pytest.approx(95_265.00, abs=CENT)
    assert result.price_per_hour == pytest.approx(2.61, abs=EXACT)


# Accounting: net cost is always rent paid minus the futures gain.
def test_net_cost_is_rent_minus_gain():
    result = hedged_cost(hours=20_000, index_price=3.75, basis=0.10, contracts=25, futures_price=3.10)
    assert result.net_cost == pytest.approx(result.rent_paid - result.futures_gain, abs=EXACT)


# No contracts means no hedge: the cost is just the rent.
def test_no_contracts_is_just_the_rent():
    result = hedged_cost(hours=29_200, index_price=4.00, basis=0.0, contracts=0, futures_price=3.10)
    assert result.futures_gain == 0
    assert result.net_cost == pytest.approx(29_200 * 4.00, abs=CENT)


# Failure case, worked by hand: the lab hedges 50 GPUs but only uses 30 GPUs' worth of hours,
# and the index falls to $2.50.
# rent    = 30 x 730 x 2.50          = 21,900 x 2.50 = $54,750
# futures = 50 x 730 x (2.50 - 3.10) = 36,500 x -0.60 = -$21,900
# net     = 54,750 + 21,900          = $76,650, which is 76,650 / 21,900 = $3.50 an hour
# The lab pays more than the $3.10 it locked, because the extra 20 contracts were a bet on price.
def test_over_hedged_case_by_hand():
    result = hedged_cost(hours=21_900, index_price=2.50, basis=0.0, contracts=50, futures_price=3.10)
    assert result.rent_paid == pytest.approx(54_750.00, abs=CENT)
    assert result.futures_gain == pytest.approx(-21_900.00, abs=CENT)
    assert result.net_cost == pytest.approx(76_650.00, abs=CENT)
    assert result.price_per_hour == pytest.approx(3.50, abs=EXACT)


# Boundary: with zero hours used there is no price per hour to report, so it must be None,
# not a division error and not a made-up number.
def test_zero_hours_has_no_price_per_hour():
    result = hedged_cost(hours=0, index_price=4.00, basis=0.0, contracts=10, futures_price=3.10)
    assert result.price_per_hour is None
    assert result.net_cost == pytest.approx(-10 * 730 * 0.90, abs=CENT)


# ---------------------------------------------------------------- contracts needed

# Hand calculations: each contract is 730 hours and halves round up.
# 29,200 / 730 = 40.  36,500 x 50% / 730 = 25.  364 / 730 = 0.4986 -> 0.  365 / 730 = 0.5 -> 1.
# 1,095 / 730 = 1.5 -> 2.  1,825 / 730 = 2.5 -> 3 (Python's own round() would say 2).
@pytest.mark.parametrize(
    "hours, share, expected",
    [(29_200, 1.0, 40), (36_500, 0.5, 25), (364, 1.0, 0), (365, 1.0, 1), (1_095, 1.0, 2), (1_825, 1.0, 3), (0, 1.0, 0)],
)
def test_contracts_to_hedge_by_hand(hours, share, expected):
    assert contracts_to_hedge(hours, share) == expected


# ---------------------------------------------------------------- settlement average

# Hand calculation: (3.00 + 3.10 + 3.20) / 3 = 9.30 / 3 = 3.10.
def test_settlement_average_by_hand():
    assert settlement_average([3.00, 3.10, 3.20]) == pytest.approx(3.10, abs=EXACT)


# Why the average matters, as an identity: a renter who uses the same hours every day and pays
# each day's price ends up paying hours x the month's average. Here 3 days at 100 hours a day.
def test_even_daily_rent_equals_hours_times_average():
    daily = [2.90, 3.30, 3.10]
    paid_day_by_day = sum(100 * p for p in daily)
    assert paid_day_by_day == pytest.approx(300 * settlement_average(daily), abs=EXACT)


# ---------------------------------------------------------------- invalid inputs

@pytest.mark.parametrize(
    "call",
    [
        lambda: hours_used(-1, 0.5),                    # negative GPUs
        lambda: hours_used(50, 1.2),                    # utilization above 100%
        lambda: hours_used(50, 80),                     # percent typed instead of decimal
        lambda: hours_used(50, -0.1),
        lambda: hours_used(50, 0.5, 0),                 # a month with no hours
        lambda: on_demand_cost(-10, 3.10),
        lambda: on_demand_cost(10, -3.10),
        lambda: on_demand_cost(10, float("nan")),
        lambda: reserved_cost(-5, 2.81),
        lambda: reserved_cost(5, -2.81),
        lambda: breakeven_utilization(0, 2.81),         # would divide by zero
        lambda: breakeven_utilization(3.10, -1),
        lambda: contracts_to_hedge(-730),
        lambda: contracts_to_hedge(730, -1),
        lambda: futures_gain(-5, 3.10, 4.00),           # negative contracts
        lambda: futures_gain(5, 3.10, 4.00, "sideways"),
        lambda: futures_gain(5, -3.10, 4.00),
        lambda: futures_gain(5, 3.10, float("inf")),
        lambda: settlement_average([]),                 # no data
        lambda: settlement_average([3.10, 0]),          # a zero price is a missing value
        lambda: settlement_average([3.10, "abc"]),
        lambda: hedged_cost(-1, 3.10, 0, 1, 3.10),
        lambda: hedged_cost(100, 0.10, -0.50, 1, 3.10), # rent rate below zero
        lambda: hedged_cost(100, None, 0, 1, 3.10),
    ],
)
def test_rejects_bad_inputs(call):
    with pytest.raises(ValueError):
        call()


# ================================================================ version 2 formulas
from math import exp, sqrt

from pricing import (
    annual_log_growth,
    asian_option_approx,
    average_moments,
    black76,
    capped_cost,
    carry_forward_price,
    fixing_times,
    future_value,
    implied_yield,
    margin_account,
    margin_totals,
)

# ---------------------------------------------------------------- trend between two published prices

# Hand calculation with two published Silicon Data figures: $2.00 on Dec 9, 2025 and $3.10 on
# Nov 24, 2026. Days between: 22 left in December + 304 for January to October + 24 in
# November = 350. ln(3.10 / 2.00) = 0.438255, and 0.438255 / (350 / 365) = 0.45704 a year.
# (Checked with the bc calculator, not with our code.)
def test_trend_between_published_prices_by_hand():
    assert annual_log_growth(2.00, 3.10, 350) == pytest.approx(0.45704, abs=0.00001)


# Identity: growing $2.00 at that rate for 350 days gets back to $3.10.
def test_trend_round_trip():
    g = annual_log_growth(2.00, 3.10, 350)
    assert 2.00 * exp(g * 350 / 365) == pytest.approx(3.10, abs=EXACT)


# ---------------------------------------------------------------- cost of carry (Hull ch. 5)

# Hand calculation: a stored commodity at $2.63 with a 4% rate and no storage cost has a
# one-year forward of 2.63 x e^0.04 = 2.63 x 1.040811 = $2.7373 (bc calculator).
def test_carry_forward_by_hand():
    assert carry_forward_price(2.63, 0.04, 1.0) == pytest.approx(2.7373, abs=0.0001)


# Limits: with no interest and no storage the forward is the spot, and at zero years too.
def test_carry_forward_limits():
    assert carry_forward_price(2.63, 0.0, 1.0) == pytest.approx(2.63, abs=EXACT)
    assert carry_forward_price(2.63, 0.04, 0.0) == pytest.approx(2.63, abs=EXACT)


# Hand calculation with Silicon Data's published curve for Sep 7, 2026 (index $2.63, $2.50 three
# months out, $2.14 twelve months out) and a 4% rate:
# 12 months: 0.04 - ln(2.14 / 2.63) / 1    = 0.04 + 0.206178 = 0.24618
# 3 months:  0.04 - ln(2.50 / 2.63) / 0.25 = 0.04 + 0.202772 = 0.24277   (bc calculator)
def test_implied_yield_by_hand():
    assert implied_yield(2.63, 2.14, 0.04, 1.0) == pytest.approx(0.24618, abs=0.00001)
    assert implied_yield(2.63, 2.50, 0.04, 0.25) == pytest.approx(0.24277, abs=0.00001)


# Identity: price a forward with a known yield, then back the yield out again.
@pytest.mark.parametrize("storage, convenience", [(0.0, 0.0), (0.02, 0.10), (0.05, 0.30)])
def test_implied_yield_round_trip(storage, convenience):
    forward = carry_forward_price(2.63, 0.04, 0.75, storage, convenience)
    assert implied_yield(2.63, forward, 0.04, 0.75, storage) == pytest.approx(convenience, abs=1e-12)


# ---------------------------------------------------------------- Black's model

# Worked example. The course template gave us Hull's Chapter 15 example: S0 = 42, K = 40,
# r = 10%, sigma = 20%, T = 0.5 gives c = 4.76 and p = 0.81. Black's model on the forward price
# F = S0 x e^(rT) = 42 x e^0.05 must give the same two prices.
def test_black76_matches_hull_example_from_the_template():
    forward = 42.0 * exp(0.10 * 0.5)
    assert black76(forward, 40.0, 0.10, 0.20, 0.5, "call") == pytest.approx(4.76, abs=0.005)
    assert black76(forward, 40.0, 0.10, 0.20, 0.5, "put") == pytest.approx(0.81, abs=0.005)


# Identity: put-call parity for options on a futures price, c - p = e^(-rT) x (F - K).
@pytest.mark.parametrize("strike", [2.50, 3.10, 4.00])
def test_black76_put_call_parity(strike):
    c = black76(3.10, strike, 0.04, 0.30, 0.25, "call")
    p = black76(3.10, strike, 0.04, 0.30, 0.25, "put")
    assert c - p == pytest.approx(exp(-0.04 * 0.25) * (3.10 - strike), abs=1e-12)


# Limit: with no volatility the option is worth its discounted intrinsic value.
def test_black76_zero_volatility_is_intrinsic():
    assert black76(3.50, 3.10, 0.04, 0.0, 0.5, "call") == pytest.approx(exp(-0.02) * 0.40, abs=1e-12)
    assert black76(3.00, 3.10, 0.04, 0.0, 0.5, "call") == 0.0
    assert black76(3.00, 3.10, 0.04, 0.0, 0.5, "put") == pytest.approx(exp(-0.02) * 0.10, abs=1e-12)


# Direction: more volatility makes an option worth more.
def test_black76_rises_with_volatility():
    assert black76(3.10, 3.10, 0.04, 0.60, 0.25) > black76(3.10, 3.10, 0.04, 0.30, 0.25) > 0


# ---------------------------------------------------------------- the monthly average

# Hand calculation: a month starting in 30 days with 30 readings has its first reading at
# 31 / 365 years and its last at 60 / 365 years.
def test_fixing_times_by_hand():
    times = fixing_times(30, 30)
    assert len(times) == 30
    assert times[0] == pytest.approx(31 / 365, abs=1e-12)
    assert times[-1] == pytest.approx(60 / 365, abs=1e-12)
    assert fixing_times(0, 1) == [pytest.approx(1 / 365, abs=1e-12)]


# Known result for one lognormal price: mean = L e^(mu t), second moment = L^2 e^((2 mu + s^2) t).
def test_average_moments_single_reading():
    mean, second = average_moments(3.10, 0.30, [0.5], drift=0.10)
    assert mean == pytest.approx(3.10 * exp(0.05), abs=1e-12)
    assert second == pytest.approx(3.10 ** 2 * exp((0.20 + 0.09) * 0.5), abs=1e-12)


# Hand calculation for two readings at 1 and 2 years, level 1, volatility 50%, no drift:
# second moment = [e^0.25 + e^0.50 + 2 x e^0.25] / 4 = (3 x 1.284025 + 1.648721) / 4 = 1.375199
# (bc calculator). The mean stays 1.
def test_average_moments_two_readings_by_hand():
    mean, second = average_moments(1.0, 0.50, [1.0, 2.0])
    assert mean == pytest.approx(1.0, abs=1e-12)
    assert second == pytest.approx(1.375199, abs=0.000001)


# Limit: with no volatility and no drift the average is just the level.
def test_average_moments_no_volatility():
    mean, second = average_moments(3.10, 0.0, fixing_times(30, 30))
    assert mean == pytest.approx(3.10, abs=1e-12)
    assert second == pytest.approx(3.10 ** 2, abs=1e-12)


# ---------------------------------------------------------------- option on the average (the cap)

# Limit: with a single reading the average is that one price, so the cap is a plain Black option.
def test_cap_with_one_reading_is_black76():
    times = fixing_times(59, 1)
    assert asian_option_approx(3.10, 3.10, 0.04, 0.30, times) == pytest.approx(black76(3.10, 3.10, 0.04, 0.30, times[0]), abs=1e-12)


# Financial check: an average moves less than a single day's price, so an option on the month's
# average must cost less than the same option on the last day's price.
def test_cap_on_average_is_cheaper_than_on_one_day():
    times = fixing_times(30, 30)
    assert 0 < asian_option_approx(3.10, 3.10, 0.04, 0.30, times) < black76(3.10, 3.10, 0.04, 0.30, times[-1])


# Identity: put-call parity on the average, c - p = e^(-rT) x (F - K).
@pytest.mark.parametrize("strike", [2.80, 3.10, 3.60])
def test_cap_put_call_parity(strike):
    times = fixing_times(30, 30)
    c = asian_option_approx(3.10, strike, 0.04, 0.30, times, "call")
    p = asian_option_approx(3.10, strike, 0.04, 0.30, times, "put")
    assert c - p == pytest.approx(exp(-0.04 * times[-1]) * (3.10 - strike), abs=1e-12)


# Limit: no volatility leaves only the discounted intrinsic value.
def test_cap_zero_volatility_is_intrinsic():
    times = fixing_times(30, 30)
    assert asian_option_approx(3.10, 2.90, 0.04, 0.0, times) == pytest.approx(exp(-0.04 * 60 / 365) * 0.20, abs=1e-12)


# Hand calculation: $100 paid today, 4% a year for half a year: 100 x e^0.02 = $102.0201 (bc).
def test_future_value_by_hand():
    assert future_value(100.0, 0.04, 0.5) == pytest.approx(102.0201, abs=0.0001)
    assert future_value(100.0, 0.04, 0.0) == 100.0


# Hand calculations for one GPU-month (730 hours) covered by one cap contract, strike $3.10,
# premium $0.12 an hour, no basis:
# index $4.00: rent 730 x 4.00 = 2,920.00; cap gain 730 x (0.90 - 0.12) = 569.40; net 2,350.60 = $3.22 an hour
# index $2.50: rent 730 x 2.50 = 1,825.00; cap gain 730 x (0 - 0.12)    = -87.60; net 1,912.60 = $2.62 an hour
def test_capped_cost_by_hand():
    high = capped_cost(730, 4.00, 0.0, 1, 3.10, 0.12)
    assert high.rent_paid == pytest.approx(2_920.00, abs=CENT)
    assert high.futures_gain == pytest.approx(569.40, abs=CENT)
    assert high.net_cost == pytest.approx(2_350.60, abs=CENT)
    assert high.price_per_hour == pytest.approx(3.22, abs=EXACT)
    low = capped_cost(730, 2.50, 0.0, 1, 3.10, 0.12)
    assert low.net_cost == pytest.approx(1_912.60, abs=CENT)
    assert low.price_per_hour == pytest.approx(2.62, abs=EXACT)


# Identity: with every hour covered, the price per hour is min(index, strike) + premium + basis.
# So the cap never costs more than strike + premium + basis.
@pytest.mark.parametrize("index", [1.00, 3.09, 3.10, 3.11, 7.50])
def test_cap_ceiling(index):
    result = capped_cost(40 * 730, index, 0.15, 40, 3.10, 0.12)
    assert result.price_per_hour == pytest.approx(min(index, 3.10) + 0.12 + 0.15, abs=EXACT)
    assert result.price_per_hour <= 3.10 + 0.12 + 0.15 + EXACT


# ---------------------------------------------------------------- margin account (Hull ch. 2)

# Hand-worked account: 10 long contracts entered at $3.00, initial margin $300 a contract
# ($3,000), maintenance $225 a contract ($2,250).
# day 1 settles 2.95: gain 10 x 730 x -0.05 = -365  -> balance 2,635 (above 2,250, no call)
# day 2 settles 2.88: gain 10 x 730 x -0.07 = -511  -> balance 2,124 (below 2,250) -> call 876 -> 3,000
# day 3 settles 2.93: gain 10 x 730 x +0.05 = +365  -> balance 3,365
def test_margin_account_by_hand():
    days = margin_account(10, 3.00, [2.95, 2.88, 2.93], 300, 225)
    assert [d.gain for d in days] == [pytest.approx(x, abs=CENT) for x in (-365, -511, 365)]
    assert [d.balance_before for d in days] == [pytest.approx(x, abs=CENT) for x in (2_635, 2_124, 3_365)]
    assert [d.deposit for d in days] == [pytest.approx(x, abs=CENT) for x in (0, 876, 0)]
    assert [d.balance for d in days] == [pytest.approx(x, abs=CENT) for x in (2_635, 3_000, 3_365)]
    totals = margin_totals(days)
    assert totals["calls"] == 1
    assert totals["deposits"] == pytest.approx(876, abs=CENT)
    assert totals["gain"] == pytest.approx(-511, abs=CENT)
    assert totals["lowest_balance"] == pytest.approx(2_124, abs=CENT)


# Accounting identities on a longer path: the daily gains add up to the gain from entry to the
# last price, and the final balance is the initial margin plus all gains plus all cash added.
def test_margin_account_adds_up():
    prices = [3.05, 2.90, 2.70, 2.95, 3.30, 3.10, 2.60, 2.85]
    days = margin_account(40, 3.10, prices, 300, 225)
    totals = margin_totals(days)
    assert totals["gain"] == pytest.approx(futures_gain(40, 3.10, prices[-1]), abs=EXACT)
    assert days[-1].balance == pytest.approx(40 * 300 + totals["gain"] + totals["deposits"], abs=EXACT)
    assert all(d.balance >= 40 * 225 - EXACT for d in days)


# Published daily cash flows again (Silicon Data's guide), now through the margin account:
# 50 contracts entered at $2.46, settlements $2.49, $2.47, $2.52, $2.50, $2.55, total +$3,285.
def test_margin_account_matches_silicon_data_cash_flows():
    days = margin_account(50, 2.46, [2.49, 2.47, 2.52, 2.50, 2.55], 300, 225)
    assert [d.gain for d in days] == [pytest.approx(x, abs=CENT) for x in (1_095, -730, 1_825, -730, 1_825)]
    assert margin_totals(days)["gain"] == pytest.approx(3_285, abs=CENT)
    assert margin_totals(days)["calls"] == 0


# Boundary: a balance exactly at the maintenance level does not trigger a call. Only below it does.
# 1 contract, initial $300, maintenance $227: a 10 cent fall loses $73 and leaves exactly $227.
def test_margin_call_only_below_maintenance():
    assert margin_account(1, 3.00, [2.90], 300, 227)[0].deposit == 0
    assert margin_account(1, 3.00, [2.89], 300, 227)[0].deposit == pytest.approx(80.30, abs=CENT)


# The short side is the mirror image: a falling price is a gain for the cloud provider.
def test_margin_account_short_side():
    long_days = margin_account(10, 3.00, [2.95, 2.88], 300, 225, "long")
    short_days = margin_account(10, 3.00, [2.95, 2.88], 300, 225, "short")
    for a, b in zip(long_days, short_days):
        assert a.gain + b.gain == pytest.approx(0, abs=EXACT)
    assert margin_totals(short_days)["calls"] == 0


@pytest.mark.parametrize(
    "call",
    [
        lambda: annual_log_growth(0, 3.10, 350),
        lambda: annual_log_growth(2.00, 3.10, 0),
        lambda: carry_forward_price(-1, 0.04, 1),
        lambda: carry_forward_price(2.63, 0.04, -1),
        lambda: implied_yield(2.63, 0, 0.04, 1),
        lambda: implied_yield(2.63, 2.14, 0.04, 0),          # would divide by zero
        lambda: black76(0, 3.10, 0.04, 0.3, 0.25),
        lambda: black76(3.10, 3.10, 0.04, -0.3, 0.25),
        lambda: black76(3.10, 3.10, 0.04, 0.3, 0.25, "swap"),
        lambda: fixing_times(-1, 30),
        lambda: fixing_times(30, 0),
        lambda: fixing_times(1.5, 30),
        lambda: average_moments(3.10, 0.3, []),
        lambda: average_moments(3.10, -0.3, [0.1]),
        lambda: future_value(100, 0.04, -1),
        lambda: capped_cost(730, 4.00, 0, 1, 0, 0.12),        # zero strike
        lambda: capped_cost(730, 4.00, 0, 1, 3.10, -0.12),    # negative premium
        lambda: capped_cost(-730, 4.00, 0, 1, 3.10, 0.12),
        lambda: margin_account(10, 3.00, [], 300, 225),        # no prices
        lambda: margin_account(10, 3.00, [2.95], 300, 400),    # maintenance above initial
        lambda: margin_account(10, 3.00, [2.95], 0, 0),
        lambda: margin_account(-10, 3.00, [2.95], 300, 225),
        lambda: margin_totals([]),
    ],
)
def test_rejects_bad_inputs_version_2(call):
    with pytest.raises(ValueError):
        call()


# ---------------------------------------------------------------- the decision map

# Hand calculations for three points on the map, with the default inputs (50 GPUs, futures
# sized to the 80% plan = 40 contracts locked at $3.10, reserved bill 50 x 730 x 2.81 = $102,565):
# index $4.00, use 100%: no hedge 36,500 x 4.00 = 146,000; futures 146,000 - 26,280 = 119,720 -> reserve wins
# index $4.00, use 80%:  no hedge 29,200 x 4.00 = 116,800; futures 116,800 - 26,280 = 90,520  -> futures win
# index $2.50, use 80%:  no hedge 29,200 x 2.50 = 73,000;  futures 73,000 + 17,520 = 90,520   -> no hedge wins
@pytest.mark.parametrize(
    "index, use, no_hedge, with_futures, winner",
    [(4.00, 1.00, 146_000, 119_720, "reserve"), (4.00, 0.80, 116_800, 90_520, "futures"), (2.50, 0.80, 73_000, 90_520, "none")],
)
def test_decision_map_points_by_hand(index, use, no_hedge, with_futures, winner):
    from pricing import cheapest_choice
    hours = hours_used(50, use)
    costs = {
        "none": hedged_cost(hours, index, 0.0, 0, 3.10).net_cost,
        "futures": hedged_cost(hours, index, 0.0, 40, 3.10).net_cost,
        "reserve": reserved_cost(50, 2.81),
    }
    assert costs["none"] == pytest.approx(no_hedge, abs=CENT)
    assert costs["futures"] == pytest.approx(with_futures, abs=CENT)
    assert costs["reserve"] == pytest.approx(102_565, abs=CENT)
    assert cheapest_choice(costs) == winner


def test_cheapest_choice_tie_and_empty():
    from pricing import cheapest_choice
    assert cheapest_choice({"a": 5.0, "b": 5.0, "c": 7.0}) == "a"
    with pytest.raises(ValueError):
        cheapest_choice({})
