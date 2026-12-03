"""Formulas for the compute-cost app. No Streamlit code here, so pytest can test every function.

Units used everywhere in this file:
- prices: US dollars per GPU-hour (3.10 means $3.10 for one GPU for one hour)
- hours: GPU-hours (one GPU running for one hour)
- utilization and hedge share: decimals (0.80, not 80)
- costs and gains: US dollars for one contract month
- one month of one GPU = 730 hours, the same convention the CME contract uses

Contract terms come from CME Group's compute futures page and Silicon Data's hedging guide
(see the Data section of the README). The contract is not trading yet, so every futures price
in this app is a scenario.
"""
import csv
import math
from datetime import date, timedelta
from typing import NamedTuple, Optional

# One contract covers 730 GPU-hours: 365 days x 24 hours / 12 months = one GPU for an average month.
HOURS_PER_CONTRACT = 730.0
# Prices are quoted in dollars and cents per GPU-hour, so the smallest move is one cent.
TICK_SIZE = 0.01


def _number(name: str, x: float) -> float:
    """Return x as a float, or raise ValueError if it is not a real, finite number."""
    try:
        value = float(x)
    except (TypeError, ValueError):
        raise ValueError(f"{name} must be a number") from None
    if math.isnan(value) or math.isinf(value):
        raise ValueError(f"{name} must be a finite number")
    return value


def hours_used(gpus: float, utilization: float, hours_per_gpu: float = HOURS_PER_CONTRACT) -> float:
    """GPU-hours actually used in the month.

    gpus: number of GPUs (count). utilization: share of the month each GPU is busy (decimal,
    0 to 1). hours_per_gpu: hours in the month for one GPU (730 by default).
    """
    gpus = _number("gpus", gpus)
    utilization = _number("utilization", utilization)
    hours_per_gpu = _number("hours_per_gpu", hours_per_gpu)
    if gpus < 0:
        raise ValueError("gpus cannot be negative")
    if not 0.0 <= utilization <= 1.0:
        raise ValueError("utilization must be a decimal between 0 and 1")
    if hours_per_gpu <= 0:
        raise ValueError("hours_per_gpu must be positive")
    return gpus * hours_per_gpu * utilization


def on_demand_cost(hours: float, price: float) -> float:
    """Cost in dollars of paying as you go: you only pay for the hours you use.

    hours: GPU-hours used. price: on-demand price in dollars per GPU-hour.
    """
    hours = _number("hours", hours)
    price = _number("price", price)
    if hours < 0:
        raise ValueError("hours cannot be negative")
    if price < 0:
        raise ValueError("price cannot be negative")
    return hours * price


def reserved_cost(gpus: float, reserved_price: float, hours_per_gpu: float = HOURS_PER_CONTRACT) -> float:
    """Cost in dollars of reserving capacity: you pay for every hour, used or not.

    gpus: number of GPUs reserved. reserved_price: dollars per GPU-hour.
    hours_per_gpu: hours in the month for one GPU (730 by default).
    """
    gpus = _number("gpus", gpus)
    reserved_price = _number("reserved_price", reserved_price)
    hours_per_gpu = _number("hours_per_gpu", hours_per_gpu)
    if gpus < 0:
        raise ValueError("gpus cannot be negative")
    if reserved_price < 0:
        raise ValueError("reserved_price cannot be negative")
    if hours_per_gpu <= 0:
        raise ValueError("hours_per_gpu must be positive")
    return gpus * hours_per_gpu * reserved_price


def breakeven_utilization(on_demand_price: float, reserved_price: float) -> float:
    """Utilization (decimal) at which reserving and paying as you go cost the same.

    Paying as you go costs utilization x on_demand_price per hour of capacity. Reserving costs
    reserved_price per hour of capacity. They are equal when utilization = reserved / on-demand.
    A result above 1 means reserving is never cheaper, because you cannot use more than 100%.
    """
    on_demand_price = _number("on_demand_price", on_demand_price)
    reserved_price = _number("reserved_price", reserved_price)
    if on_demand_price <= 0:
        raise ValueError("on_demand_price must be positive")
    if reserved_price < 0:
        raise ValueError("reserved_price cannot be negative")
    return reserved_price / on_demand_price


def tick_value() -> float:
    """Dollar value of a one-cent price move on one contract: $0.01 x 730 hours = $7.30."""
    return TICK_SIZE * HOURS_PER_CONTRACT


