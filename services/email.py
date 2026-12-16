"""Shared Resend transport. An accepted request is not proof of inbox delivery."""
import html
import os
import re
from ipaddress import ip_address
from urllib.parse import urlsplit

import requests

import config
from pipeline.exceptions import EmailServiceError


def valid_address(address):
    """Accept ordinary ASCII mailbox addresses with a fully qualified domain."""
    if not isinstance(address, str) or len(address) > 254 or address.count("@") != 1:
        return False
    local, domain = address.split("@")
    labels = domain.split(".")
    return (0 < len(local) <= 64 and all(
        re.fullmatch(r"[a-zA-Z0-9!#$%&'*+/=?^_`{|}~-]+", part) for part in local.split("."))
        and len(labels) >= 2 and not labels[-1].isdigit()
        and all(re.fullmatch(r"[A-Za-z0-9](?:[a-zA-Z0-9-]{0,61}[A-Za-z0-9])?", label)
                for label in labels))


def _is_loopback(host):
    if host == "localhost":
        return True
    try:
        return ip_address(host).is_loopback
    except ValueError:
        return False


def _origin(*, loopback_only=False):
    value = os.environ.get("APP_BASE_URL", "").strip().removesuffix("/")
    # Require a bare origin. Never derive verification links from request headers.
    if not re.fullmatch(r"https?://(?:[A-Za-z0-9.-]+|\[::1\])(?::[0-9]+)?", value,
                        flags=re.ASCII | re.IGNORECASE):
        return None
    try:
        parts = urlsplit(value)
        if not parts.hostname or parts.port == 0:
            return None
    except ValueError:
        return None
    if loopback_only:
        return value if _is_loopback(parts.hostname) else None
    if parts.scheme == "https" or parts.hostname in ("localhost", "127.0.0.1"):
        return value
    return None


def _send(to_email, subject, content, path, action):
    key = os.environ.get("EMAIL_API_KEY", "").strip()
    sender = os.environ.get("EMAIL_FROM", "").strip()
    test_mode = os.environ.get("EMAIL_TEST_MODE", "").strip().lower() == "true"
    origin = _origin(loopback_only=test_mode)
    if not key or not valid_address(sender) or not origin or to_email.lower().endswith("@scholar.test"):
        return {"mode": "simulated"}
    if not valid_address(to_email):
        raise EmailServiceError("The registered address is invalid.")
    if test_mode:
        # Never redirect someone else's confirmation link to the test mailbox.
        recipient = os.environ.get("EMAIL_TEST_RECIPIENT", "").strip()
        if (sender.lower() != "onboarding@resend.dev" or not valid_address(recipient)
                or to_email.lower() != recipient.lower()):
            return {"mode": "simulated"}
    elif sender.lower().endswith("@resend.dev"):
        return {"mode": "simulated"}
    link = html.escape(origin + path, quote=True)
    body = f'{content}<p><a href="{link}">{action}</a></p>'
    try:
        response = requests.post(
            config.RESEND_URL, headers={"Authorization": f"Bearer {key}"},
            json={"from": sender, "to": [to_email], "subject": subject, "html": body},
            timeout=8, allow_redirects=False)
        response.raise_for_status()
        data = response.json()
        provider_id = data.get("id") if isinstance(data, dict) else None
        if not (200 <= response.status_code < 300 and isinstance(provider_id, str)
                and provider_id.strip()):
            raise EmailServiceError("Provider acceptance could not be confirmed.")
    except (requests.RequestException, ValueError):
        raise EmailServiceError("Provider acceptance could not be confirmed.") from None
    return {"mode": "accepted", "provider_id": provider_id}


def send_verification_email(to_email, token, minutes):
    # The URL fragment stays out of HTTP access logs. The confirmation page POSTs it.
    content = (f"<p>Confirm your scholarship account email within {minutes} minutes. "
               "Only the newest link works. If you did not request this, ignore this message.</p>")
    return _send(to_email, "Verify your scholarship account email", content,
                 "/verify-email#" + token, "Review and confirm email")


def send_result_email(to_email, scholarship, decision, status):
    label = html.escape(config.DECISION_LABELS[decision])
    content = (f"<p>Program: {html.escape(scholarship)}</p>"
               f"<p>Committee decision: {label}. Application status: {html.escape(status)}.</p>"
               "<p>Sign in and open My applications to view the latest result.</p>")
    return _send(to_email, "Scholarship decision available", content,
                 "/applicant-dashboard", "View my applications")
