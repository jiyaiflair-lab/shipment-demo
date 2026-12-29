"""Live Slack Incoming Webhook (Block Kit) escalation service."""

from typing import Any, Optional

from ..config import settings
from .http_client import get_http_client


def _clean_url(raw: str) -> str:
    return (raw or "").strip().strip('"').strip("'").strip()


def _slack_webhook_url() -> Optional[str]:
    url = _clean_url(settings.slack_webhook_url)
    return url or None


def get_escalation_status() -> dict[str, Any]:
    """Report whether the Slack Incoming Webhook is configured."""
    url = _slack_webhook_url()
    return {
        "configured": bool(url),
        "provider": "slack" if url else "local",
        "label": "Slack Webhook" if url else "Local Audit Mode",
    }


def _build_slack_payload(exc, message: str, triggered_by: Optional[str] = None) -> dict[str, Any]:
    icon = "🚨" if exc.severity == "Critical" else "⚠️"
    top_action = (exc.rag_actions or [None])[0]
    tags = ", ".join(exc.nlp_entities or []) or "US Retail Ops"
    actor_note = f" · Escalated by {triggered_by}" if triggered_by else ""

    blocks: list[dict[str, Any]] = [
        {
            "type": "header",
            "text": {
                "type": "plain_text",
                "text": f"{icon} {exc.severity.upper()} · {exc.id}: {exc.title}"[:150],
                "emoji": True,
            },
        },
        {
            "type": "section",
            "fields": [
                {"type": "mrkdwn", "text": f"*Shipment / SKU:*\n`{exc.shipment_id}`"},
                {"type": "mrkdwn", "text": f"*SLA Timer:*\n{exc.sla_timer}"},
                {"type": "mrkdwn", "text": f"*Ops Channel:*\n`{exc.chat_channel}`"},
                {"type": "mrkdwn", "text": f"*Detected:*\n{exc.detected_at}"},
            ],
        },
        {
            "type": "section",
            "text": {
                "type": "mrkdwn",
                "text": f"*Escalation Alert:*\n>{message}",
            },
        },
    ]

    if top_action:
        blocks.append(
            {
                "type": "section",
                "text": {
                    "type": "mrkdwn",
                    "text": (
                        f"*Recommended Guide (`{top_action.get('citation', 'Ops Guide')}`):*\n"
                        f"{top_action.get('action', '')}"
                    ),
                },
            }
        )

    blocks.append(
        {
            "type": "context",
            "elements": [
                {
                    "type": "mrkdwn",
                    "text": f"Meridian Tower Control{actor_note} · Tags: {tags}",
                }
            ],
        }
    )

    return {
        "text": f"{icon} [{exc.severity}] {exc.id} ({exc.shipment_id}): {message}",
        "blocks": blocks,
    }


def dispatch_escalation_webhook(
    exc, message: str, triggered_by: Optional[str] = None
) -> dict[str, str]:
    """Send a Slack Block Kit card if SLACK_WEBHOOK_URL is set; otherwise record locally."""
    url = _slack_webhook_url()
    if not url:
        return {
            "deliveryMode": "recorded",
            "provider": "local",
            "detail": "SLACK_WEBHOOK_URL not configured in backend/.env — saved to PostgreSQL log.",
        }

    payload = _build_slack_payload(exc, message, triggered_by=triggered_by)
    try:
        resp = get_http_client().post(url, json=payload, timeout=6.0)
        resp.raise_for_status()
        return {
            "deliveryMode": "slack",
            "provider": "slack",
            "detail": f"Delivered live to Slack ({exc.chat_channel}).",
        }
    except Exception as exc_err:
        err_msg = str(exc_err)[:140] or type(exc_err).__name__
        print(f"[Slack Webhook Error] {exc.id}: {err_msg}")
        return {
            "deliveryMode": "recorded_fallback",
            "provider": "slack",
            "detail": f"Slack webhook error ({type(exc_err).__name__}); recorded in PostgreSQL.",
        }
