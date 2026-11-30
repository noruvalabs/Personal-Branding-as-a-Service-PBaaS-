"""Shared helpers for the Week 0 proof pipeline.

Stdlib only. No step in this folder pretends to succeed: if a key is missing
or a provider call fails, the script stops and says why.
"""
import json
import os
import sys
import time
import urllib.request
import urllib.error
from pathlib import Path

PROOF_DIR = Path(__file__).resolve().parent
REPO_DIR = PROOF_DIR.parent
OUTPUT_DIR = PROOF_DIR / "output"
STATE_FILE = OUTPUT_DIR / "state.json"

HEYGEN_BASE = "https://api.heygen.com"

# HeyGen API pay-as-you-go rates, USD per finished minute, checked Nov 2026
# against HeyGen's published API price list. ESTIMATES for the proof report —
# the real charge is whatever HeyGen bills per second of output.
HEYGEN_RATE_PER_MIN = {
    "avatar_iii": 0.60,
    "avatar_iv": 4.83,
    "avatar_v": 7.20,
}


def load_env():
    """Load KEY=VALUE pairs from .env.local / .env in repo root or proof dir.

    Real environment variables win over file values. Never prints values.
    """
    for name in (".env.local", ".env"):
        for folder in (REPO_DIR, PROOF_DIR):
            path = folder / name
            if not path.exists():
                continue
            for line in path.read_text(encoding="utf-8").splitlines():
                line = line.strip()
                if not line or line.startswith("#") or "=" not in line:
                    continue
                key, _, value = line.partition("=")
                os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


def require_env(key, hint):
    load_env()
    value = os.environ.get(key, "").strip()
    if not value:
        print(f"STOP: {key} is not set. {hint}")
        print("Add it to a .env.local file in the repo root (see .env.example).")
        sys.exit(2)
    return value


def heygen_key():
    return require_env(
        "HEYGEN_API_KEY",
        "Get it from the HeyGen dashboard: Developers icon in the left sidebar -> API keys. "
        "API use is pay-as-you-go; a $5 wallet top-up is enough for this proof.",
    )


def heygen_request(method, path, body=None, key=None):
    url = HEYGEN_BASE + path
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(url, data=data, method=method)
    req.add_header("X-Api-Key", key or heygen_key())
    req.add_header("Content-Type", "application/json")
    try:
        with urllib.request.urlopen(req, timeout=120) as resp:
            return json.loads(resp.read().decode())
    except urllib.error.HTTPError as e:
        detail = e.read().decode(errors="replace")[:500]
        print(f"STOP: HeyGen returned HTTP {e.code} for {method} {path}")
        print(detail)
        sys.exit(1)
    except urllib.error.URLError as e:
        print(f"STOP: could not reach HeyGen ({e.reason}). Check the network and try again.")
        sys.exit(1)


def save_state(patch):
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    state = load_state()
    state.update(patch)
    STATE_FILE.write_text(json.dumps(state, indent=2), encoding="utf-8")
    return state


def load_state():
    if STATE_FILE.exists():
        return json.loads(STATE_FILE.read_text(encoding="utf-8"))
    return {}


def now():
    return time.strftime("%Y-%m-%d %H:%M:%S")


def estimate_cost(duration_seconds, engine):
    rate = HEYGEN_RATE_PER_MIN.get(engine)
    if rate is None or not duration_seconds:
        return None
    return round(duration_seconds / 60 * rate, 4)
