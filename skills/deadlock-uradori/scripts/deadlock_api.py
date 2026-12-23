# SPDX-License-Identifier: PolyForm-Strict-1.0.0
"""Shared fixed-host GET for public Deadlock JSON. Callers construct the path."""

from contextlib import suppress
import http.client
import os
from pathlib import Path
import sys

SKILL = Path(__file__).resolve().parents[1]
IMOZURU = SKILL / "scripts" / "imozuru"
sys.path.insert(0, str(IMOZURU))
# An embedding host may have already imported an unrelated module with the same name.
for name in ("_core", "fetch"):
    if name in sys.modules and getattr(sys.modules[name], "__file__", None) != str(IMOZURU / f"{name}.py"):
        raise ImportError(f"Conflicting {name} module. Run this CLI in an isolated Python process.")
from _core import atomic_write_bytes, topic_lock
import fetch

HOST = "api.deadlock-api.com"


class Failure(Exception):
    """A safe diagnostic for the host, without server content or local paths."""


def check_environment():
    if any(os.environ.get(k) == "1" for k in ("IMOZURU_ALLOW_PRIVATE", "IMOZURU_ALLOW_FAKE_IP")):
        raise Failure("unsafe_environment")


def get_json(path, limit):
    # Reuse the pinned upstream dialer. No URL input, redirects, proxies or credentials.
    check_environment()
    conn = None
    try:
        conn = fetch._PinnedHTTPSConnection(HOST, timeout=12)
        conn.request("GET", path, headers={
            "Accept": "application/json",
            "User-Agent": "Deadlock-Uradori/1.0 (+https://github.com/NPJigaK/deadlock-uradori)",
        })
        with conn.getresponse() as response:
            if response.status != 200:
                raise Failure(f"http_{response.status}")
            if response.headers.get_content_type() != "application/json":
                raise Failure("unexpected_content_type")
            body = response.read(limit + 1)
            if len(body) > limit or response.length:
                raise Failure("invalid_size")
            return body
    except TimeoutError:
        raise Failure("timeout")
    except fetch.UnsafeURL:
        raise Failure("destination_unavailable")
    except (OSError, http.client.HTTPException):
        raise Failure("network_error")
    finally:
        if conn is not None:
            with suppress(OSError):
                conn.close()
