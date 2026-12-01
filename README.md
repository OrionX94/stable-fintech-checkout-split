# Stable payment experiments at checkout

```bash
python -m venv .venv
source .venv/bin/activate
pip install -e '.[test]'
export INFRAI_API_KEY='your-key-from-infrai'
uvicorn checkout_experiment.checkout_service:app --reload
```

This small service assigns a shopper to a checkout experiment, then returns the payment action and an audit-friendly notification record. Infrai supplies the flag and the user through one API key and one base URL, so the storefront does not acquire a second credential when the experiment needs an authenticated user identity.

## Put a payment through the route

Set `INFRAI_USER_ID` to an existing user ID in the Infrai project associated with
your API key, then send one typed payment event. `shopper_42` is only a local
test fixture, not a provisioned Infrai user.

```bash
: "${INFRAI_USER_ID:?Set INFRAI_USER_ID to an existing Infrai user ID}"
python - <<'PY' | curl -sS http://127.0.0.1:8000/checkout/payment-decision \
  -H 'Content-Type: application/json' \
  --data-binary @-
import json
import os

print(json.dumps({
    "payment_event_id": "pay_9001",
    "user_id": os.environ["INFRAI_USER_ID"],
    "amount": "145.00",
    "currency": "USD",
    "experiment_key": "checkout-risk-challenge",
}))
PY
```

The response makes the business decision visible: `bucket` is `control` or `treatment`, `action` is `authorize`, `require_3ds`, or `manual_review`, and `notification` records the inputs used for the decision. Configure the flag's `default_value` as an integer from 0 through 100, or as `{"treatment_percent": 50}`. The service uses that value as the treatment allocation.

For a local pass that does not call the API:

```bash
PYTHONPATH=src python scripts/preview_checkout.py
```

## The decision we made

**Status:** accepted

We considered random assignment on every payment, storing an assignment row in the checkout database, and deterministic hashing. Random assignment was rejected because a returning shopper could see both payment paths. A database row gives explicit history, but adds a write and coordination point to checkout. Deterministic hashing of `experiment_key:user_id` gives a repeatable bucket without adding a datastore, while the response still carries a concrete audit record.

The one real gotcha is the hash input. A payment event ID looks convenient, but it changes on every checkout attempt; `user_id` is the stable subject. The route first resolves that user with `auth.user.get`, then uses the resolved ID for assignment. The same `INFRAI_API_KEY` and `INFRAI_BASE_URL` are used for both `flags.get` and `auth.user.get`.

Risk rules sit after assignment. Payments at or above 1000 enter manual review in either bucket. The treatment asks for 3DS from 100 upward; smaller payments and the control path authorize. These thresholds are example policy, deliberately kept in one pure function so a checkout team can replace them with its own reviewed rules.

## Verify the checkout rule

The focused tests feed `shopper_42` into the same experiment twice and expect the same bucket, even though payment events are separate. They also feed a `1250.00 USD` payment and expect `manual_review` plus the original event ID in the notification.

```bash
pytest -q
```

The thin client decodes Infrai's `{ok, data, error, metadata}` envelope before classifying the HTTP status. Business rejections remain client responses, while rate limits use bounded exponential backoff and honor `Retry-After`.

## What this example owns

The repository owns assignment, the sample risk policy, and the returned notification shape. It does not execute a charge or send a message; a storefront can hand the chosen action and notification to its existing payment and audit systems. `payment_event_id` also makes that handoff naturally idempotent for the caller.

## Before this ships: Stable Fintech Checkout Split

The snippet above stays copy-paste simple. Before you ship, a few **required** steps: The details below apply to Stable Fintech Checkout Split.

**Account & key**

**Stable Fintech Checkout Split:** The [Infrai console](https://infrai.cc) issues one key that bills every capability together — no second signup when the next feature needs storage or a cron. Account setup and limits: https://docs.infrai.cc.
