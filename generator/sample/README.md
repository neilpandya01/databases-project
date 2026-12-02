# Shared data sample

Snapshot date is 2026-12-01. Cart timestamps are in UTC.

These six CSVs contain synthetic rows for developing the MongoDB and Redis loaders. Sarah has `user_id = 1` and active cart `3001`. Reuse these IDs when generating events and session data.

Use `quantity_available` for the Redis stock counts. Variants `5001` and `5003` are below five units. An empty `parent_category_id` means the category has no parent. An empty `size` means size does not apply.
