from __future__ import annotations

import streamlit as st

import ui


def render() -> None:
    m = ui.metrics()
    d = ui.demand()
    st.markdown(
        '<div class="hero"><span class="eyebrow">Resume to job matching</span>'
        '<h1>See which jobs your resume fits, and exactly what to learn next.</h1>'
        '<p>Upload a resume. ResumeMatch finds your skills, compares them with what '
        f'{m["data"]["jobs"]:,} real job postings ask for, and shows your match for each role, '
        'the skills you are missing and how they affect salary.</p></div>',
        unsafe_allow_html=True)
    st.write("")
    T = ui.theme()
    c = st.columns(4)
    ui.tile(c[0], "", f'{m["data"]["jobs"]:,}', "Real job postings (2023)", T["violet"])
    ui.tile(c[1], "", f'{len(d)}', "Skills tracked", T["sky"])
    ui.tile(c[2], "", f'{len(ui.roles())}', "Job roles compared", T["coral"])
    ui.tile(c[3], "", f'{m["skill_extraction"]["precision"]:.0%}',
            "Skill-finding precision (hand-checked)", T["mint"])

    ui.section("", "What you can do here")
    steps = [
        ("1", "Check my resume", "Upload a PDF or Word resume. Get your best-fit roles, "
         "match %, missing skills and a salary estimate. Download a PDF report.", "resume"),
        ("2", "Match a job", "Paste a job description. See how well your resume fits that "
         "exact job and which of its skills you lack.", "job"),
        ("3", "Batch report", "For colleges and trainers: upload many resumes and get a "
         "placement-readiness report for the whole batch.", "batch"),
        ("4", "Job market", "Explore what employers ask for: top skills per role, salaries "
         "and skills that pay more.", "market"),
    ]
    cols = st.columns(4)
    for col, (n, title, text, key) in zip(cols, steps, strict=True):
        with col:
            st.markdown(f'<div class="step"><div class="n" style="background:{T["violet"]}">'
                        f'{n}</div><b>{title}</b><div class="t">{text}</div></div>',
                        unsafe_allow_html=True)
            st.page_link(ui.PAGES[key], label=f"Open {title}", icon=":material/arrow_forward:")

    ui.section("", "Where the data comes from")
    st.markdown(
        '<table class="spec"><tr><th>Data</th><th>What it is</th><th>Used for</th></tr>'
        '<tr><td>lukebarousse/data_jobs (Apache-2.0)</td><td>785,741 job postings from 2023 '
        'with skills, country and salary</td><td>What each role asks for, salary model, '
        'SQL database, Power BI</td></tr>'
        '<tr><td>cnamuangtoun/resume-job-description-fit</td><td>8,000 resume + job pairs '
        'labelled Good / Potential / No Fit</td><td>Training and testing the job-fit model'
        '</td></tr>'
        '<tr><td>opensporks/resumes (CC0)</td><td>2,484 real resumes in 24 categories</td>'
        '<td>Checking skill finding by hand, batch demo</td></tr></table>',
        unsafe_allow_html=True)
