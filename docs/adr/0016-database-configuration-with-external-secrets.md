# Database Configuration With External Secrets

Editable product configuration such as source definitions, schedules, briefing windows, model identifiers, and ranking thresholds is stored in SQLite and managed through the local UI. Credentials remain external environment or local secret references, are never returned through the API, and appear in the UI only as configured status; logs, errors, jobs, and LLM call records must redact secret values.
