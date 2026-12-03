"""Chart builders for the app. Display code only: no formulas, every number is passed in.

Each strategy keeps one color everywhere. The four colors are the dark-background steps of a
palette checked for color-blind separation as neighbors, and the first three as a full set
for the decision map. Charts are drawn with theme=None so they look the same on any device.
"""
import altair as alt
import numpy as np
import pandas as pd

from simulate import CAP, FUTURES, NO_HEDGE, RESERVE
from ui import MUTED, PANEL, TEXT

COLORS = {NO_HEDGE: "#338ced", FUTURES: "#e76624", RESERVE: "#00a888", CAP: "#9887ef"}
GAIN, LOSS = "#338ced", "#eb6263"
GRID = "rgba(255,255,255,0.08)"
SOFT = "rgba(255,255,255,0.55)"
FONT = "IBM Plex Sans, Segoe UI, system-ui, sans-serif"
PRICE_AXIS = alt.Axis(format="$.2f")


def _finish(chart, height: int):
    """Shared look: transparent background, quiet grid, the page's font."""
    return (
        chart.properties(height=height)
        .configure(background="transparent", font=FONT, padding={"left": 4, "right": 14, "top": 6, "bottom": 4})
        .configure_view(strokeWidth=0)
        .configure_axis(labelColor=MUTED, titleColor=MUTED, gridColor=GRID, domain=False, ticks=False, labelFontSize=12,
                        titleFontSize=12.5, titleFontWeight=500, titlePadding=12, labelPadding=8, labelFont=FONT, titleFont=FONT)
        .configure_legend(labelColor=TEXT, titleColor=MUTED, labelFontSize=13, labelFont=FONT, titleFont=FONT,
                          symbolStrokeWidth=3.5, symbolSize=260, symbolType="stroke", columnPadding=18, padding=0, offset=10, labelLimit=0)
        .configure_title(color=TEXT, font=FONT, fontSize=13.5, fontWeight=600, anchor="start", offset=10)
    )


def _strategy_color(names, legend=True):
    return alt.Color(
        "Choice:N", title=None, legend=alt.Legend(orient="top", direction="horizontal") if legend else None,
        scale=alt.Scale(domain=list(names), range=[COLORS[n] for n in names]),
    )


def _label(frame: pd.DataFrame, x=None, y=None, align="left", dx=8, dy=0, baseline="middle", pin_y=None, pin_x=None):
    """A short text note on a chart, in the text color."""
    enc = {"text": "Label:N"}
    enc["x"] = alt.X(x) if x else alt.value(pin_x if pin_x is not None else 0)
    enc["y"] = alt.Y(y) if y else alt.value(pin_y if pin_y is not None else 0)
    return alt.Chart(frame).mark_text(align=align, dx=dx, dy=dy, baseline=baseline, color=TEXT, fontSize=12.5, fontWeight=500).encode(**enc)


def _hover(rows: pd.DataFrame, lines, x_field: str, x_title: str, x_format: str, names, value_format: str):
    """A vertical guide that follows the pointer and lists every line's value at that point."""
    nearest = alt.selection_point(nearest=True, on="pointerover", fields=[x_field], empty=False, clear="pointerout")
    tips = [alt.Tooltip(f"{x_field}:Q", title=x_title, format=x_format)]
    tips += [alt.Tooltip(field=name, type="quantitative", format=value_format) for name in names]
    guide = (
        alt.Chart(rows).transform_pivot("Choice", value="Cost", groupby=[x_field])
        .mark_rule(color="#ffffff", strokeWidth=1)
        .encode(x=f"{x_field}:Q", opacity=alt.condition(nearest, alt.value(0.5), alt.value(0)), tooltip=tips)
        .add_params(nearest)
    )
    dots = lines.mark_point(filled=True, size=90, stroke=PANEL, strokeWidth=2, opacity=1).encode(
        opacity=alt.condition(nearest, alt.value(1), alt.value(0)))
    return guide, dots


