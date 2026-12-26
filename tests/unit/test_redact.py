import pytest

from guard.redact import redact, redact_text


@pytest.mark.unit
def test_redact_password_key() -> None:
    assert redact({"password": "secret", "engine": "mysql"}) == {  # pragma: allowlist secret
        "password": "[redacted]",
        "engine": "mysql",
    }


@pytest.mark.unit
def test_redact_nested() -> None:
    payload = {"auth": {"token": "abc", "user": "guard"}}
    assert redact(payload)["auth"]["token"] == "[redacted]"
    assert redact(payload)["auth"]["user"] == "guard"


@pytest.mark.unit
def test_redact_pem() -> None:
    pem = "-----BEGIN " + "RSA PRIVATE KEY-----\nabc\n-----END " + "RSA PRIVATE KEY-----"
    assert "[redacted-pem]" in redact_text(pem)


@pytest.mark.unit
def test_redact_bearer() -> None:
    assert redact_text("Authorization: Bearer abc.def") == "Authorization: Bearer [redacted]"


@pytest.mark.unit
def test_redact_list() -> None:
    assert redact(["ok", {"api_key": "x"}]) == ["ok", {"api_key": "[redacted]"}]
