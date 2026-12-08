# Changelog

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
- Tests, CI, license and project documentation
