"""Checks for the Monte Carlo code in simulate.py.

A simulation cannot be checked against itself, so each test compares it with something worked
out another way: a closed-form formula from pricing.py (which has its own textbook checks), a
hand calculation, or an identity. Simulations are random, so tolerances are stated in standard
errors: with a fixed seed the results repeat exactly, and 4 standard errors leaves room for the
luck of the draw without hiding a real mistake.
"""
from math import exp, sqrt

import numpy as np
import pytest

import simulate as sim
from pricing import asian_option_approx, average_moments, black76, capped_cost, fixing_times, hedged_cost

N = 100_000  # paths for the statistical checks


# ---------------------------------------------------------------- the price paths

def test_same_seed_same_paths_and_shape():
    a = sim.simulate_index(3.10, 0.1, 0.3, 30, 30, 500, seed=1)
    b = sim.simulate_index(3.10, 0.1, 0.3, 30, 30, 500, seed=1)
    c = sim.simulate_index(3.10, 0.1, 0.3, 30, 30, 500, seed=2)
    assert a.shape == (500, 60)
    assert np.array_equal(a, b)
    assert not np.array_equal(a, c)
    assert (a > 0).all()


# Limit: with no volatility there is no randomness, and the price on day d is spot x e^(drift x d / 365).
def test_zero_volatility_follows_the_trend_exactly():
    paths = sim.simulate_index(3.10, 0.20, 0.0, 10, 5, 3, seed=9)
    expected = [3.10 * exp(0.20 * d / 365) for d in range(1, 16)]
    for row in paths:
        assert row == pytest.approx(expected, abs=1e-12)


# Another method: the average simulated price on the last day must match the formula
# spot x e^(drift x T), within 4 standard errors.
def test_final_day_mean_matches_formula():
    paths = sim.simulate_index(3.10, 0.25, 0.40, 30, 30, N, seed=11)
    last = paths[:, -1]
    standard_error = last.std(ddof=1) / sqrt(N)
    assert last.mean() == pytest.approx(3.10 * exp(0.25 * 60 / 365), abs=4 * standard_error)


# Another method: the simulated monthly average must match the closed-form mean and standard
# deviation of an average of lognormal prices (pricing.average_moments, tested by hand).
@pytest.mark.parametrize("drift, vol, lead", [(0.0, 0.30, 30), (0.457, 0.30, 30), (-0.30, 0.60, 0), (0.10, 0.15, 120)])
def test_monthly_average_matches_closed_form(drift, vol, lead):
    paths = sim.simulate_index(3.10, drift, vol, lead, 30, N, seed=21)
    average = sim.monthly_average(paths, 30)
    mean, second = average_moments(3.10, vol, fixing_times(lead, 30), drift)
    spread = sqrt(second - mean * mean)
    assert average.mean() == pytest.approx(mean, abs=4 * spread / sqrt(N))
    assert average.std() == pytest.approx(spread, rel=0.02)


# Hand calculation: the monthly average is the plain mean of the last days.
def test_monthly_average_by_hand():
    paths = np.array([[1.0, 2.0, 3.0, 5.0], [4.0, 4.0, 4.0, 4.0]])
    assert sim.monthly_average(paths, 2) == pytest.approx([4.0, 4.0])
    assert sim.monthly_average(paths, 4) == pytest.approx([2.75, 4.0])


def test_percentile_bands_start_at_spot():
    paths = sim.simulate_index(3.10, 0.0, 0.3, 5, 5, 2_000, seed=3)
    bands = sim.percentile_bands(paths, 3.10)
    assert len(bands["day"]) == 11
    assert all(bands[level][0] == 3.10 for level in (5, 25, 50, 75, 95))
    assert (bands[5] <= bands[25]).all() and (bands[25] <= bands[50]).all() and (bands[50] <= bands[95]).all()


# ---------------------------------------------------------------- the bills

# Hand calculation for one GPU-month (730 hours, 1 contract), futures locked at $3.10, cap struck
# at $3.10 with a $0.12 premium, reserved bill $2,000, and two settlement prices $2.50 and $4.00:
# no hedge: 730 x 2.50 = 1,825.00            and 730 x 4.00 = 2,920.00
# futures:  1,825 + 730 x 0.60 = 2,263.00    and 2,920 - 730 x 0.90 = 2,263.00
# cap:      1,825 + 730 x 0.12 = 1,912.60    and 2,920 - 730 x 0.90 + 730 x 0.12 = 2,350.60
def test_strategy_costs_by_hand():
    costs = sim.strategy_costs(np.array([2.50, 4.00]), 730, 0.0, 1, 3.10, 2_000.0, 3.10, 0.12)
    assert costs[sim.NO_HEDGE] == pytest.approx([1_825.00, 2_920.00], abs=0.005)
    assert costs[sim.FUTURES] == pytest.approx([2_263.00, 2_263.00], abs=0.005)
    assert costs[sim.CAP] == pytest.approx([1_912.60, 2_350.60], abs=0.005)
    assert costs[sim.RESERVE] == pytest.approx([2_000.00, 2_000.00], abs=0.005)


