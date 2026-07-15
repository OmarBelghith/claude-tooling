---
name: cognna-postgres
description: PostgreSQL patterns for the Cognna backend — indexing, data types, migration safety, soft-delete-aware indexes, pagination, and the Postgres/BigQuery/Elasticsearch boundary. Use when writing migrations, designing models, or fixing slow queries in the Cognna backend.
---

# Cognna Postgres Patterns

Adapted from ECC postgres-patterns (Supabase RLS material dropped — Cognna tenancy is app-level via `organization` FKs and selectors, not RLS).

## Data store boundary — decide first

| Data | Store | Access via |
|---|---|---|
| App models, system-of-record | Postgres | Django ORM (selectors) |
| Detections, analytics, threat data | BigQuery | `bq_router.py` + `global_helper/bq_helpers.py` |
| Logs, hunts | Elasticsearch | `services/elastic_search_service.py` |

Don't build Postgres tables for high-volume append-only detection/log data — that belongs in BQ/ES.

## Indexing

- **Index every FK you filter or join on** — `organization` FKs especially, since every tenant-scoped selector filters on them.
- Composite order: equality columns first, then range — `Index(fields=["organization", "status", "-date_created"])` serves `org = X AND status = Y AND date_created > Z`.
- **Soft-delete partial indexes**: most queries filter `is_deleted=False`, so use `Index(fields=[...], condition=Q(is_deleted=False), name="...")` — smaller and faster than indexing dead rows.
- GIN for JSONField containment queries; BRIN for huge append-mostly time-series tables.

## Data types

| Use case | Correct | Avoid |
|---|---|---|
| Timestamps | `DateTimeField` (tz-aware, `USE_TZ`) | naive datetimes |
| Money/scores | `DecimalField` | `FloatField` |
| Free text | `TextField` | `CharField(max_length=255)` "just because" |
| Enum-ish status | `TextChoices` + CharField | bare ints |

## Migration safety (multi-replica k8s deploys — old code runs against new schema)

- Removing a column/table is **two deployments**: 1) stop referencing + make nullable, 2) drop.
- Adding `NOT NULL` requires a default or backfill migration first.
- Data migrations: `RunPython` with `reverse_code` (use `migrations.RunPython.noop` if truly one-way and say why); batch large backfills — an unbatched `UPDATE` on a big table takes an exclusive-ish lock for its full duration.
- New index on a large table: `AddIndexConcurrently` (with `atomic = False`) to avoid blocking writes.
- `python manage.py makemigrations --check` must be clean — CI enforces it.

## Query patterns

- Cursor pagination over OFFSET for anything unbounded (`WHERE id > last ORDER BY id LIMIT n`) — `CustomPagination` is page-number based, fine for UI lists, wrong for export/sync loops.
- Existence: `.exists()`, count: `.count()` — never `len(qs)` or truthiness on a queryset you don't iterate.
- Bulk writes: `bulk_create`/`bulk_update`, and `update_fields=` on single saves to avoid clobbering concurrent writers.
- Lock ordering for multi-row `select_for_update`: `ORDER BY id` to prevent deadlocks; keep transactions short — never hold one across a BQ/ES/HTTP call.

## Diagnostics

```sql
-- slowest queries
SELECT query, mean_exec_time, calls FROM pg_stat_statements ORDER BY mean_exec_time DESC LIMIT 10;
-- unindexed FKs
SELECT conrelid::regclass, a.attname FROM pg_constraint c
JOIN pg_attribute a ON a.attrelid = c.conrelid AND a.attnum = ANY(c.conkey)
WHERE c.contype = 'f' AND NOT EXISTS (
  SELECT 1 FROM pg_index i WHERE i.indrelid = c.conrelid AND a.attnum = ANY(i.indkey));
-- dead tuples / bloat
SELECT relname, n_dead_tup, last_vacuum FROM pg_stat_user_tables WHERE n_dead_tup > 1000 ORDER BY n_dead_tup DESC;
```
