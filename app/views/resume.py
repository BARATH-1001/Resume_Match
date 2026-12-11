from __future__ import annotations

import plotly.express as px
import streamlit as st

from resumematch.analyse import analyse
from resumematch.parse import ResumeReadError, guess_experience, read_resume
from resumematch.report import candidate_pdf, signed_lpa
from resumematch.skills import SKILLS, extract

import ui

SAMPLES = {"Data Analyst fresher (Priya)": "resume_data_analyst_fresher.txt",
           "Data Scientist, 2 years (Arjun)": "resume_data_scientist.txt",
           "Software Engineer, 3 years (Kavya)": "resume_software_engineer.txt"}


def load_resume_input(key: str = "resume") -> str | None:
    """Upload / sample / paste. Remembers the text in session_state['resume_text']."""
    src = st.radio("Resume source", ["Upload a file", "Use a sample resume", "Paste text"],
                   horizontal=True, key=f"{key}_src", label_visibility="collapsed")
    text = None
    if src == "Upload a file":
        f = st.file_uploader("Resume (PDF, Word .docx or .txt)", type=["pdf", "docx", "txt"],
                             key=f"{key}_file")
        if f is not None:
            try:
                text = read_resume(f.name, f.getvalue())
            except ResumeReadError as e:
                st.error(str(e))
    elif src == "Use a sample resume":
        pick = st.selectbox("Sample resume", list(SAMPLES), key=f"{key}_sample")
        text = (ui.EXAMPLES / SAMPLES[pick]).read_text(encoding="utf-8")
    else:
        text = st.text_area("Paste the resume text", height=220, key=f"{key}_paste") or None
        if text and len(text) < 50:
            st.warning("Please paste the full resume (at least a few lines).")
            text = None
    if text:
        st.session_state["resume_text"] = text
    return text


