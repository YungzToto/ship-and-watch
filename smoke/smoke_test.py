#!/usr/bin/env python3
"""
YAML-driven post-deploy smoke tests.
Exits a non-zero value on any failure, which triggers the rollback in deployment.sh.
"""
import argparse
import json
import sys
import urllib.request
import urllib.error

try:
    import yaml
except ImportError:
    yaml = None


def run_test(base_url: str, t: dict) -> tuple:
    url = base_url.rstrip("/") + t["path"]
    method = t.get("method", "GET").upper()
    expect_status = t.get("expect_status", 200)

    req = urllib.request.Request(url, method=method)
    try:
        with urllib.request.urlopen(req, timeout=5) as resp:
            status = resp.status
            body = resp.read().decode("utf-8", errors="replace")
    except urllib.error.HTTPError as e:
        status = e.code
        body = ""
    except Exception as e:
        return False, f"request failed: {e}"

    if status != expect_status:
        return False, f"status {status} != {expect_status}"

    if "expect_body_contains" in t and t["expect_body_contains"] not in body:
        return False, f"body missing {t['expect_body_contains']!r}"

    if "expect_json_key" in t:
        try:
            data = json.loads(body)
            if data.get(t["expect_json_key"]) != t.get("expect_json_value"):
                return False, f"json {t['expect_json_key']} mismatch"
        except Exception as e:
            return False, f"json parse error: {e}"

    return True, f"{method} {t['path']} -> {status}"


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--config", default="config/shipwatch.yaml")
    p.add_argument("--base-url")
    args = p.parse_args()

    cfg = yaml.safe_load(open(args.config))
    smoke = cfg.get("smoke", {})
    base_url = args.base_url or smoke.get("base_url", "http://localhost:8000")

    failures = 0
    for t in smoke.get("tests", []):
        ok, msg = run_test(base_url, t)
        icon = "PASS" if ok else "FAIL"
        print(f"[{icon}] {t['name']}: {msg}")
        if not ok:
            failures += 1

    print(f"\nSmoke: {len(smoke.get('tests', [])) - failures}/{len(smoke.get('tests', []))} passed")
    sys.exit(1 if failures else 0)


if __name__ == "__main__":
    main()