def cost_vs_use(rows: pd.DataFrame, plan_use: float, breakeven_pct) -> alt.Chart:
    """Cost for the month against use, for pay as you go and reserve."""
    names = [NO_HEDGE, RESERVE]
    lines = alt.Chart(rows).mark_line(strokeWidth=3, strokeCap="round").encode(
        x=alt.X("Use:Q", title="Use: % of the month each GPU is busy", scale=alt.Scale(domain=[0, 100])),
        y=alt.Y("Cost:Q", title="Cost for the month", axis=alt.Axis(format="$~s", tickCount=6)),
        color=_strategy_color(names),
    )
    guide, dots = _hover(rows, lines, "Use", "Use (%)", ".0f", names, "$,.0f")
    marks = [lines, guide, dots]
    plan = pd.DataFrame({"Use": [plan_use], "Label": [f"Your plan {plan_use:.0f}%"]})
    marks.append(alt.Chart(plan).mark_rule(color="#ffffff", strokeWidth=1.5, opacity=0.85).encode(x="Use:Q"))
    marks.append(_label(plan, x="Use:Q", align="right", dx=-8, pin_y=14))
    if breakeven_pct is not None:
        even = pd.DataFrame({"Use": [breakeven_pct], "Label": [f"Break-even {breakeven_pct:.1f}%"]})
        marks.append(alt.Chart(even).mark_rule(color=SOFT, strokeWidth=1.5).encode(x="Use:Q"))
        marks.append(alt.Chart(even).mark_text(angle=270, align="right", baseline="top", dx=-12, dy=7, color=TEXT, fontSize=12.5, fontWeight=500).encode(
            x="Use:Q", y=alt.value(0), text="Label:N"))
    return _finish(alt.layer(*marks), 430)


def regime_map(cells: pd.DataFrame, plan_use: float, futures_price: float) -> alt.Chart:
    """Which choice costs least at each mix of future price and actual use."""
    names = [NO_HEDGE, FUTURES, RESERVE]
    short = "{'%s': 'No hedge', '%s': 'Futures', '%s': 'Reserve'}[datum.label]" % (NO_HEDGE, FUTURES, RESERVE)
    grid = alt.Chart(cells).mark_rect(strokeWidth=0.8).encode(
        stroke=alt.Stroke("Cheapest:N", legend=None, scale=alt.Scale(domain=names, range=[COLORS[n] for n in names])),
        x=alt.X("X0:Q", title="Index average next month ($ per GPU-hour, scenario)", axis=alt.Axis(format="$.2f", grid=False),
                scale=alt.Scale(domain=[float(cells["X0"].min()), float(cells["X1"].max())], nice=False)),
        x2="X1:Q",
        y=alt.Y("Y0:Q", title="Actual use (%)", axis=alt.Axis(grid=False),
                scale=alt.Scale(domain=[float(cells["Y0"].min()), float(cells["Y1"].max())], nice=False)),
        y2="Y1:Q",
        color=alt.Color("Cheapest:N", title=None, legend=alt.Legend(orient="top", direction="horizontal", symbolType="square", symbolStrokeWidth=0, labelExpr=short),
                        scale=alt.Scale(domain=names, range=[COLORS[n] for n in names])),
        tooltip=[
            alt.Tooltip("Index:Q", format="$.2f", title="Index average"),
            alt.Tooltip("Use:Q", format=".0f", title="Actual use (%)"),
            alt.Tooltip("Cheapest:N", title="Costs least"),
            alt.Tooltip("No hedge:Q", format="$,.0f"),
            alt.Tooltip("Futures:Q", format="$,.0f"),
            alt.Tooltip("Reserve:Q", format="$,.0f"),
        ],
    )
    plan = pd.DataFrame({"Use": [plan_use], "Label": [f"Your plan {plan_use:.0f}%"]})
    lock = pd.DataFrame({"Index": [futures_price], "Label": [f"Futures price ${futures_price:.2f}"]})
    marks = [
        grid,
        alt.Chart(plan).mark_rule(color="#ffffff", strokeWidth=1.5).encode(y="Use:Q"),
        alt.Chart(lock).mark_rule(color="#ffffff", strokeWidth=1.5).encode(x="Index:Q"),
        alt.Chart(plan).mark_text(align="left", dx=10, dy=-9, color="#ffffff", fontSize=12.5, fontWeight=600).encode(x=alt.value(0), y="Use:Q", text="Label:N"),
        alt.Chart(lock).mark_text(align="left", dx=8, dy=-10, color="#ffffff", fontSize=12.5, fontWeight=600, baseline="bottom").encode(
            x="Index:Q", y=alt.value("height"), text="Label:N"),
    ]
    return _finish(alt.layer(*marks), 430)


