"""Config env validation check."""
import os


def run(cfg: dict):
    missing = [k for k in cfg.get("required_env", []) if not os.environ.get(k)]
    if missing:
        return False, f"Missing env vars: {', '.join(missing)}", {"missing": missing}

    forbidden = cfg.get("forbidden_values", {})
    bad = []
    for k, values in forbidden.items():
        val = os.environ.get(k, "")
        if val in values:
            bad.append(k)
    if bad:
        return False, f"Forbidden/insecure values for: {', '.join(bad)}", {"bad": bad}

    return True, "All required env vars present and valid", {}
