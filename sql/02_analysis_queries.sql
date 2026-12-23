-- Business questions answered in SQL (MySQL 8).
-- Run after run_pipeline.py has loaded the customers table.
USE churn_db;

-- 1. Overall churn rate
SELECT COUNT(*) AS total_customers,
       SUM(ChurnFlag) AS churned,
       ROUND(AVG(ChurnFlag) * 100, 1) AS churn_rate
FROM customers;

-- 2. Churn by contract
SELECT Contract,
       COUNT(*) AS customers,
       ROUND(AVG(ChurnFlag) * 100, 1) AS churn_rate
FROM customers
GROUP BY Contract
ORDER BY churn_rate DESC;

-- 3. Churn by tenure group (CASE WHEN)
SELECT CASE WHEN tenure <= 12 THEN '0-12'
            WHEN tenure <= 24 THEN '13-24'
            WHEN tenure <= 48 THEN '25-48'
            ELSE '49-72' END AS tenure_group,
       COUNT(*) AS customers,
       ROUND(AVG(ChurnFlag) * 100, 1) AS churn_rate
FROM customers
GROUP BY tenure_group
ORDER BY tenure_group;

-- 4. Highest-churn combinations (HAVING)
SELECT Contract, InternetService,
       COUNT(*) AS customers,
       ROUND(AVG(ChurnFlag) * 100, 1) AS churn_rate
FROM customers
GROUP BY Contract, InternetService
HAVING COUNT(*) >= 100
ORDER BY churn_rate DESC
LIMIT 3;

-- 5. Payment methods ranked by churn (CTE and window function)
WITH pay AS (
  SELECT PaymentMethod,
         ROUND(AVG(ChurnFlag) * 100, 1) AS churn_rate
  FROM customers
  GROUP BY PaymentMethod
)
SELECT PaymentMethod, churn_rate,
       RANK() OVER (ORDER BY churn_rate DESC) AS churn_rank
FROM pay;

-- 6. Monthly revenue lost
SELECT ROUND(SUM(MonthlyCharges)) AS monthly_revenue,
       ROUND(SUM(CASE WHEN Churn = 'Yes'
                 THEN MonthlyCharges ELSE 0 END)) AS lost_revenue
FROM customers;

-- 7. Active customers with a high-churn profile
SELECT COUNT(*) AS at_risk
FROM customers
WHERE Churn = 'No'
  AND Contract = 'Month-to-month'
  AND tenure <= 12
  AND MonthlyCharges > 70;
