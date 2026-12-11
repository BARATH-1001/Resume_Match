from __future__ import annotations

import plotly.graph_objects as go
import streamlit as st

from resumematch.matcher import LABELS
from resumematch.skills import SKILLS

import ui
from .resume import load_resume_input


def render() -> None:
    ui.page_head("Match a job", "Paste a job description and see how well a resume fits that "
                 "exact job.",
                 kicker="Resume vs. one job")
    ui.guide(["Choose the resume", "Paste the job description", "See the fit and the gaps"])

    ui.section(1, "The resume")
    have = st.session_state.get("resume_text")
    if have and st.toggle("Use the resume from 'Check My Resume'", value=True):
        resume = have
        st.caption(f"Using the resume you loaded earlier ({len(resume.split()):,} words).")
    else:
        resume = load_resume_input("jm")
    if not resume:
        st.info("Load a resume to continue.")
        return

    ui.section(2, "The job description")
    if st.button("Use a sample job description (Data Analyst)"):
        st.session_state["jd"] = (ui.EXAMPLES / "job_description_data_analyst.txt").read_text(
            encoding="utf-8")
    jd = st.text_area("Job description", height=220, key="jd",
                      placeholder="Paste the full job description here...")
    if not jd or len(jd) < 80:
        st.info("Paste a job description (at least a few lines) to see the fit.")
        return

    with st.spinner("Comparing the resume with the job..."):
        r = ui.fit_model().match(resume, jd)

    ui.section(3, "Result")
    T = ui.theme()
    color = {"Good Fit": T["mint"], "Potential Fit": T["amber"], "No Fit": T["bad"],
             "Unclear": T["sky"]}
    c = st.columns(3)
    ui.tile(c[0], "", r["label"], "Model's verdict" if r["confident"]
            else "Model is not sure - use the skill check", color[r["label"]])
    ui.tile(c[1], "", f'{r["score"]:.0f} / 100', "Fit score", color[r["label"]])
    n = len(r["job_skills"])
    ui.tile(c[2], "", f'{len(r["matched"])} of {n}' if n else "-",
            "Job's listed skills found in resume", T["violet"])
    st.write("")

    left, right = st.columns([1, 1.2])
    with left, st.container(border=True):
        ui.card_title("How sure is the model?", "Probability of each answer")
        fig = go.Figure(go.Bar(x=[r["proba"][k] * 100 for k in LABELS], y=LABELS,
                               orientation="h", marker_color=[color[k] for k in LABELS],
                               text=[f'{r["proba"][k]:.0%}' for k in LABELS],
                               textposition="outside", cliponaxis=False))
        fig.update_xaxes(range=[0, 110], title="Probability %")
        st.plotly_chart(ui.style_fig(fig, 220), width="stretch", config=ui.NO_BAR)
    with right, st.container(border=True):
        ui.card_title("Skills in this job description")
        if not n:
            st.write("We did not find any skills from our list in this job description, so "
                     "the verdict relies on the overall wording only.")
        else:
            st.markdown("**You have:** " + (", ".join(SKILLS[k].name for k in r["matched"])
                                            or "none"))
            st.markdown("**Missing:** " + (", ".join(SKILLS[k].name for k in r["missing"])
                                           or "none - great!"))

    o = ui.metrics()["fit_model"]["official_test_split"]
    ui.say("Fit score = 100 × (chance of Good Fit + half the chance of Potential Fit). The model "
           "learned from 6,241 resume-job pairs labelled by people, most of them non-tech jobs. "
           f"On new jobs it was right {o['accuracy']:.0%} of the time (3 answers; guessing the "
           f"most common answer gets {ui.metrics()['fit_model']['baselines']['majority_class_accuracy']:.0%}). "
           f"When it is confident ({o['confident_share']:.0%} of cases) it is right "
           f"{o['confident_accuracy']:.0%} of the time; otherwise it says <b>Unclear</b>. "
           "Use it together with the skill check on the right, not as a final decision.")
