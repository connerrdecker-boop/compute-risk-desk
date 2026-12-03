"""Monte Carlo simulation for the compute-cost app. No Streamlit code here.

Price model: geometric Brownian motion with daily steps, the same lognormal model as
Black-Scholes. It is a simplification. Real GPU rental prices may jump or pull back toward a
normal level, and the model does not capture that.

Units: prices in dollars per GPU-hour, drift and volatility as decimals per year, time step
one day = 1/365 year, costs in dollars for the contract month.
"""
import math

import numpy as np

from pricing import HOURS_PER_CONTRACT

DAYS_PER_YEAR = 365.0

NO_HEDGE = "Pay as you go, no hedge"
FUTURES = "Pay as you go + futures"
RESERVE = "Reserve"
CAP = "Pay as you go + price cap"
STRATEGIES = [NO_HEDGE, FUTURES, RESERVE, CAP]


def simulate_index(spot: float, drift: float, vol: float, lead_days: int, month_days: int = 30,
                   n_paths: int = 10_000, seed: int = 8615) -> np.ndarray:
    """Simulate daily index prices from today through the end of the contract month.

    spot: today's price. drift: expected growth of the price per year (decimal), so that
    E[S_t] = spot x e^(drift x t). vol: volatility per year (decimal). lead_days: days until
    the contract month starts. month_days: daily readings in the month.

    Returns an array of shape (n_paths, lead_days + month_days). Column 0 is day 1.
    Each day: S_next = S x exp((drift - vol^2 / 2) x dt + vol x sqrt(dt) x Z), Z standard normal.
    """
    if not (math.isfinite(spot) and spot > 0):
        raise ValueError("spot must be positive")
    if not (math.isfinite(drift) and math.isfinite(vol)) or vol < 0:
        raise ValueError("vol cannot be negative and drift must be a number")
    if lead_days < 0 or month_days < 1 or int(lead_days) != lead_days or int(month_days) != month_days:
        raise ValueError("lead_days must be 0 or more and month_days 1 or more, both whole numbers")
    if n_paths < 1 or int(n_paths) != n_paths:
        raise ValueError("n_paths must be a whole number, one or more")
    steps = int(lead_days) + int(month_days)
    dt = 1.0 / DAYS_PER_YEAR
    rng = np.random.default_rng(seed)
    shocks = rng.standard_normal((int(n_paths), steps))
    log_steps = (drift - 0.5 * vol * vol) * dt + vol * math.sqrt(dt) * shocks
    return spot * np.exp(np.cumsum(log_steps, axis=1))


def monthly_average(paths: np.ndarray, month_days: int = 30) -> np.ndarray:
    """Average of the last month_days daily prices on each path: the settlement price."""
    if paths.ndim != 2 or month_days < 1 or month_days > paths.shape[1]:
        raise ValueError("month_days must be between 1 and the number of simulated days")
    return paths[:, -int(month_days):].mean(axis=1)


def percentile_bands(paths: np.ndarray, spot: float, levels=(5, 25, 50, 75, 95)) -> dict:
    """Percentiles of the simulated price on each day, with day 0 = today's spot."""
    out = {"day": np.arange(paths.shape[1] + 1)}
    for level in levels:
        out[level] = np.concatenate([[spot], np.percentile(paths, level, axis=0)])
    return out


def strategy_costs(average: np.ndarray, hours: float, basis: float, contracts: float, futures_price: float,
                   reserved_total: float, cap_strike: float, cap_premium: float,
                   basis_shock: np.ndarray = None) -> dict:
    """Monthly bill in dollars under each strategy, for each simulated settlement price.

    average: simulated monthly index averages. hours: GPU-hours actually used. basis: provider
    rate minus index. contracts: contracts held for the futures and for the cap.
    futures_price: locked futures price. reserved_total: the reserved bill in dollars.
    cap_strike: strike of the cap. cap_premium: cap premium in dollars per GPU-hour, already
    grown at the risk-free rate to the settlement date. basis_shock: optional random extra
    basis per path, dollars per GPU-hour.

    no hedge = hours x (average + basis)
    futures  = no hedge - contracts x 730 x (average - futures_price)
    cap      = no hedge - contracts x 730 x max(average - strike, 0) + contracts x 730 x premium
    reserve  = reserved_total on every path
    """
    average = np.asarray(average, dtype=float)
    if hours < 0 or contracts < 0 or reserved_total < 0 or cap_premium < 0:
        raise ValueError("hours, contracts, reserved_total and cap_premium cannot be negative")
    if futures_price <= 0 or cap_strike <= 0:
        raise ValueError("futures_price and cap_strike must be positive")
    rate = average + basis
    if basis_shock is not None:
        rate = rate + np.asarray(basis_shock, dtype=float)
    rate = np.maximum(rate, 0.0)  # a rental rate cannot go below zero
    rent = hours * rate
    size = contracts * HOURS_PER_CONTRACT
    return {
        NO_HEDGE: rent,
        FUTURES: rent - size * (average - futures_price),
        RESERVE: np.full(average.shape, float(reserved_total)),
        CAP: rent - size * np.maximum(average - cap_strike, 0.0) + size * cap_premium,
    }


