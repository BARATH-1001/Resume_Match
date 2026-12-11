"""Export clean tables from the SQLite database for the Power BI dashboard.

Usage:  python scripts/export_powerbi.py      (after scripts/train.py)
Writes: powerbi/data/*.csv  (star schema: one fact table + dimensions + a bridge table)
"""

from __future__ import annotations

from pathlib import Path

from resumematch import db

OUT = Path(__file__).resolve().parents[1] / "powerbi" / "data"

TABLES = {
    # fact table: one row per job posting
    "fact_jobs": """
        SELECT j.job_id, j.role_id, j.company_id, j.job_country AS country,
               j.job_schedule_type AS schedule_type,
               j.job_work_from_home AS is_remote, j.job_no_degree_mention AS no_degree,
               date(j.job_posted_date) AS posted_date,
               j.salary_year_avg AS salary_year, j.n_skills
        FROM jobs j""",
    "dim_role": "SELECT role_id, role_name FROM roles",
    "dim_company": "SELECT company_id, company_name FROM companies",
    "dim_skill": "SELECT skill_id, skill_name, category FROM skills",
    # bridge table: which skills each posting asks for (many-to-many)
    "bridge_job_skill": "SELECT job_id, skill_id FROM job_skills",
    # small pre-aggregated table, handy for the "skills per role" visual
    "agg_role_skill": "SELECT role_name, skill_name, category, postings, role_postings, share "
                      "FROM v_role_skill_demand",
}


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    for name, sql in TABLES.items():
        df = db.query(sql)
        for c in [c for c in df.columns if c.endswith("_id")]:
            df[c] = df[c].astype("Int64")  # keep ids as whole numbers (no "18155.0")
        df.to_csv(OUT / f"{name}.csv", index=False)
        print(f"{name:18s} {len(df):>9,} rows")


if __name__ == "__main__":
    main()
