# ResumeMatch: resume-to-job matching, skill gaps and ₹ salary for the Indian IT market

**Live app:** https://resume-match-india.streamlit.app

Upload a resume. ResumeMatch finds your skills, compares them with what **58,314 Indian IT job postings** ask for, and shows:
- your best-fit roles out of **34 IT roles** (Data Scientist, Java Developer, QA / Tester, DevOps, Android, SAP, Salesforce, UI/UX, Cybersecurity, ...);
- the skills you're missing, ranked by how much each one helps;
- your expected salary in **₹ LPA** (lakh rupees per year) for your role, years of experience, city and skills, always as a range.

Colleges and trainers can check a whole batch of resumes and download a placement-readiness report.

**Stack:** Python · pandas · scikit-learn · LightGBM · sentence-transformers · SQL (SQLite) · Streamlit · Power BI

| Home: upload and go | Your scorecard (match ring, ₹ salary range, next skill) |
|---|---|
| ![Home](docs/screenshots/home.jpg) | ![Scorecard](docs/screenshots/resume_report.jpg) |
| **Dark mode: scorecard** | **Dark mode: home** |
| ![Dark scorecard](docs/screenshots/skills.jpg) | ![Dark mode](docs/screenshots/dark_mode.jpg) |
| **Indian job market (₹ salary by experience)** | **How accurate is it?** |
| ![Job market](docs/screenshots/job_market.jpg) | ![Model results](docs/screenshots/results.jpg) |

**Design ("Career Studio", Ocean & Coral palette):** soft ivory with a deep-navy side menu, coral as the main colour and teal as the accent, a serif display face (Fraunces) for headlines, Plus Jakarta Sans for text and JetBrains Mono for numbers, a side menu, and a matching dark mode. The home page *is* the resume checker: upload on the first screen, results right below (role cards with match rings, a ₹ salary range bar, a numbered learning plan, have/missing skill chips).

## What it does

| Page | For | Output |
|---|---|---|
| **Check my resume** (home) | Students and job seekers | Skills found (editable), years of experience (read from the resume), best-fit roles, match %, missing skills with match gain and ₹ salary effect, ₹ salary range, PDF report |
| **Match a Job** | Students and job seekers | Fit verdict (Good / Potential / No Fit / Unclear) for one pasted job description, plus skills you have and lack |
| **Batch Report** | Colleges, trainers, placement teams | Match % per candidate, the most common skill gaps in the batch, PDF / Excel / CSV downloads |
| **Job Market** | Everyone | ₹ salary by role and experience, most-requested skills, skills per role, skills linked to higher pay (India) |
| **Model Results** | Reviewers | Every accuracy number below, with baselines |

## Data