def contracts_to_hedge(hours: float, hedge_share: float = 1.0) -> int:
    """Whole number of contracts that covers hedge_share of the given GPU-hours.

    hours: GPU-hours you plan to use. hedge_share: decimal, 1.0 = hedge all of them.
    Each contract is 730 GPU-hours. Half a contract or more rounds up.
    """
    hours = _number("hours", hours)
    hedge_share = _number("hedge_share", hedge_share)
    if hours < 0:
        raise ValueError("hours cannot be negative")
    if hedge_share < 0:
        raise ValueError("hedge_share cannot be negative")
    exact = hours * hedge_share / HOURS_PER_CONTRACT
    # floor(x + 0.5) rounds halves up. Python's round() would round 2.5 down to 2.
    return int(math.floor(exact + 0.5 + 1e-9))


def futures_gain(contracts: float, entry_price: float, settle_price: float, side: str = "long") -> float:
    """Cash gain (+) or loss (-) in dollars on a futures position.

    contracts: number of contracts. entry_price: the futures price locked in, dollars per
    GPU-hour. settle_price: the price the position is settled at, dollars per GPU-hour.
    side: "long" (bought, gains when the price rises: the renter's hedge) or "short" (sold,
    gains when the price falls: the cloud provider's hedge).
    """
    contracts = _number("contracts", contracts)
    entry_price = _number("entry_price", entry_price)
    settle_price = _number("settle_price", settle_price)
    if contracts < 0:
        raise ValueError("contracts cannot be negative. Use side='short' for a sold position")
    if entry_price < 0 or settle_price < 0:
        raise ValueError("prices cannot be negative")
    if side not in ("long", "short"):
        raise ValueError("side must be 'long' or 'short'")
    sign = 1.0 if side == "long" else -1.0
    return sign * contracts * HOURS_PER_CONTRACT * (settle_price - entry_price)


def settlement_average(daily_prices) -> float:
    """Final settlement price: the plain average of the daily index readings in the month.

    daily_prices: a list of daily index values in dollars per GPU-hour. The contract settles
    on the month's average, not on one day's price.
    """
    prices = [_number("daily price", p) for p in daily_prices]
    if not prices:
        raise ValueError("need at least one daily price")
    if any(p <= 0 for p in prices):
        raise ValueError("daily prices must be positive")
    return sum(prices) / len(prices)


class HedgeResult(NamedTuple):
    """One month for a renter who pays as they go and holds long futures."""

    rent_paid: float                 # dollars paid to the cloud provider
    futures_gain: float              # dollars gained (+) or lost (-) on the futures
    net_cost: float                  # rent_paid minus futures_gain, in dollars
    price_per_hour: Optional[float]  # net_cost / hours used, or None if no hours were used


def hedged_cost(hours: float, index_price: float, basis: float, contracts: float, futures_price: float) -> HedgeResult:
    """Net cost in dollars for a renter who pays as they go and is long futures.

    hours: GPU-hours actually used. index_price: the index average the contract settles at,
    dollars per GPU-hour. basis: the renter's own rate minus the index, dollars per GPU-hour
    (0.15 means the provider charges 15 cents above the index). contracts: long contracts held
    (0 = no hedge). futures_price: the futures price locked in, dollars per GPU-hour.

    rent paid    = hours x (index_price + basis)
    futures gain = contracts x 730 x (index_price - futures_price)
    net cost     = rent paid - futures gain
    """
    hours = _number("hours", hours)
    basis = _number("basis", basis)
    index_price = _number("index_price", index_price)
    if hours < 0:
        raise ValueError("hours cannot be negative")
    if index_price < 0:
        raise ValueError("index_price cannot be negative")
    rate = index_price + basis
    if rate < 0:
        raise ValueError("index_price + basis cannot be negative: nobody pays you to rent a GPU")
    rent = hours * rate
    gain = futures_gain(contracts, futures_price, index_price, "long")
    net = rent - gain
    per_hour = net / hours if hours > 0 else None
    return HedgeResult(rent, gain, net, per_hour)


