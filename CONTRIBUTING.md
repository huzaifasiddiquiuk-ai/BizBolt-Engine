# Contributing

Open an issue with the problem and a reproducible example for larger changes.
Branch from `main` and keep changes focused. Follow the
[code of conduct](CODE_OF_CONDUCT.md).

```bash
python -m pip install -r requirements-dev.txt
ruff check .
python -m pytest -ra
python -m build
python -m twine check --strict dist/*
```

Install FFmpeg, FFprobe and Noto fonts to run the media and text checks.
Prefer generated or redistributable fixtures. Cloud tests use mocks.
When updating n8n exports, remove credential bindings, private IDs, pinned
data, and instance IDs. Document configuration and migration changes where
developers will use them.

Builds produce a wheel and sdist. Install the wheel in a clean environment,
change out of the checkout, and run `bizbolt-short --help` and a small render.
The Verify distribution workflow publishes build artifacts to GitHub Actions
for review. PyPI uploads require a separate release decision.

[Report security issues privately](SECURITY.md).
