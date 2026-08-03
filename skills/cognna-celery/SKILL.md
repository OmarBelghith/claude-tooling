---
name: cognna-celery
description: Celery task patterns for the Cognna backend — @shared_task conventions, idempotency, retries, named queues, beat schedule, k8s workers, testing tasks. Use when adding or reviewing background jobs, scheduled tasks, or async processing in the Cognna backend.
---

# Cognna Celery Patterns

Adapted from ECC django-celery, aligned to the actual setup: app in `cognna/celery.py` (`Celery("cognna")`, `config_from_object(settings, namespace="CELERY")`, autodiscover), Redis broker, many named queues, beat schedule as a large dict in `cognna/settings.py` (~line 513), k8s worker-per-queue deployment.

## Task definition

- `@shared_task` in the app's `tasks.py` — never `@app.task`, never tasks in views/services modules.
- Follow the house decorator signature (see `cascade_fp_to_detections_task` in `cases/tasks.py`):

```python
@shared_task(
    name="cases.cascade_fp_to_detections",   # explicit dotted name, always
    bind=True,
    max_retries=3,
    default_retry_delay=60,
    soft_time_limit=540,   # warns (SoftTimeLimitExceeded) — clean up here
    time_limit=600,        # hard kill — always pair with soft
)
def cascade_fp_to_detections_task(self, case_id: int) -> None: ...
```

- **Pass PKs, never ORM instances** — objects are stale by execution time.
- Retry only on transient failures (BQ/ES/network errors), with `raise self.retry(exc=exc)`. Missing-row situations (`DoesNotExist`) log a warning and `return` — retrying can't fix them.

## Idempotency (mandatory — `CELERY_TASK_ACKS_LATE` means re-delivery happens)

Guard state transitions with a filtered `update()` or `select_for_update()` + status check:

```python
updated = Case.objects.filter(pk=case_id, status=Case.Status.OPEN).update(status=Case.Status.CLOSED, ...)
if not updated:
    logger.info(..., message="already processed, skipping")
```

Tasks that write to BigQuery must tolerate double-execution (dedup key or MERGE), not assume exactly-once.

## Queues & scheduling

- Queues are routed **per-task in `CELERY_BEAT_SCHEDULE[...]["options"]["queue"]`** (e.g. `response_every_minute`, `response_interval_job`, `response_midnight_script`, `response_result`). Adding a beat entry without a queue routes to default — usually wrong.
- New queue ⇒ new k8s worker: add `k8s/entrypoint/celery-<queue-with-dashes>.sh` following `.github/skills/add-celery-worker/SKILL.md`. Each worker also joins its `health.${POD_NAME}` queue (custom `HealthCheckTask`).
- Beat schedule is emptied in `test_settings.py` — don't rely on beat firing in tests.
- Workers clean distributed locks on `worker_ready`/`worker_shutdown` (`cleanup_all_locks`) — if your task takes a lock, release it in `finally`.

## Calling tasks

```python
task.delay(obj.pk)                                        # fire and forget
task.apply_async(args=[obj.pk], countdown=3600)           # delayed
task.apply_async(args=[obj.pk], queue="response_result")  # explicit queue
```

Never call `.apply()` (synchronous) in request paths; never do slow external I/O (BQ, ES, connectors, SendGrid, LLM calls) inline in a view — that's what tasks are for.

**Dispatching a task looked up by name/action (e.g. a generic retry endpoint choosing provision/update/revoke) — resolve the task by its imported name at call time in the *calling* module, not via a dict built in `tasks.py` that captures the task object once at import.** A dict like `{"provision": provision_task, ...}` built in `tasks.py` and imported elsewhere pins the original object; `@patch("mymodule.provision_task")` in a test only rebinds the name in `mymodule`'s namespace and never touches the dict, so the mock silently doesn't take effect and the real Celery task fires. An `if/elif` (or a dict built *inside* the calling function) referencing the module's own imported names resolves at call time and is what actually gets patched — this matches how `create()`/`partial_update()`/`destroy()`-style dispatch already works in this codebase; don't reach for a shared lookup table across modules.

## Testing

- `test_settings.py` gives you an eager-safe environment; unit-test the task function directly with `@patch` on external services, factories for data.
- Test the idempotency guard explicitly (run twice, assert single effect) and the missing-row path (must not raise).
- Tests live in `app/tests/test_tasks.py`; run via `make test-*` in `.venv` — never system pytest.

## Review checklist

- [ ] Explicit `name=`, `bind=True`, soft+hard time limits
- [ ] PKs as args, not instances
- [ ] Idempotent under re-delivery
- [ ] Retries limited to transient errors
- [ ] Queue routing declared (beat `options.queue` / `apply_async(queue=)`)
- [ ] New queue has its k8s entrypoint script
- [ ] Org access re-validated inside the task, not just at enqueue time
