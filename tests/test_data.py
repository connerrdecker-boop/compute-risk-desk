"""Checks on the files in data/ and on the code that reads them.

Expected values are typed from the sources or worked by hand, as each comment says.
"""
from datetime import date
from pathlib import Path

import pytest

from pricing import read_daily_prices, read_reference_prices, settlement_average

DATA = Path(__file__).resolve().parent.parent / "data"
PSEUDO = DATA / "pseudo-h100-index_2026-12-02.csv"
REFERENCE = DATA / "reference-prices_2026-12-02.csv"


# ---------------------------------------------------------------- the pseudo price month

# The data itself. We typed this made-up month by hand: 30 days, Nov 1 to Nov 30, 2026,
# first value 2.90, peak 3.20 on Nov 16, last value 3.04.
def test_pseudo_file_rows_match_what_we_typed():
    rows = read_daily_prices(PSEUDO)
    assert len(rows) == 30
    assert rows[0] == (date(2026, 11, 1), 2.90)
    assert rows[15] == (date(2026, 11, 16), 3.20)
    assert rows[-1] == (date(2026, 11, 30), 3.04)


# Plain facts about the file: every day once, in order, and prices in the range we chose.
def test_pseudo_file_is_clean():
    rows = read_daily_prices(PSEUDO)
    days = [d for d, _ in rows]
    assert days == sorted(set(days))
    assert all(2.90 <= p <= 3.20 for _, p in rows)


# Hand calculation of the month's average, in three blocks of ten days:
# days 1-10:  2.90 + 2.92 + ... + 3.08                 = 29.90
# days 11-20: 3.10 3.12 3.14 3.16 3.18 3.20 3.18 3.16 3.14 3.12 = 31.50
# days 21-30: 3.10 3.08 3.06 3.04 3.02 3.00 3.00 3.02 3.04 3.04 = 30.40
# total 91.80, and 91.80 / 30 = 3.06
def test_pseudo_month_average_by_hand():
    prices = [p for _, p in read_daily_prices(PSEUDO)]
    assert sum(prices) == pytest.approx(91.80, abs=1e-9)
    assert settlement_average(prices) == pytest.approx(3.06, abs=1e-9)


# ---------------------------------------------------------------- the published reference prices

# The data itself, checked against the sources. Every value below was typed from the page named,
# all viewed on Dec 2, 2026:
# - Silicon Data's blog post on GPU rental curves (Nov 26, 2026): H100 rates for Nov 24, 2026,
#   spot index $3.10 and 12-month term rate $2.81. BuySellRam's "AI GPU Market Update"
#   (Nov 28, 2026) reports the same two numbers, and our Nov 17 slides showed $3.10 for Nov 15.
# - Silicon Data's blog post on the H100 price spike (Jan 9, 2026): index $2.00 on Dec 9, 2025.
# - Silicon Data's hedging guide (Sep 14, 2026): index $2.63 on Sep 7, 2026, and its forward
#   curve at $2.50 three months out and $2.14 twelve months out.
def test_reference_prices_match_the_sources():
    ref = read_reference_prices(REFERENCE)
    expected = {
        "h100_on_demand_index": (3.10, "2026-11-24"),
        "h100_one_year_rate": (2.81, "2026-11-24"),
        "h100_index_dec_2025": (2.00, "2025-12-09"),
        "h100_index_sep_2026": (2.63, "2026-09-07"),
        "h100_forward_3m_sep_2026": (2.50, "2026-09-07"),
        "h100_forward_12m_sep_2026": (2.14, "2026-09-07"),
    }
    assert set(ref) == set(expected)
    for item, (value, as_of) in expected.items():
        assert ref[item]["value"] == value
        assert ref[item]["as_of"] == as_of
        assert ref[item]["unit"] == "USD per GPU-hour"
        assert ref[item]["url"].startswith("https://www.silicondata.com/")
        assert ref[item]["source"]


# Hand count of the days between the two index dates used for the trend presets:
# Dec 9 to Dec 31, 2025 is 22 days, January to October 2026 is 304 days, Nov 1 to Nov 24 is 24.
def test_days_between_the_two_index_dates():
    ref = read_reference_prices(REFERENCE)
    gap = date.fromisoformat(ref["h100_on_demand_index"]["as_of"]) - date.fromisoformat(ref["h100_index_dec_2025"]["as_of"])
    assert gap.days == 22 + 304 + 24 == 350


# ---------------------------------------------------------------- broken files must not load

def _write(tmp_path, text):
    path = tmp_path / "prices.csv"
    path.write_text(text, encoding="utf-8")
    return path


@pytest.mark.parametrize(
    "text",
    [
        "",                                                                   # empty file
        "date,price_usd_per_gpu_hour\n",                                      # header only
        "day,price\n2026-11-01,3.00\n",                                       # wrong columns
        "date,price_usd_per_gpu_hour\n2026-11-01,3.00\n2026-11-01,3.05\n",    # duplicate day
        "date,price_usd_per_gpu_hour\n2026-11-01,3.00\n2026-11-03,3.05\n",    # skipped day
        "date,price_usd_per_gpu_hour\n2026-11-02,3.00\n2026-11-01,3.05\n",    # out of order
        "date,price_usd_per_gpu_hour\n2026-11-01,\n",                         # missing price
        "date,price_usd_per_gpu_hour\n2026-11-01,0\n",                        # zero price
        "date,price_usd_per_gpu_hour\n2026-11-01,-3.00\n",                    # negative price
        "date,price_usd_per_gpu_hour\n11/01/2026,3.00\n",                     # wrong date format
        "date,price_usd_per_gpu_hour\n2026-11-01,abc\n",                      # text for a price
    ],
)
def test_broken_price_files_are_rejected(tmp_path, text):
    with pytest.raises(ValueError):
        read_daily_prices(_write(tmp_path, text))


def test_reference_file_rejects_repeated_items(tmp_path):
    text = (
        "item,value,unit,as_of,source,url\n"
        "a,1.0,USD per GPU-hour,2026-11-24,s,https://example.com\n"
        "a,2.0,USD per GPU-hour,2026-11-24,s,https://example.com\n"
    )
    with pytest.raises(ValueError):
        read_reference_prices(_write(tmp_path, text))
