"""Look and layout pieces for the page: the style sheet, the header, and small HTML blocks.

Display code only. No formulas live here: every number is passed in already calculated.
Fonts are open-licensed (SIL Open Font License) and stored in assets/fonts/ so the page looks
the same wherever it runs.
"""
import base64
from html import escape
from pathlib import Path

FONT_DIR = Path(__file__).parent / "assets" / "fonts"

# One set of colors for the whole page. Charts import these too.
PAGE = "#0f1530"       # page background
PANEL = "#161d3f"      # cards and the sidebar
RAISED = "#1f2856"     # selected tab, table header
LINE = "rgba(255,255,255,0.10)"
TEXT = "#eef1fb"
MUTED = "#a6aecb"
HOT, WARM, GLOW = "#ff5c7a", "#ff9a3c", "#ffd36b"   # the "heat" accent, used for the header art only


def _font_face(family: str, filename: str, weight: str, stretch: str = "") -> str:
    path = FONT_DIR / filename
    if not path.exists():
        return ""  # the page falls back to the system font
    data = base64.b64encode(path.read_bytes()).decode("ascii")
    stretch_rule = f"font-stretch: {stretch};" if stretch else ""
    return (
        f"@font-face {{font-family: '{family}'; font-style: normal; font-display: swap; font-weight: {weight}; {stretch_rule} "
        f"src: url(data:font/woff2;base64,{data}) format('woff2');}}"
    )


