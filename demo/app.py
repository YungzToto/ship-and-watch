"""
Ship & Watch — Live Interactive Demo.

Runs the pipeline as a simulation as follows:
  1. Preflight checks (DB, env config, disk, dependencies)
  2. Docker build + deploy
  3. Smoke tests
  4. Automatic rollback on failure
  5. Grafana-style monitoring dashboard (uptime, latency, errors, deploy history)

It also loads the actual config/shipwatch.yaml from the repo so the demo
reflects real YAML-driven configuration.
"""

import copy
import os
import time
import yaml
from flask import Flask, jsonify, render_template

app = Flask(__name__, template_folder="templates")

ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
YAML_PATH = os.path.join(ROOT_DIR, "config", "shipwatch.yaml")

# Load the real YAML config if present; otherwise use embedded fallback
def load_yaml_config():
    if os.path.exists(YAML_PATH):
        with open(YAML_PATH) as f:
            return yaml.safe_load(f) or {}
    return {}

CONFIG = load_yaml_config()

# In-memory state representing the "cluster"
STATE = {
    "current_tag": "v1.0.0",
    "last_good_tag": "v1.0.0",
    "deploy_history": [
        {"tag": "v1.0.0", "timestamp": "2026-12-29T09:00:00Z", "status": "SUCCESS", "duration_s": 14.2}
    ],
    "metrics": {
        "uptime_pct": 99.98,
        "p95_latency_ms": 142,
        "error_rate_pct": 0.12,
        "requests_per_min": 420,
    },
    "alert_triggered": None,
    "logs": [
        "[09:00:00] Initialized Ship & Watch demo environment",
        "[09:00:04] Loaded config/shipwatch.yaml (5 preflight checks, 3 smoke tests)",
        "[09:00:08] Active version: v1.0.0 (last known good)",
    ],
}

def log(msg: str):
    ts = time.strftime("%H:%M:%S", time.gmtime())
    STATE["logs"].append(f"[{ts}] {msg}")
    if len(STATE["logs"]) > 60:
        STATE["logs"] = STATE["logs"][-60:]

def run_preflight(flavor: str):
    """Simulate preflight checks based on the requested release flavor."""
    results = []
    # Good release: all pass
    # Bad config release: JWT_SECRET is changeme -> config check fails
    # Bad smoke release: preflight passes, but runtime endpoint returns 500
    results.append({
        "name": "Postgres reachable and schema current",
        "type": "database",
        "status": "pass",
        "message": "Postgres 16.2 reachable; required tables present",
    })
    if flavor == "bad_config":
        results.append({
            "name": "Required env vars present",
            "type": "config",
            "status": "fail",
            "message": "Forbidden/insecure value for JWT_SECRET: 'changeme'",
        })
    else:
        results.append({
            "name": "Required env vars present",
            "type": "config",
            "status": "pass",
            "message": "All required env vars present and valid",
        })

    results.append({
        "name": "Host disk headroom",
        "type": "disk",
        "status": "pass",
        "message": "42.3% free on / (minimum 15%)",
    })
    results.append({
        "name": "Redis upstream healthy",
        "type": "dependency",
        "status": "pass",
        "message": "TCP redis:6379 reachable",
    })
    results.append({
        "name": "Auth service healthy",
        "type": "dependency",
        "status": "pass",
        "message": "HTTP 200 from http://auth:9000/healthz",
    })
    return results

def run_smoke_tests(flavor: str):
    """Simulate smoke tests against the newly deployed version."""
    if flavor == "bad_smoke":
        return [
            {"name": "health endpoint returns 200", "status": "pass", "message": "GET /healthz -> 200"},
            {"name": "metrics endpoint exposes prometheus format", "status": "pass", "message": "GET /metrics -> 200"},
            {"name": "can list orders (smoke read)", "status": "fail", "message": "status 500 != 200 (NullPointerException in OrderService)"},
        ]
    
    return [
        {"name": "health endpoint returns 200", "status": "pass", "message": "GET /healthz -> 200"},
        {"name": "metrics endpoint exposes prometheus format", "status": "pass", "message": "GET /metrics -> 200"},
        {"name": "can list orders (smoke read)", "status": "pass", "message": "GET /api/orders -> 200"},
    ]

