---
name: cognna-redis
description: Redis patterns for the Cognna backend — cache-aside with the Django cache API, key naming, TTL strategy, distributed locks, stampede prevention, and keeping cache use tenant-safe. Use when adding caching, locks, or rate limiting in the Cognna backend.
---

# Cognna Redis Patterns

Adapted from ECC redis-patterns, trimmed to what the backend actually uses Redis for: Celery broker, Django cache, and distributed locks (workers run `cleanup_all_locks` on start/shutdown — locks are an established pattern here).

## Cache-aside (default pattern)

```python
from django.core.cache import cache

def get_org_dashboard_stats(organization_id: int) -> dict:
    cache_key = f"dashboard_stats:org:{organization_id}"
    stats = cache.get(cache_key)
    if stats is None:
        stats = DashboardSelector.compute_stats(organization_id=organization_id)
        cache.set(cache_key, stats, timeout=60 * 15)
    return stats
```

- Always go through the Django cache API, not a raw `redis.Redis()` client — keeps serialization, key prefixing, and backend config in one place.
- **Tenant safety**: any cached value derived from org data MUST have the org id in the key. A cache key like `dashboard_stats` shared across orgs is a data leak, same severity as an unscoped selector.
- Cache only derived/aggregate data. Never cache permission or access-control decisions — a stale grant is a security bug.

## Key naming & TTL

- Pattern: `resource:scope:id[:field]` — e.g. `case_summary:org:42`, `connector_status:org:42:conn:7`.
- Every key gets a TTL. No TTL = leak that survives until eviction bites something else.
- TTL by volatility: fast-changing stats 1–5 min; expensive aggregates 15–60 min; near-static reference data hours. When writing through a service, invalidate (`cache.delete(key)`) rather than waiting out the TTL.

## Invalidation

Prefer **delete-on-write in the service class** (the write path already lives in one place — `services.py`):

```python
class CaseService:
    def update(self, case: Case, data: dict) -> Case:
        ...
        cache.delete(f"case_summary:org:{case.organization_id}")
```

For families of keys, keep a set of member keys and delete the set's members — never `KEYS pattern*` in production (O(N) scan blocks Redis).

## Distributed locks

For "only one worker does X" (beat jobs on multiple replicas, per-org sync jobs):

```python
lock_key = f"lock:inventory_sync:org:{organization_id}"
if not cache.add(lock_key, "1", timeout=600):   # SET NX with TTL
    logger.info(..., message="sync already running, skipping")
    return
try:
    ...
finally:
    cache.delete(lock_key)
```

- `cache.add` is atomic (SET NX). Always set a TTL ≥ the task's hard `time_limit` so a killed worker can't wedge the lock forever.
- Release in `finally`. The worker-level `cleanup_all_locks` on start/shutdown is the backstop, not the mechanism.

## Stampede prevention

For expensive computations behind a hot key, take a short lock around the recompute so only one caller rebuilds while others serve stale-or-wait:

```python
value = cache.get(key)
if value is None:
    if cache.add(f"{key}:building", "1", timeout=30):
        value = compute()
        cache.set(key, value, timeout=900)
        cache.delete(f"{key}:building")
    else:
        time.sleep(0.2)  # brief wait, then re-read
        value = cache.get(key) or compute()
```

## Anti-patterns

- Raw `redis.Redis()` in domain code (config drift, no key prefix)
- Unbounded keys (no TTL), org-less keys for org data
- `KEYS`/`SCAN`-based invalidation in request paths
- Caching querysets/model instances (pickle fragility across deploys) — cache primitives/dicts
- Using Redis as system-of-record for anything (it's a cache and broker here, nothing else)
