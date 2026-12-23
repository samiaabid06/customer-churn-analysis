"""Turn the raw Kaggle CSV into an analysis-ready table."""
import numpy as np
import pandas as pd

from churn.schema import EXPECTED_COLUMNS

__all__ = ["EXPECTED_COLUMNS", "clean"]


def clean(raw: pd.DataFrame) -> pd.DataFrame:
    """Validate, fix types, fill blanks and add the grouping columns."""
    missing = [c for c in EXPECTED_COLUMNS if c not in raw.columns]
    if missing:
        raise ValueError(f"Columns missing from the raw file: {', '.join(missing)}")

    df = raw[EXPECTED_COLUMNS].drop_duplicates("customerID").copy()

    # TotalCharges arrives as text because some rows hold a single space.
    # Those customers have tenure 0, so they have not been billed yet.
    df["TotalCharges"] = pd.to_numeric(df["TotalCharges"], errors="coerce")
    unbilled = df["TotalCharges"].isna() & (df["tenure"] == 0)
    df.loc[unbilled, "TotalCharges"] = 0.0
    if df["TotalCharges"].isna().any():
        raise ValueError("TotalCharges is blank for customers who have been billed")

    df["SeniorCitizen"] = df["SeniorCitizen"].map({0: "No", 1: "Yes"})
    df["ChurnFlag"] = np.where(df["Churn"] == "Yes", 1, 0)
    df["TenureGroup"] = pd.cut(
        df["tenure"], bins=[-1, 12, 24, 48, 72],
        labels=["0-12", "13-24", "25-48", "49-72"],
    ).astype(str)
    df["ChargeGroup"] = pd.cut(
        df["MonthlyCharges"], bins=[0, 35, 70, 120],
        labels=["Low (<=35)", "Medium (35-70)", "High (>70)"],
    ).astype(str)
    return df.reset_index(drop=True)
