"""Load and clean the job-postings data, and build the long job-skill table.

Source: lukebarousse/data_jobs (Hugging Face, Apache-2.0) - 785,741 job postings from 2023.
"""

from __future__ import annotations

import ast
from pathlib import Path

import numpy as np
import pandas as pd

from .skills import SKILLS, canonical

ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT / "data" / "raw"
PROCESSED = ROOT / "data" / "processed"

JOB_COLS = ["job_title_short", "job_title", "job_location", "job_via", "job_schedule_type",
            "job_work_from_home", "job_posted_date", "job_no_degree_mention",
            "job_health_insurance", "job_country", "salary_rate", "salary_year_avg",
            "salary_hour_avg", "company_name", "job_skills"]


def _parse_skills(cell) -> list[str]:
    if not isinstance(cell, str):
        return []
    try:
        raw = ast.literal_eval(cell)
    except (ValueError, SyntaxError):
        return []
    out = []
    for s in raw:
        k = canonical(s)
        if k and k not in out:
            out.append(k)
    return out


def load_jobs(path: Path | None = None) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Return (jobs, job_skills).

    jobs: one row per posting with a stable integer ``job_id``.
    job_skills: one row per (job_id, skill) using canonical skill keys.
    Postings with no skill list are kept in ``jobs`` (has_skills=False) so counts stay true.
    """
    df = pd.read_csv(path or RAW / "data_jobs.csv", usecols=JOB_COLS)
    df = df.reset_index(names="job_id")
    df["job_id"] = df["job_id"].astype(np.int64) + 1
    df["job_posted_date"] = pd.to_datetime(df["job_posted_date"], errors="coerce")
    for c in ("job_title_short", "job_title", "job_location", "job_via", "job_schedule_type",
              "job_country", "company_name", "salary_rate"):
        df[c] = df[c].astype("string").str.strip()
    df["job_via"] = df["job_via"].str.removeprefix("via ").str.strip()
    for c in ("job_work_from_home", "job_no_degree_mention", "job_health_insurance"):
        df[c] = df[c].fillna(False).astype(bool)
    # salary_year_avg is the yearly figure; hourly postings also carry salary_hour_avg
    df.loc[df["salary_year_avg"] <= 0, "salary_year_avg"] = np.nan

    skills = df["job_skills"].map(_parse_skills)
    df["has_skills"] = skills.map(bool)
    df["n_skills"] = skills.map(len)
    js = (pd.DataFrame({"job_id": df["job_id"], "skill": skills})
          .explode("skill").dropna().reset_index(drop=True))
    js["skill"] = js["skill"].astype("string")
    jobs = df.drop(columns=["job_skills"])
    return jobs, js


def skills_table() -> pd.DataFrame:
    return pd.DataFrame([{"skill": s.key, "skill_name": s.name, "category": s.category}
                         for s in SKILLS.values()])


def role_profiles(jobs: pd.DataFrame, js: pd.DataFrame, min_share: float = 0.0) -> pd.DataFrame:
    """Share of a role's postings (with a skill list) that ask for each skill."""
    with_sk = jobs.loc[jobs["has_skills"], ["job_id", "job_title_short"]]
    n_role = with_sk["job_title_short"].value_counts()
    m = js.merge(with_sk, on="job_id")
    prof = m.groupby(["job_title_short", "skill"]).size().rename("postings").reset_index()
    prof["share"] = prof["postings"] / prof["job_title_short"].map(n_role)
    prof["role_postings"] = prof["job_title_short"].map(n_role)
    prof = prof[prof["share"] >= min_share]
    return prof.sort_values(["job_title_short", "share"], ascending=[True, False],
                            ignore_index=True)


def build(out: Path = PROCESSED) -> dict[str, pd.DataFrame]:
    out.mkdir(parents=True, exist_ok=True)
    jobs, js = load_jobs()
    tables = {"jobs": jobs, "job_skills": js, "skills": skills_table(),
              "role_profiles": role_profiles(jobs, js)}
    for name, t in tables.items():
        t.to_parquet(out / f"{name}.parquet", index=False)
    return tables
