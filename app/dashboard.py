"""ResumeMatch app: resume-to-job matching and skill-gap analysis.

    streamlit run app/dashboard.py
"""

from __future__ import annotations

import streamlit as st

import ui
from views import batch, home, job_match, market, results, resume

st.set_page_config(page_title="ResumeMatch · Resume to job matching",
                   page_icon=":material/work:", layout="wide",
                   initial_sidebar_state="collapsed")

ui.apply_theme()

pages = {
    "home": st.Page(home.render, title="Home", icon=":material/home:", url_path="home",
                    default=True),
    "resume": st.Page(resume.render, title="Check My Resume", icon=":material/description:",
                      url_path="resume"),
    "job": st.Page(job_match.render, title="Match a Job", icon=":material/compare_arrows:",
                   url_path="job"),
    "batch": st.Page(batch.render, title="Batch Report", icon=":material/groups:",
                     url_path="batch"),
    "market": st.Page(market.render, title="Job Market", icon=":material/insights:",
                      url_path="market"),
    "results": st.Page(results.render, title="Model Results", icon=":material/verified:",
                       url_path="results"),
}
ui.PAGES.update(pages)
nav = st.navigation(list(pages.values()), position="top")

left, right = st.columns([5, 1.2], vertical_alignment="center")
left.markdown('<div class="brand"><div class="logo">R</div><div><div class="name">Resume'
              '<span>Match</span></div><div class="tag">Find your best-fit job and what to '
              'learn next</div></div></div>', unsafe_allow_html=True)
right.markdown('<div class="cs" style="text-align:right;margin:0">Light or dark theme: '
               'use the <b>⋮</b> menu at the top right</div>', unsafe_allow_html=True)
st.write("")

if ui.ready():
    nav.run()
