#!/usr/bin/env python3
"""
CYBERGUARD RSA Lab - local web server (standard library only).

Run:  python3 rsa_lab.py           then open  http://127.0.0.1:8000
No external packages, no internet. Everything runs on your machine.
"""

from __future__ import annotations

import json
import math
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import rsa_attacks as attacks
import rsa_core as core

HERE = Path(__file__).resolve().parent
STATIC = HERE / "static"
HOST, PORT = "127.0.0.1", 8000

MAX_BITS = 256          # keep responses instant for a teaching tool
MAX_N = 1 << (MAX_BITS + 4)


def clamp_int(raw, name, low=None, high=None):
    try:
        v = int(str(raw).strip())
    except (TypeError, ValueError):
        raise ValueError(f"{name} must be a whole number")
    if low is not None and v < low:
        raise ValueError(f"{name} must be >= {low}")
    if high is not None and v > high:
        raise ValueError(f"{name} must be <= {high}")
    return v


# ---------------------------------------------------------------------------
# API handlers: each takes the parsed JSON body and returns a dict
# ---------------------------------------------------------------------------

def api_phi(body):
    """Either primes p, q -> n = p*q -> phi(n), or a single n -> factorize -> phi(n)."""
    if str(body.get("n") or "").strip():
        n = clamp_int(body.get("n"), "n", 1, MAX_N)
        return core.phi_report(n)
    limit = 1 << (MAX_BITS // 2 + 2)
    p = clamp_int(body.get("p"), "p", 2, limit)
    q = clamp_int(body.get("q"), "q", 2, limit)
    return core.phi_from_primes(p, q)


def api_coprime(body):
    """Grid of 1..phi marking which are coprime with n, for the visual."""
    n = clamp_int(body.get("n"), "n", 2, 4000)
    units = [g for g in range(1, n + 1) if math.gcd(g, n) == 1]
    return {"n": n, "phi": len(units),
            "units": units[:2000], "truncated": len(units) > 2000}


def api_euclid(body):
    e = clamp_int(body.get("e"), "e", 2)
    phi = clamp_int(body.get("phi"), "phi", 2)
    return core.egcd_table(e, phi)


def api_keys(body):
    mode = body.get("mode", "primes")
    if mode == "generate":
        bits = clamp_int(body.get("bits", 64), "key size", 8, MAX_BITS)
        return core.generate_keys(bits)
    p = clamp_int(body.get("p"), "p", 2)
    q = clamp_int(body.get("q"), "q", 2)
    if not core.is_prime(p):
        raise ValueError(f"p = {p} is not prime")
    if not core.is_prime(q):
        raise ValueError(f"q = {q} is not prime")
    e_raw = body.get("e")
    e = clamp_int(e_raw, "e") if str(e_raw).strip() else None
    return core.build_keys(p, q, e)


def optional_int(raw, name):
    """Blank means 'not given' (derive it); anything else must be a number."""
    return clamp_int(raw, name) if str(raw if raw is not None else "").strip() else None


def key_from_body(body, need):
    limit = 1 << (MAX_BITS // 2 + 2)
    p = clamp_int(body.get("p"), "p", 2, limit)
    q = clamp_int(body.get("q"), "q", 2, limit)
    e = optional_int(body.get("e"), "e")
    d = optional_int(body.get("d"), "d")
    return core.resolve_key(p, q, e, d, need)


def api_encrypt(body):
    key = key_from_body(body, "e")
    out = core.encrypt_message(str(body.get("message", "")), key["e"], key["n"])
    out["key"] = key
    return out


def api_decrypt(body):
    key = key_from_body(body, "d")
    d, n = key["d"], key["n"]
    raw = body.get("cipher", "")
    try:
        cipher = [int(x) for x in str(raw).replace(",", " ").split()]
    except ValueError:
        raise ValueError("cipher must be space- or comma-separated integers")
    if not cipher:
        raise ValueError("no ciphertext supplied")
    bad = [c for c in cipher if not 0 <= c < n]
    if bad:
        raise ValueError(f"every C must satisfy 0 <= C < n ({n}); got {bad[0]}")
    out = core.decrypt_message(cipher, d, n, body.get("mode", "auto"))
    out["key"] = key
    return out


def api_audit(body):
    """Audit a public key: factor a weak modulus or test Wiener's bound."""
    n = clamp_int(body.get("n"), "n", 3, MAX_N)
    e = clamp_int(body.get("e"), "e", 2)
    method = body.get("method", "auto")
    trace = attacks.Trace()
    if method == "wiener":
        result = attacks.wiener(n, e, trace)
    else:
        result = attacks.recover_private_key(n, e, trace, method)
    return {"result": result, "trace": trace.lines}


def api_weakkey(body):
    kind = body.get("kind", "small")
    bits = clamp_int(body.get("bits", 40), "bits", 16, 80)
    return attacks.make_weak_key(kind, bits)


ROUTES = {
    "/api/phi": api_phi,
    "/api/coprime": api_coprime,
    "/api/euclid": api_euclid,
    "/api/keys": api_keys,
    "/api/encrypt": api_encrypt,
    "/api/decrypt": api_decrypt,
    "/api/audit": api_audit,
    "/api/weakkey": api_weakkey,
}


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass  # quiet

    def _send(self, code, payload, ctype="application/json"):
        data = payload if isinstance(payload, bytes) else json.dumps(payload).encode()
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        path = self.path.split("?")[0]
        if path in ("/", "/index.html"):
            return self._serve_file(STATIC / "index.html", "text/html; charset=utf-8")
        if path == "/app.js":
            return self._serve_file(STATIC / "app.js", "text/javascript; charset=utf-8")
        if path == "/styles.css":
            return self._serve_file(STATIC / "styles.css", "text/css; charset=utf-8")
        self._send(404, {"error": "not found"})

    def _serve_file(self, fp: Path, ctype: str):
        if not fp.exists():
            return self._send(404, {"error": f"{fp.name} missing"})
        self._send(200, fp.read_bytes(), ctype)

    def do_POST(self):
        handler = ROUTES.get(self.path.split("?")[0])
        if not handler:
            return self._send(404, {"error": "unknown endpoint"})
        try:
            length = int(self.headers.get("Content-Length", 0))
            body = json.loads(self.rfile.read(length) or b"{}")
            return self._send(200, handler(body))
        except ValueError as exc:
            return self._send(400, {"error": str(exc)})
        except Exception as exc:  # noqa: BLE001
            return self._send(500, {"error": f"internal error: {exc}"})


def main():
    server = ThreadingHTTPServer((HOST, PORT), Handler)
    url = f"http://{HOST}:{PORT}"
    print(f"\n  CYBERGUARD RSA Lab running at  {url}")
    print("  Press Ctrl+C to stop.\n")
    try:
        webbrowser.open(url)
    except Exception:
        pass
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\n  Stopped.")
        server.shutdown()


if __name__ == "__main__":
    main()
