"""
rsa_attacks.py - Why weak RSA keys fail (teaching module).

This accompanies an Information-Security course on RSA. Every routine
here recovers the private key ONLY from keys that were built badly:

  * n small enough to factor on a laptop        -> trial / Pollard rho
  * p and q chosen too close together           -> Fermat
  * the private exponent d chosen too small     -> Wiener

The lesson is the defence. Correct RSA uses two large (>= 1024-bit),
well-separated random primes and a standard public exponent, so none
of these methods finish in human time. The demos run on toy moduli
such as the classroom n = 437 so a student can watch the recovery and
understand the requirement that protects a real key.
"""

from __future__ import annotations

import math
import time

from rsa_core import egcd_table, is_prime


class Trace:
    """Collects timestamped log lines so the UI can show the work."""

    def __init__(self) -> None:
        self._t0 = time.perf_counter()
        self.lines: list[dict] = []

    def add(self, level: str, msg: str) -> None:
        self.lines.append({
            "ms": round((time.perf_counter() - self._t0) * 1000, 2),
            "level": level,
            "msg": msg,
        })


# ---------------------------------------------------------------------------
# Factoring a weak modulus  (recovers p and q, hence phi and d)
# ---------------------------------------------------------------------------

def factor_trial(n: int, trace: Trace, ceiling: int = 5_000_000) -> int | None:
    """Direct search for the smallest factor. Fine only for tiny n."""
    limit = min(math.isqrt(n), ceiling)
    trace.add("info", f"Scanning divisors 2..{limit:,} (n has {len(str(n))} digits)")
    if n % 2 == 0:
        return 2
    d = 3
    while d <= limit:
        if n % d == 0:
            trace.add("hit", f"{n} = {d} x {n // d}")
            return d
        d += 2
    trace.add("miss", "No small factor — this is the point of a large modulus.")
    return None


def factor_fermat(n: int, trace: Trace, rounds: int = 1_000_000) -> int | None:
    """n = a^2 - b^2 when the two primes sit close together."""
    if n % 2 == 0:
        return 2
    a = math.isqrt(n)
    a += 1 if a * a < n else 0
    trace.add("info", "Searching a with a^2 - n a perfect square (primes must be close)")
    for step in range(rounds):
        gap = a * a - n
        b = math.isqrt(gap)
        if b * b == gap:
            p = a - b
            trace.add("hit", f"Found after {step + 1} step(s): p = {p}, q = {a + b}")
            return p if 1 < p < n else None
        a += 1
    trace.add("miss", "Primes are far enough apart; Fermat does not converge.")
    return None


def factor_rho(n: int, trace: Trace) -> int | None:
    """Pollard's rho (Brent): expected effort scales with sqrt of the smaller prime."""
    if n % 2 == 0:
        return 2
    if is_prime(n):
        trace.add("miss", "n is prime — nothing to factor.")
        return None
    trace.add("info", "Pollard rho: following a pseudo-random cycle mod n")
    y, c, m = 2, 1, 128
    g = r = q = 1
    x = ys = y
    while g == 1:
        x = y
        for _ in range(r):
            y = (y * y + c) % n
        k = 0
        while k < r and g == 1:
            ys = y
            for _ in range(min(m, r - k)):
                y = (y * y + c) % n
                q = q * abs(x - y) % n
            g = math.gcd(q, n)
            k += m
        r *= 2
    if g == n:
        while True:
            ys = (ys * ys + c) % n
            g = math.gcd(abs(x - ys), n)
            if g > 1:
                break
    if g == n:
        trace.add("miss", "Cycle collapsed; retry with other parameters.")
        return None
    trace.add("hit", f"Recovered factor {g}")
    return g


def recover_private_key(n: int, e: int, trace: Trace, method: str = "auto") -> dict:
    """
    Reconstruct the private key of a weak key by factoring n.
    Returns p, q, phi and d so the student can compare against the real key.
    """
    chosen = method
    factor = None
    if method in ("auto", "fermat"):
        factor = factor_fermat(n, trace)
        chosen = "fermat"
    if factor is None and method in ("auto", "trial"):
        factor = factor_trial(n, trace)
        chosen = "trial"
    if factor is None and method in ("auto", "rho"):
        factor = factor_rho(n, trace)
        chosen = "rho"
    if factor is None:
        return {"ok": False, "method": chosen,
                "reason": "modulus resisted these methods — the key is strong enough"}

    p, q = factor, n // factor
    phi = (p - 1) * (q - 1)
    table = egcd_table(e, phi)
    if table["gcd"] != 1:
        return {"ok": False, "method": chosen,
                "reason": f"gcd(e, phi) = {table['gcd']}, so e is not a valid public exponent"}
    return {"ok": True, "method": chosen, "p": p, "q": q, "phi": phi,
            "d": table["inverse"], "e": e, "n": n}


# ---------------------------------------------------------------------------
# Wiener: recovers d when the PRIVATE exponent was chosen too small
# ---------------------------------------------------------------------------

def _continued_fraction(num: int, den: int) -> list[int]:
    cf = []
    while den:
        cf.append(num // den)
        num, den = den, num % den
    return cf


def _convergents(cf: list[int]):
    h0, h1, k0, k1 = 0, 1, 1, 0
    for a in cf:
        h0, h1 = h1, a * h1 + h0
        k0, k1 = k1, a * k1 + k0
        yield h1, k1


def wiener(n: int, e: int, trace: Trace) -> dict:
    """
    When d < n^0.25 / 3 the fraction e/n exposes d through its
    continued-fraction convergents. Demonstrates why d must be large.
    """
    trace.add("info", "Expanding e/n as a continued fraction")
    cf = _continued_fraction(e, n)
    for k, d in _convergents(cf):
        if k == 0:
            continue
        if (e * d - 1) % k != 0:
            continue
        phi = (e * d - 1) // k
        # Solve x^2 - (n - phi + 1)x + n = 0 for the primes
        b = n - phi + 1
        disc = b * b - 4 * n
        if disc < 0:
            continue
        root = math.isqrt(disc)
        if root * root != disc:
            continue
        p = (b + root) // 2
        q = (b - root) // 2
        if p * q == n:
            trace.add("hit", f"Small d exposed: d = {d}")
            return {"ok": True, "d": d, "p": p, "q": q, "phi": phi, "e": e, "n": n}
    trace.add("miss", "d is large enough; Wiener's bound is not met.")
    return {"ok": False, "reason": "private exponent is not small enough to attack"}


# ---------------------------------------------------------------------------
# Weak-key generator: build deliberately broken keys to practise on
# ---------------------------------------------------------------------------

def make_weak_key(kind: str, bits: int = 32) -> dict:
    """Produce a key with one specific flaw, for the lab exercises."""
    from rsa_core import build_keys, next_prime, random_prime

    if kind == "small":
        p, q = random_prime(bits // 2), random_prime(bits // 2)
        while p == q:
            q = random_prime(bits // 2)
        key = build_keys(p, q)
        return {"flaw": "tiny modulus (factor directly)", **_public(key)}

    if kind == "close":
        p = random_prime(bits // 2)
        q = next_prime(p + 2)
        key = build_keys(p, q)
        return {"flaw": "p and q almost equal (Fermat)", **_public(key)}

    raise ValueError("kind must be 'small' or 'close'")


def _public(key: dict) -> dict:
    return {"n": key["n"], "e": key["e"], "answer": {"p": key["p"], "q": key["q"], "d": key["d"]}}
