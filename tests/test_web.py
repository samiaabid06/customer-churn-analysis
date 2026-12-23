import csv
import io

import pytest

from web import create_app


def _csv(response):
    return list(csv.DictReader(io.StringIO(response.text.lstrip("\ufeff"))))


@pytest.mark.parametrize("url, expected", [
    ("/", "1,869 of 7,043 customers have left"),
    ("/", "$139,131"),
    ("/", "30.5%"),
    ("/?contract=Two+year", "48 of 1,695 customers have left"),
    ("/?contract=Month-to-month&internet=Fiber+optic", "1,162 of 2,128 customers have left"),
    ("/?payment=Electronic+check", "of 2,365 customers have left"),
    ("/?tenure=0-12", "of 2,186 customers have left"),
    ("/summary", "Churn is costing $139,131 a month"),
    ("/summary", "Recommended actions"),
    ("/segments", "Highest-churn segment: 54.6%"),
    ("/segments?first=gender&second=gender", "Choose two different groupings"),
    ("/segments?min_size=5000", "No segment has 5,000 customers"),
    ("/segments?contract=Two+year&first=InternetService&second=PaymentMethod&min_size=30", "Segment matrix"),
    ("/customers", "265 active customers match"),
    ("/customers?max_tenure=0&min_charge=120", "No active customers match"),
    ("/customers?q=ZZZZ", "No active customer ID contains"),
    ("/method", "How these numbers are made"),
    ("/method", "Wilson score interval"),
])
def test_pages(client, url, expected):
    response = client.get(url)
    assert response.status_code == 200
    assert expected in response.text


def test_filters_that_select_nobody_show_an_empty_state(client):
    response = client.get("/?contract=Two+year&tenure=0-12&internet=Fiber+optic&payment=Mailed+check")
    assert response.status_code == 200
    assert "No customers match these filters" in response.text
    assert "Clear filters" in response.text


@pytest.mark.parametrize("url", [
    "/?contract=' OR 1=1 --", "/?tenure=<script>", "/segments?first=DROP&min_size=abc&sort=evil",
    "/customers?page=-4&max_tenure=nan&min_charge=inf", "/customers?page=99999",
    "/customers?q=%25' OR '1'='1", "/customers?tier=Extreme&sort=1;drop", "/customers?ids=;;,<x>",
    "/customers?min_charge=100&max_charge=20",
])
def test_bad_input_is_handled(client, url):
    response = client.get(url)
    assert response.status_code == 200
    assert "<script>" not in response.text


def test_unknown_filter_value_is_ignored(client):
    assert "1,869 of 7,043 customers have left" in client.get("/?contract=Lifetime").text


def test_search_finds_a_customer_by_partial_id(client, df):
    active = df[df["ChurnFlag"] == 0].iloc[0]["customerID"]
    response = client.get(f"/customers?contract=all&max_tenure=72&min_charge=0&q={active[-5:].lower()}")
    assert active in response.text


def test_search_drops_characters_ids_never_contain(client):
    # "%" is stripped, so the search is empty and every active customer is listed.
    assert "5,174 active customers match" in client.get("/customers?contract=all&max_tenure=72&min_charge=0&q=%25").text


def test_csv_has_every_matching_customer(client):
    response = client.get("/customers.csv")
    rows = _csv(response)
    assert response.mimetype == "text/csv"
    assert "attachment" in response.headers["Content-Disposition"]
    assert response.headers["X-Row-Count"] == "265"
    assert len(rows) == len({r["Customer ID"] for r in rows}) == 265
    assert {"Risk tier", "Segment churn rate (%)", "Monthly charge ($)"} <= set(rows[0])


def test_csv_respects_every_filter(client, df):
    url = ("/customers.csv?contract=all&max_tenure=72&min_charge=0&internet=DSL"
           "&payment=Mailed+check&techsupport=Yes")
    rows = _csv(client.get(url))
    mask = ((df["ChurnFlag"] == 0) & (df["InternetService"] == "DSL")
            & (df["PaymentMethod"] == "Mailed check") & (df["TechSupport"] == "Yes"))
    assert {r["Customer ID"] for r in rows} == set(df.loc[mask, "customerID"])


def test_csv_of_selected_customers(client, df):
    ids = list(df[df["ChurnFlag"] == 0]["customerID"][:3])
    churned = df[df["ChurnFlag"] == 1]["customerID"].iloc[0]
    url = f"/customers.csv?contract=all&max_tenure=72&min_charge=0&ids={','.join(ids + [churned])}"
    response = client.get(url)
    assert {r["Customer ID"] for r in _csv(response)} == set(ids)  # churned customers never exported
    assert "selected" in response.headers["Content-Disposition"]


def test_empty_csv_still_has_a_header(client):
    rows = client.get("/customers.csv?max_tenure=0&min_charge=120").text.strip().splitlines()
    assert len(rows) == 1 and rows[0].lstrip("\ufeff").startswith("Customer ID")


def test_report_csv_has_headline_figures(client):
    rows = _csv(client.get("/report.csv"))
    headline = {r["Group"]: r["Value"] for r in rows if r["Section"] == "Headline"}
    assert headline["Total customers"] == "7043"
    assert headline["Churned customers"] == "1869"
    assert headline["Monthly revenue lost ($)"] == "139130.85"
    tiers = [r for r in rows if r["Section"] == "Active customers by risk tier"]
    assert sum(int(r["Customers"]) for r in tiers) == 5174


def test_customer_profile(client, df):
    person = df[df["ChurnFlag"] == 0].iloc[0]
    response = client.get(f"/customers/{person['customerID']}")
    assert response.status_code == 200
    assert person["customerID"] in response.text
    assert "How similar customers behaved" in response.text


def test_churned_customer_has_no_profile(client, df):
    churned = df[df["ChurnFlag"] == 1].iloc[0]["customerID"]
    response = client.get(f"/customers/{churned}")
    assert response.status_code == 404
    assert "already left" in response.text


@pytest.mark.parametrize("path", ["/customers/NOPE-00000", "/customers/%3Cscript%3E"])
def test_unknown_customer(client, path):
    assert client.get(path).status_code == 404


def test_back_link_cannot_point_off_site(client, df):
    person = df[df["ChurnFlag"] == 0].iloc[0]["customerID"]
    response = client.get(f"/customers/{person}?back=https://evil.example/")
    assert "evil.example" not in response.text


def test_health(client):
    data = client.get("/health").get_json()
    assert data["status"] == "ok" and data["customers"] == 7043
    assert data["row_count"] == "7043"


def test_security_headers(client):
    headers = client.get("/").headers
    assert headers["X-Content-Type-Options"] == "nosniff"
    assert "default-src 'self'" in headers["Content-Security-Policy"]


@pytest.mark.parametrize("name", ["style.css", "app.js", "icon.svg", "fonts/archivo.woff2"])
def test_static_files(client, name):
    response = client.get(f"/static/{name}")
    assert response.status_code == 200 and response.data


def test_unknown_page(client):
    response = client.get("/nothing")
    assert response.status_code == 404
    assert "This page does not exist" in response.text


def test_empty_database_explains_what_to_do(tmp_path):
    app = create_app(f"sqlite:///{(tmp_path / 'empty.db').as_posix()}")
    response = app.test_client().get("/")
    assert response.status_code == 503
    assert "run_pipeline.py" in response.text
