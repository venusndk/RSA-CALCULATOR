"""
rsa_core.py - RSA mathematics for CYBERGUARD RSA Lab.

Pure Python (standard library only). Every function that the UI shows
"step by step" returns the steps as plain data so they can be rendered
as tables or printed in a terminal.
"""

from __future__ import annotations

import math
import random
import secrets

# ---------------------------------------------------------------------------
# Primality
# ---------------------------------------------------------------------------

_SMALL_PRIMES = [2, 3, 5, 7, 11, 13, 17, 19, 23, 29, 31, 37, 41, 43, 47, 53, 59, 61, 67, 71]

# These bases make Miller-Rabin deterministic for n < 3.3 * 10^24.
_MR_BASES = [2, 3, 5, 7, 11, 13, 17, 19, 23, 29, 31, 37, 41]


def is_prime(n: int) -> bool:
    """Miller-Rabin primality test (deterministic below 3.3e24)."""
    if n < 2:
        return False
    for p in _SMALL_PRIMES:
        if n % p == 0:
            return n == p
    d, s = n - 1, 0
    while d % 2 == 0:
        d //= 2
        s += 1
    bases = _MR_BASES if n < 3_317_044_064_679_887_385_961_981 else _MR_BASES + [
        random.randrange(2, n - 1) for _ in range(16)
    ]
    for a in bases:
        x = pow(a, d, n)
        if x in (1, n - 1):
            continue
        for _ in range(s - 1):
            x = x * x % n
            if x == n - 1:
                break
        else:
            return False
    return True


def random_prime(bits: int) -> int:
    """Random prime with exactly `bits` bits."""
    if bits < 2:
        raise ValueError("bits must be >= 2")
    while True:
        candidate = secrets.randbits(bits) | (1 << (bits - 1)) | 1
        if bits == 2:
            candidate = secrets.choice([2, 3])
        if is_prime(candidate):
            return candidate


def next_prime(n: int) -> int:
    n = max(2, n)
    if n == 2:
        return 2
    n |= 1
    while not is_prime(n):
        n += 2
    return n


# ---------------------------------------------------------------------------
# Factorization
# ---------------------------------------------------------------------------

def _pollard_brent(n: int) -> int:
    """Return a non-trivial factor of composite n (Brent's variant of rho)."""
    if n % 2 == 0:
        return 2
    while True:
        y, c, m = random.randrange(1, n), random.randrange(1, n), 128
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
            g = 1
            while g == 1:
                ys = (ys * ys + c) % n
                g = math.gcd(abs(x - ys), n)
        if g != n:
            return g


