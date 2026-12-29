#!/usr/bin/env python3
"""
Generic YAML-driven pre-release checker.

Reads config/shipwatch.yaml, dispatches each pre-tested entry to the
matching check implementation, prints a pass/fail report, and exits a non-zero
value if any check fails (so Jenkins stops the pipeline before the deployment).
"""

import argparse
import importlib
import json
import os
import sys
import time
from dataclasses import dataclass, asdict, field

try:
    import yaml
except ImportError:
    yaml = None


@dataclass
class CheckResult:
    name: str
    type: str
    status: str          # pass | fail | skip
    message: str
    details: dict = field(default_factory=dict)


def load_config(path: str) -> dict:
    if yaml is None:
        raise RuntimeError("PyYAML required: pip install pyyaml")
    with open(path) as f:
        return yaml.safe_load(f)


def run_check(check_cfg: dict) -> CheckResult:
    """Dispatch one check config to its implementation module."""
    kind = check_cfg.get("type", "")
    name = check_cfg.get("name", kind)
    try:
        mod = importlib.import_module(f"checks.{kind}")
        ok, msg, details = mod.run(check_cfg)
        return CheckResult(name, kind, "pass" if ok else "fail", msg, details)
    except Exception as e:
        return CheckResult(name, kind, "fail", f"Check error: {e}", {})


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--config", default="config/shipwatch.yaml")
    p.add_argument("--json-out")
    args = p.parse_args()

    cfg = load_config(args.config)
    checks = cfg.get("preflight", {}).get("checks", [])
    fail_fast = cfg.get("preflight", {}).get("fail_fast", False)

    results = []
    for c in checks:
        r = run_check(c)
        results.append(r)
        icon = "PASS" if r.status == "pass" else "FAIL"
        print(f"[{icon}] {r.name}: {r.message}")
        if r.status == "fail" and fail_fast:
            break

    failed = [r for r in results if r.status == "fail"]
    print(f"\nPreflight: {len(results) - len(failed)}/{len(results)} passed")

    if args.json_out:
        with open(args.json_out, "w") as f:
            json.dump([asdict(r) for r in results], f, indent=2)

    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
