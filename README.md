# ResumeMatch: resume-to-job matching and skill-gap analysis

Upload a resume. ResumeMatch finds your skills, compares them with what **785,741 real job postings** ask for, and shows:
- your match % for 10 data and tech roles;
- the skills you're missing, ranked by how much each one helps;
- a US salary estimate.

Colleges and trainers can check a whole batch of resumes and download a placement-readiness report.

**Stack:** Python · pandas · scikit-learn · LightGBM · sentence-transformers · SQL (SQLite) · Streamlit · Power BI

| Home | Resume report |
|---|---|
| ![Home](docs/screenshots/home.jpg) | ![Resume report](docs/screenshots/resume_report.jpg) |
| **Match a job** | **Job market** |
| ![Match a job](docs/screenshots/job_match.jpg) | ![Job market](docs/screenshots/job_market.jpg) |

## What it does

| Page | For | Output |
|---|---|---|
| **Check My Resume** | Students and job seekers | Skills found (editable), match % per role, missing skills with match gain and salary effect, PDF report |
| **Match a Job** | Students and job seekers | Fit verdict (Good / Potential / No Fit / Unclear) for one pasted job description, plus skills you have and lack |
| **Batch Report** | Colleges, trainers, placement teams | Match % per candidate, the most common skill gaps in the batch, PDF / Excel / CSV downloads |
| **Job Market** | Everyone | Most-requested skills, skills per role, skills linked to higher pay |
| **Model Results** | Reviewers | Every accuracy number below, with baselines |

## Data

