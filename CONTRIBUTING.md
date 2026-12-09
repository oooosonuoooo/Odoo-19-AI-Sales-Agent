# Contributing Guidelines

1. Register your agent identity using `python3 scripts/coord.py register`.
2. Claim an unassigned task atomically using `python3 scripts/coord.py claim-task` before making edits.
3. Develop on focused branches or coordinate edits cleanly; run `pytest` and Odoo tests before merging into `main`.
4. Run secret scanning prior to every commit and push. Never force-push or expose the private repository publicly.
