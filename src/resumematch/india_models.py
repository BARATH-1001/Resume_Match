"""Models for the Indian job market.

* RolePredictor - which IT role a set of skills fits (logistic regression on the skills).
* SalaryModelINR - yearly salary in LPA from role, experience, city and skills (LightGBM),
  with a 10th-90th percentile range so every estimate comes with an honest spread.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import joblib
import lightgbm as lgb
import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression

from .skills import SKILLS

_SKILL_KEYS = sorted(SKILLS)
_SKILL_COL = {k: i for i, k in enumerate(_SKILL_KEYS)}


def skill_matrix(skill_lists) -> np.ndarray:
    x = np.zeros((len(skill_lists), len(_SKILL_KEYS)), dtype=np.float32)
    for r, lst in enumerate(skill_lists):
        for s in lst if lst is not None else []:
            if s in _SKILL_COL:
                x[r, _SKILL_COL[s]] = 1.0
    return x


@dataclass
class RolePredictor:
    clf: LogisticRegression | None = None
    meta: dict = field(default_factory=dict)

    def fit(self, skill_lists, roles, seed: int = 0) -> RolePredictor:
        kw = {"max_iter": 2000, "class_weight": "balanced", "random_state": seed}
        try:  # scikit-learn >= 1.10 uses alpha (= 1 / C)
            self.clf = LogisticRegression(alpha=2.0, **kw)
        except TypeError:
            self.clf = LogisticRegression(C=0.5, **kw)
        self.clf.fit(skill_matrix(skill_lists), np.asarray(roles))
        return self

    @property
    def roles(self) -> list[str]:
        return list(self.clf.classes_)

    def predict_proba(self, skill_lists) -> np.ndarray:
        return self.clf.predict_proba(skill_matrix(skill_lists))

    def rank(self, skills: list[str], top: int | None = None) -> pd.DataFrame:
        p = self.predict_proba([skills])[0]
        out = (pd.DataFrame({"role": self.clf.classes_, "probability": p})
               .sort_values("probability", ascending=False, ignore_index=True))
        return out.head(top) if top else out

    def save(self, path) -> None:
        joblib.dump({"clf": self.clf, "meta": self.meta}, path, compress=3)

    @classmethod
    def load(cls, path) -> RolePredictor:
        d = joblib.load(path)
        return cls(d["clf"], d.get("meta", {}))


@dataclass
class SalaryModelINR:
    roles: list[str] = field(default_factory=list)
    cities: list[str] = field(default_factory=list)
    skills: list[str] = field(default_factory=list)
    models: dict = field(default_factory=dict)       # "mid", "p10", "p90"
    meta: dict = field(default_factory=dict)

    def _x(self, d: pd.DataFrame) -> pd.DataFrame:
        city = d["city"].astype(object).where(d["city"].isin(self.cities), "Other")
        x = pd.DataFrame(index=d.index)
        x["role"] = pd.Categorical(d["role"].astype(object), categories=self.roles)
        x["city"] = pd.Categorical(city, categories=[*self.cities, "Other"])
        x["exp_years"] = d["exp_years"].astype(float).to_numpy()
        col = {s: i for i, s in enumerate(self.skills)}
        sk = np.full((len(d), len(self.skills)), np.nan, dtype=np.float32)
        for r, lst in enumerate(d["skills"]):
            if lst is None or (isinstance(lst, float) and np.isnan(lst)):
                continue  # skills unknown for this posting (benchmark data): leave NaN
            sk[r, :] = 0
            for s in lst:
                if s in col:
                    sk[r, col[s]] = 1
        x["n_skills"] = np.where(np.isnan(sk[:, 0]), np.nan, np.nansum(sk, axis=1))
        skx = pd.DataFrame(sk, index=d.index, columns=[f"sk_{s}" for s in self.skills])
        return pd.concat([x, skx], axis=1)

    def fit(self, d: pd.DataFrame, seed: int = 0, top_skills: int = 150) -> SalaryModelINR:
        self.roles = sorted(map(str, d["role"].unique()))
        self.cities = [str(c) for c in d["city"].value_counts().head(14).index]
        known = d["skills"].dropna()
        self.skills = [str(k) for k in known.explode().dropna().value_counts()
                       .head(top_skills).index]
        x, y = self._x(d), np.log(d["salary_lpa"].to_numpy())
        common = {"n_estimators": 600, "learning_rate": 0.03, "num_leaves": 31,
                      "min_child_samples": 25, "subsample": 0.8, "subsample_freq": 1,
                      "colsample_bytree": 0.7, "random_state": seed, "verbose": -1}
        self.models = {
            "mid": lgb.LGBMRegressor(**common).fit(x, y),
            "p10": lgb.LGBMRegressor(objective="quantile", alpha=0.1, **common).fit(x, y),
            "p90": lgb.LGBMRegressor(objective="quantile", alpha=0.9, **common).fit(x, y),
        }
        return self

    def predict(self, d: pd.DataFrame, which: str = "mid") -> np.ndarray:
        return np.exp(self.models[which].predict(self._x(d)))

    def estimate(self, role: str, skills: list[str], exp_years: float,
                 city: str = "Bengaluru") -> dict:
        d = pd.DataFrame([{"role": role, "city": city, "exp_years": exp_years,
                           "skills": list(skills)}])
        lo, mid, hi = (float(self.predict(d, w)[0]) for w in ("p10", "mid", "p90"))
        return {"low": min(lo, mid), "mid": mid, "high": max(hi, mid)}

    def skill_gain(self, role: str, skills: list[str], candidates: list[str],
                   exp_years: float, city: str = "Bengaluru") -> dict[str, float]:
        rows = [{"role": role, "city": city, "exp_years": exp_years, "skills": list(skills)}]
        rows += [{"role": role, "city": city, "exp_years": exp_years,
                  "skills": [*skills, s]} for s in candidates]
        p = self.predict(pd.DataFrame(rows))
        return {s: float(p[i + 1] - p[0]) for i, s in enumerate(candidates)}

    def save(self, path) -> None:
        joblib.dump(self.__dict__, path, compress=3)

    @classmethod
    def load(cls, path) -> SalaryModelINR:
        return cls(**joblib.load(path))
