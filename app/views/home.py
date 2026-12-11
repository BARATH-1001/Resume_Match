"""Check my resume: upload on the left of the screen, full result right below."""

from __future__ import annotations

import streamlit as st

from resumematch.analyse import analyse
from resumematch.parse import guess_experience
from resumematch.report import candidate_pdf
from resumematch.skills import SKILLS, extract

import ui
from views.resume import load_resume_input


def _hero() -> str | None:
    m = ui.metrics()["india_data"]
    left, right = st.columns([1.1, 1], gap="large", vertical_alignment="center")
    with left:
        st.markdown(
            '<div class="kicker">Resume check · Indian IT jobs</div>'
            '<div class="display">Is your resume ready for the <em>job you want?</em></div>'
            '<div class="lede">Upload your resume. In seconds you see the IT roles you fit '
            'best, the exact skills to learn next, and a fair salary range in ₹ for your '
            'experience and city.</div>'
            f'<div class="facts"><div><b>{m["postings"]:,}</b><span>Indian IT job '
            f'postings</span></div><div><b>{m["roles"]}</b><span>IT roles</span></div>'
            f'<div><b>{m["salary_postings"]:,}</b><span>real ₹ salaries</span></div></div>',
            unsafe_allow_html=True)
    with right, st.container(border=True):
        ui.card_title("Start here", "Your file is only read in this session. Nothing is "
                      "stored.")
        return load_resume_input()


def _how() -> None:
    st.markdown(
        '<div class="how">'
        '<div><i>01 · UPLOAD</i><b>Add your resume</b><span>PDF, Word or text. We read the '
        'skills and your years of experience.</span></div>'
        '<div><i>02 · CHECK</i><b>Fix anything we missed</b><span>Add or remove skills and '
        'pick the city you want to work in.</span></div>'
        '<div><i>03 · GROW</i><b>Get your plan</b><span>Best-fit roles, skills to learn in '
        'order, ₹ salary range and a PDF report.</span></div></div>',
        unsafe_allow_html=True)


def _boost(v: float) -> str:
    return f"+₹{v:.2f} L/yr" if v >= 0.05 else "no ₹ boost"


def _role_cards(ranking, chosen: str) -> None:
    cards = []
    for r in ranking.head(6).itertuples():
        on = " on" if r.role == chosen else ""
        cards.append(f'<div class="role{on}">{ui.ring(r.match, ui.level_color(r.match), 56, "")}'
                     f'<div><b>{r.role}</b><span>{r.skills_matched} of {r.core_skills} '
                     f'key skills</span></div></div>')
    st.markdown(f'<div class="roles">{"".join(cards)}</div>', unsafe_allow_html=True)


