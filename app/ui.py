"""Shared look & feel and data access for the ResumeMatch app (all pages import this).

Design: "Career Studio" in Ocean & Coral - soft ivory, deep navy, coral and teal, a serif display face for
headlines (Fraunces), a friendly sans for text (Plus Jakarta Sans) and a mono face for
numbers (JetBrains Mono). Navigation lives in a navy side panel.
"""

from __future__ import annotations

import json
from pathlib import Path

import pandas as pd
import plotly.express as px
import streamlit as st

from resumematch.india_models import RolePredictor, SalaryModelINR
from resumematch.matcher import FitModel

# --------------------------------------------------------------------------- palettes
# Keys (kept for all pages): violet = primary (coral), coral = accent (teal),
# mint = good, amber = caution, bad = gap / negative, sky = info, pink = neutral.
THEMES = {
    False: {
        "name": "Ocean & Coral (light)",
        "bg": "#F7F4EF", "surface": "#FFFFFF", "surface2": "#F1ECE4", "ink": "#0F1B2D",
        "muted": "#5B6577", "border": "#E5DED3", "violet": "#E04E2F", "coral": "#0E9F94",
        "mint": "#1F9D6B", "amber": "#E59A1C", "sky": "#2F6FB5", "pink": "#8A94A6",
        "bad": "#D6455D", "on_primary": "#FFFFFF", "side": "#0B2545", "side_ink": "#E8EEF7",
        "plot_template": "plotly_white", "grid": "#ECE6DC",
    },
    True: {
        "name": "Ocean & Coral (dark)",
        "bg": "#0B1220", "surface": "#121B2E", "surface2": "#18233A", "ink": "#EEF1F6",
        "muted": "#9AA6BD", "border": "#24314A", "violet": "#FF7A5C", "coral": "#2DD4BF",
        "mint": "#34D399", "amber": "#FBBF24", "sky": "#60A5FA", "pink": "#94A3B8",
        "bad": "#F87171", "on_primary": "#0B1220", "side": "#070D19", "side_ink": "#E3E8F2",
        "plot_template": "plotly_dark", "grid": "#1E2A40",
    },
}
COLORWAY = ["#E04E2F", "#0B2545", "#0E9F94", "#F2A541", "#7B61FF", "#3D8BD9", "#C2417A",
            "#8A94A6", "#1F9D6B", "#B07D48"]
px.defaults.color_discrete_sequence = COLORWAY


def theme() -> dict:
    return THEMES[is_dark()]


def is_dark() -> bool:
    """The visitor's own theme (their device setting or their choice in the app menu)."""
    try:
        return st.context.theme.type == "dark"
    except AttributeError:
        return False


def apply_theme() -> None:
    """Custom CSS. Values use CSS light-dark(), so they follow the visitor's theme at once;
    Streamlit's own widgets take their colours from .streamlit/config.toml."""
    L, D = THEMES[False], THEMES[True]
    vars_ = "".join(f"--{k}:light-dark({L[k]},{D[k]});" for k in L
                    if isinstance(L[k], str) and L[k].startswith("#"))
    st.markdown(f"<style>:root{{{vars_}}}</style>" + _CSS, unsafe_allow_html=True)


_CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Fraunces:opsz,wght@9..144,500;9..144,600;9..144,700&family=Plus+Jakarta+Sans:wght@400;500;600;700&family=JetBrains+Mono:wght@500;700&display=swap');
:root{--serif:'Fraunces',Georgia,serif; --sans:'Plus Jakarta Sans',system-ui,sans-serif;
  --mono:'JetBrains Mono',ui-monospace,monospace; --radius:14px;
  --shadow:0 1px 0 light-dark(rgba(29,28,23,.04),rgba(0,0,0,.3)),
           0 10px 30px -18px light-dark(rgba(29,28,23,.25),rgba(0,0,0,.7));}
html, body, .stApp, button, input, textarea, select, p, label, li, td, th, div {
  font-family:var(--sans);}
[data-testid="stIconMaterial"], .material-symbols-rounded {
  font-family:'Material Symbols Rounded' !important;}
