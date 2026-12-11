"""Roles, salary, parsing, SQL and reports - on small synthetic data (no downloads needed)."""

import io
import sqlite3

import numpy as np
import pandas as pd
import pytest

from resumematch import db
from resumematch.analyse import analyse
from resumematch.data import role_profiles
from resumematch.parse import ResumeReadError, read_resume
from resumematch.report import batch_pdf, candidate_pdf
from resumematch.roles import rank_roles, role_match
from resumematch.salary import SalaryModel


@pytest.fixture(scope="module")
def tiny():
    rng = np.random.default_rng(0)
    roles = {"Data Analyst": ["sql", "excel", "tableau", "power bi", "python"],
             "Data Engineer": ["sql", "python", "spark", "aws", "airflow"]}
    jobs, js, jid = [], [], 0
    for role, sk in roles.items():
        for _ in range(300):
            jid += 1
            chosen = [s for i, s in enumerate(sk) if rng.random() < 0.9 - 0.15 * i]
            base = 80_000 if role == "Data Analyst" else 120_000
            sal = base + 8_000 * ("spark" in chosen) + rng.normal(0, 5_000)
            jobs.append({"job_id": jid, "job_title_short": role, "job_title": role,
                         "job_country": "India" if jid % 3 else "United States",
                         "company_name": f"Co{jid % 7}", "job_location": "x", "job_via": "y",
                         "job_schedule_type": "Full-time", "job_work_from_home": jid % 5 == 0,
                         "job_no_degree_mention": False, "job_health_insurance": False,
                         "job_posted_date": pd.Timestamp("2023-01-01")
                         + pd.Timedelta(days=jid % 300),
                         "salary_rate": "year", "salary_year_avg": sal, "salary_hour_avg": None,
                         "has_skills": bool(chosen), "n_skills": len(chosen)})
            js += [{"job_id": jid, "skill": s} for s in chosen]
    return pd.DataFrame(jobs), pd.DataFrame(js)


def test_role_profiles_shares(tiny):
    jobs, js = tiny
    p = role_profiles(jobs, js)
    da = p[p["job_title_short"] == "Data Analyst"].set_index("skill")["share"]
    assert da["sql"] > da["python"]
    assert p["share"].between(0, 1).all()


def test_role_match_math(tiny):
    p = role_profiles(*tiny)
    full = role_match(["sql", "excel", "tableau", "power bi", "python"], p, "Data Analyst")
    assert full["match"] == pytest.approx(100)
    none = role_match([], p, "Data Analyst")
    assert none["match"] == 0
    half = role_match(["sql"], p, "Data Analyst")
    assert 0 < half["match"] < 100
    # gains of all missing skills add up to what is missing
    assert half["missing"]["gain"].sum() == pytest.approx(100 - half["match"])


def test_rank_roles_orders_by_match(tiny):
    p = role_profiles(*tiny)
    r = rank_roles(["spark", "aws", "airflow", "python"], p)
    assert r.iloc[0]["role"] == "Data Engineer"
    assert r["match"].is_monotonic_decreasing


def test_salary_model_learns_skill_effect(tiny):
    d = SalaryModel.dataset(*tiny)
    m = SalaryModel().fit(d)
    with_spark = m.predict_one("Data Engineer", ["sql", "python", "spark"])
    without = m.predict_one("Data Engineer", ["sql", "python"])
    assert with_spark > without
    assert m.predict_one("Data Engineer", ["sql"]) > m.predict_one("Data Analyst", ["sql"])


def test_analyse_and_pdfs(tiny):
    p = role_profiles(*tiny)
    from test_india import salary_rows_synthetic

    from resumematch.india_models import SalaryModelINR

    sal = SalaryModelINR().fit(salary_rows_synthetic(), top_skills=20)
    a = analyse(["sql", "excel"], p, sal, exp_years=2, city="Pune")
    assert a.salary["low"] <= a.salary["mid"] <= a.salary["high"]
    assert a.role == "Data Analyst"
    assert {"skill_name", "match_gain", "salary_gain"} <= set(a.gaps.columns)
    assert candidate_pdf(a, "Test Person").startswith(b"%PDF")
    res = pd.DataFrame({"candidate_id": ["A", "B"], "match": [80.0, 30.0],
                        "skills_found": [5, 1], "top_missing": ["", "SQL"],
                        "missing_list": [[], ["sql"]]})
    assert batch_pdf(res, "Data Analyst", "Test College").startswith(b"%PDF")


def test_read_resume_txt_and_docx():
    text = "Data analyst with SQL, Python and Power BI experience. " * 3
    assert "Power BI" in read_resume("cv.txt", text.encode())
    from docx import Document

    d = Document()
    d.add_paragraph(text)
    buf = io.BytesIO()
    d.save(buf)
    assert "SQL" in read_resume("cv.docx", buf.getvalue())


def test_read_resume_errors():
    with pytest.raises(ResumeReadError):
        read_resume("cv.png", b"xx")
    with pytest.raises(ResumeReadError):
        read_resume("cv.txt", b"too short")


def test_build_db_and_queries(tiny, tmp_path):
    jobs, js = tiny
    from resumematch.data import skills_table

    proc = tmp_path / "processed"
    proc.mkdir()
    jobs.to_parquet(proc / "jobs.parquet")
    js.to_parquet(proc / "job_skills.parquet")
    skills_table().to_parquet(proc / "skills.parquet")
    path = db.build_db(tmp_path / "t.db", proc)
    with sqlite3.connect(path) as con:
        assert con.execute("select count(*) from jobs").fetchone()[0] == len(jobs)
        assert con.execute("select count(*) from job_skills").fetchone()[0] == len(js)
    queries = db.named_queries()
    assert len(queries) == 10
    for name, q in queries.items():
        out = db.query(q, path)
        assert len(out) > 0, name


@pytest.mark.parametrize("text,years", [
    ("Backend engineer with 3 years of experience building APIs.", 3.0),
    ("Over 5+ yrs of professional experience in Java", 5.0),
    ("4.5 years experience; earlier 2 years of work experience", 4.5),
    ("Final-year B.Sc. student, 2025", None),
    ("Worked 3 years in Pune", None)])
def test_guess_experience(text, years):
    from resumematch.parse import guess_experience

    assert guess_experience(text) == years
