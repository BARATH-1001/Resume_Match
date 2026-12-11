"""Build the SQLite job-market database from the processed tables."""

from __future__ import annotations

import sqlite3
from pathlib import Path

import pandas as pd

from .data import PROCESSED, ROOT

SQL_DIR = ROOT / "sql"
DB_PATH = ROOT / "data" / "jobs.db"


def build_db(path: Path = DB_PATH, processed: Path = PROCESSED) -> Path:
    jobs = pd.read_parquet(processed / "jobs.parquet")
    js = pd.read_parquet(processed / "job_skills.parquet")
    skills = pd.read_parquet(processed / "skills.parquet")

    roles = pd.DataFrame({"role_name": sorted(jobs["job_title_short"].dropna().unique())})
    roles["role_id"] = range(1, len(roles) + 1)
    comps = pd.DataFrame({"company_name": sorted(jobs["company_name"].dropna().unique())})
    comps["company_id"] = range(1, len(comps) + 1)
    skills = skills.assign(skill_id=range(1, len(skills) + 1))

    j = (jobs.merge(roles, left_on="job_title_short", right_on="role_name")
             .merge(comps, on="company_name", how="left"))
    j["job_posted_date"] = j["job_posted_date"].dt.strftime("%Y-%m-%d %H:%M:%S")
    for c in ("job_work_from_home", "job_no_degree_mention", "job_health_insurance"):
        j[c] = j[c].astype(int)
    j["company_id"] = j["company_id"].astype("Int64")
    cols = ["job_id", "role_id", "company_id", "job_title", "job_location", "job_country",
            "job_via", "job_schedule_type", "job_work_from_home", "job_no_degree_mention",
            "job_health_insurance", "job_posted_date", "salary_rate", "salary_year_avg",
            "salary_hour_avg", "n_skills"]
    jsk = js.merge(skills[["skill", "skill_id"]], on="skill")[["job_id", "skill_id"]]

    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        path.unlink()
    con = sqlite3.connect(path)
    try:
        con.executescript((SQL_DIR / "schema.sql").read_text(encoding="utf-8"))
        roles[["role_id", "role_name"]].to_sql("roles", con, if_exists="append", index=False)
        comps[["company_id", "company_name"]].to_sql("companies", con, if_exists="append",
                                                     index=False)
        skills[["skill_id", "skill", "skill_name", "category"]].to_sql(
            "skills", con, if_exists="append", index=False)
        j[cols].to_sql("jobs", con, if_exists="append", index=False, chunksize=50_000)
        jsk.to_sql("job_skills", con, if_exists="append", index=False, chunksize=100_000)
        con.executescript((SQL_DIR / "views.sql").read_text(encoding="utf-8"))
        con.execute("ANALYZE")
        con.commit()
    finally:
        con.close()
    return path


def query(sql: str, path: Path = DB_PATH) -> pd.DataFrame:
    with sqlite3.connect(path) as con:
        return pd.read_sql_query(sql, con)


def named_queries(path: Path = SQL_DIR / "queries.sql") -> dict[str, str]:
    """Split queries.sql into {name: sql} using the '-- name:' markers."""
    out, name, buf = {}, None, []
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.startswith("-- name:"):
            if name:
                out[name] = "\n".join(buf).strip()
            name, buf = line.split(":", 1)[1].strip(), []
        elif name:
            buf.append(line)
    if name:
        out[name] = "\n".join(buf).strip()
    return out
