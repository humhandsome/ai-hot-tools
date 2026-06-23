# Conservative V2 Data Migration

The operational intelligence loop introduces a v2 schema rather than reusing MVP tables whose meanings combine source items, topics, conclusions, and brief presentations. Existing candidate signals migrate with one initial source snapshot, existing hotspots migrate only as historical daily brief items with incomplete evidence where necessary, fixture sources exist only in development and tests, and the old schema remains as a read-only backup until migration validation is complete.
