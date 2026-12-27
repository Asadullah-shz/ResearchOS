import pytest

from app import auth


def test_access_token_round_trip_and_expiration(monkeypatch):
    monkeypatch.setattr(auth.settings, "auth_secret_key", "test-secret-key")
    monkeypatch.setattr(auth.settings, "auth_token_minutes", 1)
    monkeypatch.setattr(auth.time, "time", lambda: 1_000)
    token = auth.create_access_token("researcher-123")

    assert auth.decode_access_token(token) == "researcher-123"

    monkeypatch.setattr(auth.time, "time", lambda: 1_061)
    with pytest.raises(auth.AuthenticationError):
        auth.decode_access_token(token)


def test_access_token_rejects_tampered_signature(monkeypatch):
    monkeypatch.setattr(auth.settings, "auth_secret_key", "test-secret-key")
    token = auth.create_access_token("researcher-123")
    replacement = "A" if token[-1] != "A" else "B"

    with pytest.raises(auth.AuthenticationError):
        auth.decode_access_token(token[:-1] + replacement)


def test_password_hash_verification_and_wrong_password():
    encoded = auth.hash_password("correct horse battery staple")

    assert auth.verify_password("correct horse battery staple", encoded)
    assert not auth.verify_password("incorrect password", encoded)
    assert not auth.verify_password("anything", "plaintext")



def test_access_token_rejects_unsupported_algorithm_header(monkeypatch):
    import hashlib
    import hmac
    import json

    monkeypatch.setattr(auth.settings, "auth_secret_key", "test-secret-key")
    monkeypatch.setattr(auth.time, "time", lambda: 1_000)
    payload = auth._b64(
        json.dumps({"sub": "researcher-123", "iat": 1_000, "exp": 1_600}).encode()
    )
    header = auth._b64(json.dumps({"alg": "none", "typ": "JWT"}).encode())
    signing_input = header + "." + payload
    signature = auth._b64(
        hmac.new(b"test-secret-key", signing_input.encode(), hashlib.sha256).digest()
    )

    with pytest.raises(auth.AuthenticationError, match="Unsupported access token header"):
        auth.decode_access_token(signing_input + "." + signature)


def test_access_token_rejects_missing_or_invalid_required_claims(monkeypatch):
    import hashlib
    import hmac
    import json

    monkeypatch.setattr(auth.settings, "auth_secret_key", "test-secret-key")
    monkeypatch.setattr(auth.time, "time", lambda: 1_000)
    for claims in (
        {"sub": "researcher-123", "exp": 1_600},
        {"sub": "researcher-123", "iat": True, "exp": 1_600},
        {"sub": "", "iat": 1_000, "exp": 1_600},
        {"sub": "researcher-123", "iat": 1_000, "exp": 1_000},
    ):
        header = auth._b64(json.dumps({"alg": "HS256", "typ": "JWT"}).encode())
        payload = auth._b64(json.dumps(claims).encode())
        signing_input = header + "." + payload
        signature = auth._b64(
            hmac.new(b"test-secret-key", signing_input.encode(), hashlib.sha256).digest()
        )
        with pytest.raises(auth.AuthenticationError):
            auth.decode_access_token(signing_input + "." + signature)


def test_password_verification_rejects_unbounded_or_malformed_hashes():
    import base64

    salt = base64.urlsafe_b64encode(b"s" * 16).decode()
    digest = base64.urlsafe_b64encode(b"d" * 32).decode()

    assert not auth.verify_password("password", "pbkdf2_sha256$999999999$" + salt + "$" + digest)
    assert not auth.verify_password("password", "pbkdf2_sha256$310000$" + salt + "$")
    short_salt = base64.urlsafe_b64encode(b"short").decode()
    assert not auth.verify_password("password", "pbkdf2_sha256$310000$" + short_salt + "$" + digest)



def test_password_verification_rejects_non_base64_hash_bytes():
    import base64

    salt = base64.urlsafe_b64encode(b"s" * 16).decode()
    digest = base64.urlsafe_b64encode(b"d" * 32).decode()

    malformed_salt = salt[:4] + "!" + salt[4:]
    malformed_digest = digest[:4] + "!" + digest[4:]
    assert not auth.verify_password(
        "password", "pbkdf2_sha256$310000$" + malformed_salt + "$" + digest
    )
    assert not auth.verify_password(
        "password", "pbkdf2_sha256$310000$" + salt + "$" + malformed_digest
    )
