from __future__ import annotations

import streamlit as st

import ui


def _ci(v) -> str:
    return f"{v[0]:.0%} - {v[1]:.0%}" if isinstance(v, list) else "-"


def render() -> None:
    ui.page_head("How accurate is it?", "How accurate each part is, measured on data the models "
                 "never saw while training. Honest numbers, including the weak spots.",
                 kicker="Honest numbers")
    m = ui.metrics()
    T = ui.theme()

    ui.section(1, "Finding skills in a resume")
    e = m["skill_extraction"]
    c = st.columns(3)
    ui.tile(c[0], "", f'{e["precision"]:.0%}', "Precision: skills found that are real",
            T["mint"])
    ui.tile(c[1], "", f'{e["recall"]:.0%}', "Recall: real skills that were found", T["mint"])
    ui.tile(c[2], "", str(e["snippets"]), "Hand-labelled real resume sentences", T["violet"])
    st.caption("Checked on tricky sentences where a word may or may not be a skill: "
               "'R' in 'Python, R, SQL' is a skill, 'A/R' is not; 'Excel' the tool vs "
               "'excel at'. These sentences were not used to tune the rules.")

    ui.section(2, "Resume vs. job description fit")
    f = m["fit_model"]
    o, s, b = f["official_test_split"], f["new_resumes_and_jobs"], f["baselines"]
    c = st.columns(4)
    ui.tile(c[0], "", f'{o["accuracy"]:.0%}', "Accuracy, 3 classes (new jobs)", T["violet"])
    ui.tile(c[1], "", f'{b["majority_class_accuracy"]:.0%}',
            "Baseline: always say 'No Fit'", T["muted"] if "muted" in T else T["pink"])
    ui.tile(c[2], "", f'{o["auc_fit_vs_nofit"]:.2f}', "AUC: fit vs. no fit", T["sky"])
    ui.tile(c[3], "", f'{s["accuracy"]:.0%}', "Accuracy: resume AND job both new", T["coral"])
    st.markdown(
        '<table class="spec"><tr><th>Test</th><th>Pairs</th><th>Accuracy (95% range)</th>'
        '<th>Macro F1</th><th>AUC fit vs no fit (95% range)</th></tr>'
        f'<tr><td>Official test split: jobs never seen in training</td><td>{o["n"]:,}</td>'
        f'<td>{o["accuracy"]:.1%} ({_ci(o["accuracy_95ci"])})</td><td>{o["macro_f1"]:.2f}</td>'
        f'<td>{o["auc_fit_vs_nofit"]:.3f} ({o["auc_fit_vs_nofit_95ci"][0]:.2f} - '
        f'{o["auc_fit_vs_nofit_95ci"][1]:.2f})</td></tr>'
        f'<tr><td>Stricter: resume and job both never seen in training</td><td>{s["n"]:,}</td>'
        f'<td>{s["accuracy"]:.1%} ({_ci(s["accuracy_95ci"])})</td><td>{s["macro_f1"]:.2f}</td>'
        f'<td>{s["auc_fit_vs_nofit"]:.3f} ({s["auc_fit_vs_nofit_95ci"][0]:.2f} - '
        f'{s["auc_fit_vs_nofit_95ci"][1]:.2f})</td></tr>'
        f'<tr><td>Baseline: text similarity only</td><td>{o["n"]:,}</td><td>-</td><td>-</td>'
        f'<td>{b["embedding_cosine_only_auc_fit_vs_nofit"]:.3f}</td></tr></table>',
        unsafe_allow_html=True)
    ui.say("This is the hardest part. The labels are noisy (the same resume often gets "
           "different labels for similar jobs) and most jobs in this dataset are not tech "
           "roles. The model beats the baselines, but only modestly, so treat its verdict as a guide.")

    ui.section(3, "Predicting the IT role from skills (India)")
    r = m["india_roles"]
    c = st.columns(4)
    ui.tile(c[0], "", f'{r["accuracy"]:.0%}', f'Right role out of {r["roles"]}', T["violet"])
    ui.tile(c[1], "", f'{r["top3_accuracy"]:.0%}', "Right role in the top 3", T["mint"])
    ui.tile(c[2], "", f'{r["macro_f1"]:.2f}', "Macro F1 (all roles equal)", T["sky"])
    ui.tile(c[3], "", f'{r["majority_baseline"]:.0%}', "Baseline: most common role", T["pink"])
    st.caption(f'{r["test_postings"]:,} held-out Naukri postings. Many IT roles share skills '
               '(a Java Developer and a Full Stack Developer both list Java and SQL), so the app '
               'shows your top roles with a match % instead of a single answer.')
    acc = ui.REPORTS / "india_role_accuracy.csv"
    if acc.exists():
        import pandas as pd
        t = pd.read_csv(acc).rename(columns={"role": "Role", "test_postings": "Test postings",
                                             "accuracy": "Accuracy", "top3": "In top 3"})
        with st.expander("Accuracy for each role"):
            st.dataframe(t, hide_index=True, width="stretch",
                         column_config={"Accuracy": st.column_config.ProgressColumn(
                             format="percent", min_value=0, max_value=1),
                             "In top 3": st.column_config.ProgressColumn(
                             format="percent", min_value=0, max_value=1)})

    ui.section(4, "Salary estimate in ₹ (India)")
    sm = m["india_salary"]
    a, ns, b = sm["all"], sm["with_skills_naukri"], sm["without_skills_benchmarks"]
    c = st.columns(4)
    ui.tile(c[0], "", f'±₹{a["median_error_lpa"]:.1f} L', "Typical error (median)", T["violet"])
    ui.tile(c[1], "", f'{a["median_pct_error"]:.0%}', "Typical error as % of salary", T["sky"])
    ui.tile(c[2], "", f'{a["in_10_90_range"]:.0%}', "Real salary inside our range", T["mint"])
    ui.tile(c[3], "", f'{a["r2"]:.2f}', f'R² (baseline {a["baseline_r2"]:.2f})', T["coral"])
    st.markdown(
        '<table class="spec"><tr><th>Test postings</th><th>Count</th><th>Median error</th>'
        '<th>Average error</th><th>R²</th><th>Baseline average error</th></tr>'
        + "".join(
            f'<tr><td>{name}</td><td>{x["test_postings"]:,}</td>'
            f'<td>₹{x["median_error_lpa"]:.1f} L</td><td>₹{x["mae_lpa"]:.1f} L</td>'
            f'<td>{x["r2"]:.2f}</td><td>₹{x["baseline_mae_lpa"]:.1f} L</td></tr>'
            for name, x in [("All", a), ("Naukri (with skills)", ns),
                            ("Salary benchmarks (no skills)", b)])
        + '</table>', unsafe_allow_html=True)
    st.caption(f'Trained on {sm["train_postings"]:,} Indian IT postings that showed a salary; '
               'tested on 20% held back. L = lakh rupees per year. Baseline = median salary of '
               'the same role and experience band. Salaries for the same role and experience '
               'still vary a lot between companies, so the app always shows a range.')

    ui.section(5, "Where the data comes from")
    d = m["india_data"]
    st.markdown(
        '<table class="spec"><tr><th>Data</th><th>What it is</th><th>Used for</th></tr>'
        f'<tr><td>Naukri jobs dataset (muhammetakkurt, CC BY-NC 4.0)</td><td>{d["postings"]:,} '
        'Indian IT postings (2024) with skills, experience, city and some salaries</td>'
        '<td>34 IT roles, what each role asks for, role model, salary model</td></tr>'
        '<tr><td>India salary benchmarks 2026 (HarshitKZ, CC BY-NC 4.0)</td><td>Indian IT '
        f'postings 2024-26 with a ₹ salary range ({d["salary_from_benchmarks"]:,} used)</td>'
        '<td>Salary model (more salary examples)</td></tr>'
        '<tr><td>cnamuangtoun/resume-job-description-fit</td><td>8,000 resume + job pairs '
        'labelled Good / Potential / No Fit</td><td>The "Match a job" fit model</td></tr>'
        '<tr><td>opensporks/resumes (CC0)</td><td>2,484 real resumes</td><td>Hand-checking '
        'skill finding, sample batch</td></tr>'
        '<tr><td>lukebarousse/data_jobs (Apache-2.0)</td><td>785,741 job postings (2023)</td>'
        '<td>SQL database and Power BI dashboard</td></tr></table>',
        unsafe_allow_html=True)
    st.caption("The two Indian datasets allow non-commercial use with credit; this project is "
               "non-commercial and credits their authors.")