def style_sheet() -> str:
    """The page's CSS, with the fonts embedded."""
    faces = "".join([
        _font_face("Archivo", "archivo-latin-standard-normal.woff2", "100 900", "62% 125%"),
        _font_face("IBM Plex Sans", "ibm-plex-sans-latin-400-normal.woff2", "400"),
        _font_face("IBM Plex Sans", "ibm-plex-sans-latin-500-normal.woff2", "500"),
        _font_face("IBM Plex Sans", "ibm-plex-sans-latin-600-normal.woff2", "600"),
    ])
    return f"""<style>
{faces}
:root {{
  --page: {PAGE}; --panel: {PANEL}; --raised: {RAISED}; --line: {LINE}; --text: {TEXT}; --muted: {MUTED};
  --hot: {HOT}; --warm: {WARM}; --glow: {GLOW};
  --body: 'IBM Plex Sans', 'Segoe UI', system-ui, sans-serif;
  --display: 'Archivo', 'IBM Plex Sans', 'Segoe UI', system-ui, sans-serif;
}}
html, body, .stApp, .stApp :is(p, li, label, input, textarea, button, td, th, summary, small, a),
.stApp div[data-testid="stMarkdownContainer"], .stApp div[data-testid="stCaptionContainer"],
.stApp div[data-testid="stMetricLabel"], .stApp div[data-baseweb="select"] div {{font-family: var(--body) !important;}}
.stApp :is(h1, h2, h3, h4) {{font-family: var(--display) !important; letter-spacing: -0.01em;}}
.block-container {{padding-top: 2.2rem; padding-bottom: 3rem; max-width: 1360px;}}
/* The colors below repeat .streamlit/config.toml, so the page still looks right if that file is missing. */
.stApp, header[data-testid="stHeader"] {{background: var(--page);}}
section[data-testid="stSidebar"] > div {{background: var(--panel);}}
.stApp :is(p, li, label, summary, h1, h2, h3, h4) {{color: var(--text);}}
.stApp div[data-testid="stAlert"] :is(p, li) {{color: inherit;}}

/* ---------- header ---------- */
.desk {{position: relative; overflow: hidden; border-radius: 18px; border: 1px solid var(--line);
  background: linear-gradient(135deg, #1b2251 0%, #151b40 46%, #121736 100%); margin-bottom: 12px;}}
.desk-art {{position: absolute; right: 0; top: 0; width: 64%; height: 100%; display: block;
  -webkit-mask-image: linear-gradient(90deg, transparent 0%, #000 34%); mask-image: linear-gradient(90deg, transparent 0%, #000 34%);}}
.desk-copy {{position: relative; padding: 34px 36px 26px; max-width: 640px;}}
.desk-copy h1 {{font-family: var(--display) !important; font-stretch: 118%; font-weight: 800; font-size: 3.05rem; line-height: 1.0;
  letter-spacing: -0.025em; color: #ffffff; margin: 0 0 14px; padding: 0;}}
.stApp .desk-copy p {{color: #cfd6ee; font-size: 1.06rem; line-height: 1.5; margin: 0; max-width: 54ch;}}
.spec {{position: relative; display: grid; grid-template-columns: repeat(auto-fit, minmax(170px, 1fr));
  border-top: 1px solid var(--line); background: rgba(10,14,34,.55); backdrop-filter: blur(3px);}}
.spec div {{padding: 14px 16px 15px 22px; border-right: 1px solid var(--line);}}
.spec div:first-child {{padding-left: 36px;}}
.spec div:last-child {{border-right: 0;}}
.spec span {{display: block; font-size: .8rem; color: var(--muted); margin-bottom: 2px;}}
.spec b {{font-family: var(--display); font-size: 1.04rem; font-weight: 650; color: #ffffff; font-variant-numeric: tabular-nums; white-space: nowrap;}}
.spec b.wait {{color: var(--glow);}}
.spec b.wait::before {{content: ""; display: inline-block; width: 8px; height: 8px; border-radius: 50%; background: var(--glow);
  margin-right: 8px; vertical-align: 2px; box-shadow: 0 0 0 4px rgba(255,211,107,.18);}}
.stApp p.team {{color: var(--muted); font-size: .86rem; margin: 2px 2px 14px;}}
.fan-path {{stroke-dasharray: 2600; stroke-dashoffset: 2600; animation: draw 2.2s cubic-bezier(.3,.7,.2,1) forwards;}}
.fan-path.late {{animation-delay: .35s;}}
.fan-band {{opacity: 0; animation: rise 1.4s ease-out .2s forwards;}}
@keyframes draw {{to {{stroke-dashoffset: 0;}}}}
@keyframes rise {{to {{opacity: 1;}}}}
@media (prefers-reduced-motion: reduce) {{.fan-path, .fan-band {{animation: none; stroke-dashoffset: 0; opacity: 1;}}}}

/* ---------- tabs ---------- */
div[data-testid="stTabs"] div[role="tablist"] {{gap: 4px; background: var(--panel); border: 1px solid var(--line) !important; border-radius: 13px;
  padding: 5px; width: fit-content; max-width: 100%; box-shadow: none !important;}}
div[data-testid="stTabs"] div[role="tablist"]::before, div[data-testid="stTabs"] div[role="tablist"]::after {{display: none !important;}}
div[data-testid="stTab"] {{height: auto; padding: 8px 13px; border-radius: 9px; color: var(--muted); border: 0 !important; box-shadow: none !important; background: transparent;}}
div[data-testid="stTab"]::before, div[data-testid="stTab"]::after {{display: none !important;}}
div[data-testid="stTab"] p {{font-size: .93rem; font-weight: 500;}}
div[data-testid="stTab"]:hover {{color: var(--text); background: rgba(255,255,255,.05);}}
div[data-testid="stTab"][aria-selected="true"] {{background: var(--raised); color: #ffffff;}}
div[data-testid="stTab"][aria-selected="true"] p {{color: #ffffff;}}
div[data-testid="stTabPanel"] {{padding-top: 20px;}}

/* ---------- number tiles ---------- */
div[data-testid="stMetric"] {{background: var(--panel); border: 1px solid var(--line); border-radius: 14px; padding: 15px 18px 13px;}}
div[data-testid="stMetricLabel"] p {{color: var(--muted); font-size: .86rem;}}
div[data-testid="stMetricValue"], div[data-testid="stMetricValue"] * {{font-family: var(--display) !important; font-weight: 650; font-size: 2.0rem;
  font-variant-numeric: tabular-nums; letter-spacing: -0.015em; color: #ffffff;}}

/* ---------- cards around charts ---------- */
div[class*="st-key-card"] {{background: var(--panel); border: 1px solid var(--line) !important; border-radius: 16px; padding: 18px 20px 12px;}}
.stApp p.card-title {{font-family: var(--display) !important; font-weight: 650; font-size: 1.14rem; color: #ffffff; margin: 0 0 3px;}}
.stApp p.card-sub {{color: var(--muted); font-size: .9rem; margin: 0 0 4px; max-width: 82ch; line-height: 1.45;}}
.stApp p.lead {{font-size: 1.06rem; line-height: 1.55; color: #d9def0; max-width: 88ch; margin: 2px 0 10px;}}

/* ---------- the verdict line ---------- */
.verdict {{display: flex; align-items: stretch; gap: 0; background: var(--panel); border: 1px solid var(--line); border-radius: 16px; overflow: hidden; margin: 0 0 16px;}}
.verdict i {{display: block; width: 8px; flex: none;}}
.verdict div {{padding: 18px 22px;}}
.verdict b {{display: block; font-family: var(--display); font-stretch: 108%; font-weight: 750; font-size: 1.62rem; line-height: 1.15; color: #ffffff; letter-spacing: -0.015em;}}
.verdict span {{display: block; color: var(--muted); font-size: 1rem; margin-top: 5px;}}

/* ---------- tables ---------- */
.tbl {{width: 100%; border-collapse: collapse; font-variant-numeric: tabular-nums; font-size: .95rem;}}
.tbl th {{text-align: right; font-weight: 500; color: var(--muted); font-size: .84rem; padding: 9px 12px; border-bottom: 1px solid var(--line); white-space: nowrap;}}
.tbl td {{text-align: right; padding: 10px 12px; border-bottom: 1px solid rgba(255,255,255,.06); color: var(--text); white-space: nowrap;}}
.tbl th:first-child, .tbl td:first-child {{text-align: left; color: var(--text);}}
.tbl tr:last-child td {{border-bottom: 0;}}
.tbl td.em {{font-weight: 600; color: #ffffff;}}
.tbl tr.pick td {{background: rgba(255,255,255,.06); color: #ffffff; font-weight: 600;}}
.tbl tr.pick td:first-child {{box-shadow: inset 3px 0 0 var(--warm);}}
.dot {{display: inline-block; width: 10px; height: 10px; border-radius: 3px; margin-right: 9px; vertical-align: 0;}}
.tbl-wrap {{overflow-x: auto;}}

/* ---------- sidebar ---------- */
section[data-testid="stSidebar"] {{border-right: 1px solid var(--line);}}
section[data-testid="stSidebar"] h2 {{font-size: 1.02rem; font-weight: 700; margin-top: .4rem; color: #ffffff;}}
div[data-testid="stCaptionContainer"] p {{color: var(--muted);}}
div[data-testid="stExpander"] details {{border-color: var(--line); border-radius: 12px; background: var(--panel);}}
div[data-testid="stAlert"] {{border-radius: 12px;}}
</style>"""


