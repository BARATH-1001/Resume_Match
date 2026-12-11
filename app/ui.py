"""Shared look & feel and data access for the ResumeMatch app (all pages import this)."""

from __future__ import annotations

import json
from pathlib import Path

import pandas as pd
import streamlit as st

from resumematch.india_models import RolePredictor, SalaryModelINR
from resumematch.matcher import FitModel

# --------------------------------------------------------------------------- palettes
# "Indigo & Saffron": deep indigo primary, warm saffron accent, emerald for good news.
# Keys: violet = primary, coral = accent, mint = positive, amber = caution, bad = negative.
THEMES = {
    False: {
        "name": "Indigo light",
        "streamlit": {"base": "light", "primaryColor": "#4338CA", "backgroundColor": "#F6F6FB",
                      "secondaryBackgroundColor": "#FFFFFF", "textColor": "#101828"},
        "bg": "#F6F6FB", "surface": "#FFFFFF", "surface2": "#F0F0FA", "ink": "#16163A",
        "muted": "#5F6283", "border": "#E3E3F1", "violet": "#4338CA", "coral": "#E8890C",
        "mint": "#059669", "amber": "#D97706", "sky": "#0891B2", "pink": "#8A96A8",
        "bad": "#D64545", "on_primary": "#FFFFFF",
        "hero": "linear-gradient(125deg,#1E1B4B 0%,#3730A3 55%,#6D28D9 100%)",
        "card_shadow": "0 1px 2px rgba(16,24,40,.05), 0 6px 18px -8px rgba(16,24,40,.12)",
        "plot_template": "plotly_white", "grid": "#ECECF6",
    },
    True: {
        "name": "Indigo night",
        "streamlit": {"base": "dark", "primaryColor": "#A5B4FC", "backgroundColor": "#0C0B1D",
                      "secondaryBackgroundColor": "#15142E", "textColor": "#ECECFA"},
        "bg": "#0C0B1D", "surface": "#15142E", "surface2": "#1C1B3A", "ink": "#ECECFA",
        "muted": "#A0A1C4", "border": "#2A2950", "violet": "#A5B4FC", "coral": "#FBBF24",
        "mint": "#34C98E", "amber": "#F2B24C", "sky": "#5FB3F0", "pink": "#9AA6B8",
        "bad": "#F87171", "on_primary": "#0C0B1D",
        "hero": "linear-gradient(125deg,#15142E 0%,#2E2A78 60%,#4C1D95 100%)",
        "card_shadow": "0 1px 2px rgba(0,0,0,.45), 0 8px 24px -12px rgba(0,0,0,.6)",
        "plot_template": "plotly_dark", "grid": "#24234A",
    },
}


def theme() -> dict:
    return THEMES[is_dark()]


def is_dark() -> bool:
    """The visitor's own theme (their device setting or their choice in the app menu)."""
    try:
        return st.context.theme.type == "dark"
    except AttributeError:
        return False


def apply_theme() -> None:
    """Inject the custom CSS for the visitor's theme. Streamlit's own widgets get their
    colours from .streamlit/config.toml ([theme.light] / [theme.dark]), per visitor."""
    st.markdown(_css(_both()), unsafe_allow_html=True)


def _both() -> dict:
    """CSS values that follow the visitor's theme instantly, with no rerun: Streamlit sets
    `color-scheme` on the app, and CSS `light-dark(a, b)` picks a or b from it."""
    L, D = THEMES[False], THEMES[True]
    out = {k: f"light-dark({L[k]}, {D[k]})" for k in L
           if isinstance(L[k], str) and L[k].startswith("#")}
    out["hero"] = ("linear-gradient(125deg, light-dark(#1E1B4B, #15142E) 0%, "
                   "light-dark(#3730A3, #2E2A78) 55%, light-dark(#6D28D9, #4C1D95) 100%)")
    out["card_shadow"] = ("0 1px 2px light-dark(rgba(16,24,40,.05), rgba(0,0,0,.45)), "
                          "0 6px 18px -8px light-dark(rgba(16,24,40,.12), rgba(0,0,0,.6))")
    return out


