# Cloud pipeline setup

The hosted workflow uses n8n for generation, Google Drive for staging, and
GitHub Actions for rendering and YouTube upload. Use a dedicated Google account
or project that can access only the material this pipeline needs. Install the
[local renderer](INSTALL.md) separately if you only need offline rendering.

## Google OAuth and Drive

1. Create a Google Cloud project. Enable Google Drive API and YouTube Data API v3.
2. Create a Desktop app OAuth client and download `client_secret.json`.
3. Generate the refresh credentials on a trusted machine with a browser.

   ```bash
   python -m pip install ".[oauth]"
   python - <<'PY'
   import os

   from google_auth_oauthlib.flow import InstalledAppFlow

   flow = InstalledAppFlow.from_client_secrets_file("client_secret.json", [
       "https://www.googleapis.com/auth/drive",
       "https://www.googleapis.com/auth/youtube.upload",
   ])
   creds = flow.run_local_server(port=0)
   with os.fdopen(os.open("token.json", os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600),
                  "w", encoding="utf-8") as file:
       file.write(creds.to_json())
   PY
   ```

   In the consent screen's Testing mode, refresh tokens can expire after seven
   days. YouTube can restrict uploads from unaudited API projects to private.
   [Google OAuth guidance](https://developers.google.com/identity/protocols/oauth2)
   · [YouTube videos.insert](https://developers.google.com/youtube/v3/docs/videos/insert)

4. Create a project folder in My Drive. Inside it, create `music/` with mood
   subfolders such as `calm/`, `energetic/`, `suspense/`, `emotional/`, `dark/`,
   and `motivation/`. Add music you have rights to use.
5. Share the project folder with the Google identity used by n8n, if it differs from
   the render worker. The generation workflow creates `bizbolt-run-<execution-id>/`
   subfolders under the project and names the individual asset folders automatically.

For a legacy producer or a manual run with pre-staged inputs, place the assets
directly under the project folder using `input/`, `images/`, `audio/`,
`script/`, `video/`, `category/`, and `metadata/`. The renderer expects intro
and main recordings containing `intro` and `main` in their names, a
`category/category.txt` matching a music folder, and `title.txt`,
`description.txt`, and `tags.txt` under `metadata/`. Keep one input batch
in a legacy project at a time.

## GitHub and n8n

Set these under your fork's **Settings → Secrets and variables → Actions**.

| Secret | Value |
|---|---|
| `DRIVE_CREDENTIALS` | Contents of the Desktop app client JSON. |
| `YOUTUBE_TOKEN` | Contents of `token.json`. |
| `MAIN_FOLDER_ID` | ID of the project folder containing the music and run folders. |
| `N8N_CLEANUP_WEBHOOK` | Optional HTTPS URL that receives status. Use a status-only receiver. |

| GitHub variable | Default | Role |
|---|---|---|
| `YOUTUBE_PRIVACY` | `private` | Use `unlisted` or `public` to opt into wider visibility. |
| `YOUTUBE_MADE_FOR_KIDS` | `false` | Set `true` when your upload is designated for kids. |
| `BIZBOLT_CLEANUP` | `false` | Opt in with `true` to move working files to Drive Trash after success. |
| `WHISPER_MODEL` | `medium` | Select a Whisper model. Smaller models require fewer CPU resources. |
| `WHISPER_LANGUAGE` | `en` | Language code or `auto`. |

1. On a dedicated self-hosted n8n worker, install FFmpeg and Edge TTS
   (`python -m pip install edge-tts`). Make both binaries available to Code nodes.
   Allow `child_process,fs` using `NODE_FUNCTION_ALLOW_BUILTIN` in the process
   that runs the nodes. Use `N8N_CONCURRENCY_PRODUCTION_LIMIT=1` in regular mode
   or a dedicated worker with concurrency 1 in queue mode.
   [n8n concurrency controls](https://docs.n8n.io/hosting/scaling/concurrency-control/)
2. Install the Tavily community node used by the templates. Import the four
   generation workflows from [n8n/workflows](../n8n/workflows). Bind OpenRouter,
   Tavily, Mistral, Google Drive, Telegram, and Hugging Face credentials to their
   nodes. Update model IDs for your providers if needed.
3. In `youtube-automation`, replace `YOUR_PROJECT_FOLDER_ID`,
   `YOUR_TELEGRAM_CHAT_ID`, and `YOUR_GITHUB_USERNAME`. Adjust the repository
   name in the dispatch URL if you renamed your fork. Select all child workflows
   in the Execute Workflow nodes and enable waiting for completion.
4. Give the GitHub header credential a fine-grained token scoped to the fork
   with **Contents: write**, required for repository dispatch. The rendering
   workflow's own token uses **Contents: read**.
   [Repository dispatch API](https://docs.github.com/en/rest/repos/repos#create-a-repository-dispatch-event)
5. Enable Actions and activate the entry workflow. Keep the upload private for
   your first run. Set the Schedule Trigger to your intended cadence or disable it.
6. When upgrading, deactivate the old Drive cleanup trigger and any cleanup
   webhook receiver that deletes files. Existing Drive folders and OAuth
   credentials can be reused. The legacy manual cleanup export has its own
   disabled gate and is optional.

## Recovery and concurrency

- A workflow dispatch can pass `run_folder_id` to retry an isolated run. A
  successful upload records `BIZBOLT_YOUTUBE_PUBLISHED.txt` in that folder and
  a rerun skips publishing it.
- Failed uploads try to save `video/PENDING_YOUTUBE_UPLOAD.mp4` while retaining
  the inputs. Check YouTube Studio before retrying. Download or move the pending
  video and, for isolated runs, move `BIZBOLT_YOUTUBE_ATTEMPTED.txt` after
  confirming that retry is appropriate. A record of an attempted upload blocks
  automatic reruns even if the worker lost the upload response.
- GitHub queues render jobs per repository. Run one repository per Drive project.
  Direct launches, including `python pipeline.py`, share an OS lock on the same
  host and lock directory. Set `BIZBOLT_LOCK_DIR` to a shared private directory
  for services on that host. Schedule any direct runner separately from GitHub.
- Cleanup snapshots files in the working folders and moves them to Trash after
  an upload succeeds. Keep cleanup off when using legacy folders with shared
  assets. To recover a file moved by cleanup, restore it from Drive Trash.
- For `invalid_grant`, check access to the YouTube channel and Drive project,
  repeat authorization, and update the token secret. For provider failures,
  check the failed n8n node and its credentials before rerunning the producer.
