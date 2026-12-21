import os
import time

import requests
from flask import Flask, render_template_string, request
from prometheus_client import (CONTENT_TYPE_LATEST, Counter, Histogram,
                               generate_latest)

SERVICE = "frontend"
VERSION = os.environ.get("APP_VERSION", "v1")
PRODUCT_URL = os.environ.get("PRODUCT_SERVICE_URL", "http://product-service:5001")
ORDER_URL = os.environ.get("ORDER_SERVICE_URL", "http://order-service:5002")

app = Flask(__name__)

REQUESTS = Counter("http_requests_total", "Total HTTP requests",
                   ["service", "method", "endpoint", "status"])
LATENCY = Histogram("http_request_duration_seconds", "Request latency in seconds",
                    ["service", "endpoint"])

PAGE = """
<!doctype html>
<html>
<head><meta charset="utf-8"><title>MicroShop</title></head>
<body style="font-family:sans-serif;max-width:760px;margin:20px auto">
  <h1 id="title">MicroShop</h1>
  <p id="version">Version: {{ version }}</p>
  <div id="message">{{ message }}</div>

  <h2>Products</h2>
  <table id="products" border="1" cellpadding="6">
    <tr><th>ID</th><th>Name</th><th>Price</th></tr>
    {% for p in products %}
    <tr class="product-row"><td>{{ p.id }}</td><td>{{ p.name }}</td><td>{{ p.price }}</td></tr>
    {% endfor %}
  </table>

  <h2>Add product</h2>
  <form id="add-product-form" method="post" action="/add-product">
    <input id="name" name="name" placeholder="Name" required>
    <input id="price" name="price" type="number" step="0.01" placeholder="Price" required>
    <button id="add-product" type="submit">Add product</button>
  </form>

  <h2>Place order</h2>
  <form id="order-form" method="post" action="/order">
    <input id="product_id" name="product_id" type="number" min="1" placeholder="Product ID" required>
    <input id="quantity" name="quantity" type="number" min="1" value="1" required>
    <button id="place-order" type="submit">Place order</button>
  </form>

  <h2>Orders</h2>
  <table id="orders" border="1" cellpadding="6">
    <tr><th>ID</th><th>Product</th><th>Qty</th><th>Total</th></tr>
    {% for o in orders %}
    <tr class="order-row"><td>{{ o.id }}</td><td>{{ o.product_name }}</td><td>{{ o.quantity }}</td><td>{{ o.total }}</td></tr>
    {% endfor %}
  </table>
</body>
</html>
"""


def fetch_json(url):
    try:
        resp = requests.get(url, timeout=3)
        return resp.json() if resp.status_code == 200 else []
    except requests.RequestException:
        return []


def render(message=""):
    return render_template_string(
        PAGE, version=VERSION, message=message,
        products=fetch_json(f"{PRODUCT_URL}/products"),
        orders=fetch_json(f"{ORDER_URL}/orders"))


@app.before_request
def start_timer():
    request._start = time.time()


@app.after_request
def record_metrics(response):
    endpoint = request.url_rule.rule if request.url_rule else "unknown"
    if endpoint != "/metrics":
        REQUESTS.labels(SERVICE, request.method, endpoint, response.status_code).inc()
        LATENCY.labels(SERVICE, endpoint).observe(time.time() - request._start)
    return response


@app.route("/")
def index():
    return render()


@app.route("/add-product", methods=["POST"])
def add_product():
    try:
        price = float(request.form.get("price", ""))
    except ValueError:
        return render("Invalid price"), 400
    try:
        resp = requests.post(f"{PRODUCT_URL}/products",
                             json={"name": request.form.get("name", ""), "price": price},
                             timeout=3)
    except requests.RequestException:
        return render("Product service unavailable"), 503
    if resp.status_code == 201:
        return render("Product added")
    return render("Could not add product"), resp.status_code


@app.route("/order", methods=["POST"])
def order():
    try:
        payload = {"product_id": int(request.form.get("product_id", "")),
                   "quantity": int(request.form.get("quantity", "1"))}
    except ValueError:
        return render("Invalid order data"), 400
    try:
        resp = requests.post(f"{ORDER_URL}/orders", json=payload, timeout=5)
    except requests.RequestException:
        return render("Order service unavailable"), 503
    if resp.status_code == 201:
        return render("Order placed successfully")
    return render("Order failed: " + resp.json().get("error", "unknown error")), resp.status_code


@app.route("/health")
def health():
    return {"status": "ok", "service": SERVICE, "version": VERSION}


@app.route("/metrics")
def metrics():
    return generate_latest(), 200, {"Content-Type": CONTENT_TYPE_LATEST}


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000)
