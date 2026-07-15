---
name: cognna-django-patterns
description: Cognna backend architecture patterns — app layout, versioned DRF ViewSets, serializer conventions, services/selectors split, TableMetaData soft-delete models, org-scoped queries. Use when writing or reviewing code in the Cognna backend repo (Django/DRF).
---

# Cognna Django Patterns

Adapted from ECC django-patterns, rewritten against the actual Cognna backend conventions. Canonical source: `backend/.github/copilot.instructions.md` — when in doubt, that file wins.

## Layout

- Apps are **flat at repo root** (`cases/`, `organizations/`, `inventory/`, …) — no `apps/` package.
- Project config lives in `cognna/` (`settings.py`, `celery.py`, `urls.py`, `routers.py`, `middleware.py`).
- Settings split by **inheritance, not a package**: `cognna/prod_settings.py`, `staging_settings.py`, `local_settings.py`, `test_settings.py` all do `from .settings import *` and override. Never create a `settings/` directory.
- Cross-cutting code: `common/`, `utils/`, `global_helper/`, `global_selectors/`, `global_constants/`, `permissions/`. External-system clients live in the top-level `services/` app (`big_query_service.py`, `elastic_search_service.py`, `ai_triage_service.py`) — distinct from per-app `services.py`.

## Per-app module responsibilities

| Module | Holds | Never holds |
|---|---|---|
| `models.py` | Data structure only, subclass `utils.parent_model.TableMetaData` | Business logic |
| `services.py` | Write-path business logic as classes (`CaseService`), ctor takes `user`/`request`, wraps writes in `transaction.atomic()` | Query logic |
| `selectors.py` | Read/query logic: classes with `@staticmethod`, keyword-only args (`get_cases_for_user(*, user)`); also `FilterSet` classes | Writes |
| `api/views/v2_views.py` | Thin `ModelViewSet`s delegating to services/selectors | ORM queries, business rules |
| `api/serializers/v2_serializers.py` | Serializers split per operation | Business logic |
| `tasks.py` | `@shared_task` Celery tasks | — |
| `helpers.py` / `builders.py` / `constants.py` | App utilities, query builders, constants | — |

## Models

- Subclass `TableMetaData` — gives `added_by`, `date_created`, `date_updated`, and soft-delete (`is_deleted`, `deleted_by`, `date_deleted`, `can_be_deleted`).
- **Soft delete is the norm**: filter `is_deleted=False` in selectors; never hard-delete by default.
- Tenant FK: `organization = models.ForeignKey(Organization, ...)` on domain models. There is **no automatic tenant filter** — scoping is explicit in selectors.

## DRF conventions

- New endpoints go in `api/views/v2_views.py` as `viewsets.ModelViewSet`; register in `urls/v2_urls.py` with `NoRootViewRouter(trailing_slash=False)` (from `cognna/routers.py`), set `app_name` (e.g. `"cases_v2"`) and `basename=`.
- Permissions: default is `IsAuthenticated` (global); per-view use `ActionBasedPermission` from `permissions/permissions.py` with an `action_permissions` dict mapping permission class → action names.
- Serializers: **split per operation** (`CaseCreateSerializer`, `CaseUpdateSerializer`, `CaseListSerializer`, `CaseDetailSerializer`), selected in `get_serializer_class()`. Explicit `fields` tuple + `read_only_fields`; never `fields = "__all__"`. Nested reads via `read_only=True` nested serializers; writes via `PrimaryKeyRelatedField(write_only=True, source=...)`. Apply `SanitizeFieldsMixin` where user-supplied text is stored.
- Pagination: `utils/pagination/custom_pagination.py::CustomPagination` — applied per-view, always on list endpoints.
- Filtering: `django-filter` is the global backend; declare `filterset_class` (FilterSet lives in `selectors.py`) plus `filters.OrderingFilter`.
- Document endpoints with `drf-spectacular` (`@extend_schema`, `OpenApiParameter`, `inline_serializer`).

## Query patterns

- Org scoping is done in selectors, branching on `user.user_type` (`User.COGNNA_ADMIN` sees all; MSSP/client admins narrowed to their org set). Every new selector must scope; use `validate_organization_access`-style helpers.
- `select_related`/`prefetch_related` in selectors — never let views trigger N+1s. Complex `annotate`/`Subquery`/`Coalesce` expressions belong in selectors or `builders.py`.
- Analytical/detection data lives in **BigQuery** — go through `bq_router.py` (`get_bq_router_for_org`/`get_bq_router_for_user`) and `global_helper/bq_helpers.py`, never instantiate `bigquery.Client` directly. Log/hunt queries go through `services/elastic_search_service.py::ElasticsearchService(organization=...)`. Postgres is system-of-record for app models.

## Style

- Ruff only (lint + format): 120 cols, double quotes, py312 target. The legacy `.flake8` (79 cols) is stale — ruff wins.
- Type hints on all function params and returns. Docstrings with Args/Returns sections.
- Logging via `centralized_logger.logger.get_logger(__name__)` with structured kwargs (`service_name`, `method_name`, `message`) — never `print()`, never bare `logging.getLogger`.
