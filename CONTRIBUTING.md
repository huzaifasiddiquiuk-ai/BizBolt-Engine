# Contributing

Bug reports and pull requests are welcome.

1. Open an issue first for large changes.
2. Branch from `main`.
3. Run `ruff check .` and `pytest` before opening a pull request.
4. When exporting n8n workflows, remove folder IDs, pinned data and instance IDs.
   `tests/test_workflows.py` checks for these.

Never commit credentials, tokens or media you do not have the right to share.
