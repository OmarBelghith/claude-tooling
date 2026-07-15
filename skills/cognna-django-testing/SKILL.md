---
name: cognna-django-testing
description: Testing conventions for the Cognna backend — pytest + pytest-django, factory_boy factories, APITestCase view tests, conftest fixtures, AAA structure, make targets, coverage gate. Use when writing or fixing tests in the Cognna backend.
---

# Cognna Django Testing

Merged from ECC django-tdd + python-testing, rewritten to match the actual setup. House test standards also live in `backend/.github/agents/pytest.unittest.agent.md` and `.github/instructions/backend-tests.instructions.md` — follow those where they go deeper.

## Non-negotiables

- **Always run through the Makefile / `.venv`** (`make test`, `make test-cov`) — never system `python`/`pytest`.
- Settings: `cognna.test_settings` (set in `pytest.ini`). Beat schedule is emptied there; network is blocked (`--disable-socket`); DB recreated (`--create-db`); markers are strict.
- Coverage gate: `fail_under = 52` in `.coveragerc`, matched by CI (`.github/workflows/code-integrity.yml`). Don't drop it; new code should test well above it.

## Where tests go

`app/tests/` package (never `tests.py`), one file per module under test:
`test_v2_views.py`, `test_v2_serializers.py`, `test_services.py`, `test_selectors.py`, `test_tasks.py`, `test_helpers.py`, `test_builders.py`.

## Test data: factory_boy, always

- Factories live in `app/tests/factories.py`, subclass `factory.django.DjangoModelFactory`, use `factory.Sequence`/`factory.Faker`/`django_get_or_create`.
- Named variant factories for meaningful states: `ClosedCaseFactory`, `FalsePositiveCaseFactory`, `UnassignedCaseFactory` — prefer a variant factory over post-hoc field twiddling in tests.
- Shared fixtures (organization, user, admin_user, case, …) wrap factories in `app/tests/conftest.py`. Root `conftest.py` calls `django.setup()` early and autouse-blocks SendGrid — don't fight it, mock email at the service boundary.

## Structure: Arrange-Act-Assert, mock all external deps

- View/API tests: DRF `APITestCase` + `APIClient` (`cases/tests/test_v2_views.py` is the reference). Authenticate a factory user, hit the versioned URL by namespace (`reverse("cases_v2:...")`).
- Service/selector/helper tests: plain pytest functions or classes with fixtures.
- `@patch` every external system — BigQuery (`bq_router`, `services.big_query_service`), Elasticsearch, SendGrid, Secret Manager, LLM/AI services, connectors. `--disable-socket` will fail you anyway; patch at the service class boundary, not deep in the client lib.

## What to always cover

- **Permission boundaries**: the unauthorized org/user gets 403/404, not just the happy path — tenant isolation lives in selectors, so it only exists if tested.
- **Soft delete**: `is_deleted=True` rows excluded from list/detail results.
- Serializer validation errors (bad payload → 400 with the expected field error).
- Celery tasks: idempotency (run twice, one effect) and missing-row tolerance (no raise).
- Both `user_type` branches when a selector branches on role (COGNNA_ADMIN vs MSSP/client).

## Running

```bash
make test                                   # full suite
.venv/bin/pytest cases/tests/test_services.py -x -q       # one file, fail fast
.venv/bin/pytest cases/ -k "test_cascade" -q               # by pattern
make test-cov                               # with coverage report
```

## Anti-patterns

- `Model.objects.create(...)` raw in tests instead of a factory
- Asserting on internal call order instead of observable behavior
- `force_authenticate` when the test is *about* auth (fine elsewhere)
- Sleeping/waiting on Celery — tasks are called directly as functions in unit tests
- Tests that pass only because the external dep mock returns MagicMock-anything — pin return shapes