def _t(text) -> str:
    """Escape text for HTML. Dollar signs become an entity so Streamlit never reads $...$ as math."""
    return escape(str(text)).replace("$", "&#36;")


def _points(xs, ys) -> str:
    return " ".join(f"{x:.1f},{y:.1f}" for x, y in zip(xs, ys))


def header_art(days, p5, p25, p50, p75, p95, samples, futures_price: float, lead_days: int) -> str:
    """An SVG drawing of the simulated price fan, used as the header's background art.

    days: day numbers. p5..p95: the simulated price percentiles for each day. samples: a few
    single paths (lists of prices, one per day). The numbers come from simulate.py.
    """
    width, height, pad = 1200.0, 300.0, 26.0
    low = min(min(p5), futures_price, *(min(s) for s in samples))
    high = max(max(p95), futures_price, *(max(s) for s in samples))
    span = max(high - low, 1e-9)
    last = max(days[-1], 1)
    xs = [d / last * width for d in days]

    def y(price):
        return height - pad - (price - low) / span * (height - 2 * pad)

    def band(lower, upper):
        return _points(xs + xs[::-1], [y(v) for v in upper] + [y(v) for v in lower[::-1]])

    month_x = lead_days / last * width
    lines = "".join(
        f'<polyline class="fan-path late" points="{_points(xs, [y(v) for v in path])}" fill="none" stroke="#ffffff" stroke-opacity="0.26" stroke-width="1.2"/>'
        for path in samples
    )
    return f"""<svg class="desk-art" viewBox="0 0 {width:.0f} {height:.0f}" preserveAspectRatio="none" aria-hidden="true">
<defs>
  <linearGradient id="heat" x1="0" y1="0" x2="1" y2="0"><stop offset="0" stop-color="{HOT}"/><stop offset="0.55" stop-color="{WARM}"/><stop offset="1" stop-color="{GLOW}"/></linearGradient>
  <linearGradient id="heatfill" x1="0" y1="0" x2="1" y2="0"><stop offset="0" stop-color="{HOT}" stop-opacity="0.05"/><stop offset="1" stop-color="{WARM}" stop-opacity="0.34"/></linearGradient>
</defs>
<rect x="{month_x:.1f}" y="0" width="{width - month_x:.1f}" height="{height:.0f}" fill="#ffffff" fill-opacity="0.035"/>
<line x1="{month_x:.1f}" y1="0" x2="{month_x:.1f}" y2="{height:.0f}" stroke="#ffffff" stroke-opacity="0.16" stroke-width="1"/>
<polygon class="fan-band" points="{band(p5, p95)}" fill="url(#heatfill)"/>
<polygon class="fan-band" points="{band(p25, p75)}" fill="url(#heatfill)"/>
{lines}
<line x1="0" y1="{y(futures_price):.1f}" x2="{width:.0f}" y2="{y(futures_price):.1f}" stroke="#ffffff" stroke-opacity="0.5" stroke-width="1"/>
<polyline class="fan-path" points="{_points(xs, [y(v) for v in p50])}" fill="none" stroke="url(#heat)" stroke-width="3" stroke-linecap="round" stroke-linejoin="round"/>
</svg>"""


