"""SQL results are checked against the same figures calculated in Pandas."""
import pytest

from churn import queries as q
from churn.database import load


def test_summary_matches_pandas(engine, df):
    s = q.summary(engine)
    left = df[df["ChurnFlag"] == 1]
    assert (s["customers"], s["churned"]) == (len(df), len(left)) == (7043, 1869)
    assert s["churn_rate"] == pytest.approx(df["ChurnFlag"].mean() * 100)
    assert s["lost_revenue"] == pytest.approx(left["MonthlyCharges"].sum())
    assert s["tenure_left"] == pytest.approx(left["tenure"].mean(), abs=1e-3)


@pytest.mark.parametrize("dimension", q.DIMENSIONS)
def test_every_dimension_matches_pandas(engine, df, dimension):
    expected = df.groupby(dimension)["ChurnFlag"].agg(["count", "mean"])
    rows = q.churn_by(engine, dimension)
    assert len(rows) == len(expected)
    for r in rows:
        assert r["customers"] == expected.loc[r["label"], "count"]
        assert r["churn_rate"] == pytest.approx(expected.loc[r["label"], "mean"] * 100, abs=1e-3)


def test_filters_match_pandas(engine, df):
    part = df[(df["Contract"] == "Two year") & (df["InternetService"] == "DSL")]
    s = q.summary(engine, {"contract": "Two year", "internet": "DSL"})
    assert (s["customers"], s["churned"]) == (len(part), part["ChurnFlag"].sum())


def test_segments_are_ranked_and_respect_minimum(engine):
    rows = q.segments(engine, "Contract", "InternetService", 600)
    rates = [r["churn_rate"] for r in rows]
    assert rates == sorted(rates, reverse=True)
    assert min(r["customers"] for r in rows) >= 600
    assert (rows[0]["first"], rows[0]["second"], rows[0]["customers"]) == ("Month-to-month", "Fiber optic", 2128)


def test_unknown_dimension_is_rejected(engine):
    with pytest.raises(ValueError):
        q.churn_by(engine, "1; DROP TABLE customers")


def test_tenure_curve_covers_all_billed_customers(engine, df):
    assert sum(b["customers"] for b in q.tenure_curve(engine)) == (df["tenure"] > 0).sum()


def test_active_customers_match_pandas(engine, df):
    mask = ((df["Contract"] == "Month-to-month") & (df["tenure"] <= 12) & (df["MonthlyCharges"] >= 70))
    expected = set(df.loc[mask & (df["ChurnFlag"] == 0), "customerID"])
    found = q.active_customers(engine, "Month-to-month", 12, 70)
    assert {r["customerID"] for r in found} == expected
    info = q.profile_summary(engine, "Month-to-month", 12, 70)
    assert info["active"] == len(expected)
    assert info["churn_rate"] == pytest.approx(df.loc[mask, "ChurnFlag"].mean() * 100)


def test_loading_twice_does_not_duplicate(engine, df):
    load(df, engine)
    assert q.summary(engine)["customers"] == len(df)


def test_revenue_breakdown_matches_pandas(engine, df):
    rows = {r["label"]: r for r in q.churn_by(engine, "Contract")}
    lost = df[df["ChurnFlag"] == 1].groupby("Contract")["MonthlyCharges"].sum()
    for label, value in lost.items():
        assert rows[label]["lost_revenue"] == pytest.approx(value)
    assert sum(r["lost_share"] for r in rows.values()) == pytest.approx(100)
    assert sum(r["share"] for r in rows.values()) == pytest.approx(100)


@pytest.mark.parametrize("filters", [{"payment": "Electronic check"}, {"tenure": "0-12", "senior": "Yes"}])
def test_new_filters_match_pandas(engine, df, filters):
    columns = {"payment": "PaymentMethod", "tenure": "TenureGroup", "senior": "SeniorCitizen"}
    mask = True
    for key, value in filters.items():
        mask = mask & (df[columns[key]] == value)
    part = df[mask]
    s = q.summary(engine, filters)
    assert (s["customers"], s["churned"]) == (len(part), part["ChurnFlag"].sum())


def test_insights_only_compare_large_groups(engine, df):
    groups = {d: q.churn_by(engine, d) for d in ("Contract", "InternetService", "gender")}
    found = q.insights(groups, q.summary(engine))
    assert found[0]["dimension"] == "Contract"
    assert all(i["high"]["customers"] >= 100 and i["low"]["customers"] >= 100 for i in found)
    assert "gender" not in {i["dimension"] for i in found}  # gap under 5 points


def test_wilson_interval_contains_the_rate():
    low, high = q.wilson_interval(1162, 2128)
    assert low < 54.6 < high and high - low < 5
    assert q.wilson_interval(0, 0) is None
    assert q.reliability(20, q.wilson_interval(10, 20)) == "Too small"
    assert q.reliability(2128, (low, high)) == "Reliable"


def test_segments_with_filters_and_sorting(engine, df):
    rows = q.segments(engine, "InternetService", "PaymentMethod", 30, {"contract": "Month-to-month"}, "customers")
    sizes = [r["customers"] for r in rows]
    assert sizes == sorted(sizes, reverse=True)
    part = df[df["Contract"] == "Month-to-month"]
    assert sum(r["customers"] for r in rows) <= len(part)


def test_segment_matrix_covers_everyone(engine, df):
    m = q.segment_matrix(engine, "Contract", "InternetService")
    assert sum(c["customers"] for c in m["cells"].values()) == len(df)


def test_risk_tiers_match_segment_history(engine, df):
    seg = df.groupby(["Contract", "InternetService", "TenureGroup"])["ChurnFlag"].agg(["count", "mean"])
    rows = q.find_customers(engine, q.CustomerFilter(contract="", max_tenure=72, min_charge=0))
    assert len(rows) == (df["ChurnFlag"] == 0).sum() == 5174
    for r in rows[:300]:
        count, mean = seg.loc[(r["Contract"], r["InternetService"], r["TenureGroup"] if "TenureGroup" in r
                               else df.set_index("customerID").loc[r["customerID"], "TenureGroup"])]
        assert r["seg_rate"] == pytest.approx(mean * 100)
        assert r["tier"] == q.risk_tier(mean * 100, int(count))
    tiers = q.tier_breakdown(engine)
    assert sum(t["customers"] for t in tiers) == 5174


def test_customer_filter_combinations(engine, df):
    crit = q.CustomerFilter(contract="One year", max_tenure=40, min_charge=50, max_charge=90,
                            internet="DSL", techsupport="Yes")
    mask = ((df["ChurnFlag"] == 0) & (df["Contract"] == "One year") & (df["tenure"] <= 40)
            & df["MonthlyCharges"].between(50, 90) & (df["InternetService"] == "DSL")
            & (df["TechSupport"] == "Yes"))
    assert {r["customerID"] for r in q.find_customers(engine, crit)} == set(df.loc[mask, "customerID"])


def test_customer_lookup(engine, df):
    person = df.iloc[0]
    found = q.customer(engine, person["customerID"])
    assert found["MonthlyCharges"] == pytest.approx(person["MonthlyCharges"])
    assert q.customer(engine, "missing") is None


@pytest.mark.parametrize("pattern", ["%", "_", "!"])
def test_search_wildcards_are_literal(engine, pattern):
    crit = q.CustomerFilter(contract="", max_tenure=72, min_charge=0, search=pattern)
    assert q.find_customers(engine, crit) == []
