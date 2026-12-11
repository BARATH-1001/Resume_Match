-- ResumeMatch job-market database (SQLite).
-- Star schema: one fact table (jobs) + skill bridge table + dimensions.

DROP VIEW IF EXISTS v_role_skill_demand;
DROP VIEW IF EXISTS v_skill_salary;
DROP VIEW IF EXISTS v_job_summary;
DROP TABLE IF EXISTS job_skills;
DROP TABLE IF EXISTS jobs;
DROP TABLE IF EXISTS skills;
DROP TABLE IF EXISTS companies;
DROP TABLE IF EXISTS roles;

CREATE TABLE roles (
    role_id   INTEGER PRIMARY KEY,
    role_name TEXT NOT NULL UNIQUE
);

CREATE TABLE companies (
    company_id   INTEGER PRIMARY KEY,
    company_name TEXT NOT NULL UNIQUE
);

CREATE TABLE skills (
    skill_id   INTEGER PRIMARY KEY,
    skill      TEXT NOT NULL UNIQUE,     -- canonical key, e.g. 'power bi'
    skill_name TEXT NOT NULL,            -- display name, e.g. 'Power BI'
    category   TEXT NOT NULL
);

CREATE TABLE jobs (
    job_id               INTEGER PRIMARY KEY,
    role_id              INTEGER NOT NULL REFERENCES roles(role_id),
    company_id           INTEGER REFERENCES companies(company_id),
    job_title            TEXT,
    job_location         TEXT,
    job_country          TEXT,
    job_via              TEXT,
    job_schedule_type    TEXT,
    job_work_from_home   INTEGER NOT NULL CHECK (job_work_from_home IN (0, 1)),
    job_no_degree_mention INTEGER NOT NULL CHECK (job_no_degree_mention IN (0, 1)),
    job_health_insurance INTEGER NOT NULL CHECK (job_health_insurance IN (0, 1)),
    job_posted_date      TEXT,           -- ISO 8601
    salary_rate          TEXT,
    salary_year_avg      REAL CHECK (salary_year_avg IS NULL OR salary_year_avg > 0),
    salary_hour_avg      REAL,
    n_skills             INTEGER NOT NULL
);

CREATE TABLE job_skills (
    job_id   INTEGER NOT NULL REFERENCES jobs(job_id),
    skill_id INTEGER NOT NULL REFERENCES skills(skill_id),
    PRIMARY KEY (job_id, skill_id)
) WITHOUT ROWID;

CREATE INDEX ix_jobs_role    ON jobs(role_id);
CREATE INDEX ix_jobs_country ON jobs(job_country);
CREATE INDEX ix_jobs_company ON jobs(company_id);
CREATE INDEX ix_js_skill     ON job_skills(skill_id);
