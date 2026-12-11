"""Indian job-market data: Naukri postings (skills, experience, salary) + India salary benchmarks.

Sources (both CC BY-NC 4.0, credited in the README):
* muhammetakkurt/naukri-jobs-dataset - Naukri.com postings for "Software Engineer" and
  "Data Scientist" searches (mostly Sep-Dec 2024). About 6.5% show a salary.
* HarshitKZ/india-salary-benchmarks-2026 - 12,958 Indian postings (2024-2026), every row with
  a salary range in INR, plus title, seniority, experience band and city (no skills).

Salaries are in LPA (lakh rupees per year). 1 LPA = Rs 1,00,000 per year.
"""

from __future__ import annotations

import html
import json
import re
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd

from .data import PROCESSED, RAW
from .skills import extract
from .taxonomy import ROLE_FAMILY, role_of, seniority_of

NAUKRI_FILES = ("naukri_data_scientist.jsonl", "naukri_software_engineer.jsonl")
BENCH_FILE = "india_salary_benchmarks.parquet"
IT_FAMILIES = {"software-eng", "data", "devops-cloud", "security", "it-support", "design",
               "product"}

CITY_ALIASES = {"bangalore": "Bengaluru", "bengaluru": "Bengaluru", "gurgaon": "Gurugram",
                "gurugram": "Gurugram", "delhi ncr": "Delhi NCR", "new delhi": "Delhi NCR",
                "delhi": "Delhi NCR", "noida": "Delhi NCR", "greater noida": "Delhi NCR",
                "ghaziabad": "Delhi NCR", "faridabad": "Delhi NCR",
                "mumbai (all areas)": "Mumbai", "navi mumbai": "Mumbai", "thane": "Mumbai",
                "mumbai": "Mumbai", "bhubaneshwar": "Bhubaneswar",
                "trivandrum": "Thiruvananthapuram", "kochi": "Kochi", "cochin": "Kochi",
                "remote": "Remote", "india": "Anywhere in India",
                "chennai": "Chennai", "hyderabad": "Hyderabad", "pune": "Pune",
                "kolkata": "Kolkata", "ahmedabad": "Ahmedabad", "coimbatore": "Coimbatore",
                "jaipur": "Jaipur", "indore": "Indore", "chandigarh": "Chandigarh",
                "mohali": "Chandigarh"}


def city_of(location: str) -> str:
    first = str(location or "").split(",")[0].strip()
    first = re.sub(r"^(hybrid|remote)\s*-\s*", "", first, flags=re.I)
    return CITY_ALIASES.get(first.lower(), first.title() if first else "Unknown")


def parse_experience(text: str) -> tuple[float, float]:
    nums = [float(x) for x in re.findall(r"\d+(?:\.\d+)?", str(text or ""))]
    if not nums:
        return (np.nan, np.nan)
    return (nums[0], nums[1] if len(nums) > 1 else nums[0])


def parse_salary_lpa(text: str) -> tuple[float, float]:
    """'10-20 Lacs PA' -> (10, 20). Returns NaN for hidden / unpaid / monthly / unclear."""
    s = str(text or "").replace(",", "")
    if re.search(r"disclosed|unpaid|month|less than", s, re.I) or not s:
        return (np.nan, np.nan)
    m = re.match(r"\s*([\d.]+)\s*(Lacs|Cr)?\s*-\s*([\d.]+)\s*(Lacs|Cr)\s*PA", s, re.I)
    if m:
        lo, lo_u, hi, hi_u = m.groups()
        lo_u = lo_u or hi_u
        f = {"lacs": 1.0, "cr": 100.0}
        return (float(lo) * f[lo_u.lower()], float(hi) * f[hi_u.lower()])
    m = re.match(r"\s*([\d.]+)\s*(Lacs|Cr)\s*PA", s, re.I)
    if m:
        v = float(m.group(1)) * (100.0 if m.group(2).lower() == "cr" else 1.0)
        return (v, v)
    m = re.match(r"\s*([\d.]+)\s*-\s*([\d.]+)\s*PA", s)  # rupees per year, e.g. 300000-500000
    if m:
        return (float(m.group(1)) / 1e5, float(m.group(2)) / 1e5)
    return (np.nan, np.nan)


def _clean_html(text: str) -> str:
    t = re.sub(r"<[^>]+>", " ", str(text or ""))
    return re.sub(r"\s+", " ", html.unescape(t)).strip()


def _skills_for(args: tuple[str, str]) -> list[str]:
    tags, desc = args
    # tags are comma separated phrases; descriptions give context for short tags like "R"
    return extract(f"{tags.replace(',', ', ')}. {desc[:4000]}")


