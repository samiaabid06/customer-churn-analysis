-- Run once in MySQL Workbench before run_pipeline.py.
-- The pipeline creates the customers table itself (see churn/database.py).
CREATE DATABASE IF NOT EXISTS churn_db CHARACTER SET utf8mb4;
