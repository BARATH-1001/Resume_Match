"""Printable PDF reports: one candidate, or a whole batch (placement readiness)."""

from __future__ import annotations

from datetime import date

import pandas as pd
from fpdf import FPDF

from .analyse import Analysis
from .skills import SKILLS, names

NAVY, GOLD, INK, MUTED = (11, 37, 69), (224, 78, 47), (15, 27, 45), (91, 101, 119)
LINE, PANEL = (229, 222, 211), (247, 244, 239)
GOOD, WARN, BAD = (14, 159, 148), (229, 154, 28), (214, 69, 93)


def match_rgb(pct: float):
    return GOOD if pct >= 70 else WARN if pct >= 45 else BAD


def match_level(pct: float) -> str:
    return "Strong match" if pct >= 70 else "Partial match" if pct >= 45 else "Low match"


def _t(text) -> str:
    """Core PDF fonts are Latin-1 only: replace characters they cannot draw."""
    s = str(text)
    for a, b in {"–": "-", "—": "-", "’": "'", "‘": "'", "“": '"', "”": '"', "·": "-",
                 "≥": ">=", "≤": "<=", "×": "x", "÷": "/", "…": "..."}.items():
        s = s.replace(a, b)
    return s.encode("latin-1", "replace").decode("latin-1")


class _PDF(FPDF):
    def __init__(self, institution: str = "", title: str = "Resume Report"):
        super().__init__(format="A4")
        self.institution = institution
        self.title_text = title
        self.set_auto_page_break(True, margin=22)
        self.set_margins(15, 15, 15)

    def header(self):
        self.set_fill_color(*NAVY)
        self.rect(0, 0, 210, 26, "F")
        self.set_xy(15, 7)
        self.set_font("Helvetica", "B", 16)
        self.set_text_color(*GOLD)
        self.cell(40, 8, "ResumeMatch")
        self.set_text_color(255, 255, 255)
        self.set_font("Helvetica", "", 11)
        self.cell(80, 8, self.title_text)
        self.set_font("Helvetica", "", 9)
        right = _t(self.institution or "") + ("  |  " if self.institution else "") + \
            date.today().strftime("%d %b %Y")
        self.set_xy(110, 7)
        self.cell(85, 8, right, align="R")
        self.set_y(34)

    def footer(self):
        self.set_y(-17)
        self.set_draw_color(*LINE)
        self.line(15, self.get_y(), 195, self.get_y())
        self.set_font("Helvetica", "", 7.5)
        self.set_text_color(*MUTED)
        self.multi_cell(150, 3.6, _t(
            "Match % = share of a role's in-demand skills (weighted by how often Indian job "
            "postings ask for them) that the resume shows. Salaries are model estimates in "
            "LPA (lakh rupees per year) from 2024-26 Indian IT postings that showed a salary."),
            new_x="RIGHT", new_y="TOP")
        self.cell(30, 3.6, f"Page {self.page_no()}", align="R")

    # ---------------------------------------------------------------- building blocks
    def heading(self, text, size=12, color=INK, space=2):
        self.ln(space)
        self.set_font("Helvetica", "B", size)
        self.set_text_color(*color)
        self.cell(0, 7, _t(text), new_x="LMARGIN", new_y="NEXT")

    def para(self, text, size=9.5, color=INK, h=5):
        self.set_font("Helvetica", "", size)
        self.set_text_color(*color)
        self.multi_cell(0, h, _t(text), new_x="LMARGIN", new_y="NEXT")

    def stat_boxes(self, items):
        """items: [(label, value, rgb)] drawn as equal boxes in one row."""
        w = (180 - 4 * (len(items) - 1)) / len(items)
        y = self.get_y()
        for i, (label, value, rgb) in enumerate(items):
            x = 15 + i * (w + 4)
            self.set_fill_color(*PANEL)
            self.set_draw_color(*LINE)
            self.rect(x, y, w, 20, "DF")
            self.set_fill_color(*rgb)
            self.rect(x, y, w, 1.2, "F")
            self.set_xy(x + 3, y + 3.5)
            self.set_font("Helvetica", "B", 14)
            self.set_text_color(*rgb if rgb != NAVY else INK)
            self.cell(w - 6, 7, _t(value))
            self.set_xy(x + 3, y + 11.5)
            self.set_font("Helvetica", "", 8)
            self.set_text_color(*MUTED)
            self.cell(w - 6, 5, _t(label))
        self.set_y(y + 24)

    def table(self, cols, widths, rows, colors=None, aligns=None):
        """Simple bordered table. `colors`: optional {column index: callable(value)->rgb}."""
        aligns = aligns or ["L"] * len(cols)
        self.set_font("Helvetica", "B", 8.5)
        self.set_fill_color(*PANEL)
        self.set_text_color(*MUTED)
        self.set_draw_color(*LINE)
        for c, w, a in zip(cols, widths, aligns, strict=True):
            self.cell(w, 7, _t(c), border="B", fill=True, align=a)
        self.ln()
        self.set_font("Helvetica", "", 8.5)
        for row in rows:
            if self.get_y() > 265:
                self.add_page()
            for i, (v, w, a) in enumerate(zip(row, widths, aligns, strict=True)):
                rgb = colors[i](v) if colors and i in colors else INK
                self.set_text_color(*rgb)
                self.set_font("Helvetica", "B" if colors and i in colors else "", 8.5)
                text = _t(v)
                while self.get_string_width(text) > w - 2 and len(text) > 4:
                    text = text[:-2]
                if text != _t(v):
                    text = text[:-1] + "."
                self.cell(w, 6.2, text, border="B", align=a)
            self.ln()


