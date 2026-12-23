import pytest

from churn.cleaning import clean


def test_keeps_every_customer(raw, df):
    assert len(raw) == len(df) == 7043
    assert df["customerID"].is_unique


def test_blank_totals_become_zero_only_for_new_customers(raw, df):
    blank = raw["TotalCharges"].str.strip() == ""
    assert blank.sum() == 11
    assert (df.loc[blank, "tenure"] == 0).all()
    assert (df.loc[blank, "TotalCharges"] == 0).all()


def test_no_missing_values_or_unassigned_groups(df):
    assert not df.isna().any().any()
    assert set(df["TenureGroup"]) == {"0-12", "13-24", "25-48", "49-72"}
    assert set(df["ChargeGroup"]) == {"Low (<=35)", "Medium (35-70)", "High (>70)"}


def test_churn_flag_matches_churn(df):
    assert ((df["Churn"] == "Yes") == (df["ChurnFlag"] == 1)).all()


def test_duplicates_are_removed(raw):
    doubled = raw.loc[[0, 0, 1]]
    assert len(clean(doubled)) == 2


def test_missing_column_is_reported(raw):
    with pytest.raises(ValueError, match="Contract"):
        clean(raw.drop(columns="Contract"))


def test_blank_total_for_billed_customer_is_an_error(raw):
    broken = raw.head(5).copy()
    broken.loc[1, "TotalCharges"] = " "
    with pytest.raises(ValueError, match="TotalCharges"):
        clean(broken)
