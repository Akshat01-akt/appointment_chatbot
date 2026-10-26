from app.core.security import hash_password, hash_token, new_token, verify_password


def test_password_hash_verifies_and_is_salted() -> None:
    a = hash_password("correct horse battery staple")
    b = hash_password("correct horse battery staple")
    assert a != b
    assert a.startswith("$argon2id$")
    assert verify_password(a, "correct horse battery staple")


def test_wrong_password_and_garbage_hash_are_rejected() -> None:
    assert not verify_password(hash_password("one password here"), "another password")
    assert not verify_password("not-a-hash", "anything")


def test_tokens_are_unique_and_hashed_deterministically() -> None:
    t1, t2 = new_token(), new_token()
    assert t1 != t2
    assert len(t1) >= 40
    assert hash_token(t1) == hash_token(t1)
    assert hash_token(t1) != t1
