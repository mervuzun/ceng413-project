"""Password hashing and session tokens, with the standard library only (no new dependency).

Passwords: scrypt with a random salt per password. The cost parameters are stored inside
each hash, so they can be raised later without breaking existing accounts.
Session tokens: 256 random bits. Only their SHA-256 hash is stored, so a copy of the
database is not enough to sign in as anyone.
"""

import hashlib
import hmac
import secrets
from functools import cache

# One of OWASP's equivalent scrypt settings: N=2^14, r=8, p=5 (16 MiB memory per hash).
# Tests lower these numbers in tests/conftest.py so the suite stays fast.
SCRYPT_PARAMS = {"n": 2**14, "r": 8, "p": 5}
_MAX_MEMORY = 64 * 1024 * 1024
_KEY_BYTES = 32


def _scrypt(password: str, salt: bytes, n: int, r: int, p: int) -> bytes:
    return hashlib.scrypt(
        password.encode("utf-8"), salt=salt, n=n, r=r, p=p, maxmem=_MAX_MEMORY, dklen=_KEY_BYTES
    )


def hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    n, r, p = SCRYPT_PARAMS["n"], SCRYPT_PARAMS["r"], SCRYPT_PARAMS["p"]
    return f"scrypt${n}${r}${p}${salt.hex()}${_scrypt(password, salt, n, r, p).hex()}"


def verify_password(password: str, stored: str) -> bool:
    """True only if the password matches; a malformed stored hash never matches."""
    try:
        scheme, n, r, p, salt_hex, digest_hex = stored.split("$")
        if scheme != "scrypt":
            return False
        expected = bytes.fromhex(digest_hex)
        actual = _scrypt(password, bytes.fromhex(salt_hex), int(n), int(r), int(p))
    except ValueError:
        return False
    return hmac.compare_digest(actual, expected)  # constant time: no timing hints


@cache
def _dummy_hash() -> str:
    return hash_password(secrets.token_urlsafe(16))


def waste_equal_time(password: str) -> None:
    """Hash anyway when the username does not exist, so the response time does not reveal it."""
    verify_password(password, _dummy_hash())


def new_token() -> str:
    return secrets.token_urlsafe(32)


def token_hash(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()
