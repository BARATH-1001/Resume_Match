"""Build data, train all models and write honest test metrics.

Usage:  python scripts/train.py            (needs data/raw/*.csv, see README)
Writes: data/processed/*.parquet, data/jobs.db, models/*, reports/metrics.json
"""

from __future__ import annotations

import json
import time
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import sparse
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    accuracy_score,
    f1_score,
    mean_absolute_error,
    r2_score,
    roc_auc_score,
)

from resumematch import data, db, matcher
from resumematch.salary import SalaryModel

ROOT = Path(__file__).resolve().parents[1]
MODELS, REPORTS = ROOT / "models", ROOT / "reports"
SEED = 0


def boot_ci(y, p, fn, n=1000, seed=SEED):
    rng = np.random.default_rng(seed)
    vals = []
    for _ in range(n):
        i = rng.integers(0, len(y), len(y))
        try:
            vals.append(fn(y[i], p[i]))
        except ValueError:
            continue
    return [round(float(np.percentile(vals, 2.5)), 3), round(float(np.percentile(vals, 97.5)), 3)]


def fit_metrics(y, proba):
    pred = proba.argmax(1)
    conf = proba.max(1) >= matcher.CONFIDENT
    return {"accuracy": round(accuracy_score(y, pred), 3),
            "accuracy_95ci": boot_ci(y, pred, accuracy_score),
            "macro_f1": round(f1_score(y, pred, average="macro"), 3),
            "auc_fit_vs_nofit": round(roc_auc_score(y > 0, 1 - proba[:, 0]), 3),
            "auc_fit_vs_nofit_95ci": boot_ci(y > 0, 1 - proba[:, 0], roc_auc_score),
            "auc_good_vs_rest": round(roc_auc_score(y == 2, proba[:, 2]), 3),
            "confident_share": round(float(conf.mean()), 3),
            "confident_accuracy": round(float((pred[conf] == y[conf]).mean()), 3),
            "n": int(len(y))}


def embeddings(texts: list[str]) -> dict[str, np.ndarray]:
    cache = data.PROCESSED / "fit_embeddings.npz"
    if cache.exists():
        z = np.load(cache, allow_pickle=False)
        known = dict(zip(z["texts"].tolist(), z["vecs"], strict=True))
        if all(t in known for t in texts):
            return known
    vecs = matcher.embed(texts)
    np.savez_compressed(cache, texts=np.array(texts), vecs=vecs)
    return dict(zip(texts, vecs, strict=True))


def train_fit(metrics: dict) -> None:
    tr = pd.read_csv(data.RAW / "fit_train.csv")
    te = pd.read_csv(data.RAW / "fit_test.csv")
    texts = list(pd.unique(pd.concat([tr.resume_text, tr.job_description_text,
                                      te.resume_text, te.job_description_text])))
    emb = embeddings(texts)
    y = te["label"].map(matcher.LABEL_ID).to_numpy()

    # baselines on the same test set
    major = tr["label"].map(matcher.LABEL_ID).mode()[0]
    cos = np.array([emb[a] @ emb[b] for a, b in zip(te.resume_text, te.job_description_text,
                                                     strict=True)])
    base = {"majority_class_accuracy": round(float((y == major).mean()), 3),
            "embedding_cosine_only_auc_fit_vs_nofit": round(roc_auc_score(y > 0, cos), 3)}

    m = matcher.FitModel().fit(tr, emb, seed=SEED)
    official = fit_metrics(y, m.predict_proba(list(te.resume_text),
                                              list(te.job_description_text), emb))

    # stricter check: BOTH the resume and the job are new. Pick 40% of resumes and 40% of
    # jobs as "test"; train on pairs with neither, test on pairs with both, drop the rest.
    allp = pd.concat([tr, te], ignore_index=True)
    rng = np.random.default_rng(SEED)
    res_u, jd_u = allp["resume_text"].unique(), allp["job_description_text"].unique()
    test_r = set(res_u[rng.random(len(res_u)) < 0.4])
    test_j = set(jd_u[rng.random(len(jd_u)) < 0.4])
    in_r = allp["resume_text"].isin(test_r)
    in_j = allp["job_description_text"].isin(test_j)
    m2 = matcher.FitModel().fit(allp[~in_r & ~in_j], emb, seed=SEED)
    t2 = allp[in_r & in_j]
    strict = fit_metrics(t2["label"].map(matcher.LABEL_ID).to_numpy(),
                         m2.predict_proba(list(t2.resume_text), list(t2.job_description_text),
                                          emb))
    strict["train_pairs"] = int((~in_r & ~in_j).sum())

    m.meta = {"test": official}
    m.save(MODELS / "fit_model.joblib")
    metrics["fit_model"] = {"official_test_split": official, "new_resumes_and_jobs": strict,
                            "baselines": base,
                            "note": "official split: test jobs never seen in training, but "
                                    "most test resumes also appear in train. "
                                    "new_resumes_and_jobs: neither was seen in training."}