def lpa(v) -> str:
    """12.5 -> 'Rs 12.5 LPA' (fpdf's built-in font has no rupee sign)."""
    return "-" if v is None or pd.isna(v) else f"Rs {v:,.1f} LPA"


def signed_lpa(v, symbol: str = "Rs ") -> str:
    if v is None or pd.isna(v):
        return "-"
    return f"+{symbol}{v:,.2f} L" if v >= 0 else f"-{symbol}{-v:,.2f} L"


def salary_range(sal: dict | None, symbol: str = "Rs ") -> str:
    if not sal:
        return "-"
    return f"{symbol}{sal['low']:,.1f} - {sal['high']:,.1f} LPA"


def candidate_pdf(a: Analysis, name: str = "Candidate", institution: str = "") -> bytes:
    pdf = _PDF(institution, "Resume Report")
    pdf.add_page()
    pdf.set_font("Helvetica", "B", 18)
    pdf.set_text_color(*INK)
    pdf.cell(0, 9, _t(name), new_x="LMARGIN", new_y="NEXT")
    pct = a.match["match"]
    pdf.set_font("Helvetica", "", 9.5)
    pdf.set_text_color(*MUTED)
    pdf.cell(0, 6, _t(f"Target role: {a.role}  |  {match_level(pct)}  |  "
                      f"{a.exp_years:g} yrs experience  |  {a.city}"),
             new_x="LMARGIN", new_y="NEXT")
    pdf.ln(3)
    core = len(a.match["matched"]) + len(a.match["missing"])
    pdf.stat_boxes([("Match for " + a.role, f"{pct:.0f}%", match_rgb(pct)),
                    ("Skills found in resume", str(len(a.skills)), NAVY),
                    ("In-demand skills covered", f"{len(a.match['matched'])} of {core}", NAVY),
                    ("Est. salary (India)", lpa(a.salary_now), NAVY)])
    if a.salary:
        pdf.para(f"Likely salary range for {a.role} with {a.exp_years:g} years in {a.city}: "
                 f"{salary_range(a.salary)} (typical {lpa(a.salary_now)}). About 7 in 10 similar "
                 "postings fall inside a range like this.", size=8.5, color=MUTED)
    pdf.heading("Skills found in the resume")
    pdf.para(", ".join(names(a.skills)) or "No skills from our list were found.")
    pdf.heading("Skills to learn next")
    pdf.para("Ranked by how much they raise the match for this role.", size=8.5, color=MUTED)
    has_sal = "salary_gain" in a.gaps
    rows = [[r.skill_name, f"{r.pct_of_postings:.0f}%", f"+{r.match_gain:.1f} pts",
             signed_lpa(r.salary_gain) if has_sal else "-"] for r in a.gaps.itertuples()]
    pdf.table(["Skill", f"{a.role} postings asking for it", "Match gain", "Salary change"],
              [45, 60, 35, 40], rows, aligns=["L", "R", "R", "R"])
    pdf.heading("How this resume fits other roles")
    rows = [[r.role, f"{r.match:.0f}%", f"{r.skills_matched} of {r.core_skills}", r.top_missing]
            for r in a.ranking.itertuples()]
    pdf.table(["Role", "Match", "Skills covered", "Top missing skills"], [50, 18, 28, 84], rows,
              colors={1: lambda v: match_rgb(float(v.rstrip("%")))},
              aligns=["L", "R", "R", "L"])
    return bytes(pdf.output())


def batch_pdf(results: pd.DataFrame, role: str, institution: str = "") -> bytes:
    """results: one row per candidate with candidate_id, match, skills_found, top_missing."""
    pdf = _PDF(institution, "Placement Readiness")
    pdf.add_page()
    pdf.set_font("Helvetica", "B", 18)
    pdf.set_text_color(*INK)
    pdf.cell(0, 9, _t(f"Batch report - {role}"), new_x="LMARGIN", new_y="NEXT")
    n = len(results)
    strong = int((results["match"] >= 70).sum())
    partial = int(results["match"].between(45, 70, inclusive="left").sum())
    pdf.ln(2)
    pdf.stat_boxes([("Candidates", str(n), NAVY),
                    ("Average match", f"{results['match'].mean():.0f}%", NAVY),
                    ("Strong match (70%+)", str(strong), GOOD),
                    ("Partial (45-70%)", str(partial), WARN),
                    ("Low (below 45%)", str(n - strong - partial), BAD)])
    gaps = results["missing_list"].explode().dropna().value_counts().head(10)
    if len(gaps):
        pdf.heading("Most common skill gaps in this batch")
        pdf.table(["Skill", "Candidates missing it", "Share of batch"], [80, 50, 50],
                  [[SKILLS[k].name, str(v), f"{100 * v / n:.0f}%"] for k, v in gaps.items()],
                  aligns=["L", "R", "R"])
    pdf.heading("Candidates (best match first)")
    rows = [[r.candidate_id, f"{r.match:.0f}%", str(r.skills_found), r.top_missing]
            for r in results.sort_values("match", ascending=False).itertuples()]
    pdf.table(["Candidate", "Match", "Skills found", "Top missing skills"], [35, 18, 25, 102],
              rows, colors={1: lambda v: match_rgb(float(v.rstrip("%")))},
              aligns=["L", "R", "R", "L"])
    return bytes(pdf.output())
