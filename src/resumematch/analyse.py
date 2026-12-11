"""One place that turns resume text into the full ResumeMatch result."""

from __future__ import annotations

from dataclasses import dataclass

import pandas as pd

from .roles import rank_roles, role_match
from .salary import SalaryModel
from .skills import SKILLS, extract


@dataclass
class Analysis:
    skills: list[str]
    ranking: pd.DataFrame          # every role with match %
    role: str
    match: dict                    # role_match() for the chosen role
    gaps: pd.DataFrame             # missing skills with match gain and salary gain
    salary_now: float | None
    country: str


def analyse(skills: list[str], profiles: pd.DataFrame, salary: SalaryModel | None,
            role: str | None = None, country: str = "United States",
            top_gaps: int = 8) -> Analysis:
    ranking = rank_roles(skills, profiles)
    role = role or ranking.iloc[0]["role"]
    m = role_match(skills, profiles, role)
    gaps = m["missing"].head(top_gaps).copy()
    gaps["skill_name"] = gaps["skill"].map(lambda k: SKILLS[k].name)
    gaps["pct_of_postings"] = (100 * gaps["share"]).round(1)
    gaps["match_gain"] = gaps["gain"].round(1)
    sal_now = None
    if salary is not None:
        sal_now = salary.predict_one(role, skills, country)
        gain = salary.skill_gain(role, skills, gaps["skill"].tolist(), country)
        gaps["salary_gain"] = gaps["skill"].map(gain).round(-2)
    gaps = gaps.drop(columns=["share", "gain"])
    return Analysis(list(skills), ranking, role, m, gaps, sal_now, country)


def skills_from_text(text: str) -> list[str]:
    return extract(text)