def header(art_svg: str, cells) -> str:
    """The page header: title, the question, the simulated fan as art, and the contract strip.

    cells: list of (label, value, css_class) for the strip under the title.
    """
    strip = "".join(
        f'<div><span>{_t(label)}</span><b class="{escape(css)}">{_t(value)}</b></div>' for label, value, css in cells
    )
    return f"""<div class="desk">
{art_svg}
<div class="desk-copy">
  <h1>Compute risk desk</h1>
  <p>A company needs GPUs next month. Pay by the hour, reserve capacity, lock the price with futures, or buy a price cap? Compute futures are not trading yet, so every futures and option price here is a scenario you choose, not a market price.</p>
</div>
<div class="spec">{strip}</div>
</div>"""


def verdict(headline: str, detail: str, color: str) -> str:
    """The one-line answer at the top of the Decide tab."""
    return f'<div class="verdict"><i style="background:{color}"></i><div><b>{_t(headline)}</b><span>{_t(detail)}</span></div></div>'


def card_title(title: str, subtitle: str = "") -> str:
    """A heading and one line of explanation for the top of a chart card."""
    sub = f'<p class="card-sub">{_t(subtitle)}</p>' if subtitle else ""
    return f'<p class="card-title">{_t(title)}</p>{sub}'


def lead(text: str) -> str:
    """The short paragraph at the top of a tab."""
    return f'<p class="lead">{_t(text)}</p>'


def table(columns, rows, colors=None, emphasize=None, pick=None) -> str:
    """A styled table. rows: lists of text cells. colors: optional {first-cell text: swatch color}.

    emphasize: optional column name whose cells are shown brighter. pick: optional first-cell
    text of the row to highlight.
    """
    colors = colors or {}
    head = "".join(f"<th>{_t(c)}</th>" for c in columns)
    body = ""
    for row in rows:
        cells = ""
        for i, cell in enumerate(row):
            text = _t(cell)
            if i == 0 and str(cell) in colors:
                text = f'<span class="dot" style="background:{colors[str(cell)]}"></span>{text}'
            css = ' class="em"' if emphasize is not None and columns[i] == emphasize else ""
            cells += f"<td{css}>{text}</td>"
        row_css = ' class="pick"' if pick is not None and str(row[0]) == str(pick) else ""
        body += f"<tr{row_css}>{cells}</tr>"
    return f'<div class="tbl-wrap"><table class="tbl"><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table></div>'