def _css(T: dict) -> str:
    return f"""
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&display=swap');
:root {{
  --bg:{T['bg']}; --surface:{T['surface']}; --surface2:{T['surface2']}; --ink:{T['ink']};
  --muted:{T['muted']}; --border:{T['border']}; --primary:{T['violet']}; --gold:{T['coral']};
  --good:{T['mint']}; --warn:{T['amber']}; --bad:{T['bad']}; --shadow:{T['card_shadow']};
}}
html, body, .stApp, button, input, textarea, select, p, label, li, h1, h2, h3, td, th {{
  font-family:'Inter', system-ui, sans-serif !important;}}
[data-testid="stIconMaterial"], .material-symbols-rounded {{
  font-family:'Material Symbols Rounded' !important;}}
.stApp {{background:{T['bg']};}}
[data-testid="stSidebar"], [data-testid="stSidebarCollapsedControl"] {{display:none;}}
.block-container {{padding-top:4.6rem; padding-bottom:3rem; max-width:1320px;}}
footer, [data-testid="stToolbarActions"],
[data-testid="stAppDeployButton"], [data-testid="stDecoration"] {{display:none !important;}}
[data-testid="stHeader"] {{background:{T['surface']} !important;
  border-bottom:1px solid var(--border);}}
[data-testid="stTopNav"] {{gap:2px;}}
[data-testid="stTopNavLink"] {{padding:6px 14px !important; border-radius:6px !important;}}
[data-testid="stTopNavLink"] p {{font-weight:500; font-size:.9rem;}}
[data-testid="stTopNavLink"]:hover {{background:var(--surface2) !important;}}
[data-testid="stTopNavLink"][aria-current="page"] {{background:var(--primary) !important;}}
[data-testid="stTopNavLink"][aria-current="page"] p,
[data-testid="stTopNavLink"][aria-current="page"] span {{color:{T['on_primary']} !important;}}
h1, h2, h3 {{color:var(--ink); letter-spacing:-.015em;}}

/* brand */
.brand {{display:flex; align-items:center; gap:12px;}}
.brand .logo {{width:38px; height:38px; border-radius:8px; display:grid; place-items:center;
  background:linear-gradient(135deg,#4338CA,#7C3AED); color:#FDE68A; font-weight:700;
  font-size:1.05rem; box-shadow:0 4px 12px -4px rgba(67,56,202,.5);}}
.brand .name {{font-weight:700; font-size:1.2rem; color:var(--ink); line-height:1;}}
.brand .name span {{color:var(--gold);}}
.brand .tag {{color:var(--muted); font-size:.76rem; margin-top:3px; letter-spacing:.02em;}}

/* hero */
.hero {{position:relative; overflow:hidden; background:{T['hero']}; border-radius:12px;
  padding:36px 40px 32px; color:white; margin-bottom:8px; border:1px solid rgba(255,255,255,.08);
  box-shadow:0 12px 32px -16px rgba(30,27,75,.55);}}
.hero:after {{content:""; position:absolute; inset:0; pointer-events:none;
  background-image:linear-gradient(rgba(255,255,255,.04) 1px, transparent 1px),
    linear-gradient(90deg, rgba(255,255,255,.04) 1px, transparent 1px);
  background-size:32px 32px; mask-image:linear-gradient(90deg, transparent 30%, black);}}
.hero .eyebrow {{display:inline-block; font-size:.72rem; font-weight:600; letter-spacing:.14em;
  text-transform:uppercase; color:#FDE68A; border-left:2px solid #FDE68A; padding-left:10px;}}
.hero h1 {{color:white; font-size:2.3rem; font-weight:700; margin:12px 0 8px; line-height:1.15;
  padding:0; max-width:760px;}}
.hero p {{color:rgba(230,235,242,.82); font-size:1.02rem; max-width:660px; margin:0;}}
.page-head {{margin:2px 0 16px; padding-bottom:14px; border-bottom:1px solid var(--border);}}
.page-head h2 {{font-size:1.65rem; font-weight:700; margin:0; padding:0;}}
.page-head p {{color:var(--muted); margin:4px 0 0; font-size:.95rem;}}
.pill {{display:inline-flex; align-items:center; gap:6px; padding:3px 10px; border-radius:4px;
  white-space:nowrap; flex-shrink:0;
  font-size:.74rem; font-weight:600; letter-spacing:.01em;}}

/* KPI tiles */
.tile {{background:var(--surface); border:1px solid var(--border); border-radius:12px;
  padding:16px 18px; box-shadow:var(--shadow); height:100%;
  transition:transform .15s ease, box-shadow .15s ease;}}
.tile:hover {{transform:translateY(-2px);}}
.tile .l {{font-size:.84rem; color:var(--muted); font-weight:500; margin-top:4px;}}
.tile .v {{font-size:1.65rem; font-weight:700; color:var(--ink); line-height:1.15;}}

/* cards (bordered containers) */
[data-testid="stVerticalBlockBorderWrapper"] {{background:var(--surface);
  border-radius:10px !important; border:1px solid var(--border) !important;
  box-shadow:var(--shadow);}}
.ct {{font-size:1rem; font-weight:600; color:var(--ink); margin:2px 0 2px;}}
.cs {{color:var(--muted); font-size:.84rem; margin-bottom:10px;}}

/* steps */
.step {{background:var(--surface); border:1px solid var(--border); border-radius:10px;
  padding:18px; height:100%; box-shadow:var(--shadow);}}
.step .n {{width:30px; height:30px; border-radius:6px; display:grid; place-items:center;
  color:white; font-weight:700; font-size:.85rem; margin-bottom:12px;}}
.step b {{color:var(--ink); font-size:.98rem; font-weight:600;}}
.step div.t {{color:var(--muted); font-size:.86rem; margin-top:6px;}}

/* recommendation cards */
.quest {{background:var(--surface2); border:1px solid var(--border); border-radius:8px;
  border-left:3px solid var(--gold); padding:14px 16px; margin-bottom:6px;}}
.quest .row {{display:flex; justify-content:space-between; align-items:center; gap:8px;}}
.quest b {{color:var(--ink); font-size:.95rem; font-weight:600;}}
.quest .meta {{color:var(--muted); font-size:.8rem; margin-top:6px;}}
.bar {{height:6px; background:var(--border); border-radius:3px; margin-top:10px;
  overflow:hidden;}}
.bar > i {{display:block; height:100%; border-radius:3px;}}
.chips span {{display:inline-block; margin:8px 6px 0 0; padding:2px 8px; border-radius:4px;
  font-size:.75rem; font-weight:500; background:var(--surface); border:1px solid var(--border);
  color:var(--ink); font-variant-numeric:tabular-nums;}}

/* profile */
.profile {{display:flex; gap:14px; align-items:center;}}
.avatar {{width:52px; height:52px; border-radius:8px; display:grid; place-items:center;
  font-weight:700; font-size:1.05rem; color:#FDE68A;
  background:linear-gradient(135deg,#4338CA,#7C3AED);}}
.profile .who {{font-size:1.2rem; font-weight:700; color:var(--ink);}}
.profile .sub {{color:var(--muted); font-size:.85rem;}}
.kv {{display:flex; justify-content:space-between; padding:9px 0;
  border-bottom:1px solid var(--border); font-size:.9rem;}}
.kv:last-child {{border-bottom:none;}}
.kv span:first-child {{color:var(--muted);}}
.kv span:last-child {{color:var(--ink); font-weight:600; font-variant-numeric:tabular-nums;}}
.dots {{display:flex; flex-wrap:wrap; gap:5px;}}
.dots i {{width:12px; height:12px; border-radius:2px; display:inline-block;}}
.badge-row span {{display:inline-block; margin:4px 6px 0 0; padding:4px 10px; border-radius:4px;
  font-size:.8rem; font-weight:500; background:var(--surface2); color:var(--ink);
  border:1px solid var(--border);}}

/* buttons */
.stButton > button, .stDownloadButton > button {{border-radius:6px !important;
  font-weight:600 !important;}}
.stButton > button[kind="primary"], .stDownloadButton > button[kind="primary"] {{
  background:var(--primary) !important; border:1px solid var(--primary) !important;
  color:{T['on_primary']} !important;}}
.stButton > button[kind="primary"]:hover, .stDownloadButton > button[kind="primary"]:hover {{
  filter:brightness(1.12);}}
.stButton > button[kind="secondary"], .stDownloadButton > button[kind="secondary"] {{
  background:var(--surface) !important; border:1px solid var(--border) !important;
  color:var(--ink) !important;}}
.stTabs [data-baseweb="tab"] p {{font-weight:600;}}

/* "how to use this page" strip */
.guide {{display:flex; gap:10px; flex-wrap:wrap; margin:0 0 18px;}}
.guide .g {{flex:1 1 200px; display:flex; gap:10px; align-items:center; padding:10px 14px;
  background:var(--surface); border:1px solid var(--border); border-radius:8px;
  font-size:.88rem; color:var(--ink);}}
.guide .g span {{flex:0 0 24px; height:24px; border-radius:50%; display:grid;
  place-items:center; background:var(--primary); color:{T['on_primary']}; font-weight:700;
  font-size:.78rem;}}
/* numbered section headings */
.sec {{display:flex; align-items:baseline; gap:10px; margin:22px 0 4px;}}
.sec .num {{color:var(--gold); font-weight:700; font-size:.8rem; letter-spacing:.08em;
  white-space:nowrap;}}
.sec h3 {{font-size:1.2rem; font-weight:700; margin:0; padding:0;}}
.sec-sub {{color:var(--muted); font-size:.9rem; margin:0 0 12px;}}
.say {{background:var(--surface); border:1px solid var(--border); border-left:3px solid
  var(--primary); border-radius:8px; padding:12px 16px; color:var(--ink); font-size:.95rem;
  margin:6px 0 4px;}}
.legend span {{display:inline-flex; align-items:center; gap:6px; margin-right:16px;
  font-size:.85rem; color:var(--muted);}}
.legend i {{width:10px; height:10px; border-radius:2px; display:inline-block;}}
.answer {{font-size:1.05rem; color:var(--ink); margin:4px 0 10px;}}
.answer b {{color:var(--primary);}}
.spec {{width:100%; border-collapse:collapse; background:var(--surface); border:1px solid
  var(--border); border-radius:8px; overflow:hidden; font-size:.88rem; margin-bottom:6px;}}
.spec th {{text-align:left; background:var(--surface2); color:var(--muted); font-weight:600;
  padding:9px 12px; border-bottom:1px solid var(--border);}}
.spec td {{padding:9px 12px; border-bottom:1px solid var(--border); color:var(--ink);
  vertical-align:top;}}
.spec tr:last-child td {{border-bottom:none;}}
</style>
"""


