# Dispute status API runbook

Interface `INT-CARD-DISPUTE-STATUS`, owner `card-servicing` (card-servicing@example.com).
Dashboard: https://grafana.example.com/d/dispute-status-api

## Escalation

1. On-call for `card-servicing` handles pages from the error-rate and latency alerts.
2. If the cause is the payment processing platform, escalate to that platform's on-call.
3. If token validation fails, escalate to the enterprise IdP team.

Find a request by the `X-Correlation-ID` value; every log line carries `correlation_id` and `interface_id`.

## Failure modes

- **Payment platform slow or down**: calls time out after 2s and are retried up to 3 attempts. Clients see 504/502. Check `failure_class` in logs (`upstream_timeout`, `upstream_unreachable`, `upstream_5xx`).
- **PAYMENTS_API_KEY missing or rejected**: 503 / `failure_class=config`. Fix the secret in the approved secret store and redeploy.
- **IdP unavailable**: 503 `idp_unavailable`; callers cannot be authenticated, the service fails closed.
- **Duplicate note submissions**: safe; the same `Idempotency-Key` replays the first response for 24h. The store is per-process, so a restart forgets keys.