def train_roles(jobs, js, profiles, metrics: dict) -> None:
    """Sanity check: can the skill list alone tell the roles apart? (held-out postings)"""
    j = jobs[jobs["has_skills"]].reset_index(drop=True)
    sk = sorted(js["skill"].unique())
    col = {s: i for i, s in enumerate(sk)}
    row = pd.Series(np.arange(len(j)), index=j["job_id"])
    x = js[js["job_id"].isin(j["job_id"])]
    X = sparse.csr_matrix((np.ones(len(x)), (row[x["job_id"]].to_numpy(),
                                             x["skill"].map(col).to_numpy())),
                          shape=(len(j), len(sk)))
    y = j["job_title_short"].str.replace("Senior ", "", regex=False).to_numpy()
    test = np.random.default_rng(SEED).random(len(j)) < 0.2
    clf = LogisticRegression(max_iter=1000).fit(X[~test], y[~test])
    proba = clf.predict_proba(X[test])
    top2 = clf.classes_[np.argsort(-proba, 1)[:, :2]]
    metrics["role_from_skills"] = {
        "roles": int(len(clf.classes_)), "test_postings": int(test.sum()),
        "accuracy": round(float((clf.classes_[proba.argmax(1)] == y[test]).mean()), 3),
        "top2_accuracy": round(float((top2 == y[test][:, None]).any(1).mean()), 3),
        "majority_baseline": round(float((y[test] == pd.Series(y[~test]).mode()[0]).mean()), 3),
        "note": "seniority merged (Senior Data Analyst -> Data Analyst)"}
    profiles.to_parquet(MODELS / "role_profiles.parquet", index=False)


def train_salary(jobs, js, metrics: dict) -> None:
    d = SalaryModel.dataset(jobs, js)
    test = np.random.default_rng(SEED).random(len(d)) < 0.2
    tr, te = d[~test], d[test]
    m = SalaryModel().fit(tr, seed=SEED)
    pred = m.predict(te)
    med = tr.groupby("job_title_short")["salary_year_avg"].median()
    base = te["job_title_short"].map(med).fillna(tr["salary_year_avg"].median())
    yt = te["salary_year_avg"].to_numpy()
    metrics["salary_model"] = {
        "train_rows": int(len(tr)), "test_rows": int(len(te)),
        "mae_usd": round(float(mean_absolute_error(yt, pred))),
        "median_abs_error_usd": round(float(np.median(np.abs(yt - pred)))),
        "r2": round(float(r2_score(yt, pred)), 3),
        "baseline_role_median_mae_usd": round(float(mean_absolute_error(yt, base))),
        "baseline_role_median_r2": round(float(r2_score(yt, base)), 3)}
    final = SalaryModel().fit(d, seed=SEED)  # refit on all rows for the app
    final.meta = metrics["salary_model"]
    final.save(MODELS / "salary_model.joblib")


def eval_extraction(metrics: dict) -> None:
    """Skill finder vs. hand labels on real resume sentences it was NOT tuned on."""
    from resumematch.skills import extract

    g = pd.read_csv(ROOT / "tests" / "data" / "heldout_gold.csv")
    found = np.array([k in extract(t) for k, t in zip(g["skill"], g["snippet"], strict=True)])
    truth = g["is_skill"].to_numpy() == 1
    tp, fp, fn = (found & truth).sum(), (found & ~truth).sum(), (~found & truth).sum()
    metrics["skill_extraction"] = {
        "snippets": int(len(g)), "true_mentions": int(truth.sum()),
        "precision": round(float(tp / (tp + fp)), 3), "recall": round(float(tp / (tp + fn)), 3),
        "note": "hand-labelled sentences from opensporks/resumes that contain words which "
                "may or may not be skills (R, C, Go, Excel, Spark, Chef, ...)"}


def export_aggregates(tables) -> None:
    """Small tables the app ships with (the full data is too big for the repo)."""
    jobs, js, skills = tables["jobs"], tables["job_skills"], tables["skills"]
    m = js.merge(jobs[["job_id", "salary_year_avg"]], on="job_id")
    demand = (m.groupby("skill").agg(postings=("job_id", "size"),
                                     avg_salary=("salary_year_avg", "mean"),
                                     salaried=("salary_year_avg", "count"))
              .reset_index().merge(skills, on="skill"))
    demand["pct_of_postings"] = demand["postings"] / jobs["has_skills"].sum()
    demand.to_parquet(MODELS / "skill_demand.parquet", index=False)


