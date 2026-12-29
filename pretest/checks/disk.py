"""Disk space check."""
import shutil

def run(cfg: dict):
    path = cfg.get("path", "/")
    min_pct = cfg.get("min_free_percent", 10)
    usage = shutil.disk_usage(path)
    free_pct = (usage.free / usage.total) * 100
    
    if free_pct < min_pct:
        return False, f"Only {free_pct:.1f}% free on {path} (need {min_pct}%)", {"free_percent": round(free_pct, 1)}
    return True, f"{free_pct:.1f}% free on {path}", {"free_percent": round(free_pct, 1)}
