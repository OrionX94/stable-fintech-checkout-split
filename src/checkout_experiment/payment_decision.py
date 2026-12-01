"""Deterministic checkout assignment and risk-sensitive payment decisions."""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from decimal import Decimal
from typing import Any, Literal

Bucket = Literal["control", "treatment"]
Action = Literal["authorize", "require_3ds", "manual_review"]


@dataclass(frozen=True, slots=True)
class Assignment:
    experiment_key: str
    subject_id: str
    bucket: Bucket
    treatment_percent: int


@dataclass(frozen=True, slots=True)
class PaymentOutcome:
    decision_id: str
    bucket: Bucket
    action: Action
    notification: dict[str, str]


def treatment_percent(flag: dict[str, Any]) -> int:
    raw = flag.get("default_value", 50)
    if isinstance(raw, str):
        try:
            raw = json.loads(raw)
        except json.JSONDecodeError:
            raw = int(raw)
    if isinstance(raw, dict):
        raw = raw.get("treatment_percent", 50)
    value = int(raw)
    if not 0 <= value <= 100:
        raise ValueError("treatment_percent must be between 0 and 100")
    return value


def assign(experiment_key: str, subject_id: str, percent: int) -> Assignment:
    digest = hashlib.sha256(f"{experiment_key}:{subject_id}".encode()).digest()
    slot = int.from_bytes(digest[:8], "big") % 100
    bucket: Bucket = "treatment" if slot < percent else "control"
    return Assignment(experiment_key, subject_id, bucket, percent)


def decide_payment(
    *,
    payment_event_id: str,
    amount: Decimal,
    currency: str,
    assignment: Assignment,
) -> PaymentOutcome:
    if amount >= Decimal("1000.00"):
        action: Action = "manual_review"
    elif assignment.bucket == "treatment" and amount >= Decimal("100.00"):
        action = "require_3ds"
    else:
        action = "authorize"

    decision_id = hashlib.sha256(
        f"{payment_event_id}:{assignment.experiment_key}:{assignment.bucket}:{action}".encode()
    ).hexdigest()[:20]
    notification = {
        "decision_id": decision_id,
        "payment_event_id": payment_event_id,
        "subject_id": assignment.subject_id,
        "experiment_key": assignment.experiment_key,
        "bucket": assignment.bucket,
        "action": action,
        "amount": format(amount, ".2f"),
        "currency": currency.upper(),
    }
    return PaymentOutcome(decision_id, assignment.bucket, action, notification)

