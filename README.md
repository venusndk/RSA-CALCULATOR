# VENUS-DEV · RSA Lab

A clean, offline RSA teaching tool in pure Python — **φ(n) calculator, key
forge, encrypt/decrypt, and a weak-key audit lab**. Built around the classroom
example `n = 437` (p = 19, q = 23, φ = 396, e = 43, d = 175).

No internet. No pip installs. Standard library only.

![tabs: φ(n) Calculator · Key Forge · Encrypt/Decrypt · Key Audit]

---

## Run it

```bash
cd RSA-CALCULATOR
python3 rsa_lab.py
```

Then open <http://127.0.0.1:8000> (it tries to open your browser for you).
Press `Ctrl+C` to stop. Python 3.10+.

---

## What each tab does

### 1. φ(n) Calculator
- Follows the RSA algorithm in order: enter two different primes `p` and `q`,
  the lab computes `n = p × q`, then `φ(n) = (p − 1)(q − 1)`, step by step.
- Verifies the result with the board identity
  `p² + p(φ(n) − n − 1) + n = 0`, showing the discriminant.

### 2. Key Forge
- Enter two primes (or generate a random pair, 16–128 bits).
- Lists valid public exponents `e` (coprime with φ).
- Shows the full **Extended Euclidean table** `Q | A1 A2 A3 | B1 B2 B3`
  (start `(1, 0, φ)` / `(0, 1, e)`, stop when `B3 = 1`, then `d = B2 mod φ`)
  to compute `d = e⁻¹ mod φ`, then the public and private keys.

### 3. Encrypt / Decrypt
- Choose **Encrypt** or **Decrypt**. Both take the primes `p`, `q` and the public exponent `e`;
  `n` is never typed in, it is computed as `p × q`, then `φ(n) = (p − 1)(q − 1)`.
- For decryption, `d` is calculated from the key equation `e · d ≡ 1 (mod φ(n))`,
  i.e. `d = e⁻¹ mod φ(n)`, with the Extended Euclidean table shown.
- `C = Mᵉ mod n` and `M = Cᵈ mod n`, with every **square-and-multiply** step.
- Numbers or text (text longer than n is handled per character).

### 4. Key Audit (why weak keys fail)
- Given only a public key `(n, e)`, tries to recover the private key:
  - **Trial division** — n small enough to factor directly
  - **Fermat** — p and q chosen too close together
  - **Pollard rho** — general small-factor recovery
  - **Wiener** — the private exponent d chosen too small
- A timestamped trace shows the work. Generate a deliberately weak key with one
  click to practise on.

> These methods only break **deliberately weak / textbook** keys like the ones
> this lab builds. A correctly generated 2048-bit key with two large,
> well-separated random primes, a large private exponent, and OAEP padding
> defeats every one of them — which is exactly the lesson. Use this on your own
> keys and coursework.

---

## Files

| File | Purpose |
|------|---------|
| `rsa_lab.py` | Local web server + JSON API (standard library only) |
| `rsa_core.py` | φ(n), factoring, extended Euclid, modpow, keys, encrypt/decrypt |
| `rsa_attacks.py` | Weak-key recovery demos (Fermat, trial, rho, Wiener) |
| `static/` | The web UI (HTML, CSS, JS — no frameworks) |
| `rsa_calculator.sql` | The same φ / d / C calculators as MySQL functions |

## MySQL version

`rsa_calculator.sql` implements the same calculators as stored functions
(`phi_calc`, `d_calc`, `c_calc`, `m_calc`, plus an `euclid_table` procedure).

```bash
mysql -u root -p < rsa_calculator.sql
```

```sql
USE rsa_lab;
SELECT phi_calc(437), d_calc(43, 396), c_calc(65, 43, 437);  -- 396, 175, 293
CALL rsa_full(437, 43, 65);
```
