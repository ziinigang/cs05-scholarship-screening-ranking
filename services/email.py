"""Result notices through the Resend email API (key in .env). Without a key it is simulated."""
import html
import os

import requests

import config
from pipeline.exceptions import EmailServiceError


def build_message(name, status, rank, score, decision=None, scholarship=None):
    safe = html.escape(name)
    program = f" for <b>{html.escape(scholarship)}</b>" if scholarship else ""
    if status == "eligible":
        subject = "Scholarship screening result: you are on the ranked list"
        body = (f"<p>Hello {safe},</p><p>You are ranked <b>#{rank}</b>{program} "
                f"with a score of {score}.</p>")
    else:
        subject = "Scholarship screening result"
        body = (f"<p>Hello {safe},</p><p>Your application{program} did not meet "
                "the eligibility rules this round.</p>")
    if decision in config.DECISION_LABELS:
        label = config.DECISION_LABELS[decision]
        subject = f"Scholarship decision: {label}"
        body += f"<p>Committee decision: <b>{html.escape(label)}</b>.</p>"
    return subject, body


def send_result_email(to_email, name, status, rank, score, decision=None, scholarship=None):
    subject, body = build_message(name, status, rank, score, decision, scholarship)
    key = os.environ.get("EMAIL_API_KEY", "")
    if not key:
        return {"mode": "simulated", "to": to_email, "subject": subject}
    try:
        res = requests.post(
            config.RESEND_URL,
            headers={"Authorization": f"Bearer {key}"},
            json={"from": os.environ.get("EMAIL_FROM", "onboarding@resend.dev"),
                  "to": [to_email], "subject": subject, "html": body},
            timeout=8)
        res.raise_for_status()
    except requests.RequestException as exc:
        raise EmailServiceError("Email service is unavailable right now") from exc
    return {"mode": "live", "to": to_email, "subject": subject}
