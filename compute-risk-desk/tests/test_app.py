"""Smoke tests: the page runs and shows numbers we worked out another way.

These use Streamlit's own test runner, so no browser is needed. Expected values are hand
calculations with the default inputs (50 GPUs, 80% use, $3.10 on demand, $2.81 reserved,
futures locked at $3.10, 100% hedged, index scenario $4.00, no basis, margin $300 / $225):

hours            = 50 x 730 x 0.80   = 29,200
pay as you go    = 29,200 x 3.10     = $90,520
reserve          = 50 x 730 x 2.81   = $102,565
break-even       = 2.81 / 3.10       = 90.6%
contracts        = 29,200 / 730      = 40
rent at $4.00    = 29,200 x 4.00     = $116,800
futures gain     = 40 x 730 x 0.90   = $26,280
net cost         = 116,800 - 26,280  = $90,520, which is $3.10 an hour
initial margin   = 40 x 300          = $12,000
stored forward   = 2.63 x e^0.04     = $2.74, and the yield to match $2.14 is 24.6% a year
"""
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

APP = str(Path(__file__).resolve().parent.parent / "app.py")


def dollars(text: str) -> float:
    """Turn '$12,345' or '-$1,168' into a number."""
    return float(text.replace("$", "").replace(",", ""))


def run_app():
    at = AppTest.from_file(APP, default_timeout=60).run()
    assert not at.exception, [e.value for e in at.exception]
    return at


def metrics(at):
    """Metric label -> list of values, because 'Futures gain or loss' appears on two tabs."""
    out = {}
    for m in at.metric:
        out.setdefault(m.label, []).append(m.value)
    return out


def widget(collection, text):
    """Find one widget by part of its label."""
    found = [w for w in collection if text in w.label]
    assert len(found) == 1, f"expected one widget containing {text!r}, found {len(found)}"
    return found[0]


def test_defaults_show_the_hand_numbers():
    m = metrics(run_app())
    assert m["Hours you plan to use"] == ["29,200"]
    assert m["Pay as you go"] == ["$90,520"]
    assert m["Reserve"] == ["$102,565"]
    assert m["Break-even use"] == ["90.6%"]
    assert m["Contracts bought"] == ["40"]
    assert m["Rent paid"] == ["$116,800"]
    assert m["Futures gain or loss"][0] == "$26,280"
    assert m["Net cost"] == ["$90,520"]
    assert m["Net price per hour"] == ["$3.10"]


def test_page_says_futures_are_not_trading():
    at = run_app()
    assert any("not trading yet" in block.value for block in at.markdown)
    assert any("Under CFTC review" in block.value for block in at.markdown)


# Hand calculation: index falls to $2.50. Rent = 29,200 x 2.50 = $73,000.
# Futures = 40 x 730 x (2.50 - 3.10) = -$17,520. Net = 73,000 + 17,520 = $90,520 again.
def test_price_fall_still_nets_to_the_locked_price():
    at = run_app()
    widget(at.slider, "Index average").set_value(2.50).run()
    assert not at.exception
    m = metrics(at)
    assert m["Rent paid"] == ["$73,000"]
    assert m["Futures gain or loss"][0] == "-$17,520"
    assert m["Net cost"] == ["$90,520"]
    assert m["Net price per hour"] == ["$3.10"]


# Hand calculation with the pseudo month's average of $3.06 (see tests/test_data.py):
# rent = 29,200 x 3.06 = $89,352. Futures = 29,200 x (3.06 - 3.10) = -$1,168. Net = $90,520.
def test_pseudo_month_average_feeds_the_hedge():
    at = run_app()
    widget(at.radio, "Where the index ends up").set_value("Average of the pseudo month").run()
    assert not at.exception
    m = metrics(at)
    assert m["Rent paid"] == ["$89,352"]
    assert m["Futures gain or loss"][0] == "-$1,168"
    assert m["Net cost"] == ["$90,520"]


# If the reserved price is above the on-demand price, the app must say reserving never wins
# instead of showing a break-even above 100%.
def test_reserving_never_wins_when_it_is_dearer():
    at = run_app()
    widget(at.number_input, "Reserved price").set_value(3.50).run()
    assert not at.exception
    assert metrics(at)["Break-even use"] == ["Never"]
    assert any("never wins" in block.value for block in at.markdown)


# Failure case: the lab hedges its plan and then uses nothing. There is no price per hour,
# and the page must say so instead of dividing by zero.
def test_zero_actual_use_shows_no_price_per_hour():
    at = run_app()
    widget(at.checkbox, "actual use turns out different").check().run()
    widget(at.slider, "Actual use").set_value(0).run()
    assert not at.exception
    m = metrics(at)
    assert m["Net price per hour"] == ["n/a"]
    assert m["Rent paid"] == ["$0"]
    assert m["Net cost"] == ["-$26,280"]


