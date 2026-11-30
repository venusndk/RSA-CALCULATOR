-- =====================================================================
--  RSA CALCULATOR IN MySQL
--  Phi calculator  |  D calculator (Extended Euclid)  |  C calculator
--  Example from class: n = 437, e in {3, 11, 43}
-- =====================================================================

DROP DATABASE IF EXISTS rsa_lab;
CREATE DATABASE rsa_lab;
USE rsa_lab;

-- Table that stores every step of the Extended Euclidean Algorithm
CREATE TABLE euclid_steps (
    step INT PRIMARY KEY,
    q    BIGINT,
    r1   BIGINT,
    r2   BIGINT,
    r    BIGINT,
    t1   BIGINT,
    t2   BIGINT,
    t    BIGINT
);

DELIMITER $$

-- ---------------------------------------------------------------------
-- 1. PHI CALCULATOR
-- ---------------------------------------------------------------------

-- Smallest prime factor of n (trial division up to sqrt(n))
CREATE FUNCTION find_p(n BIGINT) RETURNS BIGINT
DETERMINISTIC
BEGIN
    DECLARE i BIGINT DEFAULT 2;
    WHILE i * i <= n DO
        IF n MOD i = 0 THEN
            RETURN i;
        END IF;
        SET i = i + 1;
    END WHILE;
    RETURN n;                      -- n itself is prime
END$$

-- Second factor q = n / p
CREATE FUNCTION find_q(n BIGINT) RETURNS BIGINT
DETERMINISTIC
BEGIN
    RETURN n DIV find_p(n);
END$$

-- phi(n) = (p - 1)(q - 1)
CREATE FUNCTION phi_calc(n BIGINT) RETURNS BIGINT
DETERMINISTIC
BEGIN
    DECLARE p BIGINT;
    DECLARE q BIGINT;
    SET p = find_p(n);
    IF p = n THEN
        RETURN n - 1;              -- n is prime: phi(n) = n - 1
    END IF;
    SET q = n DIV p;
    RETURN (p - 1) * (q - 1);
END$$

-- ---------------------------------------------------------------------
-- 2. GCD (used to check if e is valid)
-- ---------------------------------------------------------------------
CREATE FUNCTION gcd_calc(a BIGINT, b BIGINT) RETURNS BIGINT
DETERMINISTIC
BEGIN
    DECLARE tmp BIGINT;
    WHILE b <> 0 DO
        SET tmp = b;
        SET b = a MOD b;
        SET a = tmp;
    END WHILE;
    RETURN a;
END$$

-- ---------------------------------------------------------------------
-- 3. D CALCULATOR  (d = e^-1 mod phi, Extended Euclidean Algorithm)
--    Returns NULL when gcd(e, phi) <> 1  (e is not valid)
-- ---------------------------------------------------------------------
CREATE FUNCTION d_calc(e BIGINT, phi BIGINT) RETURNS BIGINT
DETERMINISTIC
BEGIN
    DECLARE r1 BIGINT DEFAULT phi;
    DECLARE r2 BIGINT DEFAULT e;
    DECLARE t1 BIGINT DEFAULT 0;
    DECLARE t2 BIGINT DEFAULT 1;
    DECLARE q  BIGINT;
    DECLARE r  BIGINT;
    DECLARE t  BIGINT;

    WHILE r2 > 0 DO
        SET q  = r1 DIV r2;
        SET r  = r1 - q * r2;
        SET t  = t1 - q * t2;
        SET r1 = r2;  SET r2 = r;
        SET t1 = t2;  SET t2 = t;
    END WHILE;

    IF r1 <> 1 THEN
        RETURN NULL;               -- no inverse: e is invalid
    END IF;
    IF t1 < 0 THEN
        SET t1 = t1 + phi;         -- make d positive
    END IF;
    RETURN t1;
END$$