def _save(part: dict) -> dict:
    """Merge this stage's metrics into reports/metrics.json (stages can run separately)."""
    path = REPORTS / "metrics.json"
    metrics = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
    metrics.update(part, seed=SEED)
    path.write_text(json.dumps(metrics, indent=2), encoding="utf-8")
    return metrics


def stage_build() -> None:
    print("building tables and SQLite database ...")
    data.build()
    db.build_db()


def stage_jobs() -> None:
    """Everything that needs the 785k-row job tables (about 1.5 GB of memory)."""
    cols = ["job_id", "job_title_short", "job_country", "job_work_from_home",
            "job_no_degree_mention", "salary_year_avg", "has_skills"]
    tables = {n: pd.read_parquet(data.PROCESSED / f"{n}.parquet")
              for n in ("job_skills", "skills", "role_profiles")}
    tables["jobs"] = pd.read_parquet(data.PROCESSED / "jobs.parquet", columns=cols)
    tables["jobs"]["job_title_short"] = tables["jobs"]["job_title_short"].astype("category")
    tables["job_skills"]["skill"] = tables["job_skills"]["skill"].astype("category")
    jobs = tables["jobs"]
    m: dict = {"data": {"jobs": int(len(jobs)),
                        "jobs_with_skills": int(jobs["has_skills"].sum()),
                        "job_skill_rows": int(len(tables["job_skills"])),
                        "jobs_with_salary": int(jobs["salary_year_avg"].notna().sum()),
                        "skills": int(len(tables["skills"]))}}
    print("role check ...")
    train_roles(jobs, tables["job_skills"], tables["role_profiles"], m)
    print("salary model ...")
    train_salary(jobs, tables["job_skills"], m)
    export_aggregates(tables)
    _save(m)


def stage_fit() -> None:
    """Resume-job fit model (loads the text model; does not need the job tables)."""
    m: dict = {}
    eval_extraction(m)
    print("fit model (embeddings take a few minutes the first time) ...")
    train_fit(m)
    _save(m)


def _exp_bucket(x):
    return pd.cut(x, [-1, 1, 3, 6, 10, 100], labels=["0-1", "1-3", "3-6", "6-10", "10+"])


