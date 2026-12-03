"""Giriş bilgisi doğrulama (sunucuya gitmeden)."""

import pytest

from studypulse.auth import AuthError, _translate, validate_credentials


@pytest.mark.parametrize("email,password", [("yanlis-eposta", "12345678"), ("a@b.co", "kisa")])
def test_bad_credentials_are_rejected_locally(email, password):
    with pytest.raises(AuthError):
        validate_credentials(email, password)


def test_supabase_errors_are_translated_without_leaking_details():
    err = _translate(Exception("Invalid login credentials"))
    assert str(err) == "E-posta veya şifre hatalı."
    assert "beklenmeyen-iç-ayrıntı" not in str(_translate(Exception("beklenmeyen-iç-ayrıntı")))
