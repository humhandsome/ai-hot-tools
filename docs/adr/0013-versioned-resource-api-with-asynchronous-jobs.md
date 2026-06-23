# Versioned Resource API With Asynchronous Jobs

The React application communicates with a versioned `/api/v1` resource API that exposes domain resources rather than database tables. Collection, research processing, brief generation, deep dives, and other long-running operations return `202 Accepted` with a persistent job identifier, while pagination, validation, and error shapes remain consistent; legacy HTML routes remain only during migration.
