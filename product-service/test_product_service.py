import psycopg2
import pytest

import app as product_app


@pytest.fixture
def client():
    product_app.app.config["TESTING"] = True
    return product_app.app.test_client()


def test_health_returns_ok(client):
    resp = client.get("/health")
    assert resp.status_code == 200
    assert resp.get_json()["status"] == "ok"
    assert resp.get_json()["service"] == "product-service"


def test_list_products(client, monkeypatch):
    monkeypatch.setattr(product_app, "list_products",
                        lambda: [{"id": 1, "name": "Laptop", "price": 950.0}])
    resp = client.get("/products")
    assert resp.status_code == 200
    assert resp.get_json()[0]["name"] == "Laptop"


def test_get_product_found(client, monkeypatch):
    monkeypatch.setattr(product_app, "get_product",
                        lambda pid: {"id": pid, "name": "Mouse", "price": 15.5})
    resp = client.get("/products/2")
    assert resp.status_code == 200
    assert resp.get_json()["id"] == 2


def test_get_product_not_found(client, monkeypatch):
    monkeypatch.setattr(product_app, "get_product", lambda pid: None)
    assert client.get("/products/999").status_code == 404


def test_create_product_success(client, monkeypatch):
    monkeypatch.setattr(product_app, "add_product",
                        lambda name, price: {"id": 4, "name": name, "price": price})
    resp = client.post("/products", json={"name": "Monitor", "price": 200})
    assert resp.status_code == 201
    assert resp.get_json()["name"] == "Monitor"


@pytest.mark.parametrize("payload", [
    {},
    {"name": "NoPrice"},
    {"name": "BadPrice", "price": "abc"},
    {"name": "Negative", "price": -5},
])
def test_create_product_rejects_invalid_input(client, payload):
    assert client.post("/products", json=payload).status_code == 400


def test_database_down_returns_503(client, monkeypatch):
    def broken():
        raise psycopg2.OperationalError("db down")
    monkeypatch.setattr(product_app, "list_products", broken)
    assert client.get("/products").status_code == 503


def test_metrics_endpoint_exposes_counters(client):
    client.get("/health")
    resp = client.get("/metrics")
    assert resp.status_code == 200
    assert b"http_requests_total" in resp.data