def render() -> None:
    ui.page_head("Check My Resume", "Find your best-fit roles, your match %, and the skills "
                 "that would raise it most.")
    ui.guide(["Upload your resume or pick a sample", "Check the skills we found (fix if needed)",
              "Choose a target role", "Download your PDF report"])

    ui.section(1, "Your resume")
    text = load_resume_input()
    if not text:
        st.info("Upload a resume, pick a sample, or paste text to begin.")
        return
    with st.expander("Show the text we read from the resume"):
        st.text(text[:6000] + ("..." if len(text) > 6000 else ""))

    ui.section(2, "Skills found", "Found automatically. Remove a wrong one or add one we "
               "missed. Only skills from our list of job-posting skills are counted.")
    found = extract(text)
    all_keys = sorted(SKILLS, key=lambda k: SKILLS[k].name.lower())
    skills = st.multiselect("Your skills", all_keys, default=found,
                            format_func=lambda k: SKILLS[k].name, key=f"sk_{hash(text)}",
                            label_visibility="collapsed")
    if not skills:
        st.warning("No skills found yet. Add your skills above to see your matches.")
        return

    ui.section(3, "Your experience", "Used for the salary estimate. Count only full-time "
               "work (internships count as 0).")
    c1, c2 = st.columns(2)
    found_exp = guess_experience(text)
    exp = c1.number_input("Years of work experience", 0.0, 30.0, min(found_exp or 0.0, 30.0),
                          0.5, format="%.1f", key=f"exp_{hash(text)}",
                          help="Filled in from your resume when it says, e.g. "
                               "'3 years of experience'. Change it if needed.")
    if found_exp is not None:
        c1.caption(f"Found in your resume: {found_exp:g} years.")
    city = c2.selectbox("City you want to work in", ui.CITIES, index=0)

    ui.section(4, "Your best-fit roles", "Ranked by match % (how much of what Indian "
               "employers ask for in that role your resume shows) together with how likely "
               "our role model thinks your skills belong to it.")
    prof, sal, rm = ui.profiles(), ui.salary_model(), ui.role_model()
    first = analyse(skills, prof, None, role_model=rm)
    top = first.ranking.head(12)
    role = st.selectbox("Target role", first.ranking["role"].tolist(), index=0,
                        help="Your best-fit role is selected. Pick any of the 34 IT roles.")
    a = analyse(skills, prof, sal, role=role, exp_years=exp, city=city, role_model=rm)

    T = ui.theme()
    rk = top.copy()
    rk["level"] = rk["match"].map(ui.level_name)
    colors = {"Strong match": T["mint"], "Partial match": T["amber"], "Low match": T["bad"]}
    fig = px.bar(rk.sort_values("match"), x="match", y="role", orientation="h", color="level",
                 color_discrete_map=colors, text=rk.sort_values("match")["match"].map(
                     lambda v: f"{v:.0f}%"),
                 hover_data={"top_missing": True, "level": False},
                 labels={"match": "Match %", "role": "", "top_missing": "Top missing"})
    fig.update_traces(textposition="outside", cliponaxis=False)
    fig.update_xaxes(range=[0, 105])
    fig.update_yaxes(categoryorder="array", categoryarray=rk["role"].tolist()[::-1])
    st.plotly_chart(ui.legend_top(ui.style_fig(fig, 420)), width="stretch",
                    config=ui.NO_BAR)
    st.caption("Top 12 of 34 IT roles shown.")

    ui.section(5, f"Your result for {a.role}")
    pct = a.match["match"]
    core = len(a.match["matched"]) + len(a.match["missing"])
    c = st.columns(4)
    ui.tile(c[0], "", f"{pct:.0f}%", f"Match · {ui.level_name(pct)}", ui.level_color(pct))
    ui.tile(c[1], "", f"{len(a.match['matched'])} of {core}", "In-demand skills you have",
            T["violet"])
    ui.tile(c[2], "", ui.rupees(a.salary_now), f"Estimated salary · {exp:g} yrs · {city}",
            T["sky"])
    best_gain = a.gaps.iloc[0] if len(a.gaps) else None
    ui.tile(c[3], "", best_gain["skill_name"] if best_gain is not None else "-",
            "Best skill to learn next", T["coral"])
    st.write("")

    left, right = st.columns([1, 1.35])
    with left, st.container(border=True):
        ui.card_title("Skills you already have", f"For {a.role}, most asked-for first")
        have = [SKILLS[k].name for k in a.match["matched"]]
        st.markdown('<div class="badge-row">' + "".join(f"<span>{n}</span>" for n in have)
                    + "</div>" if have else "None of this role's core skills yet.",
                    unsafe_allow_html=True)
        extra = [SKILLS[k].name for k in a.skills if k not in a.match["matched"]]
        if extra:
            st.markdown(f'<div class="cs" style="margin-top:12px">Other skills on your resume: '
                        f'{", ".join(extra)}</div>', unsafe_allow_html=True)
    with right, st.container(border=True):
        ui.card_title("Skills to learn next", "Ranked by how much each one raises your match")
        g = a.gaps.rename(columns={"skill_name": "Skill", "pct_of_postings": "Asked in",
                                   "match_gain": "Match +", "salary_gain": "Salary +"})
        g["Asked in"] = g["Asked in"].map(lambda v: f"{v:.0f}%")
        g["Match +"] = g["Match +"].map(lambda v: f"+{v:.1f}")
        g["Salary +"] = g["Salary +"].map(lambda v: signed_lpa(v, "₹"))
        st.dataframe(g[["Skill", "Asked in", "Match +", "Salary +"]], hide_index=True,
                     width="stretch")
        st.caption(f"Asked in = share of {a.role} postings asking for it. Match + = match "
                   "points gained. Salary + = change in yearly salary (₹ lakh).")
    if a.salary:
        lo, mid, hi = a.salary["low"], a.salary["mid"], a.salary["high"]
        with st.container(border=True):
            ui.card_title("Your salary estimate", f"{a.role} · {exp:g} years · {city}")
            s1, s2, s3 = st.columns(3)
            s1.metric("Lower end", ui.rupees(lo))
            s2.metric("Typical", ui.rupees(mid), help=ui.per_month(mid))
            s3.metric("Upper end", ui.rupees(hi))
            st.caption(f"Typical {ui.rupees(mid)} {ui.per_month(mid)} (before tax). About 7 in "
                       "10 similar Indian postings pay inside the lower-upper range.")
    ui.say("Salaries are <b>model estimates for India in ₹ LPA</b> (lakh rupees per year), "
           "learned from 2024-26 Indian IT job postings that showed a salary. They depend on "
           "role, years of experience, city and skills. Salary change = what the model predicts "
           "when that one skill is added. Use it to compare options, not as a salary offer.")

    ui.section(6, "Download your report")
    c1, c2 = st.columns([2, 1])
    name = c1.text_input("Name on the report", value="Candidate")
    c2.write("")
    c2.download_button("Download PDF report", candidate_pdf(a, name or "Candidate"),
                       file_name=f"ResumeMatch_{(name or 'candidate').replace(' ', '_')}.pdf",
                       mime="application/pdf", type="primary", width="stretch")
    st.session_state["resume_skills"] = skills
    st.page_link(ui.PAGES["job"], label="Next: match this resume to a specific job",
                 icon=":material/arrow_forward:")
