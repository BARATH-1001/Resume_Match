from __future__ import annotations

import streamlit as st

import ui


def _ci(v) -> str:
    return f"{v[0]:.0%} - {v[1]:.0%}" if isinstance(v, list) else "-"


def render() -> None:
    ui.page_head("Model Results", "How accurate each part is, measured on data the models "
                 "never saw while training. Honest numbers, including the weak spots.")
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

    ui.section(3, "Telling roles apart from skills")
    r = m["role_from_skills"]
    c = st.columns(3)
    ui.tile(c[0], "", f'{r["accuracy"]:.0%}', f'Right role out of {r["roles"]}', T["violet"])
    ui.tile(c[1], "", f'{r["top2_accuracy"]:.0%}', "Right role in the top 2", T["mint"])
    ui.tile(c[2], "", f'{r["majority_baseline"]:.0%}', "Baseline: most common role",
            T["pink"])
    st.caption(f'{r["test_postings"]:,} held-out postings. Roles share many skills '
               '(Data Analyst and Business Analyst both ask for SQL and Excel), which is why '
               'ResumeMatch shows a match % for every role instead of a single answer.')

    ui.section(4, "Salary estimate")
    sm = m["salary_model"]
    c = st.columns(4)
    ui.tile(c[0], "", f'${sm["median_abs_error_usd"]:,}', "Typical error (median)", T["violet"])
    ui.tile(c[1], "", f'${sm["mae_usd"]:,}', "Average error", T["sky"])
    ui.tile(c[2], "", f'${sm["baseline_role_median_mae_usd"]:,}',
            "Baseline average error (role median)", T["pink"])
    ui.tile(c[3], "", f'{sm["r2"]:.2f}', f'R² (baseline {sm["baseline_role_median_r2"]:.2f})',
            T["coral"])
    st.caption(f'Trained on {sm["train_rows"]:,} and tested on {sm["test_rows"]:,} postings '
               'in the US that published a yearly salary. Non-US salaries in this dataset are '
               'not reliable, so they are left out. Salaries vary a lot even for the same role '
               'and skills, so the estimate is a rough guide.')
