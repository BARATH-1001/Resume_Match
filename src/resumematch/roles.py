"""Role match and skill gap, based on what real job postings ask for.

For a role, each skill has a demand weight = share of that role's postings that list it
(e.g. SQL appears in 58% of Data Analyst postings). Only skills asked for in at least
`CORE_SHARE` of postings count ("core skills").

    match % = sum of weights of core skills you have / sum of weights of all core skills

A missing skill's "gain" is how many match-% points it would add.
"""

from __future__ import annotations

import pandas as pd

from .skills import SKILLS

CORE_SHARE = 0.05


def core_profile(profiles: pd.DataFrame, role: str) -> pd.DataFrame:
    p = profiles[(profiles["job_title_short"] == role) & (profiles["share"] >= CORE_SHARE)]
    return p.sort_values("share", ascending=False)


def role_match(skills: list[str] | set[str], profiles: pd.DataFrame, role: str) -> dict:
    have = set(skills)
    p = core_profile(profiles, role)
    total = p["share"].sum()
    p = p.assign(have=p["skill"].isin(have), gain=100 * p["share"] / total)
    return {"role": role, "match": float(100 * p.loc[p["have"], "share"].sum() / total),
            "matched": p.loc[p["have"], "skill"].tolist(),
            "missing": p.loc[~p["have"], ["skill", "share", "gain"]].reset_index(drop=True),
            "postings": int(p["role_postings"].iloc[0]) if len(p) else 0}


def rank_roles(skills, profiles: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for role in sorted(profiles["job_title_short"].unique()):
        m = role_match(skills, profiles, role)
        top = m["missing"].head(3)["skill"].map(lambda k: SKILLS[k].name).tolist()
        rows.append({"role": role, "match": round(m["match"], 1),
                     "skills_matched": len(m["matched"]),
                     "core_skills": len(m["matched"]) + len(m["missing"]),
                     "top_missing": ", ".join(top), "postings": m["postings"]})
    return pd.DataFrame(rows).sort_values("match", ascending=False, ignore_index=True)
