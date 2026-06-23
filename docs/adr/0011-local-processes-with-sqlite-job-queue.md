# Local Processes With a SQLite Job Queue

The private local system separates the web process, scheduler process, and worker process, with the scheduler creating work and workers executing collection, signal-development detection, research processing, deep dives, and retries. A persistent SQLite job queue records status, attempts, inputs, errors, and idempotency keys; external queues such as Redis or Celery are deferred until local concurrency requirements justify them.
