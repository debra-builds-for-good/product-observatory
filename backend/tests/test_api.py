from fastapi.testclient import TestClient

from observatory.api import app

client = TestClient(app)


def test_health():
    h = client.get("/api/health").json()
    assert h["ok"] and h["database"] == "ready" and h["llm_available"] is False


def test_overview_and_product():
    o = client.get("/api/overview").json()
    assert len(o["products"]) == 12 and o["insights"]
    p = client.get("/api/products/yog").json()
    assert len(p["series"]) == 26 and p["penetration"]["recent"] > 0
    assert client.get("/api/products/caviar").status_code == 404


def test_segments():
    s = client.get("/api/segments").json()
    assert s["k"] == len(s["segments"]) and set(s["silhouette_by_k"]) == {str(k) for k in range(3, 9)}


def test_ask_validation_and_history():
    assert client.post("/api/ask", json={"question": "x"}).status_code == 422
    r = client.post("/api/ask", json={"question": "Any unusual weeks?", "offline": True}).json()
    assert r["mode"] == "offline" and r["trace"]
    assert client.get("/api/ask/history?limit=1").json()[0]["id"] == r["id"]


def test_evaluation_shows_the_method_improvement():
    e = client.get("/api/evaluation").json()
    proto, cur = e["anomaly_and_promotion"]["prototype"], e["anomaly_and_promotion"]["current"]
    assert cur["recall"] >= 0.8 and len(cur["false_alarms"]) < len(proto["false_alarms"])
    assert e["segmentation"]["adjusted_rand_index"] > 0.6
    assert e["benchmark"]["anomaly_and_promotion"]["current"]["false_alarms_per_100_weeks"] < 3