def cost_vs_index(rows: pd.DataFrame, names, index_price: float, y_title: str, money_format: str = "$~s") -> alt.Chart:
    """Net cost against where the index ends up, one line per strategy."""
    lines = alt.Chart(rows).mark_line(strokeWidth=3, strokeCap="round").encode(
        x=alt.X("Index:Q", title="Index average for the month ($ per GPU-hour, scenario)", axis=PRICE_AXIS),
        y=alt.Y("Cost:Q", title=y_title, axis=alt.Axis(format=money_format, tickCount=6)),
        color=_strategy_color(names),
    )
    guide, dots = _hover(rows, lines, "Index", "Index average", "$.2f", names, "$,.2f" if money_format == "$.2f" else "$,.0f")
    mark = pd.DataFrame({"Index": [index_price], "Label": [f"Your scenario ${index_price:.2f}"]})
    rule = alt.Chart(mark).mark_rule(color="#ffffff", strokeWidth=1.5, opacity=0.85).encode(x="Index:Q")
    text = _label(mark, x="Index:Q", pin_y=14)
    return _finish(alt.layer(lines, rule, text, guide, dots), 430)


def fan_chart(bands: pd.DataFrame, samples: pd.DataFrame, lead_days: int, total_days: int, futures_price: float) -> alt.Chart:
    """Simulated index: middle 50% and middle 90% of paths, the median, and a few sample paths."""
    blue = COLORS[NO_HEDGE]
    month = pd.DataFrame({"start": [lead_days], "end": [total_days], "Label": ["Contract month: its average is the settlement price"]})
    shade = alt.Chart(month).mark_rect(color="#ffffff", opacity=0.05).encode(x="start:Q", x2="end:Q")
    shade_text = alt.Chart(month).mark_text(align="left", dx=10, baseline="top", color=TEXT, fontSize=12.5, fontWeight=500).encode(
        x="start:Q", y=alt.value(10), text="Label:N")
    wide = alt.Chart(bands).mark_area(color=blue, opacity=0.20).encode(
        x=alt.X("Day:Q", title="Days from today", scale=alt.Scale(domain=[0, total_days], nice=False)),
        y=alt.Y("p5:Q", title="Index ($ per GPU-hour)", axis=PRICE_AXIS, scale=alt.Scale(zero=False)), y2="p95:Q")
    narrow = alt.Chart(bands).mark_area(color=blue, opacity=0.34).encode(x="Day:Q", y="p25:Q", y2="p75:Q")
    paths = alt.Chart(samples).mark_line(strokeWidth=1.1, color="#ffffff", opacity=0.34).encode(x="Day:Q", y="Price:Q", detail="Path:N")
    median = alt.Chart(bands).mark_line(strokeWidth=3, color="#9fd0ff").encode(x="Day:Q", y="p50:Q")
    lock = pd.DataFrame({"Price": [futures_price], "Label": [f"Futures price locked ${futures_price:.2f}"]})
    lock_rule = alt.Chart(lock).mark_rule(color=COLORS[FUTURES], strokeWidth=2.5).encode(y="Price:Q")
    lock_text = alt.Chart(lock).mark_text(align="left", dx=10, dy=-10, color=TEXT, fontSize=12.5, fontWeight=500).encode(
        x=alt.value(0), y="Price:Q", text="Label:N")
    nearest = alt.selection_point(nearest=True, on="pointerover", fields=["Day"], empty=False, clear="pointerout")
    guide = alt.Chart(bands).mark_rule(color="#ffffff", strokeWidth=1).encode(
        x="Day:Q", opacity=alt.condition(nearest, alt.value(0.5), alt.value(0)),
        tooltip=[alt.Tooltip("Day:Q", title="Day"), alt.Tooltip("p95:Q", format="$.2f", title="95th percentile"),
                 alt.Tooltip("p75:Q", format="$.2f", title="75th percentile"), alt.Tooltip("p50:Q", format="$.2f", title="Median"),
                 alt.Tooltip("p25:Q", format="$.2f", title="25th percentile"), alt.Tooltip("p5:Q", format="$.2f", title="5th percentile")],
    ).add_params(nearest)
    return _finish(alt.layer(shade, wide, narrow, paths, lock_rule, median, shade_text, lock_text, guide), 440)


