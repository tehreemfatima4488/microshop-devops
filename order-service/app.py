import os
import time

import psycopg2
import requests
from flask import Flask, jsonify, request
from prometheus_client import (CONTENT_TYPE_LATEST, Counter, Histogram,
                               generate_latest)

SERVICE = "order-service"
VERSION = os.environ.get("APP_VERSION", "v1")
PRODUCT_SERVICE_URL = os.environ.get("PRODUCT_SERVICE_URL", "http://product-service:5001")

app = Flask(__name__)

REQUESTS = Counter("http_requests_total", "Total HTTP requests",
                   ["service", "method", "endpoint", "status"])
LATENCY = Histogram("http_request_duration_seconds", "Request latency in seconds",
                    ["service", "endpoint"])

_table_ready = False


def get_conn():
    return psycopg2.connect(
        host=os.environ.get("DB_HOST", "postgres"),
        dbname=os.environ.get("DB_NAME", "microshop"),
        user=os.environ.get("DB_USER", "microshop"),
        password=os.environ.get("DB_PASSWORD", "microshop"),
        connect_timeout=3,
    )


def ensure_table():
    global _table_ready
    if _table_ready:
        return
    conn = get_conn()
    try:
        with conn, conn.cursor() as cur:
            cur.execute(
                "CREATE TABLE IF NOT EXISTS orders ("
                "id SERIAL PRIMARY KEY, product_id INTEGER NOT NULL, "
                "product_name TEXT NOT NULL, quantity INTEGER NOT NULL, "
                "total NUMERIC(10,2) NOT NULL, "
                "created_at TIMESTAMP DEFAULT NOW())")
    finally:
        conn.close()
    _table_ready = True


def list_orders():
    ensure_table()
    conn = get_conn()
    try:
        with conn, conn.cursor() as cur:
            cur.execute("SELECT id, product_id, product_name, quantity, total "
                        "FROM orders ORDER BY id DESC")
            return [{"id": r[0], "product_id": r[1], "product_name": r[2],
                     "quantity": r[3], "total": float(r[4])} for r in cur.fetchall()]
    finally:
        conn.close()


def save_order(product_id, product_name, quantity, total):
    ensure_table()
    conn = get_conn()
    try:
        with conn, conn.cursor() as cur:
            cur.execute("INSERT INTO orders (product_id, product_name, quantity, total) "
                        "VALUES (%s, %s, %s, %s) RETURNING id",
                        (product_id, product_name, quantity, total))
            return {"id": cur.fetchone()[0], "product_id": product_id,
                    "product_name": product_name, "quantity": quantity,
                    "total": float(total)}
    finally:
        conn.close()


def fetch_product(product_id):
    """Ask product-service for a product. Returns (status_code, json)."""
    resp = requests.get(f"{PRODUCT_SERVICE_URL}/products/{product_id}", timeout=3)
    return resp.status_code, resp.json()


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


@app.route("/health")
def health():
    return jsonify(status="ok", service=SERVICE, version=VERSION)


@app.route("/orders", methods=["GET"])
def orders():
    try:
        return jsonify(list_orders())
    except psycopg2.Error as exc:
        return jsonify(error="database unavailable", detail=str(exc)), 503


@app.route("/orders", methods=["POST"])
def create_order():
    data = request.get_json(silent=True) or {}
    product_id = data.get("product_id")
    quantity = data.get("quantity", 1)
    if not isinstance(product_id, int) or not isinstance(quantity, int) or quantity < 1:
        return jsonify(error="product_id and a positive integer quantity are required"), 400

    try:
        status, product = fetch_product(product_id)
    except requests.RequestException:
        return jsonify(error="product-service unavailable"), 503
    if status == 404:
        return jsonify(error="product not found"), 404
    if status != 200:
        return jsonify(error="product-service error"), 502

    total = round(product["price"] * quantity, 2)
    try:
        return jsonify(save_order(product_id, product["name"], quantity, total)), 201
    except psycopg2.Error as exc:
        return jsonify(error="database unavailable", detail=str(exc)), 503


@app.route("/metrics")
def metrics():
    return generate_latest(), 200, {"Content-Type": CONTENT_TYPE_LATEST}


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5002)
