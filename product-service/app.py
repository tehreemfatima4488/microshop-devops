import os
import time

import psycopg2
from flask import Flask, jsonify, request
from prometheus_client import (CONTENT_TYPE_LATEST, Counter, Histogram,
                               generate_latest)

SERVICE = "product-service"
VERSION = os.environ.get("APP_VERSION", "v1")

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
                "CREATE TABLE IF NOT EXISTS products ("
                "id SERIAL PRIMARY KEY, name TEXT NOT NULL, "
                "price NUMERIC(10,2) NOT NULL)")
            cur.execute("SELECT COUNT(*) FROM products")
            if cur.fetchone()[0] == 0:
                cur.execute("INSERT INTO products (name, price) VALUES "
                            "('Laptop', 950.00), ('Mouse', 15.50), ('Keyboard', 45.00)")
    finally:
        conn.close()
    _table_ready = True


def list_products():
    ensure_table()
    conn = get_conn()
    try:
        with conn, conn.cursor() as cur:
            cur.execute("SELECT id, name, price FROM products ORDER BY id")
            return [{"id": r[0], "name": r[1], "price": float(r[2])} for r in cur.fetchall()]
    finally:
        conn.close()


def get_product(product_id):
    ensure_table()
    conn = get_conn()
    try:
        with conn, conn.cursor() as cur:
            cur.execute("SELECT id, name, price FROM products WHERE id = %s", (product_id,))
            r = cur.fetchone()
            return {"id": r[0], "name": r[1], "price": float(r[2])} if r else None
    finally:
        conn.close()


def add_product(name, price):
    ensure_table()
    conn = get_conn()
    try:
        with conn, conn.cursor() as cur:
            cur.execute("INSERT INTO products (name, price) VALUES (%s, %s) RETURNING id",
                        (name, price))
            return {"id": cur.fetchone()[0], "name": name, "price": float(price)}
    finally:
        conn.close()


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


@app.route("/products", methods=["GET"])
def products():
    try:
        return jsonify(list_products())
    except psycopg2.Error as exc:
        return jsonify(error="database unavailable", detail=str(exc)), 503


@app.route("/products/<int:product_id>", methods=["GET"])
def product(product_id):
    try:
        item = get_product(product_id)
    except psycopg2.Error as exc:
        return jsonify(error="database unavailable", detail=str(exc)), 503
    if item is None:
        return jsonify(error="product not found"), 404
    return jsonify(item)


@app.route("/products", methods=["POST"])
def create_product():
    data = request.get_json(silent=True) or {}
    name = data.get("name")
    price = data.get("price")
    if not name or not isinstance(price, (int, float)) or price <= 0:
        return jsonify(error="name and positive numeric price are required"), 400
    try:
        return jsonify(add_product(name, price)), 201
    except psycopg2.Error as exc:
        return jsonify(error="database unavailable", detail=str(exc)), 503


@app.route("/cpu")
def cpu():
    # Deliberately CPU-heavy endpoint, used later to trigger the HPA.
    return jsonify(result=sum(i * i for i in range(1000000)))


@app.route("/metrics")
def metrics():
    return generate_latest(), 200, {"Content-Type": CONTENT_TYPE_LATEST}


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5001)