| Dataset | Size | Licence | Used for |
|---|---|---|---|
| [Naukri jobs dataset](https://huggingface.co/datasets/muhammetakkurt/naukri-jobs-dataset) by muhammetakkurt | 58,314 Indian IT postings after cleaning (2024) | CC BY-NC 4.0 | 34 IT roles, what each role asks for, role model, salary model (4,618 postings with a salary) |
| [India salary benchmarks 2026](https://huggingface.co/datasets/HarshitKZ/india-salary-benchmarks-2026) by HarshitKZ | 3,681 Indian IT postings with a ₹ salary range (2024–26) | CC BY-NC 4.0 | Salary model (more salary examples, no skills) |
| [lukebarousse/data_jobs](https://huggingface.co/datasets/lukebarousse/data_jobs) | 785,741 postings (2023) | Apache-2.0 | SQL database and Power BI dashboard |
| [cnamuangtoun/resume-job-description-fit](https://huggingface.co/datasets/cnamuangtoun/resume-job-description-fit) | 8,000 labelled resume–job pairs | not stated | Training and testing the fit model (credited, not redistributed) |
| [opensporks/resumes](https://huggingface.co/datasets/opensporks/resumes) | 2,484 resumes | CC0 | Hand-labelled skill-extraction test set; sample batch |

The raw data isn't in this repo (see [Reproduce](#reproduce)); only trained models and small summary tables are. The two Indian datasets are **CC BY-NC 4.0**: free for non-commercial use with credit, which is why this project is non-commercial and credits both authors above.

## How it works

1. **Skill extraction.** A vocabulary of 307 IT skills (programming, web, mobile, testing, cloud, data & AI, security, design, SAP / Salesforce, embedded, process), with duplicates merged (`golang` → Go, `PowerBI` → Power BI).
   - Many skill names are ordinary words ("R", "C", "Go", "Excel", "Spark", "Chef", "Word"). These need context before they count: another tech skill nearby, or a word like *programming* or *tools*.
   - So "Python, R, SQL" counts R, but "A/R", "R&D" and "Gage R&R" don't.
2. **IT roles.** Naukri job titles are mapped to 34 IT roles with ordered rules in `taxonomy.py` (specific first: "Java Full Stack Developer" → Full Stack Developer, not Java Developer). About 90% of titles map; sales, HR, teaching and vague titles are dropped. Rules are unit-tested.
3. **Role match and role model.** For each role, a skill's weight is the share of that role's Indian postings that ask for it.
   - `match % = weights of core skills you have / weights of all core skills`, where core skills are those in at least 5% of the role's postings.
   - A missing skill's *gain* is how many points it would add.
   - A logistic-regression role model also gives the probability of each role from the skills. The app ranks roles by 50% match % + 50% role probability, so a role with very few core skills doesn't win on coverage alone.
4. **Fit model (resume vs. one job description).** LightGBM on:
   - sentence-embedding similarity (`all-MiniLM-L6-v2`, long texts chunked and averaged);
   - TF-IDF/SVD similarity;
   - skill overlap.
   - When the top answer is under 50% likely, the app says **Unclear** instead of guessing.
5. **₹ Salary model.** LightGBM on log salary (middle of the posted range, in LPA), using role, years of experience, city and the top 150 skills.
   - 8,299 Indian IT postings with a salary: 4,618 from Naukri (with skills) and 3,681 from the benchmarks (skills unknown, so left empty for the model).
   - Two quantile models give a lower (10th percentile) and upper (90th percentile) estimate, so every answer is a range.
   - Years of experience are read from the resume when it says so ("3 years of experience"); the user can change it.
   - Salary change for a skill = prediction with the skill minus prediction without it.

## Results (all measured on data not used for training)

| Part | Test | Result | Baseline |
|---|---|---|---|
| Skill extraction | 69 hand-labelled real resume sentences with ambiguous words (not used for tuning) | **95.3% precision, 95.3% recall** | – |
| IT role from skills (India) | 8,709 held-out Naukri postings, **34 roles** | **45.3%** right, **69.6%** in the top 3, macro-F1 0.41 | 27.9% (most common role) |
| Fit model | Official test split (1,759 pairs, new jobs) | **53.4%** accuracy (95% CI 51–56%), AUC fit-vs-no-fit **0.745** | 48.7% (always "No Fit"); AUC 0.624 (embedding similarity only) |
| Fit model | Resume **and** job both new (1,237 pairs) | **51.6%** accuracy, AUC **0.690** | – |
| Fit model | When confident (top answer ≥ 50%, 82% of cases) | **57.5%** accuracy | – |
| ₹ Salary (India) | 1,644 held-out postings | Median error **₹3.5 LPA** (32% of salary), MAE ₹5.5 L, R² **0.36**; real salary inside our range **70%** of the time | MAE ₹6.1 L, R² 0.29 (median of same role + experience band) |
| ₹ Salary, Naukri postings with skills | 941 held-out | Median error **₹3.4 L**, R² **0.48** | MAE ₹5.6 L, R² 0.37 |

**Honest notes**
- **The fit model is only modestly better than the baselines.** The labels are noisy (the same resume often gets different labels for similar jobs), and most jobs in that dataset aren't tech roles. That's why the app shows the skill comparison next to the verdict and says "Unclear" when unsure.
- **Leakage check.** An earlier "stricter" test that kept resumes apart but not job descriptions scored a suspiciously high 64.5%. Job descriptions were leaking between training and test, so it was replaced by the both-new split above.
- **Role prediction is hard because IT roles overlap.** Specific roles are predicted well (SAP 87%, iOS 88%, Salesforce 86%, Embedded 85%, PHP 81%), but the catch-all "Software Engineer" (28% of postings) is right only 11% of the time: its postings look like Java, Full Stack or Backend jobs. That's why the app shows the top roles with a match %, not one answer. Per-role accuracy is in `reports/india_role_accuracy.csv`.
- **Salary is the hardest part.** Only 6.5% of Naukri postings show a salary, and pay for the same role and experience varies a lot between companies. The model beats the role-and-experience baseline, and the app always shows a range. Roles with few salaried postings (Blockchain 4, Game Developer 16, BI Developer 57) are less reliable.
- **Salaries are averages from postings, not causal effects.** "Learn X → +₹Y" is a model estimate for comparing skills, not a promise.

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

Also download into `data/raw/`: `naukri_data_scientist.jsonl` and `naukri_software_engineer.jsonl` from `muhammetakkurt/naukri-jobs-dataset`, and `india_salary_benchmarks.parquet` from `HarshitKZ/india-salary-benchmarks-2026`.

`train.py` runs four stages: `build` (tables and SQLite), `jobs` (global roles and aggregates), `fit` (fit model) and `india` (34 IT roles, role model, ₹ salary model). Each runs in its own process to keep memory low; run one with `python scripts/train.py india`.

**Tests:** `pytest` (79 tests on small synthetic data plus the hand-labelled sets; no downloads needed) · **Lint:** `ruff check src tests app scripts`

## Project layout

```
src/resumematch/   skills.py (extraction) · taxonomy.py (34 IT roles) · india.py (Indian data)
                   india_models.py (role + ₹ salary models) · roles.py (match %) · matcher.py (fit model)
                   analyse.py · data.py · db.py · parse.py (PDF/Word, experience) · report.py (PDFs)
app/               Streamlit app (dashboard.py + views/)
sql/               schema.sql · views.sql · queries.sql
scripts/           train.py · export_powerbi.py
models/, reports/  trained models and metrics.json (committed so the app runs without retraining)
powerbi/           GUIDE.md (dashboard build guide)
tests/             unit tests + hand-labelled skill-extraction sets
```
