# Dispute status API runbook

Interface: INT-CARD-DISPUTE-STATUS. Owner: card-servicing (card-servicing@example.com).

## Escalation

1. On-call for card-servicing handles the alert.
2. If the payment processing platform is failing, page its on-call.
3. If the enterprise IdP is failing (503 on all calls), page the identity team.

## Failure modes

- Producer timeout or 5xx: calls are retried up to 3 times (2s timeout each), then the API returns 502. Logs carry `failure_class` `producer_timeout` or `producer_5xx`.
- Producer unreachable: 502, `failure_class` `producer_unreachable`.
- IdP unavailable or not configured: 503; requests are never allowed through unvalidated.
- Duplicate note POST: a repeated `Idempotency-Key` replays the first response for 24h.
- Missing `PAYMENTS_API_KEY`: producer rejects calls, surfacing as 502. Set it from the secret store.