# Another method: the fast array version must agree with the one-at-a-time formulas in
# pricing.py, which are checked against published and hand-worked numbers.
def test_strategy_costs_agree_with_pricing_formulas():
    averages = np.array([0.80, 2.50, 3.10, 3.75, 6.20])
    costs = sim.strategy_costs(averages, 21_900, 0.15, 40, 3.10, 99_999.0, 3.40, 0.07)
    for i, a in enumerate(averages):
        assert costs[sim.NO_HEDGE][i] == pytest.approx(hedged_cost(21_900, a, 0.15, 0, 3.10).net_cost, abs=1e-6)
        assert costs[sim.FUTURES][i] == pytest.approx(hedged_cost(21_900, a, 0.15, 40, 3.10).net_cost, abs=1e-6)
        assert costs[sim.CAP][i] == pytest.approx(capped_cost(21_900, a, 0.15, 40, 3.40, 0.07).net_cost, abs=1e-6)


# Identity: with every hour hedged and no basis noise, the futures bill is the same on every
# path (hours x futures price), so its spread is zero and the hedge removes 100% of the risk.
def test_full_hedge_removes_all_the_risk():
    average = sim.monthly_average(sim.simulate_index(3.10, 0.2, 0.5, 30, 30, 20_000, seed=5), 30)
    costs = sim.strategy_costs(average, 40 * 730, 0.0, 40, 3.10, 100_000.0, 3.10, 0.1)
    assert costs[sim.FUTURES] == pytest.approx(40 * 730 * 3.10, abs=1e-6)
    assert sim.hedge_effectiveness(costs[sim.NO_HEDGE], costs[sim.FUTURES]) == pytest.approx(1.0, abs=1e-9)


# Another method: with basis noise of standard deviation s, the fully hedged bill is
# hours x (futures price + noise), so its standard deviation must be hours x s.
def test_basis_noise_is_what_the_hedge_cannot_remove():
    average = sim.monthly_average(sim.simulate_index(3.10, 0.0, 0.3, 30, 30, N, seed=6), 30)
    noise = np.random.default_rng(7).normal(0.0, 0.10, size=average.shape)
    costs = sim.strategy_costs(average, 40 * 730, 0.0, 40, 3.10, 100_000.0, 3.10, 0.1, noise)
    assert costs[sim.FUTURES].std() == pytest.approx(40 * 730 * 0.10, rel=0.02)
    effectiveness = sim.hedge_effectiveness(costs[sim.NO_HEDGE], costs[sim.FUTURES])
    assert 0 < effectiveness < 1


# Fair-price identity: if the simulation and the option price share the same expected price,
# buying the cap at its fair premium must not change the average bill. Only the spread changes.
def test_cap_at_a_fair_premium_leaves_the_average_bill_unchanged():
    from pricing import future_value
    times = fixing_times(30, 30)
    premium = future_value(asian_option_approx(3.10, 3.10, 0.04, 0.30, times), 0.04, times[-1])
    average = sim.monthly_average(sim.simulate_index(3.10, 0.0, 0.30, 30, 30, N, seed=8), 30)
    costs = sim.strategy_costs(average, 40 * 730, 0.0, 40, 3.10, 100_000.0, 3.10, premium)
    gap = costs[sim.CAP] - costs[sim.NO_HEDGE]
    assert gap.mean() == pytest.approx(0.0, abs=4 * gap.std(ddof=1) / sqrt(N) + 0.01 * 40 * 730 * premium)
    assert costs[sim.CAP].std() < costs[sim.NO_HEDGE].std()


def test_hedge_effectiveness_undefined_without_risk():
    flat = np.full(10, 5.0)
    assert sim.hedge_effectiveness(flat, flat) is None


# Hand calculation on five numbers: mean 3, median 3, population standard deviation sqrt(2).
def test_summarize_by_hand():
    out = sim.summarize(np.array([1.0, 2.0, 3.0, 4.0, 5.0]))
    assert out["mean"] == pytest.approx(3.0)
    assert out["p50"] == pytest.approx(3.0)
    assert out["std"] == pytest.approx(sqrt(2.0))
    assert out["p5"] == pytest.approx(1.2) and out["p95"] == pytest.approx(4.8)


def test_shares_by_hand():
    values = np.array([1.0, 2.0, 3.0, 4.0])
    assert sim.share_above(values, 2.0) == pytest.approx(0.5)
    assert sim.share_below(values, 2.0) == pytest.approx(0.25)


