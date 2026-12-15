# Changelog

## 1.1.0 (unreleased)

- Added a public local Python API, validated JSON settings, configurable typography,
  timed Unicode captions, structured CLI logs, and an offline demo.
- Decode narration before allocating frames. Bound encoding resources and
  crossfade work, preserve narration through music and caption passes, and
  replace output atomically after rendering.
- Make YouTube uploads private by default and Drive cleanup opt-in. Scope
  producer assets per run and serialize cloud jobs. Preserve rendered media
  and upload markers when a publish attempt needs review.
- Expand Python CI, verify wheel and sdist installation, and replace automatic
  PyPI publishing with distribution artifacts for review.

## 1.0.0 - 2026-12-08

### Fixed
- The workflow did not pass `MAIN_FOLDER_ID` to the second and third stages
- Square images were stretched to fill the 9:16 frame
- Crossfades made the video shorter than the voiceover
- Script text was placed inside a shell command in the main voiceover node
- A full stop instead of a comma joined two YouTube tags

### Changed
- Shared code moved into the `bizbolt` package
- n8n workflows moved to `n8n/workflows` with private IDs replaced by placeholders
- Retired Gemini 2.0 models replaced with `google/gemini-3.5-flash-lite`

### Added
- `bizbolt-short`: make a captioned video locally with no account or API key
- Demo workflow that renders a sample video without any secrets
- `YOUTUBE_PRIVACY`, `WHISPER_MODEL` and `WHISPER_LANGUAGE` settings
- Tests, CI, license and project documentation
