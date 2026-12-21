import json
import sys
import time
import urllib.request

CHECKS = [
    ("frontend", "http://frontend:5000/health", None),
    ("product-service", "http://product-service:5001/products", None),
    ("order-service", "http://order-service:5002/orders", None),
    ("selenium", "http://selenium:4444/status", "ready"),
]


def is_ready(url, key):
    try:
        with urllib.request.urlopen(url, timeout=3) as resp:
            if resp.status != 200:
                return False
            if key:
                return json.load(resp)["value"]["ready"] is True
            return True
    except Exception:
        return False


deadline = time.time() + 180
for name, url, key in CHECKS:
    while not is_ready(url, key):
        if time.time() > deadline:
            print("TIMEOUT waiting for", name)
            sys.exit(1)
        time.sleep(3)
    print(name, "ready")
