from __future__ import annotations

import plotly.express as px
import streamlit as st

from resumematch.roles import CORE_SHARE
from resumematch.skills import CATEGORY_NAMES, SKILLS

import ui


def render() -> None:
    ui.page_head("Job Market", "What employers asked for in 785,741 job postings from 2023.")
    T = ui.theme()
    d = ui.demand().copy()
    d["Category"] = d["category"].map(CATEGORY_NAMES)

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
    roles = ui.roles()
    role = st.selectbox("Role", roles, index=roles.index("Data Analyst"))
    p = ui.profiles()
    p = p[(p["job_title_short"] == role) & (p["share"] >= CORE_SHARE)].copy()
    p["Skill"] = p["skill"].map(lambda k: SKILLS[k].name)
    p["Category"] = p["skill"].map(lambda k: CATEGORY_NAMES[SKILLS[k].category])
    fig = px.bar(p.sort_values("share"), x="share", y="Skill", orientation="h",
                 color_discrete_sequence=[T["violet"]],
                 labels={"share": f"Share of {role} postings", "Skill": ""})
    fig.update_xaxes(tickformat=".0%")
    st.plotly_chart(ui.style_fig(fig, max(300, 24 * len(p))), width="stretch",
                    config=ui.NO_BAR)
    st.caption(f"Core skills = asked for in at least {CORE_SHARE:.0%} of {role} postings "
               f"({int(p['role_postings'].iloc[0]):,} postings with a skill list).")

    ui.section("", "Skills linked to higher salaries",
               "Average yearly salary of postings that list the skill (only skills with 200+ "
               "salaried postings). A higher average does not mean the skill alone causes it.")
    s = d[d["salaried"] >= 200].sort_values("avg_salary", ascending=False).head(20)
    fig = px.bar(s.sort_values("avg_salary"), x="avg_salary", y="skill_name", orientation="h",
                 color="Category", labels={"avg_salary": "Average salary (USD / year)",
                                           "skill_name": ""})
    fig.update_xaxes(tickprefix="$", tickformat=",.0f")
    fig.update_yaxes(categoryorder="total ascending")
    st.plotly_chart(ui.legend_top(ui.style_fig(fig, 520)), width="stretch",
                    config=ui.NO_BAR)
    st.page_link(ui.PAGES["resume"], label="See how your resume compares",
                 icon=":material/arrow_forward:")
