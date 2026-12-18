#!/usr/bin/env python3
"""
Multi-component cloud native homework - Python component.

Two operating modes, selected with the APP_MODE environment variable:
  server          - Flask HTTP server exposing the API endpoints
  load-generator  - periodically sends /api/compute requests to the backend
"""

import logging
import os
import socket
import sys
import time
from concurrent.futures import ThreadPoolExecutor

import requests
from flask import Flask, jsonify, request

APP_MODE = os.getenv("APP_MODE", "server")
APP_VERSION = os.getenv("APP_VERSION", "1.0")
APP_MESSAGE = os.getenv("APP_MESSAGE", "Hello from Python 2.0 - NVC5PP")
MAX_COMPUTE_SECONDS = 15

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(message)s",
    stream=sys.stdout,
)
log = logging.getLogger("app")

app = Flask(__name__)


def is_prime(n):
    if n < 2:
        return False
    if n % 2 == 0:
        return n == 2
    i = 3
    while i * i <= n:
        if n % i == 0:
            return False
        i += 2
    return True


def burn_cpu(seconds):
    """Count prime numbers for the given duration. Pure CPU work."""
    deadline = time.monotonic() + seconds
    candidate = 2
    found = 0
    while time.monotonic() < deadline:
        for _ in range(200):
            if is_prime(candidate):
                found += 1
            candidate += 1
    return found


@app.get("/api/message")
def api_message():
    return jsonify(message=APP_MESSAGE, application="Kubernetes homework")


@app.get("/api/info")
def api_info():
    return jsonify(hostname=socket.gethostname(), version=APP_VERSION)


@app.get("/api/compute")
def api_compute():
    try:
        seconds = float(request.args.get("seconds", 5))
    except ValueError:
        seconds = 5.0
    seconds = max(0.1, min(seconds, MAX_COMPUTE_SECONDS))
    started = time.monotonic()
    result = burn_cpu(seconds)
    return jsonify(
        hostname=socket.gethostname(),
        execution_time=round(time.monotonic() - started, 2),
        calculation="prime numbers",
        result=result,
    )


@app.get("/health")
def health():
    return jsonify(status="ok", mode=APP_MODE), 200


def run_server():
    port = int(os.getenv("APP_PORT", "5000"))
    log.info("starting HTTP server on port %s (version %s)", port, APP_VERSION)
    app.run(host="0.0.0.0", port=port, threaded=True)


def run_load_generator():
    backend = os.getenv("BACKEND_URL", "http://python-backend:5055").rstrip("/")
    interval = float(os.getenv("REQUEST_INTERVAL", "1"))
    duration = os.getenv("COMPUTE_DURATION", "5")
    concurrency = int(os.getenv("CONCURRENT_REQUESTS", "3"))
    url = "%s/api/compute?seconds=%s" % (backend, duration)

    log.info("load generator starting")
    log.info("  BACKEND_URL         = %s", backend)
    log.info("  REQUEST_INTERVAL    = %s s", interval)
    log.info("  COMPUTE_DURATION    = %s s", duration)
    log.info("  CONCURRENT_REQUESTS = %s", concurrency)

    def one_request(_):
        try:
            resp = requests.get(url, timeout=60)
            resp.raise_for_status()
            data = resp.json()
            return "ok   host=%s time=%ss" % (data.get("hostname"), data.get("execution_time"))
        except Exception as exc:
            return "FAIL %s: %s" % (type(exc).__name__, exc)

    batch = 0
    with ThreadPoolExecutor(max_workers=concurrency) as pool:
        while True:
            batch += 1
            started = time.monotonic()
            results = list(pool.map(one_request, range(concurrency)))
            log.info("batch %s finished in %ss", batch, round(time.monotonic() - started, 2))
            for line in results:
                log.info("  %s", line)
            time.sleep(interval)


if __name__ == "__main__":
    if APP_MODE == "load-generator":
        run_load_generator()
    else:
        run_server()
