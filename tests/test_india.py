"""India data parsing, IT role taxonomy and the India models - on synthetic data."""

import numpy as np
import pandas as pd
import pytest

from resumematch.india import city_of, parse_experience, parse_salary_lpa
from resumematch.india_models import RolePredictor, SalaryModelINR
from resumematch.taxonomy import ROLE_FAMILY, role_of, seniority_of


@pytest.mark.parametrize("text,expected", [
    ("10-20 Lacs PA", (10, 20)), ("4.5-6 Lacs PA", (4.5, 6)), ("50 Lacs-1 Cr PA", (50, 100)),
    ("12 Lacs PA", (12, 12)), ("300000-500000 PA", (3, 5)),
    ("6-9 Lacs PA (Including Variable: 10%)", (6, 9))])
def test_parse_salary(text, expected):
    assert parse_salary_lpa(text) == pytest.approx(expected)


@pytest.mark.parametrize("text", ["Not disclosed", "Unpaid", "25000/month", "", None])
def test_parse_salary_hidden(text):
    assert all(np.isnan(parse_salary_lpa(text)))


def test_parse_experience_and_city():
    assert parse_experience("5-10 Yrs") == (5, 10)
    assert parse_experience("2 Yrs") == (2, 2)
    assert city_of("Hybrid - Bengaluru, Pune") == "Bengaluru"
    assert city_of("Bangalore") == "Bengaluru"
    assert city_of("Noida") == "Delhi NCR"
    assert city_of("Mumbai (All Areas)") == "Mumbai"


@pytest.mark.parametrize("title,role", [
    ("Senior Data Scientist", "Data Scientist"),
    ("Java Full Stack Developer", "Full Stack Developer"),
    ("Core Java Developer", "Java Developer"),
    ("Manual Tester", "QA / Test Engineer"),
    ("SDET - Selenium", "QA / Test Engineer"),
    ("Android Developer (Kotlin)", "Android Developer"),
    ("Flutter Developer", "Flutter / React Native Developer"),
    ("SAP ABAP Consultant", "SAP Consultant"),
    ("Salesforce Developer", "Salesforce Developer"),
    ("DevOps Engineer - AWS", "DevOps Engineer"),
    ("AWS Cloud Engineer", "Cloud Engineer"),
    ("SOC Analyst L1", "Cybersecurity Engineer"),
    ("UI/UX Designer", "UI/UX Designer"),
    ("React JS Developer", "Frontend Developer"),
    ("PHP Laravel Developer", "WordPress / PHP Developer"),
    ("Power BI Developer", "BI Developer"),
    ("Technical Architect", "Solutions Architect"),
    ("Software Engineer II", "Software Engineer"),
    ("Machine Learning Engineer", "Machine Learning Engineer"),
    (".NET Core Developer", ".NET Developer"),
])
def test_role_of(title, role):
    assert role_of(title) == role
    assert role in ROLE_FAMILY


@pytest.mark.parametrize("title", ["Business Development Executive", "Software Sales Manager",
                                   "IT Recruiter", "Python Trainer", "Telecaller", ""])
def test_role_of_non_it(title):
    assert role_of(title) is None


def test_seniority():
    assert seniority_of("Data Science Intern") == "Entry"
    assert seniority_of("Sr. Java Developer") == "Senior"
    assert seniority_of("Solution Architect") == "Principal / Architect"
    assert seniority_of("Python Developer") == "Mid"


def salary_rows_synthetic(n: int = 1500, seed: int = 0) -> pd.DataFrame:
    """Salary grows with experience; Data Scientist pays more; spark adds ~20%."""
    rng = np.random.default_rng(seed)
    role = rng.choice(["Data Analyst", "Data Scientist", "Data Engineer"], n)
    exp = rng.uniform(0, 12, n)
    skills = [list(rng.choice(["sql", "python", "excel", "spark", "aws"], rng.integers(1, 4),
                              replace=False)) for _ in range(n)]
    base = np.where(role == "Data Scientist", 8.0, np.where(role == "Data Engineer", 7.0, 4.5))
    sal = base * (1.13 ** exp) * np.array([1.2 if "spark" in s else 1.0 for s in skills])
    sal *= rng.lognormal(0, 0.1, n)
    city = rng.choice(["Bengaluru", "Pune", "Chennai"], n)
    sk = pd.Series(skills, dtype=object)
    sk[rng.random(n) < 0.3] = None  # like the benchmark rows: skills unknown
    return pd.DataFrame({"role": role, "exp_years": exp, "city": city, "skills": sk,
                         "salary_lpa": sal})


def test_salary_model_inr_learns_experience_role_and_skill():
    m = SalaryModelINR().fit(salary_rows_synthetic(), top_skills=20)
    e0 = m.estimate("Data Analyst", ["sql"], 0)["mid"]
    e8 = m.estimate("Data Analyst", ["sql"], 8)["mid"]
    assert e8 > 1.8 * e0
    assert m.estimate("Data Scientist", ["sql"], 3)["mid"] > m.estimate(
        "Data Analyst", ["sql"], 3)["mid"]
    gain = m.skill_gain("Data Engineer", ["sql", "python"], ["spark"], 4)
    assert gain["spark"] > 0
    r = m.estimate("Data Engineer", ["sql"], 5, "Unknown city")
    assert r["low"] <= r["mid"] <= r["high"]


def test_role_predictor():
    rng = np.random.default_rng(1)
    pools = {"Data Analyst": ["sql", "excel", "power bi", "tableau"],
             "Java Developer": ["java", "spring", "hibernate", "sql"],
             "QA / Test Engineer": ["selenium", "manual testing", "jira", "testng"]}
    X, y = [], []
    for role, pool in pools.items():
        for _ in range(60):
            X.append(list(rng.choice(pool, 3, replace=False)))
            y.append(role)
    rp = RolePredictor().fit(X, y)
    assert rp.rank(["selenium", "testng"]).iloc[0]["role"] == "QA / Test Engineer"
    assert rp.rank(["java", "spring"]).iloc[0]["role"] == "Java Developer"
    assert rp.predict_proba([["sql"]]).sum() == pytest.approx(1)
