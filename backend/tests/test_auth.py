from app import auth


def test_access_token_round_trip_and_expiration(monkeypatch):
    monkeypatch.setattr(auth.settings, "auth_secret_key", "test-secret-key")
    monkeypatch.setattr(auth.settings, "auth_token_minutes", 1)
    monkeypatch.setattr(auth.time, "time", lambda: 1_000)
    token = auth.create_access_token("researcher-123")

    assert auth.decode_access_token(token) == "researcher-123"

    monkeypatch.setattr(auth.time, "time", lambda: 1_061)
    try:
        auth.decode_access_token(token)
    except auth.AuthenticationError:
        pass
    else:
        raise AssertionError("Expired access token was accepted")


def test_access_token_rejects_tampered_signature(monkeypatch):
    monkeypatch.setattr(auth.settings, "auth_secret_key", "test-secret-key")
    token = auth.create_access_token("researcher-123")
    replacement = "A" if token[-1] != "A" else "B"

    try:
        auth.decode_access_token(token[:-1] + replacement)
    except auth.AuthenticationError:
        pass
    else:
        raise AssertionError("Tampered access token was accepted")


def test_password_hash_verification_and_wrong_password():
    encoded = auth.hash_password("correct horse battery staple")

    assert auth.verify_password("correct horse battery staple", encoded)
    assert not auth.verify_password("incorrect password", encoded)
    assert not auth.verify_password("anything", "plaintext")
