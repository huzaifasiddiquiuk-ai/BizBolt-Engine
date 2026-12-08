# Setup guide

## 1. Google Cloud

1. Create a project and enable **Google Drive API** and **YouTube Data API v3**.
2. Create an OAuth client of type **Desktop app** and download it as `client_secret.json`.
3. Create a token on a machine with a browser:

   ```bash
   pip install google-auth-oauthlib
   python - <<'PY'
   from google_auth_oauthlib.flow import InstalledAppFlow
   flow = InstalledAppFlow.from_client_secrets_file("client_secret.json", [
       "https://www.googleapis.com/auth/drive",
       "https://www.googleapis.com/auth/youtube.upload",
   ])
   print(flow.run_local_server(port=0).to_json())
   PY
   ```

Never commit either file.

Two Google rules to know:

- While the OAuth consent screen is in **Testing**, refresh tokens expire after 7 days.
- Uploads from an API project that has not passed YouTube's audit may be locked
  to private.

## 2. Google Drive

Create one folder for the project with these subfolders:

```
input/  script/  images/  audio/  video/  temp/  check/  category/  metadata/
music/calm/  music/energetic/  music/suspense/
music/emotional/  music/dark/  music/motivation/
```

Put music you have the right to use in each `music/` folder.

## 3. GitHub secrets

In your fork: **Settings > Secrets and variables > Actions**.

| Secret | Value |
|---|---|
| `DRIVE_CREDENTIALS` | Contents of `client_secret.json` |
| `YOUTUBE_TOKEN` | The JSON printed in step 1 |
| `MAIN_FOLDER_ID` | ID of the project folder in Drive |
| `N8N_CLEANUP_WEBHOOK` | Optional URL that receives run status |

Optional settings on the **Variables** tab:

| Variable | Default | Use |
|---|---|---|
| `YOUTUBE_PRIVACY` | `public` | Set to `private` for test runs |
| `WHISPER_MODEL` | `medium` | `small` is faster and less accurate |
| `WHISPER_LANGUAGE` | `en` | Language of the voiceover |

Then enable Actions on the **Actions** tab.

## 4. n8n

The n8n host needs `ffmpeg` and `edge-tts` (`pip install edge-tts`), and the Code
nodes need `NODE_FUNCTION_ALLOW_BUILTIN=child_process,fs`.

1. Install the community node `@tavily/n8n-nodes-tavily`
   (**Settings > Community nodes**).
2. Import the five files from `n8n/workflows`.
3. Add credentials: OpenRouter, Tavily, Mistral, Google Drive, Telegram, a header
   credential for Hugging Face, and a header credential for GitHub (a fine-grained
   token limited to your fork, with **Contents: read and write**).
4. Replace every `YOUR_..._FOLDER_ID` with the matching Drive folder ID.
5. Replace `YOUR_GITHUB_USERNAME` in the HTTP Request node of `youtube-automation`.
6. Re-select the target workflow in each **Execute Workflow** node.
7. Restrict the Telegram Trigger to your own chat ID.
8. Activate the workflows.

## Troubleshooting

| Problem | Fix |
|---|---|
| "Another run holds the lock" | If no run is active, delete `PIPELINE_RUNNING.lock` from the project folder |
| `PENDING_YOUTUBE_UPLOAD.mp4` in `video/` | The upload limit was reached. Upload it by hand, then empty `input/`, `images/`, `audio/`, `metadata/` and `video/` before the next run, or old and new files get mixed |
| `invalid_grant` | The refresh token expired. Repeat step 1 |
| Model not found in n8n | Pick a current model in the chat model node |
