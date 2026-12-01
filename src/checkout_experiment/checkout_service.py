"""HTTP entry point for a storefront payment experiment."""

from __future__ import annotations

from decimal import Decimal
from typing import Annotated

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

from .infrai import InfraiError, InfraiTransportError, infrai
from .payment_decision import assign, decide_payment, treatment_percent

app = FastAPI(title="Checkout payment experiment")


class PaymentEvent(BaseModel):
    payment_event_id: str = Field(min_length=1)
    user_id: str = Field(min_length=1)
    amount: Annotated[Decimal, Field(gt=0, decimal_places=2)]
    currency: str = Field(min_length=3, max_length=3)
    experiment_key: str = Field(default="checkout-risk-challenge", min_length=1)


class PaymentDecision(BaseModel):
    decision_id: str
    bucket: str
    action: str
    notification: dict[str, str]


@app.post("/checkout/payment-decision", response_model=PaymentDecision)
def payment_decision(event: PaymentEvent) -> PaymentDecision:
    try:
        user = infrai.auth.user.get(event.user_id)
        flag = infrai.flags.get(event.experiment_key)
        subject_id = str(user.get("id") or event.user_id)
        assignment = assign(
            event.experiment_key,
            subject_id,
            treatment_percent(flag),
        )
        outcome = decide_payment(
            payment_event_id=event.payment_event_id,
            amount=event.amount,
            currency=event.currency,
            assignment=assignment,
        )
        return PaymentDecision(
            decision_id=outcome.decision_id,
            bucket=outcome.bucket,
            action=outcome.action,
            notification=outcome.notification,
        )
    except InfraiError as exc:
        status = exc.status_code if 400 <= exc.status_code < 500 else 502
        raise HTTPException(status_code=status, detail={"code": exc.code, "error": exc.detail}) from exc
    except (InfraiTransportError, KeyError) as exc:
        raise HTTPException(status_code=503, detail="experiment dependency unavailable") from exc

