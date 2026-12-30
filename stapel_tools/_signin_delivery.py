"""Sign-in codes on a generated project: notifications delivers them, and a
stand that cannot deliver refuses the request instead of answering 200.

stapel-auth issues a code, hands it to ``request_notification`` (the bus) and
refuses when that hand-off fails. The hand-off is the one configuration seam
for "can this deployment send at all", so a generated project puts a bus
backend there. It covers the codes auth sends through its verification
services (sign-in by email or phone, password reset, contact change); a magic
link ignores the hand-off's result, which is stapel-auth's to fix.
"""
from __future__ import annotations

#: Sign-in kinds (``_auth_model.AUTH_KINDS``) that send something to a person.
SENDING_KINDS = frozenset({"email", "phone", "magic", "password"})


def sends_codes(comp) -> bool:
    """Whether the composition has a sign-in door that needs a delivery."""
    if comp is None or not comp.has_posture:
        return False
    return comp.kinds is None or bool(SENDING_KINDS & set(comp.kinds))


SIGNIN_DELIVERY_PY = '''\
"""The bus backend that refuses a sign-in code nothing can deliver.

stapel-auth treats a failed hand-off as "not sent": it drops the code and
answers the request with an error. Without this a stand with no mail provider
answers 200 and the code goes nowhere.
"""
from django.conf import settings
from stapel_core.bus.backends.memory import MemoryBus

#: provider name -> the settings it cannot send without.
_NEEDS = {
    "resend": ("RESEND_API_KEY",),
    "mailgun": ("MAILGUN_API_KEY", "MAILGUN_DOMAIN"),
    "gatewayapi": ("GATEWAYAPI_TOKEN", "GATEWAYAPI_SENDER"),
    "twilio": ("TWILIO_ACCOUNT_SID", "TWILIO_AUTH_TOKEN", "TWILIO_PHONE_NUMBER"),
}


def why_undeliverable(channel: str) -> str:
    """Why ``channel`` ("EMAIL" or "SMS") reaches nobody; "" when it can."""
    from stapel_notifications.conf import notifications_settings

    setting = f"{channel}_PROVIDER"
    name = str(getattr(notifications_settings, setting) or "").strip()
    if name.lower() in ("", "unconfigured", "mock"):
        return f"{setting} is {name or 'empty'!r}"
    missing = [key for key in _NEEDS.get(name, ()) if not getattr(notifications_settings, key)]
    if name == "smtp" and getattr(settings, "EMAIL_HOST", "") in ("", "smtp.example.com"):
        missing.append("EMAIL_HOST")
    return f"{setting}={name} needs {', '.join(missing)}" if missing else ""


class SignInBus(MemoryBus):
    """The in-process bus; publishing an undeliverable code fails."""

    def publish(self, topic, event):
        payload = event.payload or {}
        if payload.get("notification_type") == "otp_code":
            reason = why_undeliverable("SMS" if payload.get("phone") else "EMAIL")
            if reason:
                raise RuntimeError(
                    f"Sign-in code not sent: {reason}. Set the provider in .env "
                    "(see .env.example) and recreate the service."
                )
        super().publish(topic, event)
'''


#: Django reads none of these from the environment by itself.
_MAIL_FROM_ENV = """\
EMAIL_HOST = os.getenv("EMAIL_HOST", "")
EMAIL_PORT = int(os.getenv("EMAIL_PORT") or 587)
EMAIL_HOST_USER = os.getenv("EMAIL_HOST_USER", "")
EMAIL_HOST_PASSWORD = os.getenv("EMAIL_HOST_PASSWORD", "")
EMAIL_USE_TLS = os.getenv("EMAIL_USE_TLS", "true").lower() in ("true", "1", "yes")  # noqa: CFG013
DEFAULT_FROM_EMAIL = os.getenv("DEFAULT_FROM_EMAIL") or "webmaster@localhost"
"""

#: Appended to the service's ``prod.py``.
PROD_SETTINGS_BLOCK = """
# ─── Sign-in codes ──────────────────────────────────────────────────────────
# Mail server of EMAIL_PROVIDER=smtp.
""" + _MAIL_FROM_ENV + """
# A code nothing can deliver is refused (config/signin_delivery.py). With a
# broker (STAPEL_BUS_BACKEND set) nothing is refused: a code waits on the
# broker until `python manage.py consume_notifications` reads it.
if not os.getenv("STAPEL_BUS_BACKEND"):
    STAPEL_BUS_BACKEND = "config.signin_delivery.SignInBus"
"""

#: Appended to the one-file (minimal preset) ``config/settings.py``.
MINIMAL_SETTINGS_BLOCK = """
# ─── Sign-in codes ──────────────────────────────────────────────────────────
# Outside DEBUG a code goes through EMAIL_PROVIDER / SMS_PROVIDER, and one that
# nothing can deliver is refused (config/signin_delivery.py).
if not DEBUG:
    EMAIL_BACKEND = "django.core.mail.backends.smtp.EmailBackend"
""" + "".join(f"    {line}\n" for line in _MAIL_FROM_ENV.splitlines()) + """\
    STAPEL_BUS_BACKEND = "config.signin_delivery.SignInBus"
"""

#: Appended to the service's ``dev.py`` when the local stack mocks the codes.
DEV_CODE_NOTICE = """
# Nothing is sent from this machine: stapel-auth mocks the codes. Say which.
import logging  # noqa: E402

logging.getLogger("stapel.signin").warning(
    "Local stack: no sign-in code is sent; the code is %s. Staff and superusers "
    "are refused it: they sign in with a password at /%sadmin/.",
    globals().get("STAPEL_AUTH", {}).get("MOCK_OTP_CODE", "0000"),
    globals().get("URL_PREFIX", ""),
)
"""

def env_example_block(company_name: str, *, brokered: bool = False) -> str:
    """The sign-in lines of ``.env.example``. With a message broker the refusal
    is not wired, so the text says what has to run instead."""
    outcome = _BROKERED_OUTCOME if brokered else "Left unconfigured, a code request is refused."
    return (_ENV_EXAMPLE_BLOCK.replace("{{outcome}}", outcome)
            .replace("{{company_name}}", company_name))


_BROKERED_OUTCOME = """This project publishes a code
# to the message broker and answers 200: it is NOT refused when nothing can send
# it. Codes go out only while `python manage.py consume_notifications` runs beside
# the service, and the generated compose files do not start it."""

_ENV_EXAMPLE_BLOCK = """
# ─── Sign-in codes ──────────────────────────────────────────────────────────
# Who delivers them on a stand: resend (RESEND_API_KEY), mailgun (MAILGUN_API_KEY,
# MAILGUN_DOMAIN) or smtp (EMAIL_HOST*). {{outcome}}
EMAIL_PROVIDER=unconfigured
# SMS codes: twilio (TWILIO_ACCOUNT_SID, TWILIO_AUTH_TOKEN, TWILIO_PHONE_NUMBER)
# or gatewayapi (GATEWAYAPI_TOKEN, GATEWAYAPI_SENDER).
SMS_PROVIDER=unconfigured
# The name the message is signed with; with a provider set and this empty the
# service refuses to start (stapel_notifications.E007).
COMPANY_NAME={{company_name}}
"""