def bill_histogram(bins: pd.DataFrame, name: str, domain, reserve_total: float, show_axis: bool) -> alt.Chart:
    """Distribution of the monthly bill for one strategy. Panels share the same dollar axis."""
    bars = alt.Chart(bins).mark_rect(color=COLORS[name], stroke=PANEL, strokeWidth=1.5, cornerRadiusTopLeft=3, cornerRadiusTopRight=3).encode(
        x=alt.X("Low:Q", title="Bill for the month" if show_axis else None, scale=alt.Scale(domain=list(domain), nice=False),
                axis=alt.Axis(format="$~s", labels=show_axis, grid=False)),
        x2="High:Q",
        y=alt.Y("Share:Q", title="Share of months", axis=alt.Axis(format=".0%", tickCount=3, minExtent=52)),
        y2=alt.datum(0),
        tooltip=[alt.Tooltip("Low:Q", format="$,.0f", title="From"), alt.Tooltip("High:Q", format="$,.0f", title="To"),
                 alt.Tooltip("Share:Q", format=".1%", title="Share of months")],
    )
    line = pd.DataFrame({"Cost": [reserve_total], "Label": [f"Reserved bill ${reserve_total:,.0f}"]})
    rule = alt.Chart(line).mark_rule(color=COLORS[RESERVE], strokeWidth=2.5).encode(x="Cost:Q", tooltip=["Label"])
    layers = [bars, rule]
    if show_axis:
        layers.append(_label(line, x="Cost:Q", pin_y=10))
    return _finish(alt.layer(*layers).properties(title=name), 205 if show_axis else 165)


def margin_balance(days: pd.DataFrame, initial_total: float, maintenance_total: float) -> alt.Chart:
    """Margin account balance by day with the initial and maintenance levels and each margin call."""
    orange = COLORS[FUTURES]
    steps = []
    for row in days.itertuples():
        steps.append({"Day": row.Day, "Level": row.Before, "Settle": row.Settle, "Deposit": row.Deposit, "Order": len(steps)})
        if row.Deposit > 0:  # the top-up shows as a jump straight back up on the same day
            steps.append({"Day": row.Day, "Level": row.Balance, "Settle": row.Settle, "Deposit": row.Deposit, "Order": len(steps)})
    frame = pd.DataFrame(steps)
    floor = float(min(frame["Level"].min(), maintenance_total)) * 0.94
    x = alt.X("Day:Q", title="Days since the hedge was put on", scale=alt.Scale(domain=[1, int(days["Day"].max())], nice=False))
    y = alt.Y("Level:Q", title="Margin account", axis=alt.Axis(format="$~s", tickCount=6), scale=alt.Scale(domainMin=floor, nice=True))
    line = alt.Chart(frame).mark_line(strokeWidth=3, color=orange, strokeJoin="round").encode(
        x=x, y=y, order="Order:Q",
        tooltip=[alt.Tooltip("Day:Q"), alt.Tooltip("Settle:Q", format="$.2f", title="Settlement price"),
                 alt.Tooltip("Level:Q", format="$,.0f", title="Balance"), alt.Tooltip("Deposit:Q", format="$,.0f", title="Cash added that day")])
    levels = pd.DataFrame({"Level": [initial_total, maintenance_total],
                           "Label": [f"Initial margin ${initial_total:,.0f}", f"Maintenance ${maintenance_total:,.0f}"]})
    rules = alt.Chart(levels).mark_rule(color=SOFT, strokeWidth=1.5).encode(y="Level:Q")
    labels = alt.Chart(levels).mark_text(align="right", dx=-8, dy=-9, color=TEXT, fontSize=12.5, fontWeight=500).encode(
        x=alt.value("width"), y="Level:Q", text="Label:N")
    calls = alt.Chart(days[days["Deposit"] > 0]).mark_point(size=170, filled=True, color=LOSS, stroke=PANEL, strokeWidth=2, shape="triangle-down", opacity=1).encode(
        x="Day:Q", y="Before:Q",
        tooltip=[alt.Tooltip("Day:Q"), alt.Tooltip("Before:Q", format="$,.0f", title="Balance before the call"),
                 alt.Tooltip("Deposit:Q", format="$,.0f", title="Margin call")])
    return _finish(alt.layer(rules, line, calls, labels), 360)


def margin_flows(days: pd.DataFrame) -> alt.Chart:
    """Daily futures gain or loss as bars, colored by direction."""
    bars = alt.Chart(days).mark_bar(cornerRadius=2).encode(
        x=alt.X("Day:O", title="Days since the hedge was put on",
                axis=alt.Axis(labelAngle=0, values=[d for d in days["Day"] if d == 1 or d % 5 == 0])),
        y=alt.Y("Gain:Q", title="Daily gain or loss", axis=alt.Axis(format="$~s")),
        color=alt.Color("Direction:N", title=None, legend=alt.Legend(orient="top", direction="horizontal", symbolType="square", symbolStrokeWidth=0),
                        scale=alt.Scale(domain=["Gain", "Loss"], range=[GAIN, LOSS])),
        tooltip=[alt.Tooltip("Day:Q"), alt.Tooltip("Settle:Q", format="$.2f", title="Settlement price"),
                 alt.Tooltip("Gain:Q", format="$,.0f", title="Gain or loss")])
    return _finish(bars, 250)


