"""
Security utilities for FastAPI & Flask:
- PBKDF2-HMAC-SHA256 secret hashing & constant-time verification (no plaintext storage)
- Worker API key verification (supports rotation via comma-separated hashes)
- Admin password hash verification
- Simple sliding-window in-memory rate limiter
- Production detection for sanitized error handling
"""
import hashlib
import hmac
import os
import secrets
import threading
import time


def is_production_env() -> bool:
    return any(
        os.environ.get(k)
        for k in ('VERCEL', 'VERCEL_ENV', 'RAILWAY_ENVIRONMENT', 'AWS_LAMBDA_FUNCTION_NAME', 'PRODUCTION')
    )


def hash_secret(plaintext: str, iterations: int = 200_000) -> str:
    salt = secrets.token_hex(16)
    dk = hashlib.pbkdf2_hmac('sha256', plaintext.encode('utf-8'), salt.encode('utf-8'), iterations)
    return f'pbkdf2_sha256${iterations}${salt}${dk.hex()}'


def verify_secret(plaintext: str, stored_hash: str) -> bool:
    if not plaintext or not stored_hash:
        return False
    try:
        scheme, iters_str, salt, expected_hex = stored_hash.split('$', 3)
        if scheme != 'pbkdf2_sha256':
            return False
        dk = hashlib.pbkdf2_hmac(
            'sha256', plaintext.encode('utf-8'), salt.encode('utf-8'), int(iters_str)
        )
        return hmac.compare_digest(dk.hex(), expected_hex)
    except Exception:
        return False


def verify_worker_api_key(provided_key: str | None) -> bool:
    """
    Validate worker/service API key against WORKER_API_KEY_HASHES (comma-separated)
    or WORKER_API_KEY_HASH. Fails closed when not configured.
    """
    if not provided_key:
        return False
    raw_hashes = os.environ.get('WORKER_API_KEY_HASHES') or os.environ.get('WORKER_API_KEY_HASH') or ''
    hashes = [h.strip() for h in raw_hashes.split(',') if h.strip()]
    if hashes:
        return any(verify_secret(provided_key, h) for h in hashes)

    # Optional fallback if user sets WORKER_API_KEY directly in env (never hardcoded)
    raw_key = os.environ.get('WORKER_API_KEY', '')
    if raw_key:
        return hmac.compare_digest(provided_key, raw_key)
    return False


def verify_admin_password(provided_password: str | None) -> bool:
    """Validate admin password against ADMIN_PASSWORD_HASH (never plaintext)."""
    if not provided_password:
        return False
    stored_hash = os.environ.get('ADMIN_PASSWORD_HASH', '')
    if not stored_hash:
        return False
    return verify_secret(provided_password, stored_hash)


class SlidingWindowRateLimiter:
    def __init__(self, max_requests: int = 60, window_seconds: int = 60):
        self.max_requests = max_requests
        self.window_seconds = window_seconds
        self._hits: dict[str, list[float]] = {}
        self._lock = threading.Lock()

    def allow(self, client_id: str) -> bool:
        now = time.monotonic()
        cutoff = now - self.window_seconds
        with self._lock:
            recent = [t for t in self._hits.get(client_id, []) if t >= cutoff]
            if len(recent) >= self.max_requests:
                self._hits[client_id] = recent
                return False
            recent.append(now)
            self._hits[client_id] = recent
            return True
