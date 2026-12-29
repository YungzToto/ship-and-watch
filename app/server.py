"""Tiny demo API exposing health and Prometheus metrics."""
import time
from flask import Flask, jsonify, Response

app = Flask(__name__)
START_TIME = time.time()
REQUEST_COUNT = {"total": 0, "errors": 0}

@app.route("/healthz")
def healthz():
    return jsonify({"status": "ok", "uptime_seconds": round(time.time() - START_TIME, 1)})

@app.route("/api/orders")
def orders():
    REQUEST_COUNT["total"] += 1
    return jsonify({"orders": [], "count": 0})

@app.route("/metrics")
def metrics():
    uptime = time.time() - START_TIME
    body = (
        "# HELP demo_api_uptime_seconds Process uptime.\n"
        "# TYPE demo_api_uptime_seconds gauge\n"
        f"demo_api_uptime_seconds {uptime:.1f}\n"
        "# HELP http_requests_total Total HTTP requests.\n"
        "# TYPE http_requests_total counter\n"
        f'http_requests_total{{job="demo-api",status="200"}} {REQUEST_COUNT["total"]}\n'
        f'http_requests_total{{job="demo-api",status="500"}} {REQUEST_COUNT["errors"]}\n'
    )
    return Response(body, mimetype="text/plain")

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=8000)