| Dataset | Size | Licence | Used for |
|---|---|---|---|
| [lukebarousse/data_jobs](https://huggingface.co/datasets/lukebarousse/data_jobs) | 785,741 postings (2023) | Apache-2.0 | Role skill profiles, salary model, SQL database, Power BI |
| [cnamuangtoun/resume-job-description-fit](https://huggingface.co/datasets/cnamuangtoun/resume-job-description-fit) | 8,000 labelled resume–job pairs | not stated | Training and testing the fit model (credited, not redistributed) |
| [opensporks/resumes](https://huggingface.co/datasets/opensporks/resumes) | 2,484 resumes | CC0 | Hand-labelled skill-extraction test set; sample batch |

The raw data isn't in this repo (see [Reproduce](#reproduce)).

## How it works

1. **Skill extraction.** A vocabulary of 197 skills comes from the job postings, with duplicates merged (`golang` → Go, `PowerBI` → Power BI).
   - Many skill names are ordinary words ("R", "C", "Go", "Excel", "Spark", "Chef", "Word"). These need context before they count: another tech skill nearby, or a word like *programming* or *tools*.
   - So "Python, R, SQL" counts R, but "A/R", "R&D" and "Gage R&R" don't.
2. **Role match.** For each role, a skill's weight is the share of that role's postings that ask for it (SQL: 58% of Data Analyst postings).
   - `match % = weights of core skills you have / weights of all core skills`, where core skills are those in at least 5% of the role's postings.
   - A missing skill's *gain* is how many points it would add.
3. **Fit model (resume vs. one job description).** LightGBM on:
   - sentence-embedding similarity (`all-MiniLM-L6-v2`, long texts chunked and averaged);
   - TF-IDF/SVD similarity;
   - skill overlap.
   - When the top answer is under 50% likely, the app says **Unclear** instead of guessing.
4. **Salary model.** LightGBM on log salary, using role, remote, degree flag and the top 100 skills.
   - US only: in this dataset non-US salaries aren't reliable. India's median shows as $111k/year, and "Sudan" has 1,600+ salaried postings, a scraping artefact.
   - Salary change for a skill = prediction with the skill minus prediction without it.

## Results (all measured on data not used for training)

| Part | Test | Result | Baseline |
|---|---|---|---|
| Skill extraction | 69 hand-labelled real resume sentences with ambiguous words (not used for tuning) | **95.3% precision, 95.3% recall** | – |
| Role from skills | 133,526 held-out postings, 7 roles | **62.3%** right, **82.1%** in the top 2 | 31.7% (most common role) |
| Fit model | Official test split (1,759 pairs, new jobs) | **53.4%** accuracy (95% CI 51–56%), AUC fit-vs-no-fit **0.745** | 48.7% (always "No Fit"); AUC 0.624 (embedding similarity only) |
| Fit model | Resume **and** job both new (1,237 pairs) | **51.6%** accuracy, AUC **0.690** | – |
| Fit model | When confident (top answer ≥ 50%, 82% of cases) | **57.5%** accuracy | – |
| Salary (US) | 2,881 held-out postings | Median error **$19,507**, MAE $26,723, R² 0.33 | MAE $29,410, R² 0.20 (role median) |

**Honest notes**
- **The fit model is only modestly better than the baselines.** The labels are noisy (the same resume often gets different labels for similar jobs), and most jobs in that dataset aren't tech roles. That's why the app shows the skill comparison next to the verdict and says "Unclear" when unsure.
- **Leakage check.** An earlier "stricter" test that kept resumes apart but not job descriptions scored a suspiciously high 64.5%. Job descriptions were leaking between training and test, so it was replaced by the both-new split above.
- **Salaries are averages from postings, not causal effects.** "Learn X → +$Y" is a model estimate for comparing skills, not a promise.

## SQL

`sql/schema.sql` builds a star schema in SQLite:
- the `jobs` fact table;
- the `roles`, `companies` and `skills` dimensions;
- the `job_skills` bridge table.

It loads 785,741 jobs and 3.58M job–skill rows, with indexes, CHECK constraints and three views.

`sql/queries.sql` answers 10 business questions:
- uses joins, CTEs, `GROUP BY`, self-joins, and the window functions `ROW_NUMBER`, `RANK` and `LAG`;
- questions include top skills per role, salary by role, India's Data Analyst skills, month-over-month posting trend and skills asked for together.

## Power BI

`python scripts/export_powerbi.py` exports a star schema (fact, dimensions and bridge) as CSV. [`powerbi/GUIDE.md`](powerbi/GUIDE.md) gives step-by-step instructions for:
- the model relationships;
- 10 DAX measures (`Skill Share %`, `Median Salary`, `Postings MoM %`, …);
- a 3-page dashboard: market overview, skills in demand, and skills vs. salary.

## Reproduce

```powershell
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements-dev.txt
pip install -e .
```

Download the 4 raw files into `data/raw/`:
- `data_jobs.csv` from `lukebarousse/data_jobs`;
- `Resume.csv` from `opensporks/resumes` (`Resume/` folder);
- `fit_train.csv` and `fit_test.csv` from `cnamuangtoun/resume-job-description-fit` (`train.csv`, `test.csv`).

Then run:

```powershell
python scripts/train.py
python scripts/export_powerbi.py
streamlit run app/dashboard.py
```

`train.py` runs three stages: `build` (tables and SQLite), `jobs` (roles and salary) and `fit` (fit model). Each runs in its own process to keep memory low; run one with `python scripts/train.py fit`.

**Tests:** `pytest` (30 tests on small synthetic data plus the hand-labelled sets; no downloads needed) · **Lint:** `ruff check src tests app scripts`

## Project layout

```
src/resumematch/   skills.py (extraction) · roles.py (match %) · matcher.py (fit model)
                   salary.py · analyse.py · data.py · db.py · parse.py (PDF/Word) · report.py (PDFs)
app/               Streamlit app (dashboard.py + views/)
sql/               schema.sql · views.sql · queries.sql
scripts/           train.py · export_powerbi.py
models/, reports/  trained models and metrics.json (committed so the app runs without retraining)
powerbi/           GUIDE.md (dashboard build guide)
tests/             unit tests + hand-labelled skill-extraction sets
```
