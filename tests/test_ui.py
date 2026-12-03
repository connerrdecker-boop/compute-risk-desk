"""Checks on the display helpers in ui.py. These hold no formulas, so the checks are about
not breaking the page: text is escaped, dollar signs cannot turn into math, and the header
drawing has one line per path it was given."""
import ui


# A dollar sign must become an HTML entity, or Streamlit reads the text between two of them as
# math and garbles the numbers. Angle brackets must be escaped so text cannot become markup.
def test_text_is_escaped():
    out = ui._t("locked at $3.10 and capped at $3.22 <b>")
    assert "$" not in out
    assert out.count("&#36;") == 2
    assert "<b>" not in out and "&lt;b&gt;" in out


def test_table_has_every_cell_and_the_picked_row():
    html = ui.table(["Index average", "Net cost"], [["$2.50", "$90,520"], ["$4.00", "$90,520"]], pick="$4.00")
    assert html.count("<tr") == 3            # header + two rows
    assert html.count('class="pick"') == 1
    assert "$" not in html and html.count("&#36;") == 4


# The header drawing gets five percentile lines' worth of data and some sample paths.
# It must draw one thin line per sample path, plus the median line.
def test_header_art_draws_one_line_per_path():
    days = [0, 1, 2, 3]
    flat = [3.0, 3.0, 3.0, 3.0]
    svg = ui.header_art(days, [2.8] * 4, [2.9] * 4, flat, [3.1] * 4, [3.2] * 4, [flat, [3.0, 3.1, 3.0, 2.9]], 3.10, 1)
    assert svg.startswith("<svg") and svg.rstrip().endswith("</svg>")
    assert svg.count("<polyline") == 3       # two sample paths + the median
    assert svg.count("<polygon") == 2        # the two bands


def test_style_sheet_embeds_the_fonts():
    css = ui.style_sheet()
    assert css.count("@font-face") == 4
    assert "IBM Plex Sans" in css and "Archivo" in css
