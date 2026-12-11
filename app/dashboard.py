"""ResumeMatch app: resume-to-job matching, skill gaps and INR salary for Indian IT jobs.

    streamlit run app/dashboard.py
"""

from __future__ import annotations

import streamlit as st

import ui
from views import batch, home, job_match, market, results

st.set_page_config(page_title="ResumeMatch · Career Studio", page_icon=":material/work:",
                   layout="wide", initial_sidebar_state="expanded")

ui.apply_theme()

pages = {
    "resume": st.Page(home.render, title="Check my resume", icon=":material/description:",
                      url_path="resume", default=True),
    "job": st.Page(job_match.render, title="Match a job", icon=":material/compare_arrows:",
                   url_path="job"),
    "market": st.Page(market.render, title="Indian job market", icon=":material/insights:",
                      url_path="market"),
    "batch": st.Page(batch.render, title="Batch report", icon=":material/groups:",
                     url_path="batch"),
    "results": st.Page(results.render, title="How accurate is it?",
                       icon=":material/verified:", url_path="results"),
}
pages["home"] = pages["resume"]
ui.PAGES.update(pages)

nav = st.navigation(list(dict.fromkeys(pages.values())), position="hidden")

with st.sidebar:
    st.markdown('<div class="side-brand"><div class="mark">R</div><div><div class="nm">'
                'ResumeMatch</div><div class="tg">Career Studio · India</div></div></div>',
                unsafe_allow_html=True)
    for head, keys in [("For you", ["resume", "job", "market"]), ("For colleges", ["batch"]),
                       ("About", ["results"])]:
        st.markdown(f'<div class="side-head">{head}</div>', unsafe_allow_html=True)
        for k in keys:
            st.page_link(pages[k], label=pages[k].title, icon=pages[k].icon)
    st.markdown('<div class="side-note"><b>Tip.</b> Start with <b>Check my resume</b>: upload '
                'a PDF or Word file and get your best roles, skills to learn and salary in '
                '₹ LPA in seconds.<br><br>Light / dark: ⋮ menu, top right.</div>',
                unsafe_allow_html=True)

ui.mark_current("" if nav is pages["resume"] else nav.url_path)

if ui.ready():
    nav.run()
