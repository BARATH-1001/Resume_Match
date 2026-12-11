"""Yearly salary model for the US market (postings that publish a yearly salary).

Only US postings are used: in this dataset salaries outside the US are not reliable
(e.g. India's median is shown as $111k/year and "Sudan" has 1,600+ salaried postings,
a scraping artefact). LightGBM on log(salary). Features: role, remote flag,
"no degree mentioned" flag and the 100 most common skills (0/1).
"""

from __future__ import annotations

from dataclasses import dataclass, field

import joblib
import lightgbm as lgb
import numpy as np
import pandas as pd

MARKET = "United States"


@dataclass
class SalaryModel:
    roles: list[str] = field(default_factory=list)
    countries: list[str] = field(default_factory=list)
    skills: list[str] = field(default_factory=list)
    model: lgb.LGBMRegressor | None = None
    meta: dict = field(default_factory=dict)

    @staticmethod
    def dataset(jobs: pd.DataFrame, js: pd.DataFrame) -> pd.DataFrame:
        d = jobs[jobs["salary_year_avg"].notna() & jobs["has_skills"]
                 & (jobs["job_country"] == MARKET)]
        sk = js[js["job_id"].isin(d["job_id"])].groupby("job_id")["skill"].agg(list)
        d = d.assign(skill_list=d["job_id"].map(sk))
        return d[["job_id", "job_title_short", "job_country", "job_work_from_home",
                  "job_no_degree_mention", "skill_list", "salary_year_avg"]].reset_index(drop=True)

    def _x(self, d: pd.DataFrame) -> pd.DataFrame:
        role = d["job_title_short"].astype(object)
        country = d["job_country"].astype(object)
        country = country.where(country.isin(self.countries), "Other")
        col = {s: i for i, s in enumerate(self.skills)}
        sk = np.zeros((len(d), len(self.skills)), dtype=np.int8)
        for r, lst in enumerate(d["skill_list"]):
            for s in lst if isinstance(lst, (list, tuple, np.ndarray)) else []:
                if s in col:
                    sk[r, col[s]] = 1
        x = pd.DataFrame(sk, columns=[f"sk_{s}" for s in self.skills], index=d.index)
        x.insert(0, "role", pd.Categorical(role, categories=self.roles))
        x.insert(1, "country", pd.Categorical(country, categories=[*self.countries, "Other"]))
        x.insert(2, "remote", d["job_work_from_home"].astype(bool).to_numpy().astype(np.int8))
        x.insert(3, "no_degree",
                 d["job_no_degree_mention"].astype(bool).to_numpy().astype(np.int8))
        return x

    def fit(self, d: pd.DataFrame, seed: int = 0) -> SalaryModel:
        self.roles = sorted(map(str, d["job_title_short"].unique()))
        self.countries = [str(c) for c in d["job_country"].value_counts().head(15).index]
        self.skills = [str(k) for k in d["skill_list"].explode().value_counts().head(100).index]
        self.model = lgb.LGBMRegressor(n_estimators=700, learning_rate=0.03, num_leaves=31,
                                       min_child_samples=30, subsample=0.8, subsample_freq=1,
                                       colsample_bytree=0.7, random_state=seed, verbose=-1)
        self.model.fit(self._x(d), np.log(d["salary_year_avg"]))
        return self

    def predict(self, d: pd.DataFrame) -> np.ndarray:
        return np.exp(self.model.predict(self._x(d)))

    def predict_one(self, role: str, skills: list[str], country: str = "United States",
                    remote: bool = False, no_degree: bool = False) -> float:
        d = pd.DataFrame([{"job_title_short": role, "job_country": country,
                           "job_work_from_home": remote, "job_no_degree_mention": no_degree,
                           "skill_list": list(skills)}])
        return float(self.predict(d)[0])

    def skill_gain(self, role: str, skills: list[str], candidates: list[str],
                   country: str = "United States") -> dict[str, float]:
        """Change in predicted salary when each candidate skill is added."""
        base = self.predict_one(role, skills, country)
        return {s: self.predict_one(role, [*skills, s], country) - base for s in candidates}

    def save(self, path) -> None:
        joblib.dump(self.__dict__, path, compress=3)

    @classmethod
    def load(cls, path) -> SalaryModel:
        return cls(**joblib.load(path))