def summarize(costs: np.ndarray) -> dict:
    """Mean, standard deviation and the 5th, 50th and 95th percentiles of a bill, in dollars."""
    costs = np.asarray(costs, dtype=float)
    if costs.size == 0:
        raise ValueError("no simulated costs to summarize")
    return {
        "mean": float(costs.mean()),
        "std": float(costs.std()),
        "p5": float(np.percentile(costs, 5)),
        "p50": float(np.percentile(costs, 50)),
        "p95": float(np.percentile(costs, 95)),
    }


def hedge_effectiveness(unhedged: np.ndarray, hedged: np.ndarray):
    """Share of the bill's variance the hedge removes: 1 - Var(hedged) / Var(unhedged).

    1 means the hedge removes all the uncertainty, 0 means none. Returns None when the
    unhedged bill does not vary at all, because the ratio is then undefined.
    """
    base = float(np.var(unhedged))
    scale = max(1.0, float(np.mean(unhedged)) ** 2)
    if base <= 1e-12 * scale:  # no real variation, only computer rounding
        return None
    return 1.0 - float(np.var(hedged)) / base


def asian_option_mc(forward: float, strike: float, rate: float, vol: float, lead_days: int,
                    month_days: int = 30, n_paths: int = 10_000, seed: int = 8616, kind: str = "call") -> tuple:
    """Premium of an option on the monthly average by simulation, with its standard error.

    Simulates the index with no drift around `forward`, so every daily reading has expected
    value `forward`, takes the payoff on each path, averages and discounts at `rate`.
    Returns (premium, standard_error), both in dollars per GPU-hour, paid today.
    """
    if strike <= 0:
        raise ValueError("strike must be positive")
    if kind not in ("call", "put"):
        raise ValueError("kind must be 'call' or 'put'")
    paths = simulate_index(forward, 0.0, vol, lead_days, month_days, n_paths, seed)
    average = monthly_average(paths, month_days)
    payoff = np.maximum(average - strike, 0.0) if kind == "call" else np.maximum(strike - average, 0.0)
    discount = math.exp(-rate * (lead_days + month_days) / DAYS_PER_YEAR)
    premium = discount * float(payoff.mean())
    std_error = discount * float(payoff.std(ddof=1)) / math.sqrt(len(payoff)) if len(payoff) > 1 else 0.0
    return premium, std_error


def share_above(values: np.ndarray, level: float) -> float:
    """Share of simulated values strictly above a level, as a decimal between 0 and 1."""
    values = np.asarray(values, dtype=float)
    if values.size == 0:
        raise ValueError("no simulated values")
    return float((values > level).mean())


def share_below(values: np.ndarray, level: float) -> float:
    """Share of simulated values strictly below a level, as a decimal between 0 and 1."""
    values = np.asarray(values, dtype=float)
    if values.size == 0:
        raise ValueError("no simulated values")
    return float((values < level).mean())


def path_at_percentile(paths: np.ndarray, averages: np.ndarray, percentile: float) -> np.ndarray:
    """The simulated path whose monthly average sits at the given percentile (0 to 100)."""
    if not 0 <= percentile <= 100:
        raise ValueError("percentile must be between 0 and 100")
    order = np.argsort(averages)
    position = int(round(percentile / 100.0 * (len(order) - 1)))
    return paths[order[position]]


def rescale_path(path: np.ndarray, old_start: float, new_start: float) -> np.ndarray:
    """Keep a path's percentage moves but restart it from a different price.

    Used to turn a simulated index path that starts at today's spot into a scenario path for
    the daily futures settlement price that starts at the locked futures price.
    """
    if old_start <= 0 or new_start <= 0:
        raise ValueError("start prices must be positive")
    return np.asarray(path, dtype=float) * (new_start / old_start)
