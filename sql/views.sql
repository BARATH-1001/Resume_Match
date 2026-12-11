-- Reusable views (created after the data is loaded).

-- How often each role asks for each skill (only postings that list skills).
CREATE VIEW v_role_skill_demand AS
WITH role_totals AS (
    SELECT role_id, COUNT(*) AS role_postings
    FROM jobs WHERE n_skills > 0
    GROUP BY role_id
)
SELECT r.role_name, s.skill_name, s.category,
       COUNT(*) AS postings,
       rt.role_postings,
       ROUND(1.0 * COUNT(*) / rt.role_postings, 4) AS share
FROM job_skills js
JOIN jobs j        ON j.job_id = js.job_id
JOIN roles r       ON r.role_id = j.role_id
JOIN skills s      ON s.skill_id = js.skill_id
JOIN role_totals rt ON rt.role_id = j.role_id
GROUP BY r.role_name, s.skill_name, s.category, rt.role_postings;

-- Yearly salary per skill (postings that publish a yearly salary).
CREATE VIEW v_skill_salary AS
SELECT s.skill_name, s.category,
       COUNT(*) AS postings_with_salary,
       ROUND(AVG(j.salary_year_avg), 0) AS avg_salary
FROM job_skills js
JOIN jobs j   ON j.job_id = js.job_id
JOIN skills s ON s.skill_id = js.skill_id
WHERE j.salary_year_avg IS NOT NULL
GROUP BY s.skill_name, s.category;

-- Flat job view for BI tools.
CREATE VIEW v_job_summary AS
SELECT j.job_id, r.role_name, c.company_name, j.job_title, j.job_country,
       j.job_work_from_home, j.job_no_degree_mention, j.job_posted_date,
       strftime('%Y-%m', j.job_posted_date) AS posted_month,
       j.salary_year_avg, j.n_skills
FROM jobs j
JOIN roles r ON r.role_id = j.role_id
LEFT JOIN companies c ON c.company_id = j.company_id;
