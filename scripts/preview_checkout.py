"""Print a local checkout decision without starting the HTTP server."""

from decimal import Decimal

from checkout_experiment.payment_decision import assign, decide_payment


assignment = assign("checkout-risk-challenge", "shopper_42", 50)
outcome = decide_payment(
    payment_event_id="pay_preview_001",
    amount=Decimal("145.00"),
    currency="USD",
    assignment=assignment,
)
print(outcome.notification)