def read_daily_prices(path) -> list:
    """Read a dated price file from data/ and return a list of (date, price) pairs.

    The file needs the columns `date` (YYYY-MM-DD) and `price_usd_per_gpu_hour`. Raises
    ValueError if the file is empty, a price is missing or not positive, a date repeats,
    or a day is skipped, so a broken file never turns into a settlement price.
    """
    rows = []
    with open(path, newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        needed = {"date", "price_usd_per_gpu_hour"}
        if reader.fieldnames is None or not needed.issubset(reader.fieldnames):
            raise ValueError("price file needs the columns date and price_usd_per_gpu_hour")
        for line in reader:
            try:
                day = date.fromisoformat((line["date"] or "").strip())
            except ValueError:
                raise ValueError(f"bad date in price file: {line['date']!r}") from None
            price = _number(f"price on {day}", (line["price_usd_per_gpu_hour"] or "").strip() or "nan")
            if price <= 0:
                raise ValueError(f"price on {day} must be positive")
            rows.append((day, price))
    if not rows:
        raise ValueError("price file has no rows")
    for (day_before, _), (day_after, _) in zip(rows, rows[1:]):
        if day_after == day_before:
            raise ValueError(f"date {day_after} appears twice in the price file")
        if day_after != day_before + timedelta(days=1):
            raise ValueError(f"price file skips or reorders days between {day_before} and {day_after}")
    return rows


def read_reference_prices(path) -> dict:
    """Read data/reference_prices_*.csv and return {item: row dict}.

    Each row is one published figure with its unit, as-of date and source. `value` is
    converted to a float. Raises ValueError on a missing or repeated item.
    """
    out = {}
    with open(path, newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        needed = {"item", "value", "unit", "as_of", "source", "url"}
        if reader.fieldnames is None or not needed.issubset(reader.fieldnames):
            raise ValueError("reference file needs the columns " + ", ".join(sorted(needed)))
        for line in reader:
            item = (line["item"] or "").strip()
            if not item:
                raise ValueError("reference file has a row with no item name")
            if item in out:
                raise ValueError(f"item {item!r} appears twice in the reference file")
            row = dict(line)
            row["value"] = _number(item, line["value"])
            out[item] = row
    if not out:
        raise ValueError("reference file has no rows")
    return out


# ---------------------------------------------------------------- trend from two published prices

def annual_log_growth(price_start: float, price_end: float, days: float) -> float:
    """Continuously compounded growth rate per year between two prices.

    price_start and price_end in dollars per GPU-hour, days = calendar days between them.
    Returns a decimal per year: ln(end / start) / (days / 365).
    """
    price_start = _number("price_start", price_start)
    price_end = _number("price_end", price_end)
    days = _number("days", days)
    if price_start <= 0 or price_end <= 0:
        raise ValueError("prices must be positive")
    if days <= 0:
        raise ValueError("days must be positive")
    return math.log(price_end / price_start) / (days / 365.0)


# ---------------------------------------------------------------- cost of carry (Hull ch. 5)

def carry_forward_price(spot: float, rate: float, years: float, storage: float = 0.0, convenience: float = 0.0) -> float:
    """Forward price of a commodity that can be stored: F = S x e^((r + u - y) x T).

    spot in dollars, rate r, storage cost u and convenience yield y as decimals per year
    with continuous compounding, years T in years.
    """
    spot = _number("spot", spot)
    rate = _number("rate", rate)
    years = _number("years", years)
    storage = _number("storage", storage)
    convenience = _number("convenience", convenience)
    if spot <= 0:
        raise ValueError("spot must be positive")
    if years < 0:
        raise ValueError("years cannot be negative")
    return spot * math.exp((rate + storage - convenience) * years)


def implied_yield(spot: float, forward: float, rate: float, years: float, storage: float = 0.0) -> float:
    """The yield y that makes F = S x e^((r + u - y) x T) hold: y = r + u - ln(F / S) / T.

    For a stored commodity this is the convenience yield. Compute cannot be stored, so here
    it is only a way to measure how far the curve sits from a stored commodity's curve.
    Decimals per year, continuous compounding, years T in years.
    """
    spot = _number("spot", spot)
    forward = _number("forward", forward)
    rate = _number("rate", rate)
    years = _number("years", years)
    storage = _number("storage", storage)
    if spot <= 0 or forward <= 0:
        raise ValueError("spot and forward must be positive")
    if years <= 0:
        raise ValueError("years must be positive")
    return rate + storage - math.log(forward / spot) / years


# ---------------------------------------------------------------- options on the monthly average

def norm_cdf(x: float) -> float:
    """Standard normal cumulative distribution function N(x)."""
    return 0.5 * (1.0 + math.erf(x / math.sqrt(2.0)))


def black76(forward: float, strike: float, rate: float, vol: float, years: float, kind: str = "call") -> float:
    """Black's model for a European option on a futures or forward price.

    call = e^(-rT) x [F N(d1) - K N(d2)],  put = e^(-rT) x [K N(-d2) - F N(-d1)]
    d1 = [ln(F / K) + vol^2 T / 2] / (vol sqrt(T)),  d2 = d1 - vol sqrt(T)

    forward and strike in dollars per GPU-hour, rate and vol as decimals per year, years in
    years. Returns the premium in dollars per GPU-hour, paid today.
    """
    forward = _number("forward", forward)
    strike = _number("strike", strike)
    rate = _number("rate", rate)
    vol = _number("vol", vol)
    years = _number("years", years)
    if forward <= 0 or strike <= 0:
        raise ValueError("forward and strike must be positive")
    if vol < 0 or years < 0:
        raise ValueError("vol and years cannot be negative")
    if kind not in ("call", "put"):
        raise ValueError("kind must be 'call' or 'put'")
    discount = math.exp(-rate * years)
    spread = vol * math.sqrt(years)
    if spread == 0:
        intrinsic = max(forward - strike, 0.0) if kind == "call" else max(strike - forward, 0.0)
        return discount * intrinsic
    d1 = (math.log(forward / strike) + 0.5 * spread * spread) / spread
    d2 = d1 - spread
    if kind == "call":
        return discount * (forward * norm_cdf(d1) - strike * norm_cdf(d2))
    return discount * (strike * norm_cdf(-d2) - forward * norm_cdf(-d1))


def fixing_times(lead_days: int, month_days: int = 30) -> list:
    """Time in years from today to each daily index reading in the contract month.

    lead_days: days from today until the month starts. month_days: daily readings in the month.
    Reading i (1, 2, ...) happens at (lead_days + i) / 365 years.
    """
    lead_days = _number("lead_days", lead_days)
    month_days = _number("month_days", month_days)
    if lead_days < 0 or lead_days != int(lead_days):
        raise ValueError("lead_days must be a whole number of days, zero or more")
    if month_days < 1 or month_days != int(month_days):
        raise ValueError("month_days must be a whole number of days, one or more")
    return [(lead_days + i) / 365.0 for i in range(1, int(month_days) + 1)]


def average_moments(level: float, vol: float, times, drift: float = 0.0) -> tuple:
    """Mean and second moment of the average of a lognormal price read at the given times.

    The price at time t is lognormal with E[S_t] = level x e^(drift x t) and volatility vol
    (geometric Brownian motion, the same price model as Black-Scholes).
    mean          = (level / n) x sum of e^(drift x t_i)
    second moment = (level / n)^2 x sum over i, j of e^(drift x (t_i + t_j) + vol^2 x min(t_i, t_j))
    level in dollars per GPU-hour, vol and drift as decimals per year, times in years.
    """
    level = _number("level", level)
    vol = _number("vol", vol)
    drift = _number("drift", drift)
    times = [_number("time", t) for t in times]
    if level <= 0:
        raise ValueError("level must be positive")
    if vol < 0:
        raise ValueError("vol cannot be negative")
    if not times or any(t < 0 for t in times):
        raise ValueError("need at least one reading time, none negative")
    n = len(times)
    mean = level / n * sum(math.exp(drift * t) for t in times)
    second = 0.0
    for ti in times:
        for tj in times:
            second += math.exp(drift * (ti + tj) + vol * vol * min(ti, tj))
    second *= (level / n) ** 2
    return mean, second


def asian_option_approx(forward: float, strike: float, rate: float, vol: float, times, kind: str = "call") -> float:
    """Premium of an option on the monthly average, by matching two moments (Hull ch. 26).

    The average of lognormal prices is not exactly lognormal. The standard shortcut is to
    treat it as lognormal with the same mean and variance, then use Black's model. Each daily
    reading is assumed to have expected value `forward`. The option pays at the last reading.
    Returns dollars per GPU-hour, paid today.
    """
    mean, second = average_moments(forward, vol, times)
    pay_time = times[-1]
    total_variance = max(math.log(second / (mean * mean)), 0.0)
    matched_vol = math.sqrt(total_variance / pay_time) if pay_time > 0 else 0.0
    return black76(mean, strike, rate, matched_vol, pay_time, kind)


# ---------------------------------------------------------------- daily settlement and margin (Hull ch. 2)

class MarginDay(NamedTuple):
    """One day of a futures margin account."""

    day: int               # 1, 2, 3, ...
    settle: float          # that day's settlement price, dollars per GPU-hour
    gain: float            # dollars gained (+) or lost (-) that day
    balance_before: float  # balance after the gain, before any top-up
    deposit: float         # cash added to answer a margin call (0 if none)
    balance: float         # balance at the end of the day


def margin_account(contracts: float, entry_price: float, settlements, initial_margin: float,
                   maintenance_margin: float, side: str = "long") -> list:
    """Run a futures margin account day by day.

    contracts: number of contracts. entry_price: futures price at entry. settlements: the daily
    settlement prices after entry, all in dollars per GPU-hour. initial_margin and
    maintenance_margin: dollars PER CONTRACT.

    Each day the gain or loss is added to the balance. If the balance drops below the
    maintenance level, there is a margin call and the holder tops the account back up to the
    initial level. Gains are left in the account.
    """
    contracts = _number("contracts", contracts)
    initial_margin = _number("initial_margin", initial_margin)
    maintenance_margin = _number("maintenance_margin", maintenance_margin)
    if contracts < 0:
        raise ValueError("contracts cannot be negative")
    if initial_margin <= 0:
        raise ValueError("initial_margin must be positive")
    if not 0 < maintenance_margin <= initial_margin:
        raise ValueError("maintenance_margin must be positive and no higher than initial_margin")
    prices = [_number("settlement price", p) for p in settlements]
    if not prices:
        raise ValueError("need at least one settlement price")
    initial_total = contracts * initial_margin
    maintenance_total = contracts * maintenance_margin
    balance = initial_total
    previous = _number("entry_price", entry_price)
    rows = []
    for i, price in enumerate(prices, start=1):
        gain = futures_gain(contracts, previous, price, side)
        before = balance + gain
        # Compare with a tiny tolerance so a balance that is exactly at maintenance, but off by
        # computer rounding, does not trigger a call.
        deposit = initial_total - before if before < maintenance_total - 1e-6 else 0.0
        balance = before + deposit
        rows.append(MarginDay(i, price, gain, before, deposit, balance))
        previous = price
    return rows


def margin_totals(account) -> dict:
    """Totals for a margin account run: futures gain, number of margin calls and cash added.

    account: the list returned by margin_account. All amounts in dollars.
    """
    if not account:
        raise ValueError("the margin account has no days")
    return {
        "gain": sum(day.gain for day in account),
        "calls": sum(1 for day in account if day.deposit > 0),
        "deposits": sum(day.deposit for day in account),
        "lowest_balance": min(day.balance_before for day in account),
    }


# ---------------------------------------------------------------- the cap as a hedge

def future_value(amount: float, rate: float, years: float) -> float:
    """Grow a dollar amount paid today to a later date: amount x e^(rate x years)."""
    amount = _number("amount", amount)
    rate = _number("rate", rate)
    years = _number("years", years)
    if years < 0:
        raise ValueError("years cannot be negative")
    return amount * math.exp(rate * years)


def capped_cost(hours: float, index_price: float, basis: float, contracts: float, strike: float,
                premium: float) -> HedgeResult:
    """Net cost in dollars for a renter who pays as they go and holds a price cap.

    The cap is a call option on the month's index average, on contracts x 730 GPU-hours.
    hours: GPU-hours used. index_price: the index average. basis: provider rate minus index.
    strike: cap strike. premium: what the cap cost per GPU-hour, already grown to the
    settlement date. All prices in dollars per GPU-hour.

    rent paid = hours x (index_price + basis)
    cap gain  = contracts x 730 x [max(index_price - strike, 0) - premium]
    net cost  = rent paid - cap gain
    The futures_gain field of the result holds the cap gain.
    """
    hours = _number("hours", hours)
    index_price = _number("index_price", index_price)
    basis = _number("basis", basis)
    contracts = _number("contracts", contracts)
    strike = _number("strike", strike)
    premium = _number("premium", premium)
    if hours < 0 or contracts < 0:
        raise ValueError("hours and contracts cannot be negative")
    if index_price < 0 or premium < 0:
        raise ValueError("index_price and premium cannot be negative")
    if strike <= 0:
        raise ValueError("strike must be positive")
    rate = index_price + basis
    if rate < 0:
        raise ValueError("index_price + basis cannot be negative: nobody pays you to rent a GPU")
    rent = hours * rate
    gain = contracts * HOURS_PER_CONTRACT * (max(index_price - strike, 0.0) - premium)
    net = rent - gain
    return HedgeResult(rent, gain, net, net / hours if hours > 0 else None)


def cheapest_choice(costs: dict) -> str:
    """Name of the choice with the lowest cost. A tie goes to the one listed first.

    costs: {name: dollars}. Used for the decision map.
    """
    if not costs:
        raise ValueError("need at least one choice to compare")
    best_name, best_cost = None, None
    for name, cost in costs.items():
        cost = _number(f"cost of {name}", cost)
        if best_cost is None or cost < best_cost - 1e-9:
            best_name, best_cost = name, cost
    return best_name