# --------------------------------------------------------------------------- small widgets
def alpha(hex_color: str, a: float) -> str:
    h = hex_color.lstrip("#")
    r, g, b = (int(h[i:i + 2], 16) for i in (0, 2, 4))
    return f"rgba({r},{g},{b},{a})"


def tile(col, icon: str, value: str, label: str, color: str) -> None:
    del icon  # kept for call compatibility; the professional theme shows no icons
    col.markdown(f'<div class="tile" style="border-top:3px solid {color};background:'
                 f'linear-gradient(180deg,{alpha(color, 0.08)} 0%,var(--surface) 55%)">'
                 f'<div class="v">{value}</div><div class="l">{label}</div></div>',
                 unsafe_allow_html=True)


def page_head(title: str, sub: str) -> None:
    st.markdown(f'<div class="page-head"><h2>{title}</h2><p>{sub}</p></div>',
                unsafe_allow_html=True)


def card_title(title: str, sub: str = "") -> None:
    st.markdown(f'<div class="ct">{title}</div>' + (f'<div class="cs">{sub}</div>' if sub else ""),
                unsafe_allow_html=True)


def pill(text: str, color: str) -> str:
    return f'<span class="pill" style="background:{color}22;color:{color}">{text}</span>'


def style_fig(fig, height: int = 320):
    # colours of text and grid come from Streamlit's chart theme, which follows the
    # visitor's light/dark choice
    fig.update_layout(height=height, margin={"l": 8, "r": 8, "t": 16, "b": 8},
                      font={"size": 12, "family": "Inter, sans-serif"},
                      paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
                      legend_title_text="", hoverlabel={"font_family": "Inter"})
    return fig


def legend_top(fig):
    fig.update_layout(legend={"orientation": "h", "y": 1.02, "yanchor": "bottom", "x": 0},
                      margin={"t": 44})
    return fig


NO_BAR = {"displayModeBar": False}


def guide(steps: list[str]) -> None:
    """A numbered 'how to use this page' strip."""
    html = "".join(f'<div class="g"><span>{i}</span><div>{t}</div></div>'
                   for i, t in enumerate(steps, 1))
    st.markdown(f'<div class="guide">{html}</div>', unsafe_allow_html=True)


def section(num: int | str, title: str, sub: str = "") -> None:
    st.markdown(f'<div class="sec"><span class="num">STEP {num}</span><h3>{title}</h3></div>'
                if num else f'<div class="sec"><h3>{title}</h3></div>', unsafe_allow_html=True)
    if sub:
        st.markdown(f'<div class="sec-sub">{sub}</div>', unsafe_allow_html=True)


def say(text: str) -> None:
    st.markdown(f'<div class="say">{text}</div>', unsafe_allow_html=True)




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
