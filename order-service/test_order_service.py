import psycopg2
import pytest
import requests

import app as order_app


@pytest.fixture
def client():
    order_app.app.config["TESTING"] = True
    return order_app.app.test_client()


def test_health_returns_ok(client):
    resp = client.get("/health")
    assert resp.status_code == 200
    assert resp.get_json()["service"] == "order-service"


def test_create_order_success_calculates_total(client, monkeypatch):
    monkeypatch.setattr(order_app, "fetch_product",
                        lambda pid: (200, {"id": pid, "name": "Laptop", "price": 950.0}))
    saved = {}

    def fake_save(product_id, name, quantity, total):
        saved.update(product_id=product_id, name=name, quantity=quantity, total=total)
        return {"id": 1, "product_id": product_id, "product_name": name,
                "quantity": quantity, "total": total}

    monkeypatch.setattr(order_app, "save_order", fake_save)
    resp = client.post("/orders", json={"product_id": 1, "quantity": 2})
    assert resp.status_code == 201
    assert resp.get_json()["total"] == 1900.0
    assert saved["name"] == "Laptop"


def test_create_order_unknown_product_returns_404(client, monkeypatch):
    monkeypatch.setattr(order_app, "fetch_product",
                        lambda pid: (404, {"error": "product not found"}))
    assert client.post("/orders", json={"product_id": 99, "quantity": 1}).status_code == 404


def test_product_service_down_returns_503(client, monkeypatch):
    def unreachable(pid):
        raise requests.ConnectionError("product-service is down")
    monkeypatch.setattr(order_app, "fetch_product", unreachable)
    assert client.post("/orders", json={"product_id": 1, "quantity": 1}).status_code == 503


def test_product_service_error_returns_502(client, monkeypatch):
    monkeypatch.setattr(order_app, "fetch_product", lambda pid: (500, {}))
    assert client.post("/orders", json={"product_id": 1, "quantity": 1}).status_code == 502


@pytest.mark.parametrize("payload", [
    {},
    {"product_id": "abc", "quantity": 1},
    {"product_id": 1, "quantity": 0},
    {"product_id": 1, "quantity": -3},
])
def test_create_order_rejects_invalid_input(client, payload):
    assert client.post("/orders", json=payload).status_code == 400


def test_list_orders(client, monkeypatch):
    monkeypatch.setattr(order_app, "list_orders", lambda: [{"id": 1, "total": 10.0}])
    resp = client.get("/orders")
    assert resp.status_code == 200
    assert resp.get_json()[0]["id"] == 1


def test_database_down_returns_503(client, monkeypatch):
    def broken():
        raise psycopg2.OperationalError("db down")
    monkeypatch.setattr(order_app, "list_orders", broken)
    assert client.get("/orders").status_code == 503


def test_metrics_endpoint(client):
    client.get("/health")
    assert b"http_requests_total" in client.get("/metrics").data