def forward_curve(carry: pd.DataFrame, points: pd.DataFrame) -> alt.Chart:
    """Published compute forward points against what a stored commodity's curve would be."""
    names = ["Stored commodity formula", "Published H100 curve"]
    scale = alt.Scale(domain=names, range=["#d7dcee", COLORS[NO_HEDGE]])
    known = points.sort_values("Months")
    gap = carry.copy()
    gap["Published"] = np.interp(gap["Months"], known["Months"], known["Price"])  # straight lines between the published points
    shade = alt.Chart(gap).mark_area(color="#ffffff", opacity=0.07).encode(
        x=alt.X("Months:Q", title="Months ahead", scale=alt.Scale(domain=[0, 12], nice=False), axis=alt.Axis(values=[0, 3, 6, 9, 12], format="d")),
        y=alt.Y("Price:Q", title="$ per GPU-hour", axis=PRICE_AXIS, scale=alt.Scale(zero=False)), y2="Published:Q")
    line = alt.Chart(carry).mark_line(strokeWidth=3).encode(
        x="Months:Q", y="Price:Q",
        color=alt.Color("Curve:N", title=None, scale=scale, legend=alt.Legend(orient="top", direction="horizontal")),
        tooltip=["Curve", alt.Tooltip("Months:Q", format=".1f"), alt.Tooltip("Price:Q", format="$.2f")])
    published = alt.Chart(points).mark_line(strokeWidth=3, point=alt.OverlayMarkDef(size=130, filled=True, stroke=PANEL, strokeWidth=2.5, opacity=1)).encode(
        x="Months:Q", y="Price:Q", color=alt.Color("Curve:N", scale=scale),
        tooltip=["Curve", alt.Tooltip("Months:Q"), alt.Tooltip("Price:Q", format="$.2f")])
    text = alt.Chart(points[points["Months"] > 0]).mark_text(dy=20, dx=-6, align="right", color=TEXT, fontSize=13, fontWeight=600).encode(
        x="Months:Q", y="Price:Q", text=alt.Text("Price:Q", format="$.2f"))
    first = alt.Chart(points[points["Months"] == 0]).mark_text(dy=20, dx=12, align="left", color=TEXT, fontSize=13, fontWeight=600).encode(
        x="Months:Q", y="Price:Q", text=alt.Text("Price:Q", format="$.2f"))
    note = pd.DataFrame({"Months": [8.2], "Price": [float(gap.loc[gap["Months"] == 8.0, ["Price", "Published"]].mean(axis=1).iloc[0])],
                         "Label": ["The gap storage can't explain"]})
    note_text = alt.Chart(note).mark_text(color=TEXT, fontSize=12.5, fontWeight=500, align="left").encode(x="Months:Q", y="Price:Q", text="Label:N")
    return _finish(alt.layer(shade, line, published, text, first, note_text), 430)


def pseudo_month(rows: pd.DataFrame, average: float) -> alt.Chart:
    """The made-up daily price month with its average."""
    blue = COLORS[NO_HEDGE]
    low = float(rows["Price"].min()) - 0.03
    area = alt.Chart(rows).mark_area(
        color=alt.Gradient(gradient="linear", x1=1, x2=1, y1=1, y2=0,
                           stops=[alt.GradientStop(color="rgba(51,140,237,0.02)", offset=0), alt.GradientStop(color="rgba(51,140,237,0.30)", offset=1)]),
    ).encode(x=alt.X("Date:T", title="Day (made-up month)"),
             y=alt.Y("Price:Q", title="Pseudo index ($ per GPU-hour)", scale=alt.Scale(domainMin=low, nice=False), axis=PRICE_AXIS), y2=alt.datum(low))
    daily = alt.Chart(rows).mark_line(strokeWidth=3, color=blue).encode(
        x="Date:T", y="Price:Q", tooltip=[alt.Tooltip("Date:T"), alt.Tooltip("Price:Q", format="$.2f")])
    avg = pd.DataFrame({"Price": [average], "Label": [f"Month average ${average:.2f}"]})
    rule = alt.Chart(avg).mark_rule(color="#ffffff", strokeWidth=1.5, opacity=0.85).encode(y="Price:Q")
    text = alt.Chart(avg).mark_text(align="left", dx=10, dy=-10, color=TEXT, fontSize=12.5, fontWeight=500).encode(x=alt.value(0), y="Price:Q", text="Label:N")
    return _finish(alt.layer(area, daily, rule, text), 330)