def render() -> None:
    text = _hero()
    if not text:
        st.write("")
        _how()
        return

    step = st.empty()
    ui.section(1, "Check what we found", "Remove a wrong skill or add one we missed. "
               "Experience is read from your resume when it says, e.g. '3 years of experience'.")
    with st.container(border=True):
        found = extract(text)
        keys = sorted(SKILLS, key=lambda k: SKILLS[k].name.lower())
        skills = st.multiselect("Your skills", keys, default=found,
                                format_func=lambda k: SKILLS[k].name, key=f"sk_{hash(text)}")
        c1, c2, c3 = st.columns([1, 1, 1.4])
        g = guess_experience(text)
        exp = c1.number_input("Years of work experience", 0.0, 30.0, min(g or 0.0, 30.0), 0.5,
                              format="%.1f", key=f"exp_{hash(text)}",
                              help="Count full-time work only. Internships count as 0.")
        city = c2.selectbox("City you want to work in", ui.CITIES, index=0)
        note = (f"Experience found in your resume: <b>{g:g} years</b>." if g is not None
                else "Your resume doesn't state years of experience, so please enter it.")
        c3.markdown(f'<div class="cs" style="margin-top:30px">{note}</div>',
                    unsafe_allow_html=True)
    if not skills:
        with step:
            ui.stepper(["Upload", "Check skills", "Your results"], 2)
        st.warning("No skills yet. Add your skills above to see your results.")
        return
    with step:
        ui.stepper(["Upload", "Check skills", "Your results"], 3)

    prof, sal, rm = ui.profiles(), ui.salary_model(), ui.role_model()
    first = analyse(skills, prof, None, role_model=rm)
    ranking = first.ranking

    ui.section(2, "Roles you fit best", "Match % = how much of what Indian employers ask "
               "for in that role your resume shows. Pick a role to see your plan for it.")
    top = ranking.head(6)["role"].tolist()
    pick = st.pills("Show my plan for", top, default=top[0], key=f"role_{hash(text)}")
    c1, _ = st.columns([1, 2])
    other = c1.selectbox("Or pick any of the 34 IT roles", sorted(ranking["role"]), index=None,
                         placeholder="Choose another role")
    role = other or pick or top[0]
    _role_cards(ranking, role)

    a = analyse(skills, prof, sal, role=role, exp_years=exp, city=city, role_model=rm)
    pct = a.match["match"]
    core = len(a.match["matched"]) + len(a.match["missing"])

    ui.section(3, f"Your scorecard for {a.role}")
    c1, c2, c3 = st.columns([1.15, 1.25, 1])
    with c1, st.container(border=True, height="stretch"):
        st.markdown(f'<div class="score">{ui.ring(pct, ui.level_color(pct))}<div>'
                    f'<div class="big">{ui.level_name(pct)}</div><div class="small">You have '
                    f'<b>{len(a.match["matched"])} of {core}</b> skills employers ask for most '
                    f'in {a.role} jobs.</div></div></div>', unsafe_allow_html=True)
    with c2, st.container(border=True, height="stretch"):
        s = a.salary
        st.markdown(f'<div class="cs" style="margin:0 0 6px">Expected salary · {exp:g} yrs · '
                    f'{city}</div><div class="money">₹{s["mid"]:,.1f} LPA <small>/ year</small>'
                    f'</div><div class="cs" style="margin:6px 0 0">{ui.per_month(s["mid"])} '
                    f'before tax</div>{ui.salary_band(s["low"], s["mid"], s["high"])}',
                    unsafe_allow_html=True)
    with c3, st.container(border=True, height="stretch"):
        if len(a.gaps):
            b = a.gaps.iloc[0]
            sg = _boost(b["salary_gain"])
            st.markdown(f'<div class="cs" style="margin:0 0 6px">Best skill to learn next</div>'
                        f'<div class="money word">{b["skill_name"]}</div>'
                        f'<div class="small cs" style="margin-top:10px">Asked in '
                        f'{b["pct_of_postings"]:.0f}% of {a.role} jobs. Adds '
                        f'<b>+{b["match_gain"]:.1f}</b> match points · {sg}.</div>',
                        unsafe_allow_html=True)
        else:
            st.markdown('<div class="money word">You have every key '
                        'skill</div>', unsafe_allow_html=True)

    st.write("")
    t1, t2, t3, t4 = st.tabs(["Learning plan", "Your skills", "All 34 roles",
                              "Download report"])
    with t1:
        if len(a.gaps):
            top_pct = max(a.gaps["pct_of_postings"].max(), 1)
            items = "".join(
                f'<li><span class="g">+{r.match_gain:.1f} pts · '
                f'{_boost(r.salary_gain)}</span><b>{r.skill_name}</b>'
                f'<div class="m">Asked in {r.pct_of_postings:.0f}% of {a.role} postings</div>'
                f'<div class="meter"><i style="width:{100 * r.pct_of_postings / top_pct:.0f}%">'
                f'</i></div></li>' for r in a.gaps.itertuples())
            st.markdown(f'<ol class="path">{items}</ol>', unsafe_allow_html=True)
            st.caption("In order of how much each skill raises your match. ₹ = the model's "
                       "estimate of the yearly salary change when that one skill is added. "
                       "'No ₹ boost' means the skill helps you get the job but isn't linked to "
                       "higher pay on its own.")
        else:
            st.success("You already have every key skill for this role.")
    with t2:
        have = [SKILLS[k].name for k in a.match["matched"]]
        miss = a.match["missing"].head(12)
        extra = [SKILLS[k].name for k in a.skills if k not in a.match["matched"]]
        st.markdown('<div class="ct">You have</div><div class="chips">'
                    + "".join(f'<span class="chip have">✓ {n}</span>' for n in have)
                    + '</div><div class="ct" style="margin-top:18px">Missing for '
                    f'{a.role}</div><div class="chips">'
                    + "".join(f'<span class="chip miss">{SKILLS[r.skill].name} '
                              f'<i>{100 * r.share:.0f}%</i></span>' for r in miss.itertuples())
                    + '</div>' + ('<div class="ct" style="margin-top:18px">Other skills on '
                                  'your resume</div><div class="chips">'
                                  + "".join(f'<span class="chip other">{n}</span>'
                                            for n in extra) + '</div>' if extra else ""),
                    unsafe_allow_html=True)
        st.caption("% = share of postings for this role that ask for the skill.")
    with t3:
        rk = ranking[["role", "match", "skills_matched", "core_skills", "top_missing"]].copy()
        st.dataframe(rk, hide_index=True, width="stretch", height=420, column_config={
            "role": "Role",
            "match": st.column_config.ProgressColumn("Match", format="%.0f%%", min_value=0,
                                                     max_value=100),
            "skills_matched": "Key skills you have", "core_skills": "Key skills",
            "top_missing": "Top missing skills"})
    with t4:
        c1, c2 = st.columns([2, 1], vertical_alignment="bottom")
        name = c1.text_input("Name on the report", value="Candidate")
        c2.download_button("Download PDF report", candidate_pdf(a, name or "Candidate"),
                           file_name=f"ResumeMatch_{(name or 'candidate').replace(' ', '_')}"
                                     ".pdf", mime="application/pdf", type="primary",
                           width="stretch")
        st.caption("A 1–2 page report with your match, skills to learn, salary range and how "
                   "you fit other roles.")

    ui.say("<b>About the salary.</b> It's a model estimate for India in ₹ LPA (lakh rupees per "
           "year), learned from 8,299 Indian IT postings (2024–26) that showed a salary. It "
           "depends on role, experience, city and skills. About 7 in 10 real salaries fall "
           "inside the range shown. Use it to compare options, not as an offer.")
    st.session_state["resume_skills"] = skills
    st.page_link(ui.PAGES["job"], label="Next: match this resume to a specific job",
                 icon=":material/arrow_forward:")