@app.route("/")
def index():
    return render_template("index.html", config=CONFIG)

@app.route("/api/state")
def get_state():
    return jsonify({
        "state": STATE,
        "config_summary": {
            "service": CONFIG.get("service", {}).get("name", "demo-api"),
            "preflight_count": len(CONFIG.get("preflight", {}).get("checks", [])),
            "smoke_count": len(CONFIG.get("smoke", {}).get("tests", [])),
            "alert_count": len(CONFIG.get("monitoring", {}).get("alerts", [])),
        },
    })

@app.route("/api/deploy/<flavor>", methods=["POST"])
def deploy(flavor):
    """
    flavors:
      - good: v1.0.2 healthy release
      - bad_config: v1.0.2 fails preflight (stops before deploy)
      - bad_smoke: v1.0.2 deploys, fails smoke tests, triggers auto-rollback
    """
    tag = "v1.0.2" if flavor == "good" else f"v1.0.2-{flavor}"
    log(f"=== Starting release pipeline for {tag} ===")

    # 1. Pre-testing
    preflight_results = run_preflight(flavor)
    preflight_failed = any(r["status"] == "fail" for r in preflight_results)
    for r in preflight_results:
        log(f"[PREFLIGHT {'PASS' if r['status']=='pass' else 'FAIL'}] {r['name']}: {r['message']}")

    if preflight_failed:
        log("Pipeline aborted at preflight stage. No deployment occurred.")
        STATE["deploy_history"].append({
            "tag": tag,
            "timestamp": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            "status": "ABORTED_PREFLIGHT",
            "duration_s": 3.1,
        })
        return jsonify({
            "stage_reached": "preflight",
            "preflight": preflight_results,
            "smoke": [],
            "rolled_back": False,
            "current_tag": STATE["current_tag"],
            "logs": STATE["logs"][-15:],
        })

    # 2. Deploy
    log(f"[DEPLOY] Building image demo-api:{tag} and starting container...")
    STATE["current_tag"] = tag
    time.sleep(0.2)
    log(f"[DEPLOY] {tag} is running; waiting for health endpoint...")

    # 3. Smoke
    smoke_results = run_smoke_tests(flavor)
    smoke_failed = any(r["status"] == "fail" for r in smoke_results)
    for r in smoke_results:
        log(f"[SMOKE {'PASS' if r['status']=='pass' else 'FAIL'}] {r['name']}: {r['message']}")

    rolled_back = False
    if smoke_failed:
        previous = STATE["last_good_tag"]
        log(f"!! Smoke tests failed. Triggering automatic rollback to {previous}...")
        STATE["current_tag"] = previous
        rolled_back = True
        STATE["alert_triggered"] = {
            "name": "DeploymentRollbackTriggered",
            "severity": "critical",
            "summary": f"Release {tag} failed smoke tests and was rolled back to {previous}",
        }
        log(f"==> Rollback complete. Active version is {STATE['current_tag']}.")
        STATE["deploy_history"].append({
            "tag": tag,
            "timestamp": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            "status": "ROLLED_BACK",
            "duration_s": 11.4,
        })
    else:
        STATE["last_good_tag"] = tag
        STATE["alert_triggered"] = None
        STATE["metrics"]["uptime_pct"] = 100.0
        STATE["metrics"]["p95_latency_ms"] = 118
        STATE["metrics"]["error_rate_pct"] = 0.05
        log(f"==> Release {tag} passed smoke tests and is recorded as last_good_tag.")
        STATE["deploy_history"].append({
            "tag": tag,
            "timestamp": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            "status": "SUCCESS",
            "duration_s": 12.8,
        })

    return jsonify({
        "stage_reached": "smoke",
        "preflight": preflight_results,
        "smoke": smoke_results,
        "rolled_back": rolled_back,
        "current_tag": STATE["current_tag"],
        "last_good_tag": STATE["last_good_tag"],
        "alert": STATE["alert_triggered"],
        "metrics": STATE["metrics"],
        "logs": STATE["logs"][-20:],
    })

@app.route("/healthz")
def healthz():
    return jsonify({"status": "ok"})

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", port=port, debug=False)
