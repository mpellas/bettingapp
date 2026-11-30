#!/usr/bin/env python3
"""OddsPapi v4 test client. Never prints or writes the API key."""
from __future__ import annotations

import json
import os
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from urllib.parse import urlencode, urlsplit, urlunsplit, parse_qsl

import requests

BASE = "https://api.oddspapi.io/v4"
OUT = Path("/workspace/nhl-sog/oddspapi_test")
KEY = os.environ.get("ODDSPAPI_API_KEY")
if not KEY:
    sys.stderr.write("ODDSPAPI_API_KEY is not set\n")
    sys.exit(2)

# Minimum wait between two calls to the same endpoint (seconds).
MIN_WAIT = {
    "account": 1.0,
    "markets": 1.0,
    "sports": 1.0,
    "bookmakers": 1.0,
    "tournaments": 1.0,
    "participants": 1.0,
    "languages": 1.0,
    "fixtures": 2.0,
    "settlements": 2.0,
    "fixture": 0.5,
    "odds": 0.5,
    "odds-by-tournaments": 1.0,
    "scores": 1.0,
    "historical-odds": 5.0,
    "players": 5.0,
}

_last_call: dict[str, float] = {}


def _redact(text: str) -> str:
    if not KEY:
        return text
    return text.replace(KEY, "REDACTED")


def _redact_obj(obj: Any) -> Any:
    if isinstance(obj, dict):
        out = {}
        for k, v in obj.items():
            if k in {"api_key", "apiKey", "api-key"} and isinstance(v, str):
                out[k] = "REDACTED"
            else:
                out[k] = _redact_obj(v)
        return out
    if isinstance(obj, list):
        return [_redact_obj(x) for x in obj]
    if isinstance(obj, str):
        return _redact(obj)
    return obj


def _safe_url(url: str) -> str:
    parts = urlsplit(url)
    q = [(k, "REDACTED" if k.lower() in {"apikey", "api_key"} else v) for k, v in parse_qsl(parts.query, keep_blank_values=True)]
    return urlunsplit((parts.scheme, parts.netloc, parts.path, urlencode(q, safe="+"), parts.fragment))


def _wait(endpoint: str) -> None:
    need = MIN_WAIT.get(endpoint, 1.0)
    last = _last_call.get(endpoint)
    if last is not None:
        gap = time.monotonic() - last
        if gap < need:
            time.sleep(need - gap + 0.05)


def call(endpoint: str, params: dict[str, Any] | None = None, filename: str | None = None, max_retries: int = 3) -> dict[str, Any]:
    """GET /v4/{endpoint}. Saves redacted JSON. Returns {status, data, headers, safe_url, saved}."""
    params = dict(params or {})
    # Do not include the key in the params dict we persist.
    public_params = dict(params)
    req_params = dict(params)
    req_params["apiKey"] = KEY

    last_err = None
    for attempt in range(max_retries + 1):
        _wait(endpoint)
        t0 = time.time()
        try:
            resp = requests.get(f"{BASE}/{endpoint}", params=req_params, timeout=120)
        except Exception as e:
            _last_call[endpoint] = time.monotonic()
            raise RuntimeError(_redact(str(e))) from None
        _last_call[endpoint] = time.monotonic()
        elapsed = time.time() - t0
        safe = _safe_url(resp.url)
        try:
            body = resp.json()
        except Exception:
            body = {"_non_json": _redact(resp.text[:4000])}

        body = _redact_obj(body)
        # Retry rate limits.
        err = body.get("error") if isinstance(body, dict) else None
        if resp.status_code == 429 and isinstance(err, dict) and err.get("code") == "RATE_LIMITED":
            retry_ms = int(err.get("retryMs") or 1000)
            print(f"RATE_LIMITED on /{endpoint}, waiting {retry_ms}ms then retry", flush=True)
            time.sleep(retry_ms / 1000.0 + 0.1)
            last_err = body
            continue

        record = {
            "saved_at": datetime.now(timezone.utc).isoformat(),
            "endpoint": f"/v4/{endpoint}",
            "params": public_params,
            "safe_url": safe,
            "status_code": resp.status_code,
            "elapsed_s": round(elapsed, 3),
            "response_headers": {
                k: v
                for k, v in resp.headers.items()
                if k.lower() in {"etag", "cache-control", "content-type", "content-length", "date"}
            },
            "body": body,
        }
        if filename:
            path = OUT / filename
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(json.dumps(record, indent=2, ensure_ascii=False))
            record["saved"] = str(path)
        print(
            f"GET /v4/{endpoint} status={resp.status_code} elapsed={elapsed:.2f}s "
            f"params={public_params} saved={filename or '-'}",
            flush=True,
        )
        return record

    raise RuntimeError(f"rate limited after retries: {_redact(json.dumps(last_err))}")


if __name__ == "__main__":
    # Usage: python3 _client.py account
    if len(sys.argv) < 2:
        sys.stderr.write("usage: _client.py <endpoint> [k=v ...]\n")
        sys.exit(2)
    ep = sys.argv[1]
    params = {}
    fn = None
    for a in sys.argv[2:]:
        if a.startswith("filename="):
            fn = a.split("=", 1)[1]
        else:
            k, _, v = a.partition("=")
            params[k] = v
    rec = call(ep, params, filename=fn or f"{ep}.json")
    # Print a short, redacted summary only (no full body for large payloads).
    body = rec["body"]
    if isinstance(body, dict) and "error" in body:
        print("ERROR:", json.dumps(body["error"], indent=2))
    elif isinstance(body, list):
        print(f"list length={len(body)}")
    elif isinstance(body, dict):
        print("keys:", sorted(body.keys()))
