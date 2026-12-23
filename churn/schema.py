"""Column names shared by the cleaning step and the database. No heavy imports here,
so the web app can run without Pandas or NumPy (important for the Vercel bundle)."""

EXPECTED_COLUMNS = [
    "customerID", "gender", "SeniorCitizen", "Partner", "Dependents", "tenure",
    "PhoneService", "MultipleLines", "InternetService", "OnlineSecurity",
    "OnlineBackup", "DeviceProtection", "TechSupport", "StreamingTV",
    "StreamingMovies", "Contract", "PaperlessBilling", "PaymentMethod",
    "MonthlyCharges", "TotalCharges", "Churn",
]
DERIVED_COLUMNS = ["ChurnFlag", "TenureGroup", "ChargeGroup"]
