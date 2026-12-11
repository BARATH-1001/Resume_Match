"""Resume <-> job-description fit model.

Trained on `cnamuangtoun/resume-job-description-fit` (6,241 train / 1,759 test pairs,
labels No Fit / Potential Fit / Good Fit). Features for a pair:

* sentence embeddings (all-MiniLM-L6-v2, long texts split into chunks and averaged):
  element-wise product, absolute difference and cosine similarity
* TF-IDF + SVD (150 dims) of both texts: product, difference, cosine
* skill overlap: share of the job's skills found in the resume, and the count

A LightGBM classifier turns the features into class probabilities.
Fit score (0-100) = 100 * (P(Good) + 0.5 * P(Potential)).
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from functools import lru_cache

import joblib
import lightgbm as lgb
import numpy as np
import pandas as pd
from sklearn.decomposition import TruncatedSVD
from sklearn.feature_extraction.text import TfidfVectorizer

from .skills import extract

EMBED_MODEL = "sentence-transformers/all-MiniLM-L6-v2"
LABELS = ["No Fit", "Potential Fit", "Good Fit"]
LABEL_ID = {lab: i for i, lab in enumerate(LABELS)}
# below this top probability the model is close to guessing, so the verdict is "Unclear"
CONFIDENT = 0.5
_CHUNK_WORDS, _MAX_CHUNKS = 180, 12


@lru_cache(maxsize=1)
def _encoder():
    os.environ.setdefault("HF_HUB_DISABLE_SYMLINKS_WARNING", "1")
    from sentence_transformers import SentenceTransformer  # heavy import, load once

    return SentenceTransformer(EMBED_MODEL, device="cpu")


def _chunks(text: str) -> list[str]:
    w = str(text).split() or [""]
    return [" ".join(w[i:i + _CHUNK_WORDS])
            for i in range(0, len(w), _CHUNK_WORDS)][:_MAX_CHUNKS]


def embed(texts: list[str], batch_size: int = 16) -> np.ndarray:
    """One unit-length vector per text (mean of its chunk embeddings)."""
    pieces, owner = [], []
    for i, t in enumerate(texts):
        for c in _chunks(t):
            pieces.append(c)
            owner.append(i)
    vecs = _encoder().encode(pieces, batch_size=batch_size, normalize_embeddings=True,
                             show_progress_bar=False)
    owner = np.asarray(owner)
    out = np.zeros((len(texts), vecs.shape[1]), dtype=np.float32)
    np.add.at(out, owner, vecs)
    out /= np.maximum(np.linalg.norm(out, axis=1, keepdims=True), 1e-9)
    return out


def _unit(x: np.ndarray) -> np.ndarray:
    return x / np.maximum(np.linalg.norm(x, axis=1, keepdims=True), 1e-9)


@dataclass
class FitModel:
    vec: TfidfVectorizer | None = None
    svd: TruncatedSVD | None = None
    clf: lgb.LGBMClassifier | None = None
    meta: dict = field(default_factory=dict)

    # ------------------------------------------------------------------ features
    def features(self, resumes: list[str], jds: list[str],
                 emb: dict[str, np.ndarray] | None = None) -> np.ndarray:
        if emb is None:
            uniq = list(dict.fromkeys([*resumes, *jds]))
            emb = dict(zip(uniq, embed(uniq), strict=True))
        a = np.stack([emb[t] for t in resumes])
        b = np.stack([emb[t] for t in jds])
        ta = _unit(self.svd.transform(self.vec.transform(resumes)))
        tb = _unit(self.svd.transform(self.vec.transform(jds)))
        sk_cache: dict[str, set[str]] = {}

        def sk(t):
            if t not in sk_cache:
                sk_cache[t] = set(extract(t))
            return sk_cache[t]

        inter = np.array([len(sk(r) & sk(j)) for r, j in zip(resumes, jds, strict=True)])
        nj = np.array([len(sk(j)) for j in jds])
        return np.hstack([a * b, np.abs(a - b), (a * b).sum(1, keepdims=True),
                          ta * tb, np.abs(ta - tb), (ta * tb).sum(1, keepdims=True),
                          (inter / np.maximum(nj, 1))[:, None], inter[:, None]])

    # ------------------------------------------------------------------ training
    def fit(self, train: pd.DataFrame, emb: dict[str, np.ndarray] | None = None,
            seed: int = 0) -> FitModel:
        corpus = pd.concat([train["resume_text"], train["job_description_text"]]).unique()
        self.vec = TfidfVectorizer(sublinear_tf=True, min_df=2, max_df=0.9, ngram_range=(1, 2),
                                   stop_words="english", max_features=60_000).fit(corpus)
        self.svd = TruncatedSVD(150, random_state=seed).fit(self.vec.transform(corpus))
        x = self.features(list(train["resume_text"]), list(train["job_description_text"]), emb)
        y = train["label"].map(LABEL_ID).to_numpy()
        self.clf = lgb.LGBMClassifier(n_estimators=600, learning_rate=0.03, num_leaves=31,
                                      subsample=0.8, subsample_freq=1, colsample_bytree=0.5,
                                      random_state=seed, verbose=-1).fit(x, y)
        return self

    def predict_proba(self, resumes: list[str], jds: list[str],
                      emb: dict[str, np.ndarray] | None = None) -> np.ndarray:
        return self.clf.predict_proba(self.features(resumes, jds, emb))

    @staticmethod
    def score(proba: np.ndarray) -> np.ndarray:
        return 100 * (proba[:, 2] + 0.5 * proba[:, 1])

    def match(self, resume: str, jd: str) -> dict:
        p = self.predict_proba([resume], [jd])[0]
        r, j = set(extract(resume)), extract(jd)
        label = LABELS[int(p.argmax())] if p.max() >= CONFIDENT else "Unclear"
        return {"label": label, "confident": bool(p.max() >= CONFIDENT),
                "score": float(self.score(p[None])[0]),
                "proba": dict(zip(LABELS, map(float, p), strict=True)),
                "job_skills": j, "matched": [s for s in j if s in r],
                "missing": [s for s in j if s not in r]}

    def save(self, path) -> None:
        joblib.dump({"vec": self.vec, "svd": self.svd, "clf": self.clf, "meta": self.meta},
                    path, compress=3)

    @classmethod
    def load(cls, path) -> FitModel:
        d = joblib.load(path)
        return cls(d["vec"], d["svd"], d["clf"], d.get("meta", {}))
