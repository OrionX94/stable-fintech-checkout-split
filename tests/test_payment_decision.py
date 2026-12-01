from decimal import Decimal

from checkout_experiment.payment_decision import assign, decide_payment


def test_same_shopper_keeps_bucket_across_payment_events() -> None:
    first = assign("checkout-risk-challenge", "shopper_42", 50)
    second = assign("checkout-risk-challenge", "shopper_42", 50)

    assert first.bucket == second.bucket


def test_large_payment_always_enters_manual_review() -> None:
    assignment = assign("checkout-risk-challenge", "shopper_42", 100)
    outcome = decide_payment(
        payment_event_id="pay_9001",
        amount=Decimal("1250.00"),
        currency="usd",
        assignment=assignment,
    )

    assert outcome.action == "manual_review"
    assert outcome.notification["amount"] == "1250.00"
    assert outcome.notification["payment_event_id"] == "pay_9001"

