# Dispute status API runbook

Interface: INT-CARD-DISPUTE-STATUS. Owner: card-servicing@example.com.

## Escalation
1. On-call for group card-servicing (card-servicing@example.com).
2. If the payment processing platform is failing, escalate to its on-call.
3. If token validation fails broadly, escalate to the enterprise IdP team.

## Failure modes
- Upstream timeout or 5xx: calls time out after 2s and are retried up to 3 attempts; the API then returns 502.
- Upstream 404: returned to the caller as 404.
- Missing/invalid token: 401. Check the IdP and token audience.
- Missing DISPUTES_API_KEY: 502; check the secret store injection.
- Replayed POST: the first response is replayed for 24h per Idempotency-Key.
