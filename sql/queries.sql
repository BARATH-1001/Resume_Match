-- ResumeMatch: business questions answered with SQL (SQLite).
-- Each query starts with "-- name: <id>" so scripts/tests can run them one by one.

-- name: top_skills_overall
-- Q1. Which 15 skills do employers ask for most?
SELECT s.skill_name, s.category, COUNT(*) AS postings,
       ROUND(100.0 * COUNT(*) / (SELECT COUNT(*) FROM jobs WHERE n_skills > 0), 1) AS pct_of_postings
FROM job_skills js
JOIN skills s ON s.skill_id = js.skill_id
GROUP BY s.skill_id
ORDER BY postings DESC
LIMIT 15;

-- name: top3_skills_per_role
-- Q2. Top 3 skills for every role (window function: ROW_NUMBER).
SELECT role_name, rank, skill_name, ROUND(100 * share, 1) AS pct_of_role_postings
FROM (
    SELECT role_name, skill_name, share,
           ROW_NUMBER() OVER (PARTITION BY role_name ORDER BY share DESC) AS rank
    FROM v_role_skill_demand
)
WHERE rank <= 3
ORDER BY role_name, rank;

-- name: salary_by_role
-- Q3. Yearly salary by role: average, min, max and how many postings show a salary.
SELECT r.role_name, COUNT(*) AS postings_with_salary,
       ROUND(AVG(j.salary_year_avg)) AS avg_salary,
       ROUND(MIN(j.salary_year_avg)) AS min_salary,
       ROUND(MAX(j.salary_year_avg)) AS max_salary
FROM jobs j JOIN roles r ON r.role_id = j.role_id
WHERE j.salary_year_avg IS NOT NULL
GROUP BY r.role_name
ORDER BY avg_salary DESC;

-- name: best_paid_skills
-- Q4. Skills linked to the highest average salary (at least 100 salaried postings).
SELECT skill_name, category, postings_with_salary, avg_salary
FROM v_skill_salary
WHERE postings_with_salary >= 100
ORDER BY avg_salary DESC
LIMIT 15;

-- name: india_top_skills_data_analyst
-- Q5. What do Data Analyst postings in India ask for?
SELECT s.skill_name, COUNT(*) AS postings,
       ROUND(100.0 * COUNT(*) / (SELECT COUNT(*) FROM jobs j2 JOIN roles r2 ON r2.role_id = j2.role_id
                                 WHERE j2.job_country = 'India' AND r2.role_name = 'Data Analyst'
                                   AND j2.n_skills > 0), 1) AS pct
FROM job_skills js
JOIN jobs j   ON j.job_id = js.job_id
JOIN roles r  ON r.role_id = j.role_id
JOIN skills s ON s.skill_id = js.skill_id
WHERE j.job_country = 'India' AND r.role_name = 'Data Analyst'
GROUP BY s.skill_name
ORDER BY postings DESC
LIMIT 10;

-- name: monthly_postings_trend
-- Q6. Postings per month with month-over-month change (window function: LAG).
SELECT posted_month, postings,
       postings - LAG(postings) OVER (ORDER BY posted_month) AS change_vs_last_month,
       ROUND(100.0 * (postings - LAG(postings) OVER (ORDER BY posted_month))
             / LAG(postings) OVER (ORDER BY posted_month), 1) AS pct_change
FROM (SELECT strftime('%Y-%m', job_posted_date) AS posted_month, COUNT(*) AS postings
      FROM jobs GROUP BY posted_month)
ORDER BY posted_month;

-- name: skill_rank_by_country
-- Q7. Where does Python rank among skills in the 8 biggest countries? (CTE + RANK)
WITH top_countries AS (
    SELECT job_country FROM jobs WHERE job_country IS NOT NULL
    GROUP BY job_country ORDER BY COUNT(*) DESC LIMIT 8
),
counts AS (
    SELECT j.job_country, s.skill_name, COUNT(*) AS postings
    FROM job_skills js
    JOIN jobs j   ON j.job_id = js.job_id
    JOIN skills s ON s.skill_id = js.skill_id
    WHERE j.job_country IN (SELECT job_country FROM top_countries)
    GROUP BY j.job_country, s.skill_name
),
ranked AS (
    SELECT *, RANK() OVER (PARTITION BY job_country ORDER BY postings DESC) AS skill_rank
    FROM counts
)
SELECT job_country, skill_rank, postings FROM ranked
WHERE skill_name = 'Python'
ORDER BY skill_rank, postings DESC;

-- name: remote_and_no_degree_share
-- Q8. Share of remote jobs and jobs that don't mention a degree, per role.
SELECT r.role_name, COUNT(*) AS postings,
       ROUND(100.0 * AVG(j.job_work_from_home), 1) AS pct_remote,
       ROUND(100.0 * AVG(j.job_no_degree_mention), 1) AS pct_no_degree
FROM jobs j JOIN roles r ON r.role_id = j.role_id
GROUP BY r.role_name
ORDER BY pct_remote DESC;

-- name: top_hiring_companies
-- Q9. Companies with the most Data Analyst / Data Scientist postings.
SELECT c.company_name, r.role_name, COUNT(*) AS postings
FROM jobs j
JOIN companies c ON c.company_id = j.company_id
JOIN roles r     ON r.role_id = j.role_id
WHERE r.role_name IN ('Data Analyst', 'Data Scientist')
GROUP BY c.company_name, r.role_name
ORDER BY postings DESC
LIMIT 15;

-- name: skill_pairs
-- Q10. Which two skills are asked for together most often? (self-join)
SELECT s1.skill_name AS skill_a, s2.skill_name AS skill_b, COUNT(*) AS postings_together
FROM job_skills a
JOIN job_skills b ON a.job_id = b.job_id AND a.skill_id < b.skill_id
JOIN skills s1 ON s1.skill_id = a.skill_id
JOIN skills s2 ON s2.skill_id = b.skill_id
WHERE a.skill_id IN (SELECT skill_id FROM job_skills GROUP BY skill_id ORDER BY COUNT(*) DESC LIMIT 30)
  AND b.skill_id IN (SELECT skill_id FROM job_skills GROUP BY skill_id ORDER BY COUNT(*) DESC LIMIT 30)
GROUP BY a.skill_id, b.skill_id
ORDER BY postings_together DESC
LIMIT 10;
