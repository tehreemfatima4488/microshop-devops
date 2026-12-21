import pytest
import requests

import app as frontend_app


class FakeResponse:
    def __init__(self, status_code, body):
        self.status_code = status_code
        self._body = body

    def json(self):
        return self._body


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setattr(frontend_app, "fetch_json", lambda url: (
        [{"id": 1, "name": "Laptop", "price": 950.0}] if "products" in url
        else [{"id": 1, "product_name": "Laptop", "quantity": 2, "total": 1900.0}]))
    frontend_app.app.config["TESTING"] = True
    return frontend_app.app.test_client()


def test_health(client):
    resp = client.get("/health")
    assert resp.status_code == 200
    assert resp.get_json()["service"] == "frontend"


def test_home_page_shows_products_and_orders(client):
    html = client.get("/").get_data(as_text=True)
    assert 'id="title"' in html
    assert "Laptop" in html
    assert 'id="place-order"' in html
    assert "1900.0" in html


def test_order_success_message(client, monkeypatch):
    monkeypatch.setattr(frontend_app.requests, "post",
                        lambda *a, **k: FakeResponse(201, {"id": 5}))
    resp = client.post("/order", data={"product_id": "1", "quantity": "2"})
    assert resp.status_code == 200
    assert "Order placed successfully" in resp.get_data(as_text=True)


def test_order_failure_shows_backend_error(client, monkeypatch):
    monkeypatch.setattr(frontend_app.requests, "post",
                        lambda *a, **k: FakeResponse(404, {"error": "product not found"}))
    resp = client.post("/order", data={"product_id": "99", "quantity": "1"})
    assert resp.status_code == 404
    assert "product not found" in resp.get_data(as_text=True)


def test_order_with_non_numeric_input_returns_400(client):
    resp = client.post("/order", data={"product_id": "abc", "quantity": "1"})
    assert resp.status_code == 400


def test_order_service_down_returns_503(client, monkeypatch):
    def unreachable(*a, **k):
        raise requests.ConnectionError("down")
    monkeypatch.setattr(frontend_app.requests, "post", unreachable)
    resp = client.post("/order", data={"product_id": "1", "quantity": "1"})
    assert resp.status_code == 503


def test_add_product_success(client, monkeypatch):
    monkeypatch.setattr(frontend_app.requests, "post",
                        lambda *a, **k: FakeResponse(201, {"id": 4}))
    resp = client.post("/add-product", data={"name": "Monitor", "price": "200"})
    assert "Product added" in resp.get_data(as_text=True)


def test_add_product_invalid_price(client):
    resp = client.post("/add-product", data={"name": "X", "price": "abc"})
    assert resp.status_code == 400


def test_metrics_endpoint(client):
    client.get("/health")
    assert b"http_requests_total" in client.get("/metrics").data