# Failure case: using less than planned leaves the lab over-hedged, and the page must warn.
# 40 contracts cover 29,200 hours. At 40% use the lab uses 50 x 730 x 0.40 = 14,600 hours.
def test_over_hedge_warning_appears():
    at = run_app()
    widget(at.checkbox, "actual use turns out different").check().run()
    widget(at.slider, "Actual use").set_value(40).run()
    assert not at.exception
    assert any("bet on the price" in w.value for w in at.warning)


# Invalid input: a basis so negative that the rent rate would be below zero. The page must show
# an error and no hedge numbers, not a negative rent bill.
def test_negative_rent_rate_is_blocked():
    at = run_app()
    widget(at.number_input, "basis").set_value(-5.0).run()
    assert not at.exception
    assert any("Check your inputs" in e.value for e in at.error)
    assert "Net cost" not in metrics(at)


# ---------------------------------------------------------------- price cap tab

# The page shows the cap premium two ways. They must agree to the cent with the defaults, and
# the ceiling must be strike + premium: 3.10 + 0.12 = $3.22 (the premium grows by under a tenth
# of a cent in 60 days at 4%). Premium for 40 contracts is 29,200 hours x the premium.
def test_cap_premium_two_methods_agree_on_the_page():
    m = metrics(run_app())
    assert m["Cap premium"] == m["Premium by simulation"] == ["$0.12"]
    assert m["Most you can pay an hour"] == ["$3.22"]
    assert dollars(m["Premium for your contracts"][0]) == pytest.approx(29_200 * 0.1227, abs=15)


# Limit: with zero volatility an at-the-money cap is worth nothing, by formula and by simulation.
def test_cap_is_free_with_no_volatility():
    at = run_app()
    widget(at.slider, "Volatility").set_value(0).run()
    assert not at.exception
    m = metrics(at)
    assert m["Cap premium"] == ["$0.00"]
    assert m["Premium by simulation"] == ["$0.00"]
    assert m["Risk removed"] == ["n/a"]


# ---------------------------------------------------------------- risk simulator tab

# With no trend the expected average is today's $3.10 (closed form), and a full hedge with no
# basis noise removes all of the risk.
def test_risk_tab_defaults():
    m = metrics(run_app())
    assert m["Expected average"] == ["$3.10"]
    assert m["Risk removed"] == ["100%"]
    assert dollars(m["Low month"][0]) < 3.10 < dollars(m["High month"][0])


# With basis noise the futures can no longer remove all the risk.
def test_basis_noise_lowers_the_risk_removed():
    at = run_app()
    widget(at.slider, "Basis noise").set_value(0.20).run()
    assert not at.exception
    removed = metrics(at)["Risk removed"][0]
    assert removed != "100%" and removed.endswith("%")


# ---------------------------------------------------------------- margin tab

# Hand calculation: 40 contracts x $300 = $12,000 initial margin. Identity: the most cash tied
# up is the initial margin plus the extra cash wired. On the falling path the long hedge loses.
def test_margin_tab_adds_up():
    m = metrics(run_app())
    assert m["Initial margin posted"] == ["$12,000"]
    assert dollars(m["Most cash tied up"][0]) == pytest.approx(12_000 + dollars(m["Extra cash wired"][0]), abs=1)
    assert dollars(m["Futures gain or loss"][1]) < 0
    assert int(m["Margin calls"][0]) >= 1


# Invalid input: maintenance margin above initial margin must be refused with a message.
def test_maintenance_above_initial_is_blocked():
    at = run_app()
    widget(at.number_input, "Maintenance margin").set_value(400.0).run()
    assert not at.exception
    assert any("maintenance margin cannot be above" in e.value for e in at.error)
    assert "Margin calls" not in metrics(at)


# With no futures there is no margin account, and the page must say so.
def test_no_hedge_means_no_margin_account():
    at = run_app()
    widget(at.slider, "Share of planned hours to hedge").set_value(0).run()
    assert not at.exception
    assert metrics(at)["Contracts bought"] == ["0"]
    assert "Margin calls" not in metrics(at)
    assert any("no margin account" in i.value for i in at.info)


# ---------------------------------------------------------------- storage tab

# Hand calculations (bc calculator): 2.63 x e^0.04 = 2.7373, and 0.04 - ln(2.14 / 2.63) = 0.2462.
def test_storage_tab_shows_the_hand_numbers():
    m = metrics(run_app())
    assert m["Index that day"] == ["$2.63"]
    assert m["12-month price if storable"] == ["$2.74"]
    assert m["Published 12-month forward"] == ["$2.14"]
    assert m["Yield needed to match"] == ["24.6% a year"]