.stApp {background:var(--bg);}
.block-container {padding-top:2.2rem; padding-bottom:4rem; max-width:1180px;}
footer, [data-testid="stToolbarActions"], [data-testid="stAppDeployButton"],
[data-testid="stDecoration"] {display:none !important;}
[data-testid="stHeader"] {background:transparent !important;}
h1, h2, h3, h4 {font-family:var(--serif) !important; color:var(--ink); letter-spacing:-.01em;}

/* ---------- side panel */
[data-testid="stSidebar"] {border-right:none;
  background:radial-gradient(120% 60% at 0% 0%, rgba(255,122,92,.22), transparent 60%),
             linear-gradient(180deg,#0B2545 0%,#0A1C36 100%) !important;}
[data-testid="stSidebar"] * {color:var(--side_ink);}
.side-head {font-family:var(--mono); font-size:.66rem; letter-spacing:.16em;
  text-transform:uppercase; opacity:.55; margin:16px 10px 4px;}
[data-testid="stSidebar"] [data-testid="stPageLink"] a {border-radius:10px; padding:8px 12px;
  margin:1px 0;}
[data-testid="stSidebar"] [data-testid="stPageLink"] a:hover {
  background:rgba(255,255,255,.07);}
[data-testid="stSidebar"] [data-testid="stPageLink"] a span {font-weight:500;
  font-size:.93rem;}
.side-brand {display:flex; gap:10px; align-items:center; margin:4px 4px 18px;}
.side-brand .mark {width:40px; height:40px; border-radius:12px; display:grid;
  place-items:center; background:linear-gradient(135deg,#FF7A5C,#E04E2F);
  color:#FFFFFF !important; box-shadow:0 6px 16px -6px rgba(224,78,47,.7);
  font-family:var(--serif); font-weight:700; font-size:1.3rem;}
.side-brand .nm {font-family:var(--serif); font-weight:700; font-size:1.3rem; line-height:1;}
.side-brand .tg {font-size:.72rem; opacity:.7; margin-top:4px;}
.side-note {margin:14px 8px 0; padding:12px 14px; border-radius:12px;
  background:rgba(255,255,255,.06); font-size:.8rem; line-height:1.45;}
.side-note b {color:#FF9A80 !important;}

/* ---------- hero (home) */
.kicker {font-family:var(--mono); font-size:.72rem; letter-spacing:.16em;
  text-transform:uppercase; color:var(--violet); font-weight:700;}
.display {font-family:var(--serif); font-size:2.9rem; line-height:1.05; font-weight:600;
  color:var(--ink); margin:12px 0 14px; letter-spacing:-.02em;}
.display em {font-style:italic; color:var(--violet);
  background:linear-gradient(transparent 62%, light-dark(#FFD6C9,#5A2A1E) 62%);
  padding:0 4px;}
.lede {color:var(--muted); font-size:1.06rem; line-height:1.55; max-width:520px;}
.facts {display:flex; gap:22px; margin-top:22px; flex-wrap:wrap;}
.facts div {border-left:2px solid var(--coral); padding-left:12px;}
.facts b {display:block; font-family:var(--mono); font-size:1.35rem; color:var(--ink);}
.facts span {font-size:.8rem; color:var(--muted);}

/* ---------- page heads and sections */
.page-head {margin:0 0 22px;}
.page-head h2 {font-size:2.2rem; font-weight:600; margin:6px 0 0; padding:0;}
.page-head p {color:var(--muted); margin:6px 0 0; font-size:1rem; max-width:720px;}
.sec {display:flex; align-items:center; gap:12px; margin:30px 0 6px;}
.sec .num {flex:0 0 30px; height:30px; border-radius:50%; display:grid; place-items:center;
  background:var(--violet); color:var(--on_primary); font-family:var(--mono);
  font-weight:700; font-size:.8rem;}
.sec h3 {font-size:1.45rem; font-weight:600; margin:0; padding:0;}
.sec-sub {color:var(--muted); font-size:.92rem; margin:0 0 14px;}

/* ---------- progress stepper */
.stepper {display:flex; gap:0; margin:6px 0 22px; background:var(--surface);
  border:1px solid var(--border); border-radius:999px; padding:5px; width:fit-content;}
.stepper div {padding:7px 16px; border-radius:999px; font-size:.84rem; color:var(--muted);
  font-weight:600; display:flex; gap:8px; align-items:center;}
.stepper div i {font-style:normal; font-family:var(--mono); font-size:.75rem;}
.stepper div.done {color:var(--violet);}
.stepper div.on {background:var(--violet); color:var(--on_primary);}

/* ---------- cards */
[data-testid="stVerticalBlockBorderWrapper"] {background:var(--surface);
  border-radius:var(--radius) !important; border:1px solid var(--border) !important;
  box-shadow:var(--shadow);}
.ct {font-family:var(--serif); font-size:1.15rem; font-weight:600; color:var(--ink);
  margin:2px 0 2px;}
.cs {color:var(--muted); font-size:.85rem; margin-bottom:10px;}
.tile {background:var(--surface); border:1px solid var(--border); border-radius:var(--radius);
  padding:16px 18px; box-shadow:var(--shadow); height:100%; position:relative;
  overflow:hidden;}
.tile:before {content:""; position:absolute; left:0; top:0; bottom:0; width:4px;
  background:var(--c);}
.tile .v {font-family:var(--mono); font-size:1.5rem; font-weight:700; color:var(--ink);
  line-height:1.2; word-break:break-word;}
.tile .l {font-size:.82rem; color:var(--muted); font-weight:500; margin-top:6px;}

/* score card: ring + text */
.score {display:flex; gap:18px; align-items:center; flex-wrap:wrap;}
.ring {flex:0 0 auto;}
.score > div:last-child {flex:1 1 150px;}
.score .big {font-family:var(--serif); font-size:1.5rem; font-weight:600; color:var(--ink);
  line-height:1.15;}
.score .small {color:var(--muted); font-size:.88rem; margin-top:6px;}
.ring text {font-family:var(--mono);}

/* salary band */
.band {margin:8px 0 4px;}
.band .track {position:relative; height:14px; border-radius:999px; background:var(--surface2);
  border:1px solid var(--border);}
.band .fill {position:absolute; top:-1px; bottom:-1px; border-radius:999px;
  background:linear-gradient(90deg, var(--coral), var(--violet));}
.band .mid {position:absolute; top:-7px; width:4px; height:26px; border-radius:2px;
  background:var(--ink); transform:translateX(-2px);}
.band .lab {display:flex; justify-content:space-between; margin-top:12px;
  font-family:var(--mono); font-size:.8rem; color:var(--muted);}
.band .lab b {color:var(--ink); font-size:1rem;}
.money {font-family:var(--serif); font-size:2.3rem; font-weight:600; color:var(--ink);
  line-height:1;}
.money.word {font-size:1.45rem; line-height:1.15; hyphens:auto; overflow-wrap:break-word;}
.money small {font-family:var(--sans); font-size:.9rem; color:var(--muted); font-weight:500;}

/* role cards */
.roles {display:grid; grid-template-columns:repeat(auto-fill,minmax(200px,1fr)); gap:10px;}
.role {background:var(--surface); border:1px solid var(--border); border-radius:12px;
  padding:12px 14px; display:flex; gap:12px; align-items:center;}
.role.on {border:2px solid var(--violet); background:light-dark(#FFF3EE,#2A1B1E);}
.role b {font-size:.88rem; color:var(--ink); display:block; line-height:1.25;}
.role span {font-size:.75rem; color:var(--muted);}

/* skill chips */
.chips {display:flex; flex-wrap:wrap; gap:7px;}
.chip {display:inline-flex; gap:6px; align-items:center; padding:5px 11px;
  border-radius:999px; font-size:.82rem; font-weight:600;}
.chip.have {background:light-dark(#DDF3F0,#0F2E2D); color:light-dark(#0B7A71,#5EE6D3);}
.chip.miss {border:1.5px dashed var(--bad); color:var(--bad); background:transparent;}
.chip.other {background:var(--surface2); color:var(--muted); font-weight:500;}
.chip i {font-style:normal; font-family:var(--mono); font-size:.72rem; opacity:.85;}

/* learning path */
.path {counter-reset:p; margin:0; padding:0; list-style:none;}
.path li {position:relative; padding:10px 0 12px 44px; border-bottom:1px solid var(--border);}
.path li:last-child {border-bottom:none;}
.path li:before {counter-increment:p; content:counter(p); position:absolute; left:0; top:9px;
  width:30px; height:30px; border-radius:50%; display:grid; place-items:center;
  background:var(--surface2); color:var(--violet); font-family:var(--mono); font-weight:700;
  font-size:.8rem; border:1px solid var(--border);}
.path b {color:var(--ink); font-size:.96rem;}
.path .m {color:var(--muted); font-size:.82rem; margin-top:3px;}
.path .g {float:right; font-family:var(--mono); font-size:.82rem; color:var(--violet);
  font-weight:700;}
.path .meter {height:5px; border-radius:3px; background:var(--surface2); margin-top:8px;
  overflow:hidden;}
.path .meter i {display:block; height:100%; border-radius:3px;
  background:linear-gradient(90deg, var(--coral), var(--violet));}

/* how-it-works cards */
.how {display:grid; grid-template-columns:repeat(3,1fr); gap:14px; margin-top:8px;}
.how div {background:var(--surface); border:1px solid var(--border); border-radius:var(--radius);
  padding:18px;}
.how i {font-style:normal; font-family:var(--mono); color:var(--coral); font-weight:700;
  font-size:.78rem; letter-spacing:.1em;}
.how b {display:block; font-family:var(--serif); font-size:1.1rem; color:var(--ink);
  margin:6px 0 4px;}
.how span {color:var(--muted); font-size:.87rem;}
@media (max-width:760px){ .how {grid-template-columns:1fr;} .display {font-size:2.1rem;} }

/* misc */
.pill {display:inline-flex; align-items:center; gap:6px; padding:3px 10px; border-radius:999px;
  white-space:nowrap; font-size:.74rem; font-weight:700;}
.say {background:light-dark(#EAF6F5,#0E2328); border:1px solid light-dark(#BFE5E1,#1C4247);
  border-radius:12px; padding:12px 16px; color:var(--ink); font-size:.92rem; margin:10px 0 4px;}
.badge-row span {display:inline-block; margin:4px 6px 0 0; padding:4px 11px;
  border-radius:999px; font-size:.8rem; font-weight:600;
  background:light-dark(#DDF3F0,#0F2E2D); color:light-dark(#0B7A71,#5EE6D3);}
.spec {width:100%; border-collapse:collapse; background:var(--surface);
  border:1px solid var(--border); border-radius:12px; overflow:hidden; font-size:.88rem;
  margin-bottom:6px;}
.spec th {text-align:left; background:var(--surface2); color:var(--muted); font-weight:600;
  padding:10px 12px; border-bottom:1px solid var(--border);}
.spec td {padding:10px 12px; border-bottom:1px solid var(--border); color:var(--ink);
  vertical-align:top;}
.spec tr:last-child td {border-bottom:none;}
.guide {display:none;}

/* buttons and inputs */
.stButton > button, .stDownloadButton > button {border-radius:999px !important;
  font-weight:700 !important; padding:.5rem 1.2rem !important;}
.stButton > button[kind="primary"], .stDownloadButton > button[kind="primary"] {
  background:var(--violet) !important; border:1px solid var(--violet) !important;
  color:var(--on_primary) !important;}
.stButton > button[kind="primary"]:hover, .stDownloadButton > button[kind="primary"]:hover {
  filter:brightness(1.1);}
[data-testid="stFileUploaderDropzone"] {border:2px dashed var(--violet) !important;
  background:light-dark(#FFF7F3,#1A1625) !important; border-radius:14px !important;
  padding:22px !important;}
.stTabs [data-baseweb="tab-list"] {gap:4px; border-bottom:1px solid var(--border);}
.stTabs [data-baseweb="tab"] {padding:10px 16px;}
.stTabs [data-baseweb="tab"] p {font-weight:700; font-size:.92rem;}
[data-testid="stMultiSelectTagsContainer"] > span > span {border-radius:999px !important;
  background:light-dark(#FFE9E2,#3A201D) !important;
  border:1px solid light-dark(#FBC9B9,#5C2E26) !important;}
[data-testid="stMultiSelectTagsContainer"] > span > span * {
  color:light-dark(#B8371C,#FFB4A1) !important; fill:light-dark(#B8371C,#FFB4A1) !important;
  font-weight:600;}
</style>
"""


# --------------------------------------------------------------------------- small widgets
def mark_current(href: str) -> None:
    """Highlight the open page in the side menu (page links carry no 'current' flag)."""
    sel = f'[data-testid="stSidebar"] a[data-testid="stPageLink-NavLink"][href="{href}"]'
    st.markdown(f"<style>{sel}{{background:linear-gradient(135deg,#FF7A5C,#E04E2F) "
                f"!important; box-shadow:0 6px 16px -8px rgba(224,78,47,.8);}}"
                f"{sel} *{{color:#FFFFFF !important; font-weight:700 !important;}}</style>",
                unsafe_allow_html=True)


def alpha(hex_color: str, a: float) -> str:
    h = hex_color.lstrip("#")
    r, g, b = (int(h[i:i + 2], 16) for i in (0, 2, 4))
    return f"rgba({r},{g},{b},{a})"


def tile(col, icon: str, value: str, label: str, color: str) -> None:
    del icon
    col.markdown(f'<div class="tile" style="--c:{color}"><div class="v">{value}</div>'
                 f'<div class="l">{label}</div></div>', unsafe_allow_html=True)


def page_head(title: str, sub: str, kicker: str = "") -> None:
    k = f'<div class="kicker">{kicker}</div>' if kicker else ""
    st.markdown(f'<div class="page-head">{k}<h2>{title}</h2><p>{sub}</p></div>',
                unsafe_allow_html=True)


def card_title(title: str, sub: str = "") -> None:
    st.markdown(f'<div class="ct">{title}</div>' + (f'<div class="cs">{sub}</div>' if sub else ""),
                unsafe_allow_html=True)


def pill(text: str, color: str) -> str:
    return f'<span class="pill" style="background:{color}22;color:{color}">{text}</span>'


def style_fig(fig, height: int = 320):
    fig.update_layout(height=height, margin={"l": 8, "r": 8, "t": 16, "b": 8},
                      font={"size": 12, "family": "Plus Jakarta Sans, sans-serif"},
                      paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
                      colorway=COLORWAY, legend_title_text="",
                      hoverlabel={"font_family": "Plus Jakarta Sans"})
    fig.update_traces(selector={"type": "bar"}, marker_line_width=0)
    return fig


def legend_top(fig):
    fig.update_layout(legend={"orientation": "h", "y": 1.02, "yanchor": "bottom", "x": 0},
                      margin={"t": 44})
    return fig


NO_BAR = {"displayModeBar": False}


def guide(steps: list[str]) -> None:
    """Kept for compatibility; the stepper replaces the old 'how to use' strip."""
    del steps


def stepper(steps: list[str], current: int) -> None:
    """Pill-shaped progress bar; `current` is 1-based."""
    html = "".join(
        f'<div class="{"on" if i == current else "done" if i < current else ""}">'
        f'<i>{"✓" if i < current else f"{i:02d}"}</i>{s}</div>'
        for i, s in enumerate(steps, 1))
    st.markdown(f'<div class="stepper">{html}</div>', unsafe_allow_html=True)


def section(num: int | str, title: str, sub: str = "") -> None:
    st.markdown(f'<div class="sec"><span class="num">{num}</span><h3>{title}</h3></div>'
                if num else f'<div class="sec"><h3>{title}</h3></div>', unsafe_allow_html=True)
    if sub:
        st.markdown(f'<div class="sec-sub">{sub}</div>', unsafe_allow_html=True)


def say(text: str) -> None:
    st.markdown(f'<div class="say">{text}</div>', unsafe_allow_html=True)


def ring(pct: float, color: str, size: int = 112, label: str = "match") -> str:
    """Circular gauge as inline SVG."""
    r = size / 2 - 9
    c = 2 * 3.14159 * r
    off = c * (1 - max(0.0, min(pct, 100)) / 100)
    h = size / 2
    return (f'<svg class="ring" width="{size}" height="{size}" viewBox="0 0 {size} {size}">'
            f'<circle cx="{h}" cy="{h}" r="{r}" fill="none" stroke="var(--surface2)" '
            f'stroke-width="9"/><circle cx="{h}" cy="{h}" r="{r}" fill="none" '
            f'stroke="{color}" stroke-width="9" stroke-linecap="round" '
            f'stroke-dasharray="{c:.1f}" stroke-dashoffset="{off:.1f}" '
            f'transform="rotate(-90 {h} {h})"/>'
            f'<text x="50%" y="{h + 2}" text-anchor="middle" font-size="{size * .22:.0f}" '
            f'font-weight="700" fill="var(--ink)">{pct:.0f}%</text>'
            f'<text x="50%" y="{h + size * .2:.0f}" text-anchor="middle" '
            f'font-size="{size * .095:.0f}" fill="var(--muted)">{label}</text></svg>')


def salary_band(lo: float, mid: float, hi: float, scale: float | None = None) -> str:
    top = scale or max(hi * 1.15, 1)
    p = lambda v: 100 * v / top  # noqa: E731
    return (f'<div class="band"><div class="track"><div class="fill" style="left:{p(lo):.1f}%;'
            f'width:{p(hi) - p(lo):.1f}%"></div><div class="mid" style="left:{p(mid):.1f}%">'
            f'</div></div><div class="lab"><span>Lower end<br><b>₹{lo:,.1f} L</b></span>'
            f'<span style="text-align:center">Typical<br><b>₹{mid:,.1f} L</b></span>'
            f'<span style="text-align:right">Upper end<br><b>₹{hi:,.1f} L</b></span></div>'
            f'</div>')


def level_color(pct: float) -> str:
    T = theme()
    return T["mint"] if pct >= 70 else T["amber"] if pct >= 45 else T["bad"]


def level_name(pct: float) -> str:
    return "Strong match" if pct >= 70 else "Partial match" if pct >= 45 else "Low match"


PAGES: dict = {}  # filled by dashboard.py so pages can link to each other


# --------------------------------------------------------------------------- data
ROOT = Path(__file__).resolve().parents[1]
MODELS = ROOT / "models"
REPORTS = ROOT / "reports"
EXAMPLES = ROOT / "examples"


@st.cache_resource(show_spinner="Loading the matching model...")
def fit_model() -> FitModel:
    return FitModel.load(MODELS / "fit_model.joblib")


@st.cache_resource(show_spinner="Loading the salary model...")
def salary_model() -> SalaryModelINR:
    return SalaryModelINR.load(MODELS / "india_salary_model.joblib")


@st.cache_resource(show_spinner="Loading the role model...")
def role_model() -> RolePredictor:
    return RolePredictor.load(MODELS / "india_role_model.joblib")


@st.cache_data
def profiles() -> pd.DataFrame:
    """Indian market: what each IT role asks for (Naukri postings)."""
    return pd.read_parquet(MODELS / "india_role_profiles.parquet")


@st.cache_data
def salary_by_role() -> pd.DataFrame:
    return pd.read_parquet(MODELS / "india_salary_by_role.parquet")


@st.cache_data
def demand() -> pd.DataFrame:
    return pd.read_parquet(MODELS / "india_skill_demand.parquet")


CITIES = ["Bengaluru", "Hyderabad", "Pune", "Chennai", "Mumbai", "Delhi NCR", "Gurugram",
          "Kolkata", "Ahmedabad", "Kochi", "Coimbatore", "Jaipur", "Remote", "Other"]


def rupees(v: float | None) -> str:
    """12.5 -> '₹12.5 LPA' (lakh rupees per year)."""
    return "-" if v is None else f"₹{v:,.1f} LPA"


def per_month(v: float | None) -> str:
    """Yearly LPA -> rough monthly take-home before tax, e.g. '≈ ₹1.04 lakh / month'."""
    if v is None:
        return ""
    m = v * 1e5 / 12
    return f"≈ ₹{m / 1e5:,.2f} lakh / month" if m >= 1e5 else f"≈ ₹{m:,.0f} / month"


@st.cache_data
def metrics() -> dict:
    return json.loads((REPORTS / "metrics.json").read_text(encoding="utf-8"))


def roles() -> list[str]:
    return sorted(profiles()["job_title_short"].unique())


def ready() -> bool:
    needed = [MODELS / f for f in ("fit_model.joblib", "india_salary_model.joblib",
                                   "india_role_model.joblib", "india_role_profiles.parquet",
                                   "india_skill_demand.parquet")]
    missing = [p.name for p in needed if not p.exists()]
    if missing:
        st.error("Model files missing: " + ", ".join(missing)
                 + ". Run `python scripts/train.py` first.")
        return False
    return True
