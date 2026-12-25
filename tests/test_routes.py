import re

VALID = {"name": "Maruti Suzuki Swift", "company": "Maruti", "year": 2019,
         "kms_driven": 100, "fuel_type": "Petrol"}


def test_pages_render(client):
    for path in ["/", "/predict", "/dataset", "/analytics", "/model-performance", "/about"]:
        r = client.get(path)
        assert r.status_code == 200, path
        assert b"Traceback" not in r.data


def test_home_shows_dynamic_stats(client):
    html = client.get("/").get_data(as_text=True)
    assert "816" in html and "Cleaned listings" in html


def test_api_predict_success(client):
    r = client.post("/api/predict", json=VALID)
    body = r.get_json()
    assert r.status_code == 200 and body["success"] is True
    assert body["predicted_price"] > 0
    assert body["formatted_price"].startswith("₹")


def test_api_predict_invalid(client):
    for change in ({"year": "x"}, {"kms_driven": -1}, {"name": "Nope"}, {"fuel_type": "Steam"}):
        r = client.post("/api/predict", json={**VALID, **change})
        assert r.status_code == 400 and r.get_json()["success"] is False


def test_api_predict_bad_requests(client):
    assert client.post("/api/predict", data="x=1").status_code == 415
    r = client.post("/api/predict", data="{broken", content_type="application/json")
    assert r.status_code == 400
    assert client.get("/api/predict").status_code == 405


def test_lookup_apis(client):
    assert "Maruti" in client.get("/api/companies").get_json()["companies"]
    assert "Petrol" in client.get("/api/fuel-types").get_json()["fuel_types"]
    models = client.get("/api/models").get_json()
    assert "Maruti Suzuki Swift" in models["models"]


def test_dataset_api_filter_sort_paginate(client):
    d = client.get("/api/dataset?per_page=10&sort=Price&order=asc&company=Maruti&fuel_type=Petrol").get_json()
    assert d["success"] and len(d["rows"]) <= 10
    assert all(r["company"] == "Maruti" and r["fuel_type"] == "Petrol" for r in d["rows"])
    prices = [r["Price"] for r in d["rows"]]
    assert prices == sorted(prices)
    all_rows = client.get("/api/dataset?per_page=100").get_json()
    assert all_rows["total"] == 816 and all_rows["pages"] == 9
    ranged = client.get("/api/dataset?price_min=100000&price_max=200000&year_min=2010").get_json()
    assert all(100000 <= r["Price"] <= 200000 and r["year"] >= 2010 for r in ranged["rows"])
    assert client.get("/api/dataset?search=swift").get_json()["total"] > 0
    assert client.get("/api/dataset?page=abc&per_page=zzz").status_code == 200


def test_analytics_api(client):
    d = client.get("/api/analytics").get_json()
    for key in ("avg_price_by_company", "count_by_company", "avg_price_by_fuel", "price_vs_kms",
                "price_vs_year", "price_distribution", "top_models"):
        assert key in d
    assert len(d["top_models"]["labels"]) == 10


def test_download_dataset(client):
    r = client.get("/download-dataset")
    assert r.status_code == 200 and r.mimetype == "text/csv"
    assert b"name,company,year,Price,kms_driven,fuel_type" in r.data


def test_form_post_requires_csrf_and_works_with_token(client):
    assert client.post("/predict", data=VALID).status_code == 400
    html = client.get("/predict").get_data(as_text=True)
    token = re.search(r'name="csrf_token" value="([^"]+)"', html).group(1)
    r = client.post("/predict", data={**VALID, "csrf_token": token})
    assert r.status_code == 200 and "Estimated Market Value" in r.get_data(as_text=True)
    bad = client.post("/predict", data={**VALID, "kms_driven": "-3", "csrf_token": token})
    assert bad.status_code == 400 and "negative" in bad.get_data(as_text=True)


def test_error_pages_hide_internals(client):
    r = client.get("/nope")
    assert r.status_code == 404 and b"Traceback" not in r.data
    assert client.get("/api/nope").get_json()["success"] is False


def test_train_endpoint_protected(client):
    assert client.post("/train").status_code == 403
    assert client.post("/train", headers={"X-Admin-Token": "wrong"}).status_code == 403
    assert client.get("/train").status_code == 405


def test_models_not_exposed_statically(client):
    assert client.get("/static/../models/LinearRegressionModel.pkl").status_code == 404
    assert client.get("/models/LinearRegressionModel.pkl").status_code == 404
