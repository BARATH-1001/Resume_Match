from __future__ import annotations

import io

import pandas as pd
import plotly.express as px
import streamlit as st

from resumematch.parse import ResumeReadError, read_resume
from resumematch.report import batch_pdf
from resumematch.roles import role_match
from resumematch.skills import SKILLS, extract, names

import ui


def score_batch(texts: dict[str, str], role: str, profiles: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for cid, text in texts.items():
        sk = extract(text)
        m = role_match(sk, profiles, role)
        miss = m["missing"]["skill"].tolist()
        rows.append({"candidate_id": cid, "match": round(m["match"], 1),
                     "level": ui.level_name(m["match"]), "skills_found": len(sk),
                     "skills": ", ".join(names(sk)),
                     "top_missing": ", ".join(names(miss[:3])), "missing_list": miss[:5]})
    return pd.DataFrame(rows).sort_values("match", ascending=False, ignore_index=True)


def _read_inputs(files, csv) -> tuple[dict[str, str], list[str]]:
    texts, errors = {}, []
    if csv is not None:
        df = pd.read_csv(csv)
        if not {"candidate_id", "resume_text"} <= set(df.columns):
            errors.append("The CSV needs two columns: candidate_id and resume_text.")
        else:
            for r in df.dropna(subset=["resume_text"]).itertuples():
                texts[str(r.candidate_id)] = str(r.resume_text)
    for f in files or []:
        try:
            texts[f.name.rsplit(".", 1)[0]] = read_resume(f.name, f.getvalue())
        except ResumeReadError as e:
            errors.append(f"{f.name}: {e}")
    return texts, errors


def render() -> None:
    ui.page_head("Batch report", "For colleges, trainers and placement teams: check a whole "
                 "batch of resumes against one target role.",
                 kicker="For colleges & trainers")
    ui.guide(["Upload resumes (files or one CSV)", "Choose the target role",
              "See who is ready and the common gaps", "Download PDF / Excel"])

    ui.section(1, "Upload resumes")
    c1, c2 = st.columns(2)
    files = c1.file_uploader("Resume files (PDF, Word, .txt) - select many",
                             type=["pdf", "docx", "txt"], accept_multiple_files=True)
    csv = c2.file_uploader("Or one CSV with columns candidate_id, resume_text", type=["csv"])
    use_sample = st.button("Use the sample batch (25 real IT resumes)")
    if use_sample:
        st.session_state["batch_sample"] = True
    if st.session_state.get("batch_sample") and not files and csv is None:
        csv = ui.EXAMPLES / "batch_resumes.csv"
        st.caption("Using the sample batch: 25 anonymous resumes from the public "
                   "opensporks/resumes dataset (CC0).")
    texts, errors = _read_inputs(files, csv)
    for e in errors:
        st.error(e)
    if not texts:
        st.info("Upload resumes or use the sample batch to begin.")
        return

    ui.section(2, "Target role")
    roles = ui.roles()
    role = st.selectbox("Role", roles, index=roles.index("Data Analyst"))
    res = score_batch(texts, role, ui.profiles())

    ui.section(3, "Batch summary")
    T = ui.theme()
    n = len(res)
    strong = int((res["match"] >= 70).sum())
    partial = int(res["match"].between(45, 70, inclusive="left").sum())
    c = st.columns(5)
    ui.tile(c[0], "", str(n), "Candidates", T["violet"])
    ui.tile(c[1], "", f'{res["match"].mean():.0f}%', "Average match", T["sky"])
    ui.tile(c[2], "", str(strong), "Strong match (70%+)", T["mint"])
    ui.tile(c[3], "", str(partial), "Partial (45-70%)", T["amber"])
    ui.tile(c[4], "", str(n - strong - partial), "Low (below 45%)", T["bad"])
    st.write("")

    left, right = st.columns(2)
    with left, st.container(border=True):
        ui.card_title("Match % for each candidate")
        colors = {"Strong match": T["mint"], "Partial match": T["amber"], "Low match": T["bad"]}
        fig = px.bar(res.sort_values("match"), x="match", y="candidate_id", orientation="h",
                     color="level", color_discrete_map=colors,
                     labels={"match": "Match %", "candidate_id": ""})
        fig.update_xaxes(range=[0, 100])
        fig.update_yaxes(categoryorder="total ascending")
        st.plotly_chart(ui.legend_top(ui.style_fig(fig, max(300, 22 * n))),
                        width="stretch", config=ui.NO_BAR)
    with right, st.container(border=True):
        ui.card_title("Most common skill gaps", "Share of the batch missing each core skill "
                      "(top 5 gaps per candidate)")
        gaps = res["missing_list"].explode().dropna().value_counts().head(10)
        g = pd.DataFrame({"skill": [SKILLS[k].name for k in gaps.index],
                          "pct": 100 * gaps.to_numpy() / n})
        fig = px.bar(g.sort_values("pct"), x="pct", y="skill", orientation="h",
                     labels={"pct": "% of candidates missing it", "skill": ""},
                     color_discrete_sequence=[T["coral"]])
        st.plotly_chart(ui.style_fig(fig, 360), width="stretch", config=ui.NO_BAR)
        if len(g):
            ui.say(f"Teach <b>{g.iloc[0]['skill']}</b> first: {g.iloc[0]['pct']:.0f}% of this "
                   "batch is missing it.")

    ui.section(4, "All candidates")
    show = res.drop(columns=["missing_list"]).rename(columns={
        "candidate_id": "Candidate", "match": "Match %", "level": "Level",
        "skills_found": "Skills found", "skills": "Skills", "top_missing": "Top missing"})
    st.dataframe(show, hide_index=True, width="stretch")
    no_sk = int((res["skills_found"] == 0).sum())
    if no_sk:
        st.caption(f"{no_sk} resume(s) list no skills from our job-posting skill list (often "
                   "non-technical or very short resumes); they score 0%.")

    ui.section(5, "Download")
    inst = st.text_input("Institution name (shown on the PDF)", value="")
    c1, c2, c3 = st.columns(3)
    c1.download_button("Batch report (PDF)", batch_pdf(res, role, inst),
                       file_name=f"ResumeMatch_batch_{role.replace(' ', '_')}.pdf",
                       mime="application/pdf", type="primary", width="stretch")
    buf = io.BytesIO()
    show.to_excel(buf, index=False, sheet_name="Candidates")
    c2.download_button("Results (Excel)", buf.getvalue(), file_name="ResumeMatch_batch.xlsx",
                       width="stretch")
    c3.download_button("Results (CSV)", show.to_csv(index=False).encode("utf-8"),
                       file_name="ResumeMatch_batch.csv", width="stretch")
