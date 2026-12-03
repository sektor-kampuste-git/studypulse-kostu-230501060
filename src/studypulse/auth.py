"""E-posta ve şifreyle giriş (Supabase Auth).

Şifreler hiçbir zaman bizim kodumuzda saklanmaz; doğrudan Supabase'e gönderilir.
Her tarayıcı oturumu kendi istemcisini kullanır, böylece bir kullanıcının oturum
anahtarı başka bir kullanıcının isteğine karışmaz.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from studypulse.config import Settings

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


class AuthError(RuntimeError):
    """Kullanıcıya gösterilecek Türkçe giriş hatası."""


@dataclass(frozen=True)
class SignedInUser:
    """Giriş yapmış kullanıcı."""

    id: str
    email: str


def validate_credentials(email: str, password: str) -> None:
    """Sunucuya gitmeden önce bariz hataları yakalar."""
    if not EMAIL_RE.match(email.strip()):
        raise AuthError("Geçerli bir e-posta adresi yazın.")
    if len(password) < 8:
        raise AuthError("Şifre en az 8 karakter olmalı.")


def _translate(err: Exception) -> AuthError:
    text = str(err).lower()
    if "invalid login" in text or "invalid credentials" in text:
        return AuthError("E-posta veya şifre hatalı.")
    if "already registered" in text or "already exists" in text:
        return AuthError("Bu e-postayla zaten bir hesap var; giriş yapmayı deneyin.")
    if "email not confirmed" in text:
        return AuthError("E-posta adresiniz henüz onaylanmamış.")
    if "rate limit" in text:
        return AuthError("Çok fazla deneme yapıldı; birkaç dakika sonra tekrar deneyin.")
    return AuthError("Giriş sırasında bir sorun oluştu; tekrar deneyin.")


class AuthService:
    """Tek bir tarayıcı oturumunun Supabase istemcisi ve giriş durumu."""

    def __init__(self, settings: Settings) -> None:
        """Oturuma özel Supabase istemcisi oluşturur."""
        from supabase import create_client

        if not settings.database_enabled:
            raise AuthError("SUPABASE_URL ve SUPABASE_KEY ayarlanmamış.")
        self.client = create_client(
            str(settings.supabase_url).rstrip("/"), settings.supabase_key.get_secret_value()
        )
        self.user: SignedInUser | None = None

    def _set_session(self, response) -> SignedInUser:
        if response.session is None or response.user is None:
            raise AuthError(
                "Hesap oluşturuldu ama oturum açılamadı. E-posta onayı açıksa gelen "
                "kutunuzu kontrol edin."
            )
        self.client.postgrest.auth(response.session.access_token)
        self.user = SignedInUser(response.user.id, response.user.email or "")
        return self.user

    def sign_up(self, email: str, password: str) -> SignedInUser:
        """Yeni hesap oluşturup giriş yapar."""
        validate_credentials(email, password)
        try:
            response = self.client.auth.sign_up({"email": email.strip(), "password": password})
        except Exception as err:
            raise _translate(err) from err
        return self._set_session(response)

    def sign_in(self, email: str, password: str) -> SignedInUser:
        """Var olan hesapla giriş yapar."""
        validate_credentials(email, password)
        try:
            response = self.client.auth.sign_in_with_password(
                {"email": email.strip(), "password": password}
            )
        except Exception as err:
            raise _translate(err) from err
        return self._set_session(response)

    def sign_out(self) -> None:
        """Oturumu kapatır."""
        try:
            self.client.auth.sign_out()
        finally:
            self.user = None
