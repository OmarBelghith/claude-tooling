---
name: cognna-django-security
description: Security review checklist and secure-coding patterns for the Cognna backend — tenant isolation, DRF permission/serializer exposure, secrets, raw SQL/BigQuery injection, file uploads, throttling. Use when writing, reviewing, or security-auditing Cognna backend code.
---

# Cognna Django Security

Adapted from ECC django-security + security rules, trimmed to what applies to a multi-tenant SIEM backend (JWT cookie auth, org-scoped data, BigQuery/Elasticsearch side channels). Cognna already runs bandit (`.bandit.yml`) and weekly semgrep in CI — this skill is the review-time complement.

## Tenant isolation (the #1 risk class here)

Multi-tenancy is enforced **explicitly in selectors**, not by middleware or managers — so every new read path is a potential cross-org leak.

- [ ] Every selector method scopes by organization via `user.user_type` branching; only `User.COGNNA_ADMIN` may see cross-org data.
- [ ] Every detail/update/delete path validates org access (`validate_organization_access`-style helper) — `get_object_or_404(pk=...)` alone is an IDOR.
- [ ] `ElasticsearchService` and BQ routers are constructed with the correct `Organization` — passing a user-supplied org id without access validation is a cross-tenant query.
- [ ] Exports and async report tasks (Celery) re-check access at execution time — the requesting user's permissions may have changed between enqueue and run.

## DRF exposure

- [ ] No `fields = "__all__"` — explicit `fields` tuple; sensitive/internal columns stay out of list serializers.
- [ ] `read_only_fields` covers `id`, timestamps, `added_by`, `organization` where applicable — an org FK writable through a serializer is a tenant-hop.
- [ ] Every ViewSet declares permissions (`ActionBasedPermission` map or explicit `permission_classes`) — don't silently rely on the global default.
- [ ] Throttle scopes on expensive/abuse-prone endpoints (auth, export, AI triage) — named scopes already exist in `REST_FRAMEWORK`.
- [ ] User-supplied rich text goes through `SanitizeFieldsMixin`; never `mark_safe()` on user input without `escape()` first.

## Injection

- [ ] ORM for Postgres; if `raw()` is unavoidable, `%s` params only — never f-strings.
- [ ] BigQuery SQL goes through `bq_router.py` (it has placeholder validation) — never string-interpolate user input into BQ SQL, including table/dataset names (resolve via `global_helper/bq_helpers.py`).
- [ ] Elasticsearch query bodies built from user input must use match/term parameters, not string-concatenated query_string DSL.
- [ ] No `eval()`/`exec()`/`pickle.loads` on external data (connectors/log ingestion payloads count as external).

## Secrets & config

- [ ] No hardcoded secrets — GCP Secret Manager or env vars; required secrets fail loudly at startup.
- [ ] `@csrf_exempt` only on genuine webhook endpoints (connectors), and those must verify a signature or shared secret instead.
- [ ] `DEBUG` never forced on outside `local_settings.py`; env branching stays in `cognna/settings.py` (`SERVER_ENVIRONMENT`).
- [ ] pre-commit `detect-private-key` passing; anything exposed gets rotated, not just removed.

## File uploads (connectors, marketplace, evidence attachments)

- [ ] Validate MIME by magic bytes AND cross-check extension; enforce size limit.
- [ ] Store in GCS with generated object names — never user-controlled paths (traversal).
- [ ] Never serve uploads back with user-controlled Content-Type.

## Error handling & logging

- [ ] Errors go through `cognna.custom_exception_handler` — no raw tracebacks or internal identifiers in API responses.
- [ ] Security-relevant events (auth failures, permission denials, cross-org attempts) logged via `centralized_logger` with structured kwargs; never log tokens, passwords, or raw log-source payloads containing customer data.

## Verification commands

```bash
bandit -c .bandit.yml -r . -ll          # matches CI config
python manage.py check --deploy         # Django security check
grep -rn "fields = '__all__'\|fields = \"__all__\"" --include='*serializers*'
grep -rn "csrf_exempt" --include='*.py' | grep -v tests
```