def load_naukri(raw: Path = RAW, workers: int = 1) -> pd.DataFrame:
    rows = []
    for name in NAUKRI_FILES:
        with open(raw / name, encoding="utf-8") as fh:
            for line in fh:
                try:
                    d = json.loads(line)
                except json.JSONDecodeError:
                    continue
                rows.append({"job_id": d.get("jobId"), "title": d.get("title"),
                             "company": d.get("companyName"), "tags": d.get("tagsAndSkills") or "",
                             "experience": d.get("experience"), "salary_text": d.get("salary"),
                             "location": d.get("location"), "posted": d.get("createdDate"),
                             "description": d.get("jobDescription") or ""})
    df = pd.DataFrame(rows).drop_duplicates("job_id").reset_index(drop=True)
    df["posted"] = pd.to_datetime(df["posted"], errors="coerce")
    df = df[df["posted"] >= "2024-01-01"].reset_index(drop=True)  # drop a 2019 batch
    df["role"] = df["title"].map(role_of)
    df = df[df["role"].notna()].reset_index(drop=True)
    df["family"] = df["role"].map(ROLE_FAMILY)
    df["seniority"] = df["title"].map(seniority_of)
    df[["exp_min", "exp_max"]] = df["experience"].map(parse_experience).tolist()
    df[["sal_min", "sal_max"]] = df["salary_text"].map(parse_salary_lpa).tolist()
    df["city"] = df["location"].map(city_of)
    df["description"] = df["description"].map(_clean_html)
    args = list(zip(df["tags"], df["description"], strict=True))
    if workers > 1:  # faster, but each worker needs its own memory
        with ProcessPoolExecutor(max_workers=workers) as ex:
            df["skills"] = list(ex.map(_skills_for, args, chunksize=500))
    else:
        df["skills"] = [_skills_for(a) for a in args]
    df["source"] = "naukri"
    return df.drop(columns=["description"])


def load_benchmarks(raw: Path = RAW) -> pd.DataFrame:
    b = pd.read_parquet(raw / BENCH_FILE)
    b = b[b["role_family"].isin(IT_FAMILIES)].copy()
    b["role"] = b["job_title"].map(role_of)
    b = b[b["role"].notna()]
    b[["exp_min", "exp_max"]] = b["experience_band"].map(parse_experience).tolist()
    out = pd.DataFrame({
        "job_id": "B" + b["posting_id"].astype(str), "title": b["job_title"],
        "company": b["company"], "role": b["role"], "family": b["role"].map(ROLE_FAMILY),
        "seniority": b["job_title"].map(seniority_of), "exp_min": b["exp_min"],
        "exp_max": b["exp_max"], "sal_min": b["salary_min_inr"] / 1e5,
        "sal_max": b["salary_max_inr"] / 1e5, "city": b["city"].map(city_of),
        "posted": pd.to_datetime(b["posted_month"] + "-01", errors="coerce"),
        "source": "benchmarks"})
    out["skills"] = [None] * len(out)  # this source has no skill lists
    return out.reset_index(drop=True)


def salary_rows(naukri: pd.DataFrame, bench: pd.DataFrame) -> pd.DataFrame:
    """Postings usable for the salary model: salary and experience known, sane values."""
    cols = ["job_id", "role", "family", "seniority", "exp_min", "exp_max", "city", "skills",
            "sal_min", "sal_max", "source"]
    d = pd.concat([naukri[cols], bench[cols]], ignore_index=True)
    d = d[d["sal_min"].notna() & d["sal_max"].notna() & d["exp_min"].notna()]
    d = d[(d["sal_min"] > 0) & (d["sal_max"] >= d["sal_min"])]
    d["salary_lpa"] = (d["sal_min"] + d["sal_max"]) / 2
    d["exp_years"] = (d["exp_min"] + d["exp_max"]) / 2
    # drop clear data errors: below Rs 1 LPA or above Rs 2 Cr for IT roles
    d = d[d["salary_lpa"].between(1, 200)]
    return d.reset_index(drop=True)


def role_profiles_india(naukri: pd.DataFrame) -> pd.DataFrame:
    """Share of each role's postings (with a skill list) that ask for each skill."""
    d = naukri[naukri["skills"].map(len) > 0]
    n_role = d["role"].value_counts()
    long = d[["role", "skills"]].explode("skills").dropna()
    prof = long.groupby(["role", "skills"]).size().rename("postings").reset_index()
    prof = prof.rename(columns={"role": "job_title_short", "skills": "skill"})
    prof["role_postings"] = prof["job_title_short"].map(n_role)
    prof["share"] = prof["postings"] / prof["role_postings"]
    return prof.sort_values(["job_title_short", "share"], ascending=[True, False],
                            ignore_index=True)


def build_india(out: Path = PROCESSED) -> dict[str, pd.DataFrame]:
    out.mkdir(parents=True, exist_ok=True)
    naukri = load_naukri()
    bench = load_benchmarks()
    sal = salary_rows(naukri, bench)
    prof = role_profiles_india(naukri)
    naukri.to_parquet(out / "india_jobs.parquet", index=False)
    bench.to_parquet(out / "india_benchmarks.parquet", index=False)
    sal.to_parquet(out / "india_salaries.parquet", index=False)
    prof.to_parquet(out / "india_role_profiles.parquet", index=False)
    return {"jobs": naukri, "bench": bench, "salaries": sal, "profiles": prof}
