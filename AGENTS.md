# AGENTS.md

## Project

- A Python 3.12 service built with FastAPI.
- Code lives in `src/app/`. The app object is `app` in `src/app/main.py`.
- Tests live in `tests/` and run with pytest.

## Commands

- Install: `pip install -r requirements.txt`
- Test: `pytest`
- Run: `uvicorn app.main:app --app-dir src --reload`

## Conventions

- Add or update tests with every change.
- Keep the health check at `GET /health` working.

<!-- governance:begin -->
## Governance

This repository builds against an approved governance release. The pipeline fetches that
release into `.governance/` before you start. It is never committed.

**Decided before you start**
- `.architecture/pattern-application.yaml` is the approved claim. It records the interface,
  its data classification, its timeouts, retries and idempotency, and its observability, as
  agreed at intake.
- `.architecture/grants/` holds the grant that approves the pattern for this component. Never
  edit anything in `.architecture/grants/`. Changing the claim voids the grant and needs
  re-approval, so if the claim looks wrong, say so in your commit message instead of editing it.
- `config/integration.yaml` names the stack, the app entrypoint and the auth dependency.
  Keep those values and add the settings the pattern asks for.
- `catalog-info.yaml` is this component's catalog entry, including its service tier.

**Read before you write code**
- The granted pattern: `.governance/agent/patterns/PAT-001_standard_api_integration.v1.md`.
  Section 7 lists its checks, and section 12 lists the code and files they expect.
- The requirements of the standards it satisfies: `.governance/agent/requirements.json`. Each
  has an id, `must` or `should`, and the checks that evidence it.
- The rest of the governance body is in `.governance/agent/`: every pattern, standard and
  principle. Read whatever helps, but the grant covers PAT-001 only.

**The bar**

Run the checker before you push, and treat its result as the bar:

```bash
python -m pattern_verify run --repo . --patterns-dir .governance/agent/patterns --catalog-dir .governance/agent/catalog --stage pr --mode warn --out pattern-verify-out
```

The same checker runs on the pull request in enforce mode. If you cannot meet a check, say
which one and why in your commit message: the workflow puts your commit messages in the pull
request description. Never work around a check.

Never commit `.governance/` or `pattern-verify-out/`.
<!-- governance:end -->