def stage_india() -> None:
    """Indian market: IT role prediction + salary in LPA (Naukri + India salary benchmarks)."""
    from sklearn.metrics import f1_score as _f1

    from resumematch import india
    from resumematch.india_models import RolePredictor, SalaryModelINR

    proc = data.PROCESSED
    if not (proc / "india_jobs.parquet").exists():
        india.build_india()
    jobs = pd.read_parquet(proc / "india_jobs.parquet")
    sal = pd.read_parquet(proc / "india_salaries.parquet")
    prof = pd.read_parquet(proc / "india_role_profiles.parquet")
    jobs["skills"] = jobs["skills"].map(list)
    sal["skills"] = sal["skills"].map(lambda v: None if v is None else list(v))
    m: dict = {}

    # ---------------- role prediction (postings with at least 3 skills)
    rj = jobs[jobs["skills"].map(len) >= 3].reset_index(drop=True)
    test = np.random.default_rng(SEED).random(len(rj)) < 0.2
    rp = RolePredictor().fit(rj.loc[~test, "skills"], rj.loc[~test, "role"], seed=SEED)
    proba = rp.predict_proba(rj.loc[test, "skills"])
    y = rj.loc[test, "role"].to_numpy()
    cls = np.array(rp.roles)
    pred = cls[proba.argmax(1)]
    top3 = cls[np.argsort(-proba, 1)[:, :3]]
    per_role = (pd.DataFrame({"role": y, "right": pred == y,
                              "in_top3": (top3 == y[:, None]).any(1)})
                .groupby("role").agg(test_postings=("right", "size"),
                                     accuracy=("right", "mean"), top3=("in_top3", "mean"))
                .round(3).sort_values("test_postings", ascending=False))
    per_role.to_csv(REPORTS / "india_role_accuracy.csv")
    m["india_roles"] = {
        "roles": len(cls), "train_postings": int((~test).sum()),
        "test_postings": int(test.sum()),
        "accuracy": round(float((pred == y).mean()), 3),
        "top3_accuracy": round(float((top3 == y[:, None]).any(1).mean()), 3),
        "macro_f1": round(float(_f1(y, pred, average="macro")), 3),
        "majority_baseline": round(float((y == pd.Series(rj.loc[~test, "role"])
                                          .mode()[0]).mean()), 3)}
    final_rp = RolePredictor().fit(rj["skills"], rj["role"], seed=SEED)
    final_rp.meta = m["india_roles"]
    final_rp.save(MODELS / "india_role_model.joblib")
    prof.to_parquet(MODELS / "india_role_profiles.parquet", index=False)

    # ---------------- salary in LPA
    test = np.random.default_rng(SEED + 1).random(len(sal)) < 0.2
    tr, te = sal[~test], sal[test]
    sm = SalaryModelINR().fit(tr, seed=SEED)
    mid, lo, hi = sm.predict(te), sm.predict(te, "p10"), sm.predict(te, "p90")
    base = (tr.assign(b=_exp_bucket(tr["exp_years"]))
            .groupby(["role", "b"], observed=True)["salary_lpa"].median())
    tb = pd.MultiIndex.from_arrays([te["role"], _exp_bucket(te["exp_years"])])
    base_pred = pd.Series(base.reindex(tb).to_numpy(), index=te.index).fillna(
        tr["salary_lpa"].median()).to_numpy()
    yt = te["salary_lpa"].to_numpy()

    def block(mask):
        e, eb = np.abs(yt[mask] - mid[mask]), np.abs(yt[mask] - base_pred[mask])
        return {"test_postings": int(mask.sum()),
                "mae_lpa": round(float(e.mean()), 2),
                "median_error_lpa": round(float(np.median(e)), 2),
                "median_pct_error": round(float(np.median(e / yt[mask])), 3),
                "r2": round(float(r2_score(yt[mask], mid[mask])), 3),
                "in_10_90_range": round(float(((yt[mask] >= lo[mask])
                                                & (yt[mask] <= hi[mask])).mean()), 3),
                "baseline_mae_lpa": round(float(eb.mean()), 2),
                "baseline_r2": round(float(r2_score(yt[mask], base_pred[mask])), 3)}

    with_sk = te["skills"].notna().to_numpy()
    m["india_salary"] = {
        "train_postings": int(len(tr)), "all": block(np.ones(len(te), bool)),
        "with_skills_naukri": block(with_sk), "without_skills_benchmarks": block(~with_sk),
        "baseline": "median salary of the same role and experience band (training data)",
        "note": "salary = middle of the posted range, in lakh rupees per year (LPA)"}
    final_sm = SalaryModelINR().fit(sal, seed=SEED)
    final_sm.meta = m["india_salary"]
    final_sm.save(MODELS / "india_salary_model.joblib")

    # ---------------- small tables for the app's Indian job-market page
    js = jobs[["job_id", "role", "family", "city", "skills", "sal_min", "sal_max",
               "exp_min", "exp_max", "company", "posted"]]
    from resumematch.skills import SKILLS as _SK

    n_with = int((js["skills"].map(len) > 0).sum())
    sal_sk = sal[sal["skills"].notna()][["salary_lpa", "skills"]].explode("skills").dropna()
    sal_by = sal_sk.groupby("skills")["salary_lpa"].agg(salaried="size", median_lpa="median")
    dem = (js[["job_id", "skills"]].explode("skills").dropna().groupby("skills").size()
           .rename("postings").to_frame().join(sal_by).reset_index()
           .rename(columns={"skills": "skill"}))
    dem["skill_name"] = dem["skill"].map(lambda k: _SK[k].name)
    dem["category"] = dem["skill"].map(lambda k: _SK[k].category)
    dem["pct_of_postings"] = dem["postings"] / n_with
    dem["salaried"] = dem["salaried"].fillna(0).astype(int)
    dem.to_parquet(MODELS / "india_skill_demand.parquet", index=False)
    by = (sal.assign(exp_band=_exp_bucket(sal["exp_years"]).astype(str))
          .groupby(["role", "exp_band"], observed=True)["salary_lpa"]
          .agg(postings="size", median_lpa="median",
               p25_lpa=lambda v: v.quantile(0.25), p75_lpa=lambda v: v.quantile(0.75))
          .reset_index())
    by.to_parquet(MODELS / "india_salary_by_role.parquet", index=False)
    m["india_data"] = {"postings": int(len(jobs)), "roles": int(jobs["role"].nunique()),
                       "salary_postings": int(len(sal)),
                       "salary_from_naukri": int((sal["source"] == "naukri").sum()),
                       "salary_from_benchmarks": int((sal["source"] == "benchmarks").sum())}
    _save(m)
    print(json.dumps(m, indent=1))


STAGES = {"build": stage_build, "jobs": stage_jobs, "fit": stage_fit, "india": stage_india}


def main() -> None:
    """python scripts/train.py [build] [jobs] [fit]   (no argument = all three)

    Run each stage in its own process so memory is freed between them."""
    import subprocess
    import sys

    MODELS.mkdir(exist_ok=True)
    REPORTS.mkdir(exist_ok=True)
    chosen = [a for a in sys.argv[1:] if a in STAGES]
    t0 = time.time()
    if len(chosen) == 1:
        STAGES[chosen[0]]()
    else:
        for name in chosen or list(STAGES):
            print(f"== stage: {name}")
            subprocess.run([sys.executable, __file__, name], check=True)
    print(f"done in {time.time() - t0:.0f}s")


if __name__ == "__main__":
    main()