def test_path_at_percentile_and_rescale_by_hand():
    paths = np.array([[3.0, 3.0], [1.0, 1.0], [2.0, 2.0]])
    averages = np.array([3.0, 1.0, 2.0])
    assert sim.path_at_percentile(paths, averages, 0) == pytest.approx([1.0, 1.0])
    assert sim.path_at_percentile(paths, averages, 50) == pytest.approx([2.0, 2.0])
    assert sim.path_at_percentile(paths, averages, 100) == pytest.approx([3.0, 3.0])
    # A path that goes 3.10 -> 3.41 (+10%) restarted from 2.00 goes 2.00 -> 2.20.
    assert sim.rescale_path(np.array([3.10, 3.41]), 3.10, 2.00) == pytest.approx([2.00, 2.20])


# ---------------------------------------------------------------- the cap price by simulation

# Two methods for one number: the simulated premium and the moment-matched formula must agree
# within 4 standard errors plus 1% of the premium. The 1% allows for the formula's own shortcut
# (it treats the average as lognormal).
@pytest.mark.parametrize("strike, vol, lead", [(3.10, 0.30, 30), (3.50, 0.30, 30), (2.80, 0.60, 0), (3.10, 0.15, 120)])
def test_cap_simulation_agrees_with_formula(strike, vol, lead):
    premium, standard_error = sim.asian_option_mc(3.10, strike, 0.04, vol, lead, 30, N, seed=31)
    formula = asian_option_approx(3.10, strike, 0.04, vol, fixing_times(lead, 30))
    assert premium == pytest.approx(formula, abs=4 * standard_error + 0.01 * formula)


# With one reading the option is a plain Black option, which has an exact formula (itself
# checked against Hull's example), so the simulation must match it within 4 standard errors.
def test_one_reading_simulation_matches_black76():
    premium, standard_error = sim.asian_option_mc(3.10, 3.10, 0.04, 0.30, 59, 1, N, seed=32)
    assert premium == pytest.approx(black76(3.10, 3.10, 0.04, 0.30, 60 / 365), abs=4 * standard_error)


# Identity: put-call parity on the simulated prices, c - p = e^(-rT) x (F - K), within the
# simulation's sampling error.
def test_cap_simulation_put_call_parity():
    call, se_call = sim.asian_option_mc(3.10, 3.30, 0.04, 0.30, 30, 30, N, seed=33, kind="call")
    put, se_put = sim.asian_option_mc(3.10, 3.30, 0.04, 0.30, 30, 30, N, seed=33, kind="put")
    assert call - put == pytest.approx(exp(-0.04 * 60 / 365) * (3.10 - 3.30), abs=4 * (se_call + se_put))


# Limit: with no volatility the simulated premium is the discounted intrinsic value, with no error.
def test_cap_simulation_zero_volatility():
    premium, standard_error = sim.asian_option_mc(3.10, 2.90, 0.04, 0.0, 30, 30, 1_000, seed=34)
    assert premium == pytest.approx(exp(-0.04 * 60 / 365) * 0.20, abs=1e-12)
    assert standard_error == pytest.approx(0.0, abs=1e-12)


@pytest.mark.parametrize(
    "call",
    [
        lambda: sim.simulate_index(0, 0.0, 0.3, 30, 30, 100),          # zero spot
        lambda: sim.simulate_index(3.10, 0.0, -0.3, 30, 30, 100),      # negative volatility
        lambda: sim.simulate_index(3.10, 0.0, 0.3, -1, 30, 100),
        lambda: sim.simulate_index(3.10, 0.0, 0.3, 30, 0, 100),
        lambda: sim.simulate_index(3.10, 0.0, 0.3, 30, 30, 0),         # no paths
        lambda: sim.monthly_average(np.ones((5, 10)), 11),             # month longer than the path
        lambda: sim.strategy_costs(np.array([3.0]), -1, 0, 1, 3.10, 1.0, 3.10, 0.1),
        lambda: sim.strategy_costs(np.array([3.0]), 730, 0, 1, 0, 1.0, 3.10, 0.1),
        lambda: sim.strategy_costs(np.array([3.0]), 730, 0, 1, 3.10, 1.0, 3.10, -0.1),
        lambda: sim.summarize(np.array([])),
        lambda: sim.share_above(np.array([]), 1.0),
        lambda: sim.path_at_percentile(np.ones((2, 2)), np.ones(2), 101),
        lambda: sim.rescale_path(np.ones(3), 0, 1),
        lambda: sim.asian_option_mc(3.10, 0, 0.04, 0.3, 30),
        lambda: sim.asian_option_mc(3.10, 3.10, 0.04, 0.3, 30, kind="swap"),
    ],
)
def test_rejects_bad_inputs(call):
    with pytest.raises(ValueError):
        call()
