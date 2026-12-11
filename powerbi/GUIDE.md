# Power BI dashboard: step-by-step guide

Build time: about 30–45 minutes. You need **Power BI Desktop** (free, from the Microsoft Store).

## 0. Get the data files

```powershell
python scripts/export_powerbi.py
```

This writes 6 CSV files to `powerbi/data/`:

| File | Rows | What it is |
|---|---|---|
| `fact_jobs.csv` | 785,741 | One row per job posting (role, country, date, salary, remote) |
| `dim_role.csv` | 10 | Role names |
| `dim_company.csv` | 139,982 | Company names |
| `dim_skill.csv` | 197 | Skill name and category |
| `bridge_job_skill.csv` | 3,583,338 | Which skills each posting asks for |
| `agg_role_skill.csv` | 1,919 | Ready-made: share of each role's postings asking for each skill |

## 1. Load the data

1. Open Power BI Desktop → **Get data → Text/CSV**. Load all 6 files, one at a time, and click **Load**.
2. In **Power Query** (Transform data), check the column types:
   - `fact_jobs`: `posted_date` = Date; `salary_year` = Decimal number; `is_remote` and `no_degree` = Whole number.
   - Every `_id` column = Whole number.
3. Click **Close & Apply**.

## 2. Build the model (Model view)

Create these relationships. All are many-to-one, single direction, unless noted.

| From (many) | To (one) |
|---|---|
| `fact_jobs[role_id]` | `dim_role[role_id]` |
| `fact_jobs[company_id]` | `dim_company[company_id]` |
| `bridge_job_skill[job_id]` | `fact_jobs[job_id]` (set cross-filter to **Both**) |
| `bridge_job_skill[skill_id]` | `dim_skill[skill_id]` |

This is a star schema: `fact_jobs` is the centre, and `bridge_job_skill` handles the many-to-many link between jobs and skills.

## 3. Add the measures

In `fact_jobs`, choose **New measure** and paste each one:

```DAX
Postings = COUNTROWS(fact_jobs)

Postings With Salary = COUNTROWS(FILTER(fact_jobs, NOT ISBLANK(fact_jobs[salary_year])))

Avg Salary = AVERAGE(fact_jobs[salary_year])

Median Salary = MEDIAN(fact_jobs[salary_year])

Remote % = DIVIDE(SUM(fact_jobs[is_remote]), [Postings])

No Degree % = DIVIDE(SUM(fact_jobs[no_degree]), [Postings])

Postings With Skills = CALCULATE([Postings], fact_jobs[n_skills] > 0)

Skill Postings = DISTINCTCOUNT(bridge_job_skill[job_id])

Skill Share % =
DIVIDE(
    [Skill Postings],
    CALCULATE([Postings With Skills], REMOVEFILTERS(dim_skill))
)

Postings MoM % =
VAR cur = [Postings]
VAR prev = CALCULATE([Postings], DATEADD(fact_jobs[posted_date], -1, MONTH))
RETURN DIVIDE(cur - prev, prev)
```

Format the measures:
- `Remote %`, `No Degree %`, `Skill Share %` and `Postings MoM %` as **Percentage**.
- `Avg Salary` and `Median Salary` as **Currency (USD)**, with 0 decimals.

## 4. Build the three pages

### Page 1: Market overview
- **Cards:** `Postings`, `Median Salary`, `Remote %`, `No Degree %`.
- **Line chart:** X = `posted_date` (Month), Y = `Postings`.
- **Bar chart:** Y = `dim_role[role_name]`, X = `Postings`.
- **Filled map:** Location = `country`, Color = `Postings`.
- **Slicers:** `dim_role[role_name]`, `country`.

### Page 2: Skills in demand
- **Bar chart:** Y = `dim_skill[skill_name]`, X = `Skill Share %`. Add a **Top N** filter: 15 by `Skill Postings`.
- **Matrix:** Rows = `dim_role[role_name]`, Columns = `dim_skill[category]`, Values = `Skill Share %`.
- **Slicer:** `dim_role[role_name]`. Pick "Data Analyst" and watch the skills change.
- **Tip:** for a quick and exact "top skills per role" visual, use `agg_role_skill` (columns `role_name`, `skill_name`, `share`).

### Page 3: Skills and salary
- **Scatter chart:**
  - Values = `dim_skill[skill_name]`;
  - X = `Skill Share %`, Y = `Avg Salary`, Size = `Postings With Salary`;
  - this shows skills that are common versus skills that pay well.
- **Table:** `skill_name`, `Avg Salary`, `Postings With Salary`. Filter it to skills with `Postings With Salary` ≥ 100.
- **Slicers:** `dim_role[role_name]`, `country`.

## 5. Finish

- **Theme:** View → Themes. Pick a calm theme, or use teal `#0F766E` with amber `#C2780E` to match the app.
- **Save as** `powerbi/ResumeMatch.pbix`.
- **Screenshots:** take one of each page and save them to `docs/screenshots/powerbi_*.png` for the README.

## Notes on the data (so your numbers are explained correctly)
- Only about 2.8% of postings (22,003) publish a yearly salary, and most of those are in the US. Salary visuals use only those postings.
- About 15% of postings have no skill list. `Skill Share %` divides by postings that *do* list skills.
- All postings are from 2023, so the trend line covers January to December 2023.