def factorize(n: int) -> dict[int, int]:
    """Full prime factorization {prime: exponent}."""
    if n < 1:
        raise ValueError("n must be a positive integer")
    factors: dict[int, int] = {}
    for p in _SMALL_PRIMES:
        while n % p == 0:
            factors[p] = factors.get(p, 0) + 1
            n //= p
    stack = [n] if n > 1 else []
    while stack:
        m = stack.pop()
        if m == 1:
            continue
        if is_prime(m):
            factors[m] = factors.get(m, 0) + 1
            continue
        root = math.isqrt(m)
        if root * root == m:
            stack += [root, root]
            continue
        f = _pollard_brent(m)
        stack += [f, m // f]
    return dict(sorted(factors.items()))


# ---------------------------------------------------------------------------
# Euler's totient, with explanation
# ---------------------------------------------------------------------------

def totient(n: int) -> int:
    result = n
    for p in factorize(n):
        result = result // p * (p - 1)
    return result


def phi_report(n: int) -> dict:
    """Everything the phi(n) calculator displays."""
    if n < 1:
        raise ValueError("n must be >= 1")
    factors = factorize(n) if n > 1 else {}
    phi = totient(n) if n > 1 else 1
    steps: list[str] = []

    if n == 1:
        steps.append("phi(1) = 1 by definition.")
    elif len(factors) == 1 and list(factors.values())[0] == 1:
        steps.append(f"{n} is prime, so phi(n) = n - 1 = {phi}.")
    else:
        fac_str = " x ".join(f"{p}^{k}" if k > 1 else f"{p}" for p, k in factors.items())
        steps.append(f"Factorize: n = {fac_str}")
        product = " x ".join(f"(1 - 1/{p})" for p in factors)
        steps.append(f"phi(n) = n x {product}")
        terms = " x ".join(
            f"{p}^{k - 1} x ({p} - 1)" if k > 1 else f"({p} - 1)" for p, k in factors.items()
        )
        steps.append(f"phi(n) = {terms}")
        values = " x ".join(str(p ** (k - 1) * (p - 1)) for p, k in factors.items())
        steps.append(f"phi(n) = {values} = {phi}")

    # RSA modulus = product of two DIFFERENT primes
    is_rsa_modulus = len(factors) == 2 and all(k == 1 for k in factors.values())
    rsa = None
    if is_rsa_modulus:
        p, q = list(factors)
        b = phi - n - 1
        disc = b * b - 4 * n
        root = math.isqrt(disc)
        rsa = {
            "p": p,
            "q": q,
            "quadratic": f"p^2 + p({phi} - {n} - 1) + {n} = 0  ->  p^2 - {-b}p + {n} = 0"
            if b < 0 else f"p^2 + {b}p + {n} = 0",
            "discriminant": disc,
            "sqrt_discriminant": root,
            "roots": [(-b - root) // 2, (-b + root) // 2],
        }

    return {
        "n": n,
        "bits": n.bit_length(),
        "factors": [{"p": p, "k": k} for p, k in factors.items()],
        "phi": phi,
        "steps": steps,
        "is_prime": n > 1 and is_prime(n),
        "rsa": rsa,
        "ratio": phi / n,
    }


def phi_from_primes(p: int, q: int) -> dict:
    """RSA algorithm order: choose primes p, q -> n = p*q -> phi(n) = (p-1)(q-1)."""
    if not is_prime(p):
        raise ValueError(f"p = {p} is not prime")
    if not is_prime(q):
        raise ValueError(f"q = {q} is not prime")
    if p == q:
        raise ValueError("p and q must be two different primes")
    n = p * q
    phi = (p - 1) * (q - 1)
    b = phi - n - 1                       # = -(p + q)
    steps = [
        f"n = p x q = {p} x {q} = {n}",
        "phi(n) = (p - 1) x (q - 1)",
        f"phi(n) = ({p} - 1) x ({q} - 1) = {p - 1} x {q - 1} = {phi}",
        f"Check: p^2 + p(phi - n - 1) + n = 0  ->  p^2 - {-b}p + {n} = 0",
    ]
    return {"p": p, "q": q, "n": n, "phi": phi, "bits": n.bit_length(),
            "steps": steps, "discriminant": b * b - 4 * n}


# ---------------------------------------------------------------------------
# Extended Euclid (table form) and modular inverse
# ---------------------------------------------------------------------------

def egcd_table(e: int, phi: int) -> dict:
    """
    Extended Euclidean algorithm in the Q | A1 A2 A3 | B1 B2 B3 format:
      (A1, A2, A3) = (1, 0, phi),  (B1, B2, B3) = (0, 1, e)
      repeat: Q = A3 // B3;  (A, B) <- (B, A - Q x B)
      stop when B3 = 1 (inverse = B2 mod phi) or B3 = 0 (gcd = A3, no inverse)
    """
    a, b = (1, 0, phi), (0, 1, e)

    def row(q):
        return {"q": q, "a1": a[0], "a2": a[1], "a3": a[2],
                "b1": b[0], "b2": b[1], "b3": b[2]}

    rows = [row(None)]
    while b[2] not in (0, 1):
        q = a[2] // b[2]
        a, b = b, tuple(x - q * y for x, y in zip(a, b))
        rows.append(row(q))
    if b[2] == 1:
        gcd, b2 = 1, b[1]
        inverse = b2 % phi
    else:
        gcd, b2, inverse = a[2], None, None
    return {"rows": rows, "phi": phi, "e": e, "gcd": gcd,
            "b2": b2, "inverse": inverse}


def mod_inverse(a: int, m: int) -> int:
    return pow(a, -1, m)


def valid_e_candidates(phi: int, limit: int = 12) -> list[int]:
    """Small public exponents that are coprime with phi."""
    out, e = [], 3
    preferred = [3, 5, 17, 257, 65537]
    for p in preferred:
        if p < phi and math.gcd(p, phi) == 1:
            out.append(p)
    while len(out) < limit and e < phi:
        if math.gcd(e, phi) == 1 and e not in out:
            out.append(e)
        e += 2
    return sorted(out)[:limit]


# ---------------------------------------------------------------------------
# Square-and-multiply with steps
# ---------------------------------------------------------------------------

def modpow_steps(base: int, exp: int, mod: int, max_rows: int = 64) -> dict:
    """Left-to-right binary exponentiation, returning each step."""
    bits = bin(exp)[2:]
    result = 1
    rows = []
    for i, bit in enumerate(bits):
        squared = result * result % mod
        if bit == "1":
            result = squared * base % mod
            op = "square + multiply"
        else:
            result = squared
            op = "square"
        if len(rows) < max_rows:
            rows.append({"i": i, "bit": bit, "op": op, "value": result})
    return {"bits": bits, "rows": rows, "truncated": len(bits) > max_rows,
            "result": result}


# ---------------------------------------------------------------------------
# Keys, encryption, decryption
# ---------------------------------------------------------------------------

def choose_e(phi: int) -> tuple[int, str]:
    """Default public exponent: 65537 when it fits, else the smallest valid e."""
    if 65537 < phi and math.gcd(65537, phi) == 1:
        return 65537, "the standard choice e = 65537"
    e = 3
    while math.gcd(e, phi) != 1:   # phi is even, so only odd e can work
        e += 2
    if e >= phi:
        raise ValueError(f"phi(n) = {phi} is too small to choose e; use larger primes")
    return e, "the smallest e > 1 with gcd(e, phi(n)) = 1"


def _check_exponent(name: str, x: int, phi: int) -> None:
    if not 1 < x < phi:
        raise ValueError(f"{name} must satisfy 1 < {name} < phi(n) = {phi}")
    g = math.gcd(x, phi)
    if g != 1:
        raise ValueError(f"gcd({name}, phi(n)) = gcd({x}, {phi}) = {g}, "
                         f"so {name} has no inverse mod phi(n); pick another {name}")


def _solve_key_equation(known_name: str, known: int, phi: int) -> tuple[int, dict, list[str]]:
    """
    Solve e x d = 1 (mod phi(n)) for the missing exponent, given the other one.
    Returns (value, extended-Euclid table, explanation lines).
    """
    unknown_name = "d" if known_name == "e" else "e"
    table = egcd_table(known, phi)
    x = table["inverse"]
    e, d = (known, x) if known_name == "e" else (x, known)
    k = (e * d - 1) // phi
    filled = f"{known} x d" if known_name == "e" else f"e x {known}"
    steps = [
        "Key equation: e x d ≡ 1 (mod phi(n))",
        f"{filled} ≡ 1 (mod {phi})",
        f"{unknown_name} = {known_name}^-1 mod phi(n) = {known}^-1 mod {phi}"
        f" (extended Euclid, table below) = {x}",
        f"Check: e x d = {e} x {d} = {e * d} = {k} x {phi} + 1"
        f"  ->  e x d mod phi(n) = 1",
    ]
    return x, table, steps


def resolve_key(p: int, q: int, e: int | None, d: int | None, need: str) -> dict:
    """
    Follow the RSA algorithm from the primes to the full key pair, solving
    e x d = 1 (mod phi(n)) step by step:
      - e given -> d is calculated from it
      - d given -> e is calculated from it
      - both given -> they must satisfy the equation; encrypt ('e') shows how
        d follows from e, decrypt ('d') shows how e follows from d
    """
    if e is None and d is None:
        raise ValueError("enter e or d: the other one is calculated from e x d ≡ 1 (mod phi(n))")
    base = phi_from_primes(p, q)
    n, phi = base["n"], base["phi"]
    steps = [base["steps"][0], base["steps"][2]]

    if e is not None:
        _check_exponent("e", e, phi)
    if d is not None:
        _check_exponent("d", d, phi)
    if e is not None and d is not None and e * d % phi != 1:
        raise ValueError(f"e x d mod phi(n) = {e} x {d} mod {phi} = {e * d % phi}, not 1, "
                         "so e and d are not a key pair; clear one of them to derive it")

    if e is not None:
        steps.append(f"e = {e} (given): 1 < e < phi(n), gcd({e}, {phi}) = 1")
    if d is not None:
        steps.append(f"d = {d} (given): 1 < d < phi(n), gcd({d}, {phi}) = 1")

    # Which exponent to derive from the key equation.
    if d is None:
        derive = "d"
    elif e is None:
        derive = "e"
    else:                      # both given: derive the one this operation does not use
        derive = "d" if need == "e" else "e"

    if derive == "d":
        d, table, eq = _solve_key_equation("e", e, phi)
    else:
        e, table, eq = _solve_key_equation("d", d, phi)
    steps += eq
    return {"p": p, "q": q, "n": n, "phi": phi, "e": e, "d": d,
            "derived": derive, "steps": steps, "table": table}


def build_keys(p: int, q: int, e: int | None = None) -> dict:
    if not is_prime(p) or not is_prime(q):
        raise ValueError("p and q must both be prime")
    if p == q:
        raise ValueError("p and q must be different primes")
    n = p * q
    phi = (p - 1) * (q - 1)
    if e is None:
        e, _ = choose_e(phi)
    if not 1 < e < phi:
        raise ValueError(f"e must satisfy 1 < e < phi(n) = {phi}")
    table = egcd_table(e, phi)
    return {
        "p": p, "q": q, "n": n, "phi": phi, "e": e,
        "bits": n.bit_length(),
        "gcd": table["gcd"],
        "valid": table["gcd"] == 1,
        "d": table["inverse"],
        "table": table,
        "candidates": valid_e_candidates(phi),
    }


def generate_keys(bits: int, e: int = 65537) -> dict:
    """Generate a fresh RSA key pair with an n of roughly `bits` bits."""
    if not 8 <= bits <= 4096:
        raise ValueError("key size must be between 8 and 4096 bits")
    half = bits // 2
    while True:
        p = random_prime(half)
        q = random_prime(bits - half)
        if p == q:
            continue
        phi = (p - 1) * (q - 1)
        use_e = e if e < phi else 3
        if math.gcd(use_e, phi) == 1:
            return build_keys(p, q, use_e)


def text_to_int(text: str) -> int:
    return int.from_bytes(text.encode("utf-8"), "big")


def int_to_text(value: int) -> str | None:
    """Decode an integer as UTF-8 text, or None if it is not printable text."""
    if value <= 0:
        return None
    raw = value.to_bytes((value.bit_length() + 7) // 8, "big")
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError:
        return None
    if all(ch.isprintable() or ch in "\n\t" for ch in text):
        return text
    return None


def encrypt_message(message: str, e: int, n: int) -> dict:
    """
    Encrypt a number or a text.
    - number  -> C = M^e mod n
    - text    -> one block if it fits in n, otherwise one block per character
    """
    message = message.strip()
    if message.lstrip("-").isdigit():
        m = int(message)
        if not 0 <= m < n:
            raise ValueError(f"M must satisfy 0 <= M < n ({n})")
        steps = modpow_steps(m, e, n)
        return {"mode": "number", "blocks": [m], "cipher": [steps["result"]], "steps": steps}

    m = text_to_int(message)
    if m < n:
        steps = modpow_steps(m, e, n)
        return {"mode": "text-block", "blocks": [m], "cipher": [steps["result"]], "steps": steps}

    codes = [ord(ch) for ch in message]
    if max(codes) >= n:
        raise ValueError(f"n = {n} is too small even for single characters; use a bigger key")
    cipher = [pow(c, e, n) for c in codes]
    steps = modpow_steps(codes[0], e, n)
    return {"mode": "per-char", "blocks": codes, "cipher": cipher, "steps": steps}


def decrypt_message(cipher: list[int], d: int, n: int, mode: str = "auto") -> dict:
    plain = [pow(c, d, n) for c in cipher]
    text = None
    if mode in ("auto", "per-char") and len(plain) > 1 and all(0 < m < 0x110000 for m in plain):
        try:
            text = "".join(chr(m) for m in plain)
        except ValueError:
            text = None
    if text is None and len(plain) == 1:
        text = int_to_text(plain[0])
    steps = modpow_steps(cipher[0], d, n) if cipher else None
    return {"plain": plain, "text": text, "steps": steps}
