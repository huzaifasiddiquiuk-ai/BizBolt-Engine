# Engineering review

The review covered the renderer, cloud scripts, tests, packaging and dependencies,
documentation, GitHub Actions, and all five n8n exports. Git history review included
the fetched branches and release tag. Gitleaks scanning of that history returned
zero findings with secret redaction enabled.

| Area | Finding in 1.0.0 | Change in 1.1.0 |
|---|---|---|
| API and CLI | Rendering orchestration lived inside CLI argument handling. | Public local API with typed timestamps and validated settings. CLI keeps its existing input options. |
| Video timeline | Each crossfade re-encoded the preceding timeline. Clip count could outgrow the frame budget. | Bounded fan-in, explicit frame accounting, and adaptive crossfades. |
| Audio and caption timing | Container duration included padding and ASS distributed time equally among words. | PCM-based frame budgets, per-word ASS timing, silence-aware grouping, and independent picture and audio joins. |
| Text and temporary files | Caption font and position were fixed. Failed CLI writes could replace output. | Unicode font configuration, temporary workspaces, and atomic output replacement. |
| Cloud concurrency | A non-atomic Drive marker covered only the final stage. n8n producers wrote to shared asset folders. | Whole-job Actions concurrency, an OS-backed lock for local runs, and isolated n8n staging. |
| YouTube and Drive | Default public visibility, permanent cleanup, and deletion before replacing existing files. | Private uploads, opt-in Trash cleanup, in-place Drive updates, and attempt and success records. |
| External input and failures | Unbounded Google chunk loops, filename-derived download paths, and fixed n8n TTS paths. | Bounded per-request and transfer limits, generated local names, sanitized errors, and private TTS directories. |
| Workflows and distribution | Single-version test CI, a network-dependent demo, and automatic PyPI publishing on release. | Five-version test CI, offline demo, least-privilege pinned actions, and build verification without publishing. |

The automated checks cover real FFmpeg output, short clips, caption onset and end,
Arabic and Devanagari rendering, malformed inputs, output recovery, and cloud
behavior using mocks. The n8n exports have JSON, connection, and embedded JavaScript
checks. Live n8n imports and provider calls, OAuth refresh against an actual account,
YouTube upload, and locally downloaded Whisper models require a configured deployment
to verify. The local lock coordinates processes on one host. The hosted queue
coordinates runs in one repository.

[Benchmarks](BENCHMARKS.md) · [Cloud setup and recovery](SETUP.md) · [Public API](API.md)
