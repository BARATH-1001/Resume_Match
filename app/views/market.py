from __future__ import annotations

import plotly.express as px
import streamlit as st

from resumematch.roles import CORE_SHARE
from resumematch.skills import CATEGORY_NAMES, SKILLS

import ui

BANDS = ["0-1", "1-3", "3-6", "6-10", "10+"]


def render() -> None:
    m = ui.metrics()["india_data"]
    ui.page_head("Indian IT job market", f"What Indian employers asked for in "
                 f"{m['postings']:,} IT job postings (Naukri, 2024) and what "
                 f"{m['salary_postings']:,} postings with a salary paid.",
                 kicker="Market insights")
    T = ui.theme()
    d = ui.demand().copy()
    d["Category"] = d["category"].map(CATEGORY_NAMES)

    ui.section("", "Salary by role and experience", "Median yearly salary in ₹ LPA (lakh "
               "rupees per year) of postings that showed a salary.")
    by = ui.salary_by_role()
    roles = ui.roles()
    pick = st.multiselect("Roles to compare", roles,
                          default=[r for r in ("Data Scientist", "Java Developer",
                                               "QA / Test Engineer", "DevOps Engineer")
                                   if r in roles])
    b = by[by["role"].isin(pick) & (by["postings"] >= 15)].copy()
    b["order"] = b["exp_band"].map({k: i for i, k in enumerate(BANDS)})
    b = b.sort_values(["role", "order"])
    if len(b):
        fig = px.line(b, x="exp_band", y="median_lpa", color="role", markers=True,
                      color_discrete_sequence=[T["violet"], T["sky"], T["coral"], T["amber"],
                                               "#7B61FF", T["pink"]],
                      category_orders={"exp_band": BANDS},
                      labels={"exp_band": "Years of experience", "median_lpa": "Median ₹ LPA",
                              "role": ""}, hover_data={"postings": True})
        fig.update_yaxes(tickprefix="₹", ticksuffix=" L")
        st.plotly_chart(ui.legend_top(ui.style_fig(fig, 380)), width="stretch",
                        config=ui.NO_BAR)
        st.caption("Points with fewer than 15 salaried postings are hidden.")

    ui.section("", "Skills asked for most")
    top = d.sort_values("postings", ascending=False).head(20)
    fig = px.bar(top.sort_values("postings"), x="pct_of_postings", y="skill_name",
                 orientation="h", color="Category",
                 labels={"pct_of_postings": "Share of postings", "skill_name": ""})
    fig.update_xaxes(tickformat=".0%")
    fig.update_yaxes(categoryorder="total ascending")
    st.plotly_chart(ui.legend_top(ui.style_fig(fig, 520)), width="stretch",
                    config=ui.NO_BAR)

    ui.section("", "What each role asks for")
    role = st.selectbox("Role", roles, index=roles.index("Data Analyst"))
    p = ui.profiles()
    p = p[(p["job_title_short"] == role) & (p["share"] >= CORE_SHARE)].copy()
    p["Skill"] = p["skill"].map(lambda k: SKILLS[k].name)
    fig = px.bar(p.sort_values("share"), x="share", y="Skill", orientation="h",
                 color_discrete_sequence=[T["violet"]],
                 labels={"share": f"Share of {role} postings", "Skill": ""})
    fig.update_xaxes(tickformat=".0%")
    st.plotly_chart(ui.style_fig(fig, max(300, 24 * len(p))), width="stretch",
                    config=ui.NO_BAR)
    if len(p):
        st.caption(f"Core skills = asked for in at least {CORE_SHARE:.0%} of {role} postings "
                   f"({int(p['role_postings'].iloc[0]):,} postings with a skill list).")

    ui.section("", "Skills linked to higher salaries",
               "Median yearly salary of postings that list the skill (only skills with 60+ "
               "salaried postings). A higher median does not mean the skill alone causes it - "
               "senior roles also list more advanced skills.")
    s = d[d["salaried"] >= 60].sort_values("median_lpa", ascending=False).head(20)
    fig = px.bar(s.sort_values("median_lpa"), x="median_lpa", y="skill_name", orientation="h",
                 color="Category", labels={"median_lpa": "Median salary (₹ LPA)",
                                           "skill_name": ""})
    fig.update_xaxes(tickprefix="₹", ticksuffix=" L")
    fig.update_yaxes(categoryorder="total ascending")
    st.plotly_chart(ui.legend_top(ui.style_fig(fig, 520)), width="stretch",
                    config=ui.NO_BAR)
    st.page_link(ui.PAGES["resume"], label="See how your resume compares",
                 icon=":material/arrow_forward:")
