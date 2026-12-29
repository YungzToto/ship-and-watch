"""Upstream dependency health: TCP or HTTP."""
import os
import socket
import urllib.request
from urllib.parse import urlparse

def run(cfg: dict):
    url = cfg.get("url") or os.environ.get(cfg.get("url_env", ""))
    
    if not url:
        return False, "No dependency URL configured", {}
    kind = cfg.get("kind", "http")
    timeout = cfg.get("timeout_seconds", 3)

    if kind == "tcp":
        parsed = urlparse(url)
        host, port = parsed.hostname, parsed.port or 6379
        
        try:
            with socket.create_connection((host, port), timeout=timeout):
                return True, f"TCP {host}:{port} reachable", {}
        except Exception as e:
            return False, f"TCP {host}:{port} unreachable: {e}", {}

    # http request
    try:
        with urllib.request.urlopen(url, timeout=timeout) as resp:
            expect = cfg.get("expect_status", 200)
            
            if resp.status != expect:
                return False, f"HTTP {resp.status} (expected {expect})", {"status": resp.status}
            return True, f"HTTP {resp.status} from {url}", {"status": resp.status}
    
    except Exception as e:
        return False, f"HTTP dependency failed: {e}", {}
