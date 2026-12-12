from __future__ import annotations

import base64
import hashlib
import hmac
import json
import secrets
import time

from app.config import settings


class AuthenticationError(ValueError):
    pass


def hash_password(password: str) -> str:
    salt = secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), salt, 310_000)
    return "pbkdf2_sha256$310000$" + base64.urlsafe_b64encode(salt).decode() + "$" + base64.urlsafe_b64encode(digest).decode()


def verify_password(password: str, encoded: str) -> bool:
    try:
        scheme, rounds, salt_text, digest_text = encoded.split("$", 3)
        if scheme != "pbkdf2_sha256":
            return False
        salt = base64.urlsafe_b64decode(salt_text.encode())
        expected = base64.urlsafe_b64decode(digest_text.encode())
        actual = hashlib.pbkdf2_hmac("sha256", password.encode(), salt, int(rounds))
        return hmac.compare_digest(actual, expected)
    except (ValueError, TypeError):
        return False


def _b64(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode()


def create_access_token(user_id: str) -> str:
    now = int(time.time())
    header = _b64(json.dumps({"alg": "HS256", "typ": "JWT"}, separators=(",", ":")).encode())
    payload = _b64(json.dumps({"sub": user_id, "iat": now, "exp": now + settings.auth_token_minutes * 60}, separators=(",", ":")).encode())
    signing_input = header + "." + payload
    signature = _b64(hmac.new(settings.auth_secret_key.encode(), signing_input.encode(), hashlib.sha256).digest())
    return signing_input + "." + signature


def decode_access_token(token: str) -> str:
    try:
        header, payload, signature = token.split(".")
        signing_input = header + "." + payload
        expected = _b64(hmac.new(settings.auth_secret_key.encode(), signing_input.encode(), hashlib.sha256).digest())
        if not hmac.compare_digest(signature, expected):
            raise AuthenticationError("Invalid access token")
        claims = json.loads(base64.urlsafe_b64decode(payload + "=" * (-len(payload) % 4)))
        if claims.get("exp", 0) <= int(time.time()) or not claims.get("sub"):
            raise AuthenticationError("Access token expired or invalid")
        return str(claims["sub"])
    except AuthenticationError:
        raise
    except Exception as exc:
        raise AuthenticationError("Invalid access token") from exc
