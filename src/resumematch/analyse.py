"""One place that turns a resume's skills into the full ResumeMatch result (Indian market)."""

from __future__ import annotations

from dataclasses import dataclass

import pandas as pd

from .roles import rank_roles, role_match
from .skills import SKILLS, extract


@dataclass
class Analysis:
    skills: list[str]
    ranking: pd.DataFrame          # every role: match %, model likelihood, top missing skills
    role: str
    match: dict                    # role_match() for the chosen role
    gaps: pd.DataFrame             # missing skills with match gain and salary gain (LPA)
    salary: dict | None            # {"low", "mid", "high"} in LPA
    exp_years: float
    city: str

    @property
    def salary_now(self) -> float | None:
        return None if self.salary is None else self.salary["mid"]


def analyse(skills: list[str], profiles: pd.DataFrame, salary=None, role: str | None = None,
            exp_years: float = 0.0, city: str = "Bengaluru", role_model=None,
            top_gaps: int = 8) -> Analysis:
    """salary: SalaryModelINR (or None). role_model: RolePredictor (or None).

    With a role model, roles are ranked by a blend of match % (skill coverage) and the
    model's likelihood, so a role with only a few core skills does not win on coverage alone.
    """
    ranking = rank_roles(skills, profiles)
    if role_model is not None and skills:
        p = role_model.rank(skills).set_index("role")["probability"]
        ranking["likelihood"] = (100 * ranking["role"].map(p).fillna(0)).round(1)
        top = ranking["likelihood"].max() or 1
        ranking["fit"] = 0.5 * ranking["match"] + 50 * ranking["likelihood"] / top
        ranking = ranking.sort_values("fit", ascending=False, ignore_index=True)
    role = role or ranking.iloc[0]["role"]
    m = role_match(skills, profiles, role)
    gaps = m["missing"].head(top_gaps).copy()
    gaps["skill_name"] = gaps["skill"].map(lambda k: SKILLS[k].name)
    gaps["pct_of_postings"] = (100 * gaps["share"]).round(1)
    gaps["match_gain"] = gaps["gain"].round(1)
    sal = None
    if salary is not None:
        sal = salary.estimate(role, skills, exp_years, city)
        gain = salary.skill_gain(role, skills, gaps["skill"].tolist(), exp_years, city)
        gaps["salary_gain"] = gaps["skill"].map(gain).round(2)
    gaps = gaps.drop(columns=["share", "gain"])
    return Analysis(list(skills), ranking, role, m, gaps, sal, float(exp_years), city)


def skills_from_text(text: str) -> list[str]:
    return extract(text)