-- Same algorithm, but it fills euclid_steps and displays the table
CREATE PROCEDURE euclid_table(IN e BIGINT, IN phi BIGINT)
BEGIN
    DECLARE r1 BIGINT DEFAULT phi;
    DECLARE r2 BIGINT DEFAULT e;
    DECLARE t1 BIGINT DEFAULT 0;
    DECLARE t2 BIGINT DEFAULT 1;
    DECLARE q  BIGINT;
    DECLARE r  BIGINT;
    DECLARE t  BIGINT;
    DECLARE s  INT DEFAULT 1;

    TRUNCATE TABLE euclid_steps;

    WHILE r2 > 0 DO
        SET q = r1 DIV r2;
        SET r = r1 - q * r2;
        SET t = t1 - q * t2;
        INSERT INTO euclid_steps VALUES (s, q, r1, r2, r, t1, t2, t);
        SET r1 = r2;  SET r2 = r;
        SET t1 = t2;  SET t2 = t;
        SET s = s + 1;
    END WHILE;

    -- Final row: r1 = gcd, t1 = inverse
    INSERT INTO euclid_steps VALUES (s, NULL, r1, r2, NULL, t1, t2, NULL);

    SELECT * FROM euclid_steps ORDER BY step;
    SELECT r1 AS gcd,
           IF(r1 = 1, IF(t1 < 0, t1 + phi, t1), NULL) AS d;
END$$

-- ---------------------------------------------------------------------
-- 4. MODULAR EXPONENTIATION (square-and-multiply)
--    result = base^exp mod m
-- ---------------------------------------------------------------------
CREATE FUNCTION mod_pow(base BIGINT, exp BIGINT, m BIGINT) RETURNS BIGINT
DETERMINISTIC
BEGIN
    DECLARE result BIGINT DEFAULT 1;
    SET base = base MOD m;
    WHILE exp > 0 DO
        IF exp MOD 2 = 1 THEN
            SET result = (result * base) MOD m;
        END IF;
        SET base = (base * base) MOD m;
        SET exp  = exp DIV 2;
    END WHILE;
    RETURN result;
END$$

-- ---------------------------------------------------------------------
-- 5. C CALCULATOR (encryption)   C = M^e mod n
--    M CALCULATOR (decryption)   M = C^d mod n
-- ---------------------------------------------------------------------
CREATE FUNCTION c_calc(m BIGINT, e BIGINT, n BIGINT) RETURNS BIGINT
DETERMINISTIC
BEGIN
    IF m >= n THEN
        RETURN NULL;               -- message must be smaller than n
    END IF;
    RETURN mod_pow(m, e, n);
END$$

CREATE FUNCTION m_calc(c BIGINT, d BIGINT, n BIGINT) RETURNS BIGINT
DETERMINISTIC
BEGIN
    RETURN mod_pow(c, d, n);
END$$

-- ---------------------------------------------------------------------
-- 6. FULL RSA IN ONE CALL
-- ---------------------------------------------------------------------
CREATE PROCEDURE rsa_full(IN n BIGINT, IN e BIGINT, IN m BIGINT)
BEGIN
    DECLARE phi BIGINT;
    DECLARE d   BIGINT;
    DECLARE c   BIGINT;

    SET phi = phi_calc(n);
    SET d   = d_calc(e, phi);

    IF d IS NULL THEN
        SELECT CONCAT('e = ', e, ' is NOT valid: gcd(e, phi) = ',
                      gcd_calc(e, phi)) AS error;
    ELSE
        SET c = c_calc(m, e, n);
        SELECT n, find_p(n) AS p, find_q(n) AS q, phi, e, d,
               CONCAT('(', e, ', ', n, ')') AS public_key,
               CONCAT('(', d, ', ', n, ')') AS private_key,
               m AS plaintext_M,
               c AS ciphertext_C,
               m_calc(c, d, n) AS decrypted_M;
    END IF;
END$$

DELIMITER ;

-- =====================================================================
--  TESTS (class exercise: n = 437)
-- =====================================================================

-- a) p, q and phi(n)
SELECT 437 AS n, find_p(437) AS p, find_q(437) AS q, phi_calc(437) AS phi;
--   -> p = 19, q = 23, phi = 396

-- b) Which e is valid: 3, 11 or 43?
SELECT e,
       gcd_calc(e, 396) AS gcd_e_phi,
       IF(gcd_calc(e, 396) = 1, 'VALID', 'NOT VALID') AS status
FROM (SELECT 3 AS e UNION SELECT 11 UNION SELECT 43) AS candidates;
--   -> 3: gcd 3 (NOT VALID), 11: gcd 11 (NOT VALID), 43: gcd 1 (VALID)

-- c) Private key d
SELECT d_calc(43, 396) AS d;
--   -> d = 175

-- Extended Euclidean table, step by step
CALL euclid_table(43, 396);

-- Encrypt and decrypt M = 65
SELECT c_calc(65, 43, 437) AS C;                 -- -> 293
SELECT m_calc(293, 175, 437) AS M;               -- -> 65

-- Everything in one call
CALL rsa_full(437, 43, 65);
CALL rsa_full(437, 3, 65);                       -- -> error, e not valid
